from django.utils import timezone
from rest_framework import serializers

from families.access import family_member_or_400

from .models import Transaction


class TransactionSerializer(serializers.ModelSerializer):
    member_id = serializers.IntegerField(required=False)
    created_by = serializers.IntegerField(source="created_by_id", read_only=True)
    amount = serializers.IntegerField(min_value=1, max_value=10**12)
    occurred_at = serializers.DateTimeField(required=False)
    client_id = serializers.UUIDField(required=False, allow_null=True)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "member_id",
            "created_by",
            "type",
            "amount",
            "category",
            "payment_method",
            "note",
            "occurred_at",
            "client_id",
        ]
        validators = []  # (family, client_id) duplicates are handled by the view

    def validate_member_id(self, value):
        return family_member_or_400(self.context["member"].family, value).pk

    def validate(self, attrs):
        if self.instance is None:
            attrs.setdefault("member_id", self.context["member"].pk)
            attrs.setdefault("occurred_at", timezone.now())
        else:
            attrs.pop("client_id", None)
        return attrs


class TransactionFilterSerializer(serializers.Serializer):
    month = serializers.DateField(input_formats=["%Y-%m"], required=False)
    member_id = serializers.IntegerField(required=False)
    category = serializers.ChoiceField(choices=Transaction.Category.choices, required=False)
    type = serializers.ChoiceField(choices=Transaction.Type.choices, required=False)


class SummaryQuerySerializer(serializers.Serializer):
    month = serializers.DateField(input_formats=["%Y-%m"], required=False)


class CategoryTotalSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=Transaction.Category.choices)
    total = serializers.IntegerField()


class MemberTotalSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()
    name = serializers.CharField()
    expense = serializers.IntegerField()
    monthly_limit = serializers.IntegerField(allow_null=True)


class SummarySerializer(serializers.Serializer):
    month = serializers.CharField()
    income = serializers.IntegerField()
    expense = serializers.IntegerField()
    balance = serializers.IntegerField()
    by_category = CategoryTotalSerializer(many=True)
    by_member = MemberTotalSerializer(many=True)
