import json

from rest_framework import serializers

from accounts.models import phone_validator
from catalog.models import Product
from catalog.serializers import ProductSerializer

from .files import FIELD_SYNONYMS
from .models import (
    ApiKey,
    Branch,
    ImportRow,
    Offer,
    Organization,
    PriceImport,
    Staff,
    tin_validator,
)
from .services import import_summary, suggest_products


class OrganizationSerializer(serializers.ModelSerializer):
    # Declared so that a taken TIN is reported by the service as 409, not as a field error.
    tin = serializers.CharField(validators=[tin_validator])

    class Meta:
        model = Organization
        fields = ["id", "name", "tin", "license_number", "license_expires", "status"]
        read_only_fields = ["status"]


class StaffSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = Staff
        fields = ["id", "phone", "role"]


class StaffCreateSerializer(serializers.Serializer):
    phone = serializers.CharField(validators=[phone_validator])
    role = serializers.ChoiceField(choices=Staff.Role.choices, default=Staff.Role.PHARMACIST)


class PharmacyProfileSerializer(serializers.Serializer):
    staff_id = serializers.IntegerField(source="pk")  # needed to leave the pharmacy
    organization = OrganizationSerializer()
    role = serializers.ChoiceField(choices=Staff.Role.choices)


class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = [
            "id",
            "name",
            "address",
            "latitude",
            "longitude",
            "phone",
            "working_hours",
            "is_active",
        ]
        # Without an explicit default, a form-data request that omits it would mean False.
        extra_kwargs = {"is_active": {"default": True}}


class OfferSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    branch_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Offer
        fields = ["id", "branch_id", "product", "price", "quantity", "in_stock", "confirmed_at"]
        read_only_fields = ["confirmed_at"]
        extra_kwargs = {"price": {"min_value": 1, "max_value": 999_999_999}}


class OfferCreateSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField()
    product_id = serializers.PrimaryKeyRelatedField(
        source="product", queryset=Product.objects.filter(is_active=True)
    )
    price = serializers.IntegerField(min_value=1, max_value=999_999_999)
    quantity = serializers.IntegerField(
        min_value=0, max_value=999_999_999, required=False, allow_null=True
    )


class OfferFilterSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(required=False)


class ImportUploadSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField()
    file = serializers.FileField()
    mapping = serializers.CharField(
        required=False,
        help_text='JSON: {"name": "...", "price": "...", "quantity": "...", '
        '"barcode": "...", "code": "..."}; qiymatlar fayldagi sarlavhalar.',
    )

    def validate_mapping(self, value):
        try:
            mapping = json.loads(value)
        except ValueError:
            mapping = None
        if not isinstance(mapping, dict) or not all(
            key in FIELD_SYNONYMS and isinstance(header, str) and header
            for key, header in mapping.items()
        ):
            raise serializers.ValidationError("Ustun moslamasi noto'g'ri.")
        return mapping


class ImportSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    matched = serializers.IntegerField()
    unmatched = serializers.IntegerField()
    error = serializers.IntegerField()
    will_be_out_of_stock = serializers.IntegerField()


class PriceImportSerializer(serializers.ModelSerializer):
    branch_id = serializers.IntegerField()
    summary = serializers.SerializerMethodField()

    class Meta:
        model = PriceImport
        fields = [
            "id",
            "branch_id",
            "filename",
            "source",
            "status",
            "created_at",
            "applied_at",
            "summary",
        ]

    def get_summary(self, price_import) -> ImportSummarySerializer:
        return import_summary(price_import)


class ApplySerializer(serializers.Serializer):
    confirm_removals = serializers.BooleanField(default=False)


class ImportRowSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True, allow_null=True)
    suggestions = serializers.SerializerMethodField()

    class Meta:
        model = ImportRow
        fields = [
            "id",
            "number",
            "name",
            "barcode",
            "code",
            "price",
            "quantity",
            "status",
            "error",
            "product",
            "suggestions",
        ]

    def get_suggestions(self, row) -> ProductSerializer(many=True):
        if row.status != ImportRow.Status.UNMATCHED:
            return []
        return ProductSerializer(suggest_products(row.name), many=True).data


class ImportRowFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ImportRow.Status.choices, required=False)


class RowMatchSerializer(serializers.Serializer):
    product_id = serializers.PrimaryKeyRelatedField(
        source="product", queryset=Product.objects.filter(is_active=True)
    )


class ApiKeySerializer(serializers.ModelSerializer):
    class Meta:
        model = ApiKey
        fields = ["id", "name", "prefix", "created_at", "last_used_at"]
        read_only_fields = ["prefix", "last_used_at"]


class ApiKeyCreatedSerializer(ApiKeySerializer):
    key = serializers.CharField(read_only=True, help_text="Faqat bir marta ko'rsatiladi.")

    class Meta(ApiKeySerializer.Meta):
        fields = [*ApiKeySerializer.Meta.fields, "key"]


class SyncItemSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=500, required=False, allow_blank=True)
    barcode = serializers.CharField(max_length=32, required=False, allow_blank=True)
    code = serializers.CharField(max_length=64, required=False, allow_blank=True)
    price = serializers.IntegerField(min_value=1, max_value=999_999_999)
    quantity = serializers.IntegerField(
        min_value=0, max_value=999_999_999, required=False, allow_null=True
    )


class SyncSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField()
    items = SyncItemSerializer(many=True, allow_empty=False, max_length=5000)
    full = serializers.BooleanField(
        default=False, help_text="true: ro'yxatda yo'q dorilar 'mavjud emas' bo'ladi."
    )
    confirm_removals = serializers.BooleanField(default=False)
