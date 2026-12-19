import decimal
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0004_customer_payment_salesreturn"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="sale",
            name="unit_cost",
            field=models.DecimalField(decimal_places=2, default=decimal.Decimal("0.00"), editable=False, max_digits=12),
        ),
        migrations.CreateModel(
            name="Expense",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("title", models.CharField(max_length=180)),
                ("category", models.CharField(choices=[("rent", "Kira"), ("utilities", "Elektrik / Su / İnternet"), ("payroll", "Personel"), ("transport", "Nakliye"), ("marketing", "Pazarlama"), ("maintenance", "Bakım / Onarım"), ("tax", "Vergi / Harç"), ("office", "Ofis / Sarf"), ("other", "Diğer")], default="other", max_length=20)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14, validators=[django.core.validators.MinValueValidator(decimal.Decimal("0.01"))])),
                ("expense_date", models.DateField()),
                ("vendor", models.CharField(blank=True, max_length=180)),
                ("payment_method", models.CharField(choices=[("cash", "Nakit"), ("bank_transfer", "Havale / EFT"), ("card", "Kredi kartı"), ("other", "Diğer")], default="cash", max_length=20)),
                ("reference", models.CharField(blank=True, max_length=120)),
                ("note", models.CharField(blank=True, max_length=500)),
                ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="recorded_expenses", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-expense_date", "-created"]},
        ),
    ]
