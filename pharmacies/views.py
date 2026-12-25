from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .access import current_staff, own_branch_or_400, require_not_blocked, require_owner
from .auth import ApiKeyAuthentication
from .models import ApiKey, Branch, ImportRow, Offer, PriceImport, Staff
from .serializers import (
    ApiKeyCreatedSerializer,
    ApiKeySerializer,
    ApplySerializer,
    BranchSerializer,
    ImportRowFilterSerializer,
    ImportRowSerializer,
    ImportUploadSerializer,
    OfferCreateSerializer,
    OfferFilterSerializer,
    OfferSerializer,
    OrganizationSerializer,
    PharmacyProfileSerializer,
    PriceImportSerializer,
    RowMatchSerializer,
    StaffCreateSerializer,
    StaffSerializer,
    SyncSerializer,
)


def _validated(serializer_class, data, **kwargs):
    serializer = serializer_class(data=data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer


def _profile(staff):
    return PharmacyProfileSerializer(staff).data


class StaffMixin:
    """Resolves the caller's pharmacy; a blocked one may read but not change anything."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.staff = current_staff(request)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            require_not_blocked(self.staff)


class OrganizationCreateView(APIView):
    @extend_schema(request=OrganizationSerializer, responses={201: PharmacyProfileSerializer})
    def post(self, request):
        data = _validated(OrganizationSerializer, request.data).validated_data
        staff = services.register_organization(request.user, **data)
        return Response(_profile(staff), status=status.HTTP_201_CREATED)


class ProfileView(StaffMixin, APIView):
    @extend_schema(responses=PharmacyProfileSerializer)
    def get(self, request):
        return Response(_profile(self.staff))

    @extend_schema(request=OrganizationSerializer, responses=PharmacyProfileSerializer)
    def patch(self, request):
        require_owner(self.staff)
        serializer = _validated(
            OrganizationSerializer,
            request.data,
            instance=self.staff.organization,
            partial=True,
        )
        services.update_organization(self.staff.organization, serializer.validated_data)
        return Response(_profile(self.staff))


class BranchListView(StaffMixin, generics.ListCreateAPIView):
    serializer_class = BranchSerializer
    queryset = Branch.objects.none()  # for schema generation only

    def get_queryset(self):
        return Branch.objects.filter(organization=self.staff.organization).order_by("id")

    def perform_create(self, serializer):
        require_owner(self.staff)
        serializer.save(organization=self.staff.organization)


class BranchDetailView(StaffMixin, generics.RetrieveUpdateAPIView):
    """Branches are switched off with is_active, never deleted."""

    serializer_class = BranchSerializer
    queryset = Branch.objects.none()  # for schema generation only
    http_method_names = ["get", "patch"]

    def get_queryset(self):
        return Branch.objects.filter(organization=self.staff.organization)

    def perform_update(self, serializer):
        require_owner(self.staff)
        serializer.save()


class StaffListView(StaffMixin, generics.ListAPIView):
    serializer_class = StaffSerializer
    queryset = Staff.objects.none()  # for schema generation only

    def get_queryset(self):
        require_owner(self.staff)
        return (
            Staff.objects.select_related("user")
            .filter(organization=self.staff.organization)
            .order_by("id")
        )

    @extend_schema(request=StaffCreateSerializer, responses={201: StaffSerializer})
    def post(self, request):
        require_owner(self.staff)
        data = _validated(StaffCreateSerializer, request.data).validated_data
        member = services.add_staff(self.staff.organization, **data)
        return Response(StaffSerializer(member).data, status=status.HTTP_201_CREATED)


class StaffDetailView(StaffMixin, APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        if pk != self.staff.pk:  # anyone may leave, only owners remove others
            require_owner(self.staff)
        member = get_object_or_404(Staff, pk=pk, organization=self.staff.organization)
        services.remove_staff(member)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _own_offers(staff):
    return Offer.objects.select_related("product").filter(branch__organization=staff.organization)


@extend_schema_view(get=extend_schema(parameters=[OfferFilterSerializer]))
class OfferListView(StaffMixin, generics.ListAPIView):
    serializer_class = OfferSerializer
    queryset = Offer.objects.none()  # for schema generation only

    def get_queryset(self):
        query = _validated(OfferFilterSerializer, self.request.query_params)
        return _own_offers(self.staff).filter(**query.validated_data)

    @extend_schema(request=OfferCreateSerializer, responses={200: OfferSerializer})
    def post(self, request):
        """Create or replace the offer of one product in one branch."""
        data = dict(_validated(OfferCreateSerializer, request.data).validated_data)
        branch = own_branch_or_400(self.staff.organization, data.pop("branch_id"))
        quantity = data.get("quantity")
        offer, _ = Offer.objects.update_or_create(
            branch=branch,
            product=data.pop("product"),
            defaults={
                "price": data["price"],
                "quantity": quantity,
                "in_stock": quantity != 0,
                "confirmed_at": timezone.now(),
            },
        )
        return Response(OfferSerializer(offer).data)


class OfferDetailView(StaffMixin, APIView):
    @extend_schema(request=OfferSerializer, responses=OfferSerializer)
    def patch(self, request, pk):
        """Any change, even an empty one, re-confirms the offer as of now."""
        offer = get_object_or_404(_own_offers(self.staff), pk=pk)
        serializer = _validated(OfferSerializer, request.data, instance=offer, partial=True)
        extra = {"confirmed_at": timezone.now()}
        changes = serializer.validated_data
        if "quantity" in changes and "in_stock" not in changes:
            extra["in_stock"] = changes["quantity"] != 0
        serializer.save(**extra)
        return Response(serializer.data)


def _own_imports(staff):
    return PriceImport.objects.filter(branch__organization=staff.organization)


class ImportListView(StaffMixin, generics.ListAPIView):
    serializer_class = PriceImportSerializer
    queryset = PriceImport.objects.none()  # for schema generation only
    parser_classes = [MultiPartParser]

    def get_queryset(self):
        return _own_imports(self.staff)

    @extend_schema(
        request={"multipart/form-data": ImportUploadSerializer},
        responses={201: PriceImportSerializer},
    )
    def post(self, request):
        """Check a file without changing any offer."""
        data = _validated(ImportUploadSerializer, request.data).validated_data
        branch = own_branch_or_400(self.staff.organization, data["branch_id"])
        price_import = services.create_import(
            branch, request.user, data["file"], data.get("mapping")
        )
        return Response(PriceImportSerializer(price_import).data, status=status.HTTP_201_CREATED)


class ImportDetailView(StaffMixin, APIView):
    @extend_schema(responses=PriceImportSerializer)
    def get(self, request, pk):
        price_import = get_object_or_404(_own_imports(self.staff), pk=pk)
        return Response(PriceImportSerializer(price_import).data)


class ImportApplyView(StaffMixin, APIView):
    @extend_schema(request=ApplySerializer, responses=PriceImportSerializer)
    def post(self, request, pk):
        price_import = get_object_or_404(_own_imports(self.staff), pk=pk)
        data = _validated(ApplySerializer, request.data).validated_data
        price_import = services.apply_import(price_import, **data)
        return Response(PriceImportSerializer(price_import).data)


@extend_schema_view(get=extend_schema(parameters=[ImportRowFilterSerializer]))
class ImportRowListView(StaffMixin, generics.ListAPIView):
    serializer_class = ImportRowSerializer
    queryset = ImportRow.objects.none()  # for schema generation only

    def get_queryset(self):
        price_import = get_object_or_404(_own_imports(self.staff), pk=self.kwargs["pk"])
        query = _validated(ImportRowFilterSerializer, self.request.query_params)
        return price_import.rows.select_related("product").filter(**query.validated_data)


class ImportRowMatchView(StaffMixin, APIView):
    @extend_schema(request=RowMatchSerializer, responses=ImportRowSerializer)
    def post(self, request, pk, row_id):
        price_import = get_object_or_404(_own_imports(self.staff), pk=pk)
        row = get_object_or_404(price_import.rows, pk=row_id)
        data = _validated(RowMatchSerializer, request.data).validated_data
        row = services.match_row(price_import, row, data["product"])
        return Response(ImportRowSerializer(row).data)


class ApiKeyListView(StaffMixin, generics.ListAPIView):
    serializer_class = ApiKeySerializer
    queryset = ApiKey.objects.none()  # for schema generation only

    def get_queryset(self):
        require_owner(self.staff)
        return ApiKey.objects.filter(organization=self.staff.organization, revoked_at__isnull=True)

    @extend_schema(request=ApiKeySerializer, responses={201: ApiKeyCreatedSerializer})
    def post(self, request):
        require_owner(self.staff)
        data = _validated(ApiKeySerializer, request.data).validated_data
        key = services.create_api_key(self.staff.organization, request.user, data["name"])
        return Response(ApiKeyCreatedSerializer(key).data, status=status.HTTP_201_CREATED)


class ApiKeyDetailView(StaffMixin, APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        require_owner(self.staff)
        key = get_object_or_404(ApiKey, pk=pk, organization=self.staff.organization)
        key.revoked_at = key.revoked_at or timezone.now()
        key.save(update_fields=["revoked_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PriceSyncView(APIView):
    """For the pharmacy's own system: the API key is the only credential accepted."""

    authentication_classes = [ApiKeyAuthentication]

    @extend_schema(request=SyncSerializer, responses=PriceImportSerializer)
    def post(self, request):
        data = dict(_validated(SyncSerializer, request.data).validated_data)
        branch = own_branch_or_400(request.auth.organization, data.pop("branch_id"))
        price_import = services.sync_prices(branch, request.user, **data)
        return Response(PriceImportSerializer(price_import).data)
