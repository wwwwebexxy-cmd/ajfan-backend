import calendar
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum

from government_invoices.models import GovernmentInvoice, GovernmentInvoiceItem
from sales.models import SalesInvoice, SalesInvoiceItem


ZERO = Decimal("0.00")
INVOICE_SOURCES = (
    ("sales", "Sales Invoice", SalesInvoice),
    ("government", "Govt. Invoice", GovernmentInvoice),
)
ITEM_SOURCES = {
    SalesInvoice: SalesInvoiceItem,
    GovernmentInvoice: GovernmentInvoiceItem,
}


def money(value):
    return f"{(value or ZERO).quantize(Decimal('0.01')):.2f}"


def _sum(queryset, field):
    return queryset.aggregate(total=Sum(field))["total"] or ZERO


def _profit_expression(service_profit_field="service_profit", quantity_field="quantity"):
    return ExpressionWrapper(
        F(service_profit_field) * F(quantity_field),
        output_field=DecimalField(max_digits=20, decimal_places=2),
    )


def _profit_sum(queryset):
    return queryset.aggregate(
        total=Sum(_profit_expression("items__service_profit", "items__quantity"))
    )["total"] or ZERO


def _net_profit(queryset):
    return _profit_sum(queryset) - _sum(queryset, "discount_amount")


def _grouped_profit(item_model, start_date, end_date):
    return {
        row["invoice__invoice_date"]: row["profit_amount"] or ZERO
        for row in item_model.objects.filter(
            invoice__is_deleted=False,
            invoice__invoice_date__gte=start_date,
            invoice__invoice_date__lte=end_date,
        ).values("invoice__invoice_date").annotate(
            profit_amount=Sum(_profit_expression()),
        )
    }


def _summary(queryset):
    return {
        "invoice_count": queryset.count(),
        "invoice_amount": money(_sum(queryset, "total_amount")),
        "discount_amount": money(_sum(queryset, "discount_amount")),
        "received_amount": money(_sum(queryset, "received_amount")),
        "balance_amount": money(_sum(queryset, "balance_amount")),
        "profit_amount": money(_net_profit(queryset)),
    }


def _invoice_row(invoice, document_type, label):
    return {
        "id": invoice.id,
        "document_type": document_type,
        "document_label": label,
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date.isoformat(),
        "customer_name": invoice.customer.name,
        "customer_email": invoice.customer.email,
        "total_amount": money(invoice.total_amount),
        "received_amount": money(invoice.received_amount),
        "balance_amount": money(invoice.balance_amount),
        "profit_amount": money(
            sum((item.service_profit * item.quantity for item in invoice.items.all()), ZERO)
            - invoice.discount_amount
        ),
        "payment_mode": invoice.payment_mode,
    }


def _combine_summary(first, second):
    return {
        "invoice_count": first["invoice_count"] + second["invoice_count"],
        "invoice_amount": money(Decimal(first["invoice_amount"]) + Decimal(second["invoice_amount"])),
        "discount_amount": money(Decimal(first["discount_amount"]) + Decimal(second["discount_amount"])),
        "received_amount": money(Decimal(first["received_amount"]) + Decimal(second["received_amount"])),
        "balance_amount": money(Decimal(first["balance_amount"]) + Decimal(second["balance_amount"])),
        "profit_amount": money(Decimal(first["profit_amount"]) + Decimal(second["profit_amount"])),
    }


def _querysets_for_date(report_date, *, before=False):
    lookup = {"invoice_date__lt": report_date} if before else {"invoice_date": report_date}
    return [model.objects.filter(is_deleted=False, **lookup) for _, _, model in INVOICE_SOURCES]


def get_daily_report(report_date):
    sales_queryset, government_queryset = _querysets_for_date(report_date)
    previous_sales, previous_government = _querysets_for_date(report_date, before=True)
    sales_summary = _summary(sales_queryset)
    government_summary = _summary(government_queryset)
    daily_summary = _combine_summary(sales_summary, government_summary)
    opening_balance = _sum(previous_sales, "balance_amount") + _sum(previous_government, "balance_amount")
    closing_balance = opening_balance + Decimal(daily_summary["invoice_amount"]) - Decimal(daily_summary["received_amount"])

    entries = [
        *(_invoice_row(invoice, "sales", "Sales Invoice") for invoice in sales_queryset.select_related("customer")),
        *(_invoice_row(invoice, "government", "Govt. Invoice") for invoice in government_queryset.select_related("customer")),
    ]
    entries.sort(key=lambda entry: (entry["invoice_number"], entry["id"]), reverse=True)
    return {
        "date": report_date.isoformat(),
        "opening_balance": money(opening_balance),
        "invoice_amount": daily_summary["invoice_amount"],
        "discount_amount": daily_summary["discount_amount"],
        "received_amount": daily_summary["received_amount"],
        "profit_amount": daily_summary["profit_amount"],
        "closing_balance": money(closing_balance),
        "invoice_count": daily_summary["invoice_count"],
        "sales": sales_summary,
        "government": government_summary,
        "entries": entries,
    }


def get_pending_payment_report(as_of, search=""):
    entries = []
    normalized_search = search.strip()
    for document_type, label, model in INVOICE_SOURCES:
        queryset = model.objects.filter(
            is_deleted=False,
            invoice_date__lte=as_of,
            balance_amount__gt=ZERO,
        ).select_related("customer")
        if normalized_search:
            queryset = queryset.filter(
                customer__name__icontains=normalized_search,
            ) | queryset.filter(customer__email__icontains=normalized_search)
            if normalized_search.isdigit():
                queryset = queryset | model.objects.filter(
                    is_deleted=False,
                    invoice_date__lte=as_of,
                    balance_amount__gt=ZERO,
                    invoice_number_value=int(normalized_search),
                ).select_related("customer")
        entries.extend(_invoice_row(invoice, document_type, label) for invoice in queryset.distinct())

    entries.sort(key=lambda entry: (entry["invoice_date"], entry["invoice_number"]), reverse=True)
    return {
        "as_of": as_of.isoformat(),
        "search": normalized_search,
        "invoice_count": len(entries),
        "balance_amount": money(sum((Decimal(entry["balance_amount"]) for entry in entries), ZERO)),
        "entries": entries,
    }


def get_report_overview(today, days=7):
    start_date = today - timedelta(days=days - 1)
    grouped = {}
    grouped_profit = {}
    for _, _, model in INVOICE_SOURCES:
        grouped[model] = {
            row["invoice_date"]: row
            for row in model.objects.filter(
                is_deleted=False,
                invoice_date__gte=start_date,
                invoice_date__lte=today,
            ).values("invoice_date").annotate(
                invoice_count=Count("id"),
                invoice_amount=Sum("total_amount"),
                discount_amount=Sum("discount_amount"),
                received_amount=Sum("received_amount"),
            )
        }
        grouped_profit[model] = _grouped_profit(ITEM_SOURCES[model], start_date, today)
    opening_balance = sum(
        (
            _sum(
                model.objects.filter(is_deleted=False, invoice_date__lt=start_date),
                "balance_amount",
            )
            for _, _, model in INVOICE_SOURCES
        ),
        ZERO,
    )
    daily = []
    for offset in range(days):
        report_date = start_date + timedelta(days=offset)
        sales = grouped[SalesInvoice].get(report_date, {})
        government = grouped[GovernmentInvoice].get(report_date, {})
        discount_amount = (sales.get("discount_amount") or ZERO) + (government.get("discount_amount") or ZERO)
        profit_amount = grouped_profit[SalesInvoice].get(report_date, ZERO) + grouped_profit[GovernmentInvoice].get(
            report_date,
            ZERO,
        ) - discount_amount
        invoice_count = (sales.get("invoice_count") or 0) + (government.get("invoice_count") or 0)
        invoice_amount = (sales.get("invoice_amount") or ZERO) + (government.get("invoice_amount") or ZERO)
        received_amount = (sales.get("received_amount") or ZERO) + (government.get("received_amount") or ZERO)
        closing_balance = opening_balance + invoice_amount - received_amount
        daily.append(
            {
                "date": report_date.isoformat(),
                "invoice_count": invoice_count,
                "invoice_amount": money(invoice_amount),
                "received_amount": money(received_amount),
                "profit_amount": money(profit_amount),
                "balance_amount": money(closing_balance),
            }
        )
        opening_balance = closing_balance
    pending_count = 0
    pending_amount = ZERO
    for _, _, model in INVOICE_SOURCES:
        pending = model.objects.filter(
            is_deleted=False,
            invoice_date__lte=today,
            balance_amount__gt=ZERO,
        ).aggregate(count=Count("id"), total=Sum("balance_amount"))
        pending_count += pending["count"] or 0
        pending_amount += pending["total"] or ZERO
    current_month_start = today.replace(day=1)
    monthly_profit_amount = sum(
        (
            _net_profit(
                model.objects.filter(
                    is_deleted=False,
                    invoice_date__gte=current_month_start,
                    invoice_date__lte=today,
                )
            )
            for _, _, model in INVOICE_SOURCES
        ),
        ZERO,
    )
    today_values = daily[-1]
    return {
        "period_start": start_date.isoformat(),
        "period_end": today.isoformat(),
        "daily": daily,
        "today": {
            "invoice_count": today_values["invoice_count"],
            "invoice_amount": today_values["invoice_amount"],
            "received_amount": today_values["received_amount"],
            "profit_amount": today_values["profit_amount"],
            "opening_balance": money(
                Decimal(today_values["balance_amount"])
                - Decimal(today_values["invoice_amount"])
                + Decimal(today_values["received_amount"])
            ),
            "closing_balance": today_values["balance_amount"],
        },
        "pending_payment_count": pending_count,
        "pending_payment_amount": money(pending_amount),
        "monthly_profit_amount": money(monthly_profit_amount),
    }


def get_monthly_profit_report(month_date):
    month_start = month_date.replace(day=1)
    month_end = month_date.replace(day=calendar.monthrange(month_date.year, month_date.month)[1])
    grouped = {}
    grouped_profit = {}
    summaries = []
    for _, _, model in INVOICE_SOURCES:
        queryset = model.objects.filter(
            is_deleted=False,
            invoice_date__gte=month_start,
            invoice_date__lte=month_end,
        )
        summaries.append(_summary(queryset))
        grouped[model] = {
            row["invoice_date"]: row
            for row in queryset.values("invoice_date").annotate(
                invoice_count=Count("id"),
                invoice_amount=Sum("total_amount"),
                discount_amount=Sum("discount_amount"),
                received_amount=Sum("received_amount"),
            )
        }
        grouped_profit[model] = _grouped_profit(ITEM_SOURCES[model], month_start, month_end)

    summary = _combine_summary(summaries[0], summaries[1])
    daily = []
    for offset in range((month_end - month_start).days + 1):
        report_date = month_start + timedelta(days=offset)
        sales = grouped[SalesInvoice].get(report_date, {})
        government = grouped[GovernmentInvoice].get(report_date, {})
        discount_amount = (sales.get("discount_amount") or ZERO) + (government.get("discount_amount") or ZERO)
        profit = grouped_profit[SalesInvoice].get(report_date, ZERO) + grouped_profit[GovernmentInvoice].get(
            report_date,
            ZERO,
        ) - discount_amount
        daily.append(
            {
                "date": report_date.isoformat(),
                "invoice_count": (sales.get("invoice_count") or 0) + (government.get("invoice_count") or 0),
                "invoice_amount": money(
                    (sales.get("invoice_amount") or ZERO) + (government.get("invoice_amount") or ZERO)
                ),
                "discount_amount": money(
                    (sales.get("discount_amount") or ZERO) + (government.get("discount_amount") or ZERO)
                ),
                "received_amount": money(
                    (sales.get("received_amount") or ZERO) + (government.get("received_amount") or ZERO)
                ),
                "profit_amount": money(profit),
            }
        )

    return {
        "month": month_start.strftime("%Y-%m"),
        "period_start": month_start.isoformat(),
        "period_end": month_end.isoformat(),
        **summary,
        "daily": daily,
    }
