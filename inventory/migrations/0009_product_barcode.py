from django.db import migrations, models
import uuid


def populate_product_barcodes(apps, schema_editor):
    Product = apps.get_model("inventory", "Product")
    for product in Product.objects.filter(barcode__isnull=True).iterator():
        product.barcode = "SP" + uuid.uuid4().hex[:12].upper()
        product.save(update_fields=["barcode"])


class Migration(migrations.Migration):
    dependencies = [("inventory", "0008_warehouse_management")]

    operations = [
        migrations.AddField(
            model_name="product",
            name="barcode",
            field=models.CharField(max_length=32, null=True, unique=True),
        ),
        migrations.RunPython(populate_product_barcodes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="product",
            name="barcode",
            field=models.CharField(blank=True, max_length=32, unique=True),
        ),
    ]
