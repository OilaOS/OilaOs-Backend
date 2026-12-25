"""Where families and pharmacies meet. Nothing about a family may reach a pharmacy from here."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from catalog.models import Product
from families.models import Family, Member
from medications.models import Medication
from pharmacies.models import Branch, Offer


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        CONFIRMED = "confirmed", "Tasdiqlandi"
        REJECTED = "rejected", "Rad etildi"
        CANCELLED = "cancelled", "Bekor qilindi"
        COMPLETED = "completed", "Olib ketildi"
        EXPIRED = "expired", "Muddati o'tdi"

    ACTIVE = (Status.PENDING, Status.CONFIRMED)

    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="reservations")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="reservations")
    medication = models.ForeignKey(
        Medication, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="reservations")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="+")
    quantity = models.PositiveSmallIntegerField(default=1)  # packs
    price = models.PositiveBigIntegerField()  # of one pack, at the time of reserving
    code = models.CharField(max_length=6)  # what the person says at the counter
    status = models.CharField(max_length=9, choices=Status, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-id"]

    @property
    def total(self):
        return self.price * self.quantity


class OfferReport(models.Model):
    """ "I went there and it was not available"."""

    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="reports")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
