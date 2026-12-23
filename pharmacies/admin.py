from django.contrib import admin

from .models import Branch, ImportRow, Offer, Organization, PriceImport, Staff


class BranchInline(admin.TabularInline):
    model = Branch
    extra = 0


class StaffInline(admin.TabularInline):
    model = Staff
    extra = 0
    raw_id_fields = ["user"]


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ["name", "tin", "license_number", "license_expires", "status"]
    list_filter = ["status"]
    search_fields = ["name", "tin", "license_number"]
    inlines = [BranchInline, StaffInline]
    actions = ["approve", "block"]

    @admin.action(description="Tasdiqlash")
    def approve(self, request, queryset):
        queryset.update(status=Organization.Status.APPROVED)

    @admin.action(description="Bloklash")
    def block(self, request, queryset):
        queryset.update(status=Organization.Status.BLOCKED)


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ["product", "branch", "price", "in_stock", "confirmed_at"]
    search_fields = ["product__search_text", "branch__organization__name"]
    raw_id_fields = ["branch", "product"]


class UnmatchedRowInline(admin.TabularInline):
    model = ImportRow
    extra = 0
    fields = ["number", "name", "barcode", "code", "price", "status", "error"]
    readonly_fields = fields
    can_delete = False

    def get_queryset(self, request):
        return super().get_queryset(request).exclude(status=ImportRow.Status.MATCHED)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(PriceImport)
class PriceImportAdmin(admin.ModelAdmin):
    list_display = ["filename", "branch", "status", "created_at"]
    list_filter = ["status"]
    raw_id_fields = ["branch", "created_by"]
    inlines = [UnmatchedRowInline]
