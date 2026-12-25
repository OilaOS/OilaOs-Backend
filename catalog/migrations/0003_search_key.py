from django.db import migrations, models

from catalog.text import search_key


def rebuild(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    for product in Product.objects.all().iterator():
        pack = f"№{product.pack_size}" if product.pack_size else ""
        parts = (product.name, product.strength, product.form, pack, product.inn)
        product.search_text = search_key(" ".join(part for part in parts if part))
        product.save(update_fields=["search_text"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_initial")]

    operations = [
        migrations.AlterField(
            model_name="product",
            name="search_text",
            field=models.TextField(editable=False),
        ),
        migrations.RunPython(rebuild, migrations.RunPython.noop),
    ]
