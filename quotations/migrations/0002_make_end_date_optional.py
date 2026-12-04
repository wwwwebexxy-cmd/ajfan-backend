from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("quotations", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="quotationitem",
            name="end_date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
