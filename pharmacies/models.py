from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

from catalog.models import Product

tin_validator = RegexValidator(r"^\d{9}$", "STIR 9 ta raqamdan iborat.")


class Organization(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Tekshiruvda"
        APPROVED = "approved", "Tasdiqlangan"
        BLOCKED = "blocked", "Bloklangan"

    name = models.CharField(max_length=150)
    tin = models.CharField("STIR", max_length=9, unique=True, validators=[tin_validator])
    license_number = models.CharField(max_length=60)
    license_expires = models.DateField()
    status = models.CharField(max_length=8, choices=Status, default=Status.PENDING)
    column_mapping = models.JSONField(default=dict, blank=True)  # price list headers
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Branch(models.Model):
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="branches"
    )
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=300)
    latitude = models.FloatField(validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.FloatField(validators=[MinValueValidator(-180), MaxValueValidator(180)])
    phone = models.CharField(max_length=20)
    working_hours = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.organization} — {self.name}"


class Staff(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Egasi"
        PHARMACIST = "pharmacist", "Farmatsevt"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pharmacy_staff"
    )
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="staff")
    role = models.CharField(max_length=10, choices=Role)
    created_at = models.DateTimeField(auto_now_add=True)


class Offer(models.Model):
    """Price and availability of one product in one branch."""

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="offers")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="offers")
    price = models.PositiveBigIntegerField()  # so'm
    quantity = models.PositiveIntegerField(null=True, blank=True)  # packs, if reported
    in_stock = models.BooleanField(default=True)
    confirmed_at = models.DateTimeField(default=timezone.now)  # when the pharmacy said so

    class Meta:
        ordering = ["product__name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["branch", "product"], name="one_offer_per_branch")
        ]


class PriceImport(models.Model):
    class Source(models.TextChoices):
        FILE = "file", "Fayl"
        API = "api", "API"

    class Status(models.TextChoices):
        PREVIEW = "preview", "Tekshirilgan"
        APPLIED = "applied", "Qo'llangan"

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="imports")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    filename = models.CharField(max_length=255)
    source = models.CharField(max_length=4, choices=Source, default=Source.FILE)
    status = models.CharField(max_length=7, choices=Status, default=Status.PREVIEW)
    created_at = models.DateTimeField(auto_now_add=True)
    applied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]


class ImportRow(models.Model):
    class Status(models.TextChoices):
        MATCHED = "matched", "Moslandi"
        UNMATCHED = "unmatched", "Moslanmadi"
        ERROR = "error", "Xato"

    price_import = models.ForeignKey(PriceImport, on_delete=models.CASCADE, related_name="rows")
    number = models.PositiveIntegerField()  # line in the file, header included
    name = models.CharField(max_length=500, blank=True)
    barcode = models.CharField(max_length=32, blank=True)
    code = models.CharField(max_length=64, blank=True)
    price = models.PositiveBigIntegerField(null=True, blank=True)
    quantity = models.PositiveIntegerField(null=True, blank=True)
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=9, choices=Status)
    error = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["number"]


class ApiKey(models.Model):
    """Lets a pharmacy's own system (1C and the like) send prices. Only the hash is stored."""

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="api_keys"
    )
    name = models.CharField(max_length=100)
    prefix = models.CharField(max_length=12)
    key_hash = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]
