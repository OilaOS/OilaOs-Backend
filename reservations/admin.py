from django.contrib import admin

from .models import OfferReport, Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["id", "branch", "product", "quantity", "status", "created_at"]
    list_filter = ["status"]
    raw_id_fields = ["family", "member", "medication", "branch", "product"]


@admin.register(OfferReport)
class OfferReportAdmin(admin.ModelAdmin):
    list_display = ["offer", "created_at"]
    raw_id_fields = ["offer", "user"]
