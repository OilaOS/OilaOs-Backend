from rest_framework import serializers

from catalog.serializers import ProductSerializer

from .models import Reservation


class ReservationSerializer(serializers.ModelSerializer):
    """What the family sees."""

    product = ProductSerializer(read_only=True)
    total = serializers.IntegerField(read_only=True)
    medication_id = serializers.IntegerField(read_only=True, allow_null=True)
    member_id = serializers.IntegerField(read_only=True)
    pharmacy = serializers.CharField(source="branch.organization.name", read_only=True)
    branch = serializers.CharField(source="branch.name", read_only=True)
    address = serializers.CharField(source="branch.address", read_only=True)
    phone = serializers.CharField(source="branch.phone", read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id",
            "code",
            "status",
            "quantity",
            "price",
            "total",
            "product",
            "medication_id",
            "member_id",
            "pharmacy",
            "branch",
            "address",
            "phone",
            "created_at",
            "expires_at",
        ]


class PharmacyReservationSerializer(serializers.ModelSerializer):
    """What the pharmacy sees. Fields are listed one by one: no family, member or phone."""

    product = ProductSerializer(read_only=True)
    total = serializers.IntegerField(read_only=True)
    branch_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id",
            "code",
            "status",
            "quantity",
            "price",
            "total",
            "product",
            "branch_id",
            "created_at",
            "expires_at",
        ]


class ReserveSerializer(serializers.Serializer):
    offer_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=10, default=1)
    medication_id = serializers.IntegerField(required=False, allow_null=True)


class PharmacyReservationFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Reservation.Status.choices, required=False)
    branch_id = serializers.IntegerField(required=False)
    code = serializers.CharField(max_length=6, required=False)


class DemandItemSerializer(serializers.Serializer):
    product = ProductSerializer()
    families = serializers.IntegerField()
    in_my_offers = serializers.BooleanField()


class SearchDemandSerializer(serializers.Serializer):
    query = serializers.CharField()
    users = serializers.IntegerField()


class DemandSerializer(serializers.Serializer):
    upcoming = DemandItemSerializer(many=True)
    not_found_searches = SearchDemandSerializer(many=True)
