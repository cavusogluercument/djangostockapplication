import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
import inventory.models

class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0002_category_ordering"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="Invoice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("invoice_number", models.CharField(default=inventory.models.generate_invoice_number, editable=False, max_length=32, unique=True)),
                ("customer_name", models.CharField(max_length=180)),
                ("tax_number", models.CharField(blank=True, max_length=40)),
                ("customer_address", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("issued", "Düzenlendi"), ("cancelled", "İptal edildi")], default="issued", max_length=12)),
                ("issued_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="invoices", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-issued_at", "-id"]},
        ),
        migrations.CreateModel(
            name="InvoiceLine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("product_name", models.CharField(max_length=180)),
                ("quantity", models.PositiveIntegerField()),
                ("unit_price", models.DecimalField(decimal_places=2, max_digits=12)),
                ("line_total", models.DecimalField(decimal_places=2, max_digits=14)),
                ("invoice", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lines", to="inventory.invoice")),
                ("sale", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="invoice_line", to="inventory.sale")),
            ],
            options={"ordering": ["id"]},
        ),
    ]
