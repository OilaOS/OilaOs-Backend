from django.db import models

from families.models import Family, Member


class Medication(models.Model):
    class MealRelation(models.TextChoices):
        BEFORE = "before", "Ovqatdan oldin"
        AFTER = "after", "Ovqatdan keyin"
        ANY = "any", "Farqi yo'q"

    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="medications")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="medications")
    # Optional link to the catalog: it is what makes pharmacy offers possible.
    product = models.ForeignKey(
        "catalog.Product",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="medications",
    )
    name = models.CharField(max_length=150)
    dosage = models.CharField(max_length=50, blank=True)
    times = models.JSONField()  # sorted list of "HH:MM", Asia/Tashkent
    meal_relation = models.CharField(max_length=6, choices=MealRelation, default=MealRelation.ANY)
    stock_count = models.PositiveIntegerField(null=True, blank=True)
    units_per_dose = models.PositiveSmallIntegerField(default=1)
    low_stock_days = models.PositiveSmallIntegerField(default=3)
    notify_family = models.BooleanField(default=True)  # tell managers about missed doses
    start_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)  # of the box at home
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def days_left(self):
        if self.stock_count is None or not self.times:
            return None
        return self.stock_count // (self.units_per_dose * len(self.times))

    @property
    def is_low_stock(self):
        days = self.days_left
        return days is not None and days <= self.low_stock_days


class DoseLog(models.Model):
    class Status(models.TextChoices):
        TAKEN = "taken", "Ichildi"
        SKIPPED = "skipped", "O'tkazib yuborildi"

    medication = models.ForeignKey(Medication, on_delete=models.CASCADE, related_name="doses")
    date = models.DateField()
    time = models.CharField(max_length=5)
    status = models.CharField(max_length=7, choices=Status)
    marked_by = models.ForeignKey(Member, on_delete=models.PROTECT)
    units_deducted = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Double-dose protection: one record per scheduled dose, enforced by the database.
            models.UniqueConstraint(fields=["medication", "date", "time"], name="one_log_per_dose"),
        ]
