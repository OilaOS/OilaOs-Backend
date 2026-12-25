from django.utils import timezone
from rest_framework import serializers

from catalog.models import Product
from catalog.serializers import ProductSerializer, PublicOfferSerializer
from core.errors import APIError
from families.access import family_member_or_400

from .models import DoseLog, Medication


class MedicationSerializer(serializers.ModelSerializer):
    member_id = serializers.IntegerField()
    product_id = serializers.IntegerField(required=False, allow_null=True)
    product = ProductSerializer(read_only=True, allow_null=True)
    name = serializers.CharField(max_length=150, required=False)
    times = serializers.ListField(
        child=serializers.RegexField(r"^([01]\d|2[0-3]):[0-5]\d$"), min_length=1, max_length=12
    )
    units_per_dose = serializers.IntegerField(min_value=1, max_value=100, default=1)
    start_date = serializers.DateField(required=False)
    days_left = serializers.IntegerField(read_only=True, allow_null=True)
    low_stock = serializers.SerializerMethodField()

    class Meta:
        model = Medication
        fields = [
            "id",
            "member_id",
            "product_id",
            "product",
            "name",
            "dosage",
            "times",
            "meal_relation",
            "stock_count",
            "units_per_dose",
            "low_stock_days",
            "notify_family",
            "start_date",
            "end_date",
            "expiry_date",
            "days_left",
            "low_stock",
        ]

    def get_low_stock(self, medication) -> bool:
        return medication.is_low_stock

    def validate_member_id(self, value):
        return family_member_or_400(self.context["member"].family, value).pk

    def validate_product_id(self, value):
        current = getattr(self.instance, "product_id", None)
        if value not in (None, current) and not Product.objects.filter(pk=value, is_active=True):
            raise APIError("product_not_found", "Katalogda bunday dori yo'q.")
        return value

    def validate_times(self, value):
        return sorted(set(value))

    def validate(self, attrs):
        start = attrs.get("start_date") or getattr(self.instance, "start_date", None)
        start = start or timezone.localdate()
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if end and end < start:
            raise serializers.ValidationError({"end_date": "Boshlanish sanasidan oldin."})
        if self.instance is None:
            attrs["start_date"] = start
            if not attrs.get("name"):
                product = Product.objects.filter(pk=attrs.get("product_id")).first()
                if product is None:
                    raise serializers.ValidationError({"name": "Dori nomi yoki product_id kerak."})
                attrs["name"] = product.name[:150]
                attrs.setdefault("dosage", product.strength[:50])
        return attrs


class DoseSerializer(serializers.Serializer):
    medication_id = serializers.IntegerField()
    member_id = serializers.IntegerField()
    name = serializers.CharField()
    dosage = serializers.CharField()
    meal_relation = serializers.ChoiceField(choices=Medication.MealRelation.choices)
    date = serializers.DateField()
    time = serializers.CharField()
    status = serializers.ChoiceField(choices=["pending", "overdue", "taken", "skipped"])
    log_id = serializers.IntegerField(allow_null=True)


class DoseCreateSerializer(serializers.Serializer):
    date = serializers.DateField()
    time = serializers.CharField(max_length=5)
    status = serializers.ChoiceField(choices=DoseLog.Status.choices)


class DoseLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = DoseLog
        fields = ["id", "medication", "date", "time", "status", "marked_by", "created_at"]


class ScheduleQuerySerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    member_id = serializers.IntegerField(required=False)


class RefillSerializer(serializers.Serializer):
    medication = MedicationSerializer()
    offers = PublicOfferSerializer(many=True)
