from django.contrib import admin

from .models import Product, ProductAlias


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "strength", "form", "pack_size", "manufacturer", "max_price"]
    list_filter = ["requires_prescription", "is_active"]
    search_fields = ["search_text", "barcode"]


@admin.register(ProductAlias)
class ProductAliasAdmin(admin.ModelAdmin):
    list_display = ["value", "kind", "product", "organization"]
    list_filter = ["kind"]
    search_fields = ["value"]
    raw_id_fields = ["product", "organization"]
