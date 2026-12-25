from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import APIError
from families.access import current_member
from pharmacies.models import Organization
from pharmacies.views import StaffMixin

from . import services
from .demand import demand_for
from .models import Reservation
from .serializers import (
    DemandSerializer,
    PharmacyReservationFilterSerializer,
    PharmacyReservationSerializer,
    ReservationSerializer,
    ReserveSerializer,
)


class ReservationListView(generics.ListAPIView):
    serializer_class = ReservationSerializer
    queryset = Reservation.objects.none()  # for schema generation only

    def get_queryset(self):
        return services.visible_reservations(current_member(self.request))

    @extend_schema(request=ReserveSerializer, responses={201: ReservationSerializer})
    def post(self, request):
        member = current_member(request)
        data = ReserveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        reservation = services.reserve(member, **data.validated_data)
        return Response(ReservationSerializer(reservation).data, status=status.HTTP_201_CREATED)


class ReservationCancelView(APIView):
    @extend_schema(request=None, responses=ReservationSerializer)
    def post(self, request, pk):
        member = current_member(request)
        reservation = get_object_or_404(services.visible_reservations(member), pk=pk)
        if member.role == "child":
            raise APIError("forbidden", "Bekor qilish uchun ruxsat yo'q.", 403)
        return Response(ReservationSerializer(services.cancel(reservation)).data)


def _own_reservations(staff):
    services.expire_stale()
    return Reservation.objects.select_related("product").filter(
        branch__organization=staff.organization
    )


@extend_schema_view(get=extend_schema(parameters=[PharmacyReservationFilterSerializer]))
class PharmacyReservationListView(StaffMixin, generics.ListAPIView):
    serializer_class = PharmacyReservationSerializer
    queryset = Reservation.objects.none()  # for schema generation only

    def get_queryset(self):
        query = PharmacyReservationFilterSerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        return _own_reservations(self.staff).filter(**query.validated_data)


class _PharmacyActionView(StaffMixin, APIView):
    step = None

    @extend_schema(request=None, responses=PharmacyReservationSerializer)
    def post(self, request, pk):
        reservation = get_object_or_404(_own_reservations(self.staff), pk=pk)
        moved = type(self).step(reservation)
        return Response(PharmacyReservationSerializer(moved).data)


class ConfirmView(_PharmacyActionView):
    step = staticmethod(services.confirm)


class RejectView(_PharmacyActionView):
    step = staticmethod(services.reject)


class CompleteView(_PharmacyActionView):
    step = staticmethod(services.complete)


class DemandView(StaffMixin, APIView):
    @extend_schema(responses=DemandSerializer)
    def get(self, request):
        organization = self.staff.organization
        if (
            organization.status != Organization.Status.APPROVED
            or organization.license_expires < timezone.localdate()
        ):
            raise APIError("not_approved", "Hisobot faqat tasdiqlangan dorixonalar uchun.", 403)
        return Response(DemandSerializer(demand_for(organization)).data)


class NotFoundReportView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        services.report_not_found(request.user, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
