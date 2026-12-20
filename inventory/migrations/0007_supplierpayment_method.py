from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("inventory", "0006_supplierpayment")]
    operations = [
        migrations.AddField(
            model_name="supplierpayment",
            name="method",
            field=models.CharField(choices=[("cash", "Nakit"), ("bank_transfer", "Havale / EFT"), ("card", "Kredi kartı"), ("other", "Diğer")], default="bank_transfer", max_length=20),
        ),
    ]
