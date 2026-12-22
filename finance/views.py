from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import APIError
from families.access import current_member

from . import services
from .models import Transaction
from .serializers import (
    SummaryQuerySerializer,
    SummarySerializer,
    TransactionFilterSerializer,
    TransactionSerializer,
)


def _require_self_or_manager(member, member_id):
    if not member.is_manager and member_id != member.pk:
        raise APIError("forbidden", "Faqat o'zingiz uchun yozuv qo'sha olasiz.", 403)


class TransactionMixin:
    serializer_class = TransactionSerializer
    queryset = Transaction.objects.none()  # for schema generation only

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.member = current_member(request)
        services.require_finance_access(self.member)

    def get_queryset(self):
        return services.visible_transactions(self.member)

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "member": getattr(self, "member", None)}


@extend_schema_view(get=extend_schema(parameters=[TransactionFilterSerializer]))
class TransactionListView(TransactionMixin, generics.ListCreateAPIView):
    def filter_queryset(self, queryset):
        query = TransactionFilterSerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        filters = dict(query.validated_data)
        if month := filters.pop("month", None):
            start, end = services.month_range(month)
            filters.update(occurred_at__gte=start, occurred_at__lt=end)
        return queryset.filter(**filters)

    def create(self, request, *args, **kwargs):
        """201 for a new record, 200 with the stored one when client_id was already used."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        _require_self_or_manager(self.member, data["member_id"])
        try:
            with transaction.atomic():
                serializer.save(family=self.member.family, created_by=self.member)
        except IntegrityError:
            existing = self.get_queryset().filter(client_id=data.get("client_id")).first()
            if data.get("client_id") is None:
                raise
            if existing is None:  # the id belongs to a record this member may not see
                raise APIError("client_id_conflict", "client_id band.", 409) from None
            return Response(self.get_serializer(existing).data)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class TransactionDetailView(TransactionMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete"]

    def _require_edit(self, instance):
        if not services.can_edit(self.member, instance):
            raise APIError("forbidden", "Bu yozuvni o'zgartira olmaysiz.", 403)

    def perform_update(self, serializer):
        self._require_edit(serializer.instance)
        member_id = serializer.validated_data.get("member_id", serializer.instance.member_id)
        _require_self_or_manager(self.member, member_id)
        serializer.save()

    def perform_destroy(self, instance):
        self._require_edit(instance)
        instance.delete()


class SummaryView(APIView):
    @extend_schema(parameters=[SummaryQuerySerializer], responses=SummarySerializer)
    def get(self, request):
        member = current_member(request)
        query = SummaryQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        month = query.validated_data.get("month") or timezone.localdate()
        return Response(SummarySerializer(services.monthly_summary(member, month)).data)
