import decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("inventory", "0005_expense_sale_unit_cost"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="SupplierPayment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("amount", models.DecimalField(max_digits=14, decimal_places=2, validators=[django.core.validators.MinValueValidator(decimal.Decimal("0.01"))])),
                ("reference", models.CharField(max_length=120, blank=True)),
                ("paid_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="supplier_payments", to=settings.AUTH_USER_MODEL)),
                ("purchase", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="supplier_payments", to="inventory.purchase")),
            ],
            options={"ordering": ["-created"]},
        ),
    ]
