from rest_framework import serializers

from .models import Product


class ProductSerializer(serializers.ModelSerializer):
    label = serializers.CharField(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "label",
            "name",
            "inn",
            "strength",
            "form",
            "pack_size",
            "manufacturer",
            "barcode",
            "requires_prescription",
            "max_price",
        ]


class ProductSearchSerializer(serializers.Serializer):
    q = serializers.CharField(min_length=2, max_length=100)


class OfferQuerySerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90, required=False)
    lng = serializers.FloatField(min_value=-180, max_value=180, required=False)
    sort = serializers.ChoiceField(choices=["price", "distance"], default="price")

    def validate(self, attrs):
        if ("lat" in attrs) != ("lng" in attrs):
            raise serializers.ValidationError("lat va lng birga yuboriladi.")
        if attrs["sort"] == "distance" and "lat" not in attrs:
            raise serializers.ValidationError("Masofa bo'yicha saralash uchun lat va lng kerak.")
        return attrs


class PublicOfferSerializer(serializers.Serializer):
    """What a user sees. Exact stock counts stay with the pharmacy."""

    id = serializers.IntegerField()
    price = serializers.IntegerField()
    confirmed_at = serializers.DateTimeField()
    is_stale = serializers.BooleanField()
    above_max_price = serializers.BooleanField()
    distance_km = serializers.FloatField(allow_null=True)
    pharmacy = serializers.CharField(source="branch.organization.name")
    branch = serializers.CharField(source="branch.name")
    address = serializers.CharField(source="branch.address")
    phone = serializers.CharField(source="branch.phone")
    working_hours = serializers.CharField(source="branch.working_hours")
    latitude = serializers.FloatField(source="branch.latitude")
    longitude = serializers.FloatField(source="branch.longitude")
    license_number = serializers.CharField(source="branch.organization.license_number")
