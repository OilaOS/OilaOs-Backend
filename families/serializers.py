from rest_framework import serializers

from .models import Family, Invite, Member


class MemberSerializer(serializers.ModelSerializer):
    has_account = serializers.SerializerMethodField()

    class Meta:
        model = Member
        fields = ["id", "name", "role", "monthly_limit", "has_account"]

    def get_has_account(self, member) -> bool:
        return member.user_id is not None


class FamilySerializer(serializers.ModelSerializer):
    me = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()

    class Meta:
        model = Family
        fields = ["id", "name", "me", "members"]

    def get_me(self, family) -> int:
        return self.context["member"].pk

    def get_members(self, family) -> MemberSerializer(many=True):
        members = family.members.filter(is_active=True).order_by("id")
        return MemberSerializer(members, many=True).data


class FamilyCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    member_name = serializers.CharField(max_length=100)


class FamilyUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Family
        fields = ["name"]


class InviteCreateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Member.Role.choices, required=False)
    member_id = serializers.IntegerField(required=False)

    def validate(self, attrs):
        if not attrs.get("role") and not attrs.get("member_id"):
            raise serializers.ValidationError("role yoki member_id berilishi kerak.")
        return attrs


class InviteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invite
        fields = ["code", "role", "member", "expires_at"]


class InviteAcceptSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=8)
    member_name = serializers.CharField(max_length=100)
