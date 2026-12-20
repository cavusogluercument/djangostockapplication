import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import inventory.models


def create_default_warehouse_and_seed_stock(apps, schema_editor):
    Warehouse = apps.get_model("inventory", "Warehouse")
    WarehouseStock = apps.get_model("inventory", "WarehouseStock")
    Product = apps.get_model("inventory", "Product")
    Purchase = apps.get_model("inventory", "Purchase")
    Sale = apps.get_model("inventory", "Sale")
    warehouse, _ = Warehouse.objects.get_or_create(
        name="Merkez Depo", defaults={"code": "MERKEZ", "is_active": True}
    )
    Purchase.objects.filter(warehouse__isnull=True).update(warehouse=warehouse)
    Sale.objects.filter(warehouse__isnull=True).update(warehouse=warehouse)
    WarehouseStock.objects.bulk_create([
        WarehouseStock(warehouse=warehouse, product_id=product.pk, quantity=product.stock)
        for product in Product.objects.all()
    ], ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0007_supplierpayment_method"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Warehouse",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=160, unique=True)),
                ("code", models.CharField(max_length=30, unique=True)),
                ("address", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="WarehouseStock",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("quantity", models.PositiveIntegerField(default=0)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="warehouse_stocks", to="inventory.product")),
                ("warehouse", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stocks", to="inventory.warehouse")),
            ],
            options={"ordering": ["warehouse__name", "product__name"]},
        ),
        migrations.AddConstraint(
            model_name="warehousestock",
            constraint=models.UniqueConstraint(fields=("warehouse", "product"), name="unique_product_stock_per_warehouse"),
        ),
        migrations.CreateModel(
            name="StockTransfer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("quantity", models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ("note", models.CharField(blank=True, max_length=500)),
                ("destination_warehouse", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="incoming_transfers", to="inventory.warehouse")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_transfers", to="inventory.product")),
                ("source_warehouse", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="outgoing_transfers", to="inventory.warehouse")),
                ("transferred_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_transfers", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created"]},
        ),
        migrations.AddField(
            model_name="purchase", name="warehouse",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="purchases", to="inventory.warehouse"),
        ),
        migrations.AddField(
            model_name="sale", name="warehouse",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="sales", to="inventory.warehouse"),
        ),
        migrations.RunPython(create_default_warehouse_and_seed_stock, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="purchase", name="warehouse",
            field=models.ForeignKey(default=inventory.models.default_warehouse, on_delete=django.db.models.deletion.PROTECT, related_name="purchases", to="inventory.warehouse"),
        ),
        migrations.AlterField(
            model_name="sale", name="warehouse",
            field=models.ForeignKey(default=inventory.models.default_warehouse, on_delete=django.db.models.deletion.PROTECT, related_name="sales", to="inventory.warehouse"),
        ),
    ]
