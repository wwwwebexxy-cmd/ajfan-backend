from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("government_invoices", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="governmentinvoiceitem",
            name="end_date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
