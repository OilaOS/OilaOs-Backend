import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.models import Product
from catalog.text import normalize

TEXT_FIELDS = ["name", "inn", "strength", "form", "manufacturer"]


class Command(BaseCommand):
    help = (
        "Load the catalog from a UTF-8 CSV with the columns: name, inn, strength, form, "
        "pack_size, manufacturer, barcode, requires_prescription, max_price."
    )

    def add_arguments(self, parser):
        parser.add_argument("path")

    def handle(self, *args, path, **options):
        created = updated = 0
        with open(path, encoding="utf-8-sig", newline="") as file, transaction.atomic():
            reader = csv.DictReader(file)
            if "name" not in (reader.fieldnames or []):
                raise CommandError("CSV sarlavhasida 'name' ustuni yo'q.")
            for row in reader:
                try:
                    is_new = self.upsert(row)
                except ValueError as exc:
                    raise CommandError(f"{reader.line_num}-qator: {exc}") from exc
                created += is_new
                updated += not is_new
        self.stdout.write(f"Qo'shildi: {created}, yangilandi: {updated}")

    def upsert(self, row):
        values = {field: (row.get(field) or "").strip() for field in TEXT_FIELDS}
        if not values["name"]:
            raise ValueError("nom bo'sh")
        for field in ("pack_size", "max_price"):
            values[field] = int(row[field]) if (row.get(field) or "").strip() else None
        flag = (row.get("requires_prescription") or "").strip().lower()
        values["requires_prescription"] = flag in {"1", "true", "ha", "yes"}
        barcode = (row.get("barcode") or "").strip() or None

        product = Product.objects.filter(barcode=barcode).first() if barcode else None
        if product is None:
            key = normalize(Product(**values).label)
            candidates = Product.objects.filter(match_key=key, manufacturer=values["manufacturer"])
            if barcode:  # a different barcode means a different pack
                candidates = candidates.filter(barcode__isnull=True)
            product = candidates.first()

        is_new = product is None
        product = product or Product()
        for field, value in values.items():
            setattr(product, field, value)
        product.barcode = barcode or product.barcode
        product.save()
        return is_new
