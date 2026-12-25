from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.serializers import OfferQuerySerializer
from core.errors import APIError
from families.access import current_member

from . import services
from .models import DoseLog, Medication
from .serializers import (
    DoseCreateSerializer,
    DoseLogSerializer,
    DoseSerializer,
    MedicationSerializer,
    RefillSerializer,
    ScheduleQuerySerializer,
)


def _require_manager_or_owner(member, member_id):
    if not member.is_manager and member.pk != member_id:
        raise APIError("forbidden", "Faqat o'zingizning dorilaringizni boshqara olasiz.", 403)


class MedicationMixin:
    serializer_class = MedicationSerializer
    queryset = Medication.objects.none()  # for schema generation only

    def get_queryset(self):
        return services.visible_medications(self.member)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.member = current_member(request)

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "member": getattr(self, "member", None)}


class MedicationListView(MedicationMixin, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        _require_manager_or_owner(self.member, serializer.validated_data["member_id"])
        if self.member.role == "child":
            raise APIError("forbidden", "Dori qo'shish uchun ruxsat yo'q.", 403)
        serializer.save(family=self.member.family)


class MedicationDetailView(MedicationMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete"]

    def _require_edit(self, medication):
        _require_manager_or_owner(self.member, medication.member_id)
        if self.member.role == "child":
            raise APIError("forbidden", "Dorini o'zgartirish uchun ruxsat yo'q.", 403)

    def perform_update(self, serializer):
        self._require_edit(serializer.instance)
        new_owner = serializer.validated_data.get("member_id", serializer.instance.member_id)
        _require_manager_or_owner(self.member, new_owner)
        serializer.save()

    def perform_destroy(self, instance):
        self._require_edit(instance)
        instance.is_active = False  # dose history is kept
        instance.save(update_fields=["is_active"])


class ScheduleView(APIView):
    @extend_schema(parameters=[ScheduleQuerySerializer], responses=DoseSerializer(many=True))
    def get(self, request):
        member = current_member(request)
        query = ScheduleQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        doses = services.daily_schedule(
            member,
            query.validated_data.get("date") or timezone.localdate(),
            query.validated_data.get("member_id"),
        )
        return Response(DoseSerializer(doses, many=True).data)


class RefillView(APIView):
    @extend_schema(parameters=[OfferQuerySerializer], responses=RefillSerializer(many=True))
    def get(self, request):
        member = current_member(request)
        query = OfferQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        items = services.refills(
            member, query.validated_data["location"], query.validated_data["sort"]
        )
        return Response(RefillSerializer(items, many=True).data)


class DoseCreateView(APIView):
    @extend_schema(request=DoseCreateSerializer, responses={201: DoseLogSerializer})
    def post(self, request, pk):
        member = current_member(request)
        medication = get_object_or_404(services.visible_medications(member), pk=pk)
        data = DoseCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        log = services.log_dose(member, medication, **data.validated_data)
        return Response(DoseLogSerializer(log).data, status=status.HTTP_201_CREATED)


class DoseUndoView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, pk, log_id):
        member = current_member(request)
        medication = get_object_or_404(services.visible_medications(member), pk=pk)
        services.undo_dose(get_object_or_404(DoseLog, pk=log_id, medication=medication))
        return Response(status=status.HTTP_204_NO_CONTENT)
