from django.conf import settings
from django.db import models
from django.utils import timezone

from families.models import Member


class Device(models.Model):
    class TokenType(models.TextChoices):
        FID = "fid", "Firebase installation ID"
        TOKEN = "token", "FCM registration token"

    class Platform(models.TextChoices):
        IOS = "ios", "iOS"
        ANDROID = "android", "Android"
        WEB = "web", "Web"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices"
    )
    token = models.CharField(max_length=512, unique=True)
    token_type = models.CharField(max_length=5, choices=TokenType)
    platform = models.CharField(max_length=7, choices=Platform)
    updated_at = models.DateTimeField(auto_now=True)


class Notification(models.Model):
    """One message to one family member: the in-app list and the push outbox."""

    class Kind(models.TextChoices):
        REMINDER = "dose_reminder", "Doza vaqti"
        REPEAT = "dose_repeat", "Takroriy eslatma"
        ESCALATION = "dose_missed", "Doza belgilanmadi"
        LOW_STOCK = "low_stock", "Dori tugayapti"
        EXPIRY = "expiry", "Yaroqlilik muddati"
        RESERVATION = "reservation", "Band qilish"

    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=13, choices=Kind)
    title = models.CharField(max_length=150)
    body = models.CharField(max_length=300)
    data = models.JSONField(default=dict)  # values are strings: FCM accepts nothing else
    # Makes the scheduler safe to run repeatedly: the same event is inserted only once.
    dedupe_key = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
