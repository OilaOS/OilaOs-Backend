from django.conf import settings
from django.db import models

from .text import normalize, search_key


class Product(models.Model):
    """One sellable pack. Prices and stock of every pharmacy point here."""

    name = models.CharField("savdo nomi", max_length=200)
    inn = models.CharField("ta'sir etuvchi modda", max_length=200, blank=True)
    strength = models.CharField("dozasi", max_length=60, blank=True)
    form = models.CharField("shakli", max_length=60, blank=True)
    pack_size = models.PositiveIntegerField("qutidagi soni", null=True, blank=True)
    manufacturer = models.CharField(max_length=150, blank=True)
    barcode = models.CharField(max_length=32, unique=True, null=True, blank=True)
    requires_prescription = models.BooleanField(default=False)
    max_price = models.PositiveBigIntegerField("chegara narx (so'm)", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Derived in save(); never edited by hand.
    match_key = models.CharField(max_length=500, db_index=True, editable=False)
    search_text = models.TextField(editable=False)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.label

    def save(self, *args, **kwargs):
        self.barcode = self.barcode or None  # "" would collide on the unique index
        self.match_key = normalize(self.label)
        self.search_text = search_key(f"{self.label} {self.inn}")
        super().save(*args, **kwargs)

    @property
    def label(self):
        pack = f"№{self.pack_size}" if self.pack_size else ""
        return " ".join(part for part in (self.name, self.strength, self.form, pack) if part)


class ProductAlias(models.Model):
    """How a price list calls a product. Without an organization it applies to everyone."""

    class Kind(models.TextChoices):
        NAME = "name", "Nom"
        CODE = "code", "Dorixona kodi"
        BARCODE = "barcode", "Shtrix-kod"

    organization = models.ForeignKey(
        "pharmacies.Organization",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="aliases",
    )
    kind = models.CharField(max_length=7, choices=Kind)
    value = models.CharField(max_length=500)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="aliases")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "kind", "value"], name="alias_per_organization"
            ),
            models.UniqueConstraint(
                fields=["kind", "value"],
                condition=models.Q(organization__isnull=True),
                name="global_alias",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.kind == self.Kind.NAME:
            self.value = normalize(self.value)
        super().save(*args, **kwargs)


class SearchMiss(models.Model):
    """A search that found nothing. Shown to pharmacies only as counts over many users."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    query = models.CharField(max_length=200)  # already folded by search_key
    date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "query", "date"], name="one_miss_a_day")
        ]
