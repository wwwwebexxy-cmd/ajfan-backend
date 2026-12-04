from io import BytesIO
from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from pypdf import PdfReader
from reportlab.graphics.barcode.qr import QrCodeWidget as ReportLabQrCodeWidget
from rest_framework.test import APIClient

from config.pdf_documents import _INVOICE_QR_URL, _invoice_qr
from customers.models import Customer
from reminders.models import Reminder
from services.models import Service

from .models import SalesInvoice


class SalesInvoiceApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(
            email="invoice-admin@example.com",
            password="Strong-test-password-123!",
        )
        cls.customer = Customer.objects.create(
            name="Invoice Customer",
            email="invoice-customer@example.com",
            phone="0500000000",
        )
        cls.service_one = Service.objects.create(
            name="Visa Service",
            service_charge="100.00",
            government_fee="25.00",
            service_profit="30.00",
        )
        cls.service_two = Service.objects.create(
            name="Typing Service",
            service_charge="50.00",
            government_fee="10.00",
            service_profit="15.00",
        )

    def setUp(self):
        self.client = APIClient()

    def authenticate(self):
        self.client.force_authenticate(user=self.user)

    def payload(self):
        today = date.today()
        payload = {
            "invoice_date": today.isoformat(),
            "customer": self.customer.id,
            "items": [
                {
                    "service": self.service_one.id,
                    "description": "Main application",
                    "sub_fee": "25.00",
                    "service_fee": "100.00",
                    "quantity": 2,
                    "start_date": today.isoformat(),
                    "expiry_date": (today + timedelta(days=30)).isoformat(),
                },
                {
                    "service": self.service_two.id,
                    "description": "Document typing",
                    "sub_fee": "10.00",
                    "service_fee": "50.00",
                    "quantity": 1,
                    "start_date": today.isoformat(),
                    "expiry_date": (today + timedelta(days=10)).isoformat(),
                },
            ],
            "discount_amount": "20.00",
            "received_amount": "100.00",
            "payment_mode": "bank",
            "paid_by_staff": False,
            "notes": "Invoice note",
        }
        return payload

    def test_anonymous_invoice_list_is_rejected(self):
        response = self.client.get("/api/sales-invoices/")

        self.assertEqual(response.status_code, 401)

    def test_admin_can_create_sequential_zero_padded_numbers(self):
        self.authenticate()

        first_response = self.client.post(
            "/api/sales-invoices/", self.payload(), format="json"
        )
        second_response = self.client.post(
            "/api/sales-invoices/", self.payload(), format="json"
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 201)
        self.assertEqual(first_response.data["invoice_number"], "001")
        self.assertEqual(second_response.data["invoice_number"], "002")

    def test_admin_can_create_invoice_with_generated_number_and_totals(self):
        self.authenticate()

        response = self.client.post("/api/sales-invoices/", self.payload(), format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["invoice_number"], "001")
        self.assertEqual(response.data["subtotal"], "310.00")
        self.assertEqual(response.data["total_amount"], "290.00")
        self.assertEqual(response.data["balance_amount"], "190.00")
        self.assertEqual(response.data["payment_mode"], "bank")
        self.assertEqual(len(response.data["items"]), 2)
        self.assertEqual(response.data["items"][0]["line_total"], "250.00")
        self.assertEqual(response.data["items"][0]["service_profit"], "30.00")

        invoice = SalesInvoice.objects.get()
        self.assertEqual(invoice.invoice_number, "001")

    def test_admin_can_download_invoice_as_pdf(self):
        self.authenticate()
        create_response = self.client.post(
            "/api/sales-invoices/", self.payload(), format="json"
        )

        response = self.client.get(
            f"/api/sales-invoices/{create_response.data['id']}/pdf/",
            HTTP_ACCEPT="application/pdf",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_sales_invoice_pdf_contains_reference_layout_sections(self):
        self.authenticate()
        create_response = self.client.post(
            "/api/sales-invoices/", self.payload(), format="json"
        )

        response = self.client.get(
            f"/api/sales-invoices/{create_response.data['id']}/pdf/",
            HTTP_ACCEPT="application/pdf",
        )

        page = PdfReader(BytesIO(response.content)).pages[0]
        text = page.extract_text() or ""

        self.assertEqual(float(page.mediabox.width), 612.0)
        self.assertEqual(float(page.mediabox.height), 792.0)
        for section in (
            "AJFAN TYPING STUDIO LLC SPC",
            "CUSTOMER",
            "INVOICE DETAILS",
            "Invoice Customer",
            "Receiver Details",
            "Customer Bank Details",
            "Company Bank Details",
            "Balance Amount",
        ):
            self.assertIn(section, text)
        self.assertNotIn("Sub fee", text)
        self.assertIn("Discount", text)
        self.assertNotIn("Service Profit", text)
        self.assertNotIn(
            (date.today() + timedelta(days=30)).strftime("%d-%m-%Y"),
            text,
        )

    def test_invoice_details_qr_uses_ajfan_typing_domain(self):
        with patch(
            "config.pdf_documents.QrCodeWidget",
            wraps=ReportLabQrCodeWidget,
        ) as qr_widget:
            _invoice_qr(None)

        qr_widget.assert_called_once_with(_INVOICE_QR_URL)
        self.assertEqual(_INVOICE_QR_URL, "https://www.ajfantyping.com/")

    def test_invoice_item_expiry_dates_create_automatic_reminders(self):
        self.authenticate()

        response = self.client.post("/api/sales-invoices/", self.payload(), format="json")

        self.assertEqual(response.status_code, 201)
        reminders = Reminder.objects.filter(customer=self.customer, is_deleted=False)
        self.assertEqual(reminders.count(), 2)
        self.assertEqual(
            {reminder.reminder_title for reminder in reminders},
            {"Sales invoice 001: Visa Service expiry", "Sales invoice 001: Typing Service expiry"},
        )
        reminders_by_title = {reminder.reminder_title: reminder for reminder in reminders}
        self.assertEqual(reminders_by_title["Sales invoice 001: Visa Service expiry"].due_date, date.today() + timedelta(days=30))
        self.assertEqual(reminders_by_title["Sales invoice 001: Typing Service expiry"].due_date, date.today() + timedelta(days=10))
        reminder_response = self.client.get("/api/reminders/")
        source = next(item for item in reminder_response.data if item["reminder_title"].startswith("Sales invoice 001"))
        self.assertEqual(source["source_document_type"], "sales-invoice")
        self.assertEqual(source["source_document_id"], response.data["id"])
        self.assertEqual(source["source_pdf_path"], f"/api/sales-invoices/{response.data['id']}/pdf/")

    def test_admin_can_create_invoice_without_expiry_dates(self):
        self.authenticate()
        payload = self.payload()
        for item in payload["items"]:
            item.pop("expiry_date")

        response = self.client.post("/api/sales-invoices/", payload, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertTrue(all(item["expiry_date"] is None for item in response.data["items"]))
        self.assertFalse(Reminder.objects.filter(customer=self.customer, is_deleted=False).exists())

    def test_item_start_dates_follow_invoice_date(self):
        self.authenticate()
        payload = self.payload()
        payload["items"][0]["start_date"] = (date.today() - timedelta(days=30)).isoformat()

        response = self.client.post("/api/sales-invoices/", payload, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            {item["start_date"] for item in response.data["items"]},
            {response.data["invoice_date"]},
        )

    def test_admin_can_update_invoice_items_and_amounts(self):
        self.authenticate()
        create_response = self.client.post(
            "/api/sales-invoices/", self.payload(), format="json"
        )
        invoice_id = create_response.data["id"]
        today = date.today().isoformat()

        response = self.client.patch(
            f"/api/sales-invoices/{invoice_id}/",
            {
                "items": [
                    {
                        "service": self.service_two.id,
                        "description": "Updated service",
                        "sub_fee": "10.00",
                        "service_fee": "50.00",
                        "quantity": 3,
                        "start_date": today,
                        "expiry_date": today,
                    }
                ],
                "discount_amount": "5.00",
                "received_amount": "20.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["invoice_number"], "001")
        self.assertEqual(response.data["subtotal"], "180.00")
        self.assertEqual(response.data["total_amount"], "175.00")
        self.assertEqual(response.data["balance_amount"], "155.00")
        self.assertEqual(len(response.data["items"]), 1)

    def test_admin_can_soft_delete_invoice_and_list_hides_it(self):
        self.authenticate()
        create_response = self.client.post(
            "/api/sales-invoices/", self.payload(), format="json"
        )
        invoice_id = create_response.data["id"]

        response = self.client.delete(f"/api/sales-invoices/{invoice_id}/")

        self.assertEqual(response.status_code, 204)
        invoice = SalesInvoice.objects.get(pk=invoice_id)
        self.assertTrue(invoice.is_deleted)
        self.assertIsNotNone(invoice.deleted_at)
        self.assertEqual(self.client.get("/api/sales-invoices/").data, [])

    def test_invoice_requires_at_least_one_item(self):
        self.authenticate()
        payload = self.payload()
        payload["items"] = []

        response = self.client.post("/api/sales-invoices/", payload, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.data)

    def test_staff_endpoint_returns_active_admin_users(self):
        self.authenticate()

        response = self.client.get("/api/sales-invoices/staff/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["email"], self.user.email)
        self.assertIn("name", response.data[0])
