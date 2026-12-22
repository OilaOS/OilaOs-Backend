from rest_framework import serializers

from .models import Device, Notification


class DeviceSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)
    token_type = serializers.ChoiceField(choices=Device.TokenType.choices)
    platform = serializers.ChoiceField(choices=Device.Platform.choices)


class DeviceRemoveSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "title", "body", "data", "created_at", "read_at"]


class NotificationQuerySerializer(serializers.Serializer):
    unread = serializers.BooleanField(required=False, default=False)
