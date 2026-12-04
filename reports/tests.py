from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from customers.models import Customer
from government_invoices.models import GovernmentInvoice, GovernmentInvoiceItem
from sales.models import SalesInvoice, SalesInvoiceItem
from services.models import Service


class ReportsApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            email="reports-admin@example.com",
            password="Strong-test-password-123!",
        )
        cls.customer = Customer.objects.create(
            name="Reports Customer",
            email="reports-customer@example.com",
            phone="0500000000",
        )
        cls.service = Service.objects.create(
            name="Reports Service",
            service_charge="100.00",
            government_fee="25.00",
            service_profit="25.00",
        )

    def setUp(self):
        self.client = APIClient()

    def authenticate(self):
        self.client.force_authenticate(user=self.user)

    def create_sales_invoice(self, invoice_date, total, received, number):
        invoice = SalesInvoice.objects.create(
            invoice_number_value=number,
            invoice_date=invoice_date,
            customer=self.customer,
            subtotal=Decimal(total),
            total_amount=Decimal(total),
            received_amount=Decimal(received),
            balance_amount=Decimal(total) - Decimal(received),
        )
        SalesInvoiceItem.objects.create(
            invoice=invoice,
            service=self.service,
            service_fee=Decimal(total),
            service_profit=self.service.service_profit,
            quantity=1,
            start_date=invoice_date,
            expiry_date=invoice_date + timedelta(days=30),
        )
        invoice.recalculate_totals()
        invoice.received_amount = Decimal(received)
        invoice.recalculate_totals()
        return invoice

    def create_government_invoice(self, invoice_date, total, received, number):
        invoice = GovernmentInvoice.objects.create(
            invoice_number_value=number,
            invoice_date=invoice_date,
            customer=self.customer,
            subtotal=Decimal(total),
            total_amount=Decimal(total),
            received_amount=Decimal(received),
            balance_amount=Decimal(total) - Decimal(received),
        )
        GovernmentInvoiceItem.objects.create(
            invoice=invoice,
            service=self.service,
            service_fee=Decimal(total),
            service_profit=self.service.service_profit,
            quantity=1,
            start_date=invoice_date,
            end_date=invoice_date + timedelta(days=30),
        )
        invoice.recalculate_totals()
        invoice.received_amount = Decimal(received)
        invoice.recalculate_totals()
        return invoice

    def test_daily_report_returns_opening_and_closing_balances(self):
        self.authenticate()
        today = date.today()
        self.create_sales_invoice(today - timedelta(days=1), "200.00", "50.00", 1)
        self.create_government_invoice(today, "100.00", "40.00", 1)

        response = self.client.get(f"/api/reports/daily/?date={today.isoformat()}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["opening_balance"], "150.00")
        self.assertEqual(response.data["invoice_amount"], "100.00")
        self.assertEqual(response.data["received_amount"], "40.00")
        self.assertEqual(response.data["profit_amount"], "25.00")
        self.assertEqual(response.data["closing_balance"], "210.00")
        self.assertEqual(len(response.data["entries"]), 1)

    def test_pending_payment_report_lists_only_open_balances(self):
        self.authenticate()
        today = date.today()
        self.create_sales_invoice(today, "200.00", "50.00", 1)
        self.create_government_invoice(today, "100.00", "100.00", 1)

        response = self.client.get(f"/api/reports/pending-payments/?as_of={today.isoformat()}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["invoice_count"], 1)
        self.assertEqual(response.data["balance_amount"], "150.00")
        self.assertEqual(response.data["entries"][0]["document_type"], "sales")

    def test_discount_reduces_reported_service_profit(self):
        self.authenticate()
        today = date.today()
        invoice = self.create_sales_invoice(today, "200.00", "50.00", 1)
        invoice.discount_amount = Decimal("10.00")
        invoice.save(update_fields=("discount_amount", "updated_at"))
        invoice.recalculate_totals()
        invoice.received_amount = Decimal("50.00")
        invoice.recalculate_totals()

        response = self.client.get(f"/api/reports/daily/?date={today.isoformat()}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["profit_amount"], "15.00")
        self.assertEqual(response.data["entries"][0]["profit_amount"], "15.00")

    def test_reports_reject_invalid_dates_and_require_admin(self):
        anonymous_response = self.client.get("/api/reports/daily/?date=not-a-date")
        self.assertEqual(anonymous_response.status_code, 401)

        self.authenticate()
        response = self.client.get("/api/reports/daily/?date=not-a-date")
        self.assertEqual(response.status_code, 400)

    def test_report_overview_returns_daily_chart_data_and_pending_totals(self):
        self.authenticate()
        today = date.today()
        self.create_sales_invoice(today, "200.00", "50.00", 1)

        response = self.client.get("/api/reports/overview/?days=7")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["daily"]), 7)
        self.assertEqual(response.data["today"]["invoice_amount"], "200.00")
        self.assertEqual(response.data["today"]["profit_amount"], "25.00")
        self.assertEqual(response.data["pending_payment_count"], 1)
        self.assertEqual(response.data["pending_payment_amount"], "150.00")
        self.assertEqual(response.data["monthly_profit_amount"], "25.00")

    def test_monthly_profit_report_returns_calendar_month_totals(self):
        self.authenticate()
        today = date.today()
        self.create_sales_invoice(today, "200.00", "50.00", 1)

        response = self.client.get(f"/api/reports/monthly/?month={today.strftime('%Y-%m')}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["profit_amount"], "25.00")
        self.assertEqual(response.data["invoice_count"], 1)
        today_row = next(row for row in response.data["daily"] if row["date"] == today.isoformat())
        self.assertEqual(today_row["profit_amount"], "25.00")
