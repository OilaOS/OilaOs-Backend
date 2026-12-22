from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from families.access import current_member

from .models import Device, Notification
from .serializers import (
    DeviceRemoveSerializer,
    DeviceSerializer,
    NotificationQuerySerializer,
    NotificationSerializer,
)

NO_CONTENT = status.HTTP_204_NO_CONTENT


class DeviceRegisterView(APIView):
    @extend_schema(request=DeviceSerializer, responses={204: None})
    def post(self, request):
        data = DeviceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        # A phone that changes hands moves to the new account.
        Device.objects.update_or_create(
            token=values.pop("token"), defaults={**values, "user": request.user}
        )
        return Response(status=NO_CONTENT)


class DeviceUnregisterView(APIView):
    @extend_schema(request=DeviceRemoveSerializer, responses={204: None})
    def post(self, request):
        data = DeviceRemoveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        Device.objects.filter(user=request.user, token=data.validated_data["token"]).delete()
        return Response(status=NO_CONTENT)


@extend_schema_view(get=extend_schema(parameters=[NotificationQuerySerializer]))
class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    queryset = Notification.objects.none()  # for schema generation only

    def get_queryset(self):
        query = NotificationQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        queryset = Notification.objects.filter(member=current_member(self.request))
        if query.validated_data["unread"]:
            queryset = queryset.filter(read_at__isnull=True)
        return queryset


class NotificationReadView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, member=current_member(request))
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(status=NO_CONTENT)


class NotificationReadAllView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        Notification.objects.filter(member=current_member(request), read_at__isnull=True).update(
            read_at=timezone.now()
        )
        return Response(status=NO_CONTENT)
