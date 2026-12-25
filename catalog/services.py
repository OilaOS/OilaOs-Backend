from .gs1 import barcode_variants
from .models import Product, ProductAlias


def product_by_gtin(gtin):
    """None when unknown, or when the code points at more than one product."""
    codes = barcode_variants(gtin)
    if not codes:
        return None
    aliases = ProductAlias.objects.filter(
        organization__isnull=True, kind=ProductAlias.Kind.BARCODE, value__in=codes
    ).values("product_id")
    active = Product.objects.filter(is_active=True)
    found = list(active.filter(barcode__in=codes)[:2]) or list(active.filter(pk__in=aliases)[:2])
    return found[0] if len(found) == 1 else None
