from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("customer_documents", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="customerdocument",
            name="expiry_date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
