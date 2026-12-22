from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .access import current_member, family_member_or_400, require_admin
from .models import Member
from .serializers import (
    FamilyCreateSerializer,
    FamilySerializer,
    FamilyUpdateSerializer,
    InviteAcceptSerializer,
    InviteCreateSerializer,
    InviteSerializer,
    MemberSerializer,
)


def _validated(serializer_class, request, **kwargs):
    serializer = serializer_class(data=request.data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer


def _family_data(member):
    return FamilySerializer(member.family, context={"member": member}).data


class FamilyView(APIView):
    @extend_schema(responses=FamilySerializer)
    def get(self, request):
        return Response(_family_data(current_member(request)))

    @extend_schema(request=FamilyCreateSerializer, responses={201: FamilySerializer})
    def post(self, request):
        data = _validated(FamilyCreateSerializer, request).validated_data
        services.create_family(request.user, **data)
        return Response(_family_data(current_member(request)), status=status.HTTP_201_CREATED)

    @extend_schema(request=FamilyUpdateSerializer, responses=FamilySerializer)
    def patch(self, request):
        member = current_member(request)
        require_admin(member)
        serializer = FamilyUpdateSerializer(member.family, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(_family_data(member))


class MemberListView(APIView):
    @extend_schema(request=MemberSerializer, responses={201: MemberSerializer})
    def post(self, request):
        """Add a member who has no account (yet)."""
        me = current_member(request)
        require_admin(me)
        serializer = _validated(MemberSerializer, request)
        serializer.save(family=me.family)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class MemberDetailView(APIView):
    @extend_schema(request=MemberSerializer, responses=MemberSerializer)
    def patch(self, request, pk):
        me = current_member(request)
        require_admin(me)
        member = family_member_or_400(me.family, pk)
        serializer = MemberSerializer(member, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("role", member.role) != Member.Role.ADMIN:
            services.ensure_not_last_admin(member)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        me = current_member(request)
        require_admin(me)
        services.remove_member(family_member_or_400(me.family, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class InviteCreateView(APIView):
    @extend_schema(request=InviteCreateSerializer, responses={201: InviteSerializer})
    def post(self, request):
        me = current_member(request)
        require_admin(me)
        data = _validated(InviteCreateSerializer, request).validated_data
        member = None
        if data.get("member_id"):
            member = family_member_or_400(me.family, data["member_id"])
        invite = services.create_invite(me.family, data.get("role"), member)
        return Response(InviteSerializer(invite).data, status=status.HTTP_201_CREATED)


class InviteAcceptView(APIView):
    @extend_schema(request=InviteAcceptSerializer, responses=FamilySerializer)
    def post(self, request):
        data = _validated(InviteAcceptSerializer, request).validated_data
        services.accept_invite(request.user, **data)
        return Response(_family_data(current_member(request)))
