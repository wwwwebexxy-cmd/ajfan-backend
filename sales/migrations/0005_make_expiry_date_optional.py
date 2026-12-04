from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0004_salesinvoice_payment_mode"),
    ]

    operations = [
        migrations.AlterField(
            model_name="salesinvoiceitem",
            name="expiry_date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
