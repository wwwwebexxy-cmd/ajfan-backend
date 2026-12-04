from django.db import migrations, models


def backfill_service_profit(apps, schema_editor):
    item_model = apps.get_model("government_invoices", "GovernmentInvoiceItem")
    for item in item_model.objects.select_related("service").all():
        item.service_profit = item.service.service_profit
        item.save(update_fields=("service_profit",))


class Migration(migrations.Migration):

    dependencies = [
        ("government_invoices", "0002_make_end_date_optional"),
        ("services", "0002_service_profit"),
    ]

    operations = [
        migrations.AddField(
            model_name="governmentinvoiceitem",
            name="service_profit",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=10),
        ),
        migrations.RunPython(backfill_service_profit, migrations.RunPython.noop),
    ]
