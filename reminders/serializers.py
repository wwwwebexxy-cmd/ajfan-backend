from django.urls import reverse
from rest_framework import serializers

from customer_documents.models import CustomerDocument
from customers.models import Customer
from government_invoices.models import GovernmentInvoiceItem
from quotations.models import QuotationItem
from sales.models import SalesInvoiceItem

from .models import Reminder


class ReminderSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.filter(is_deleted=False))
    source_document_type = serializers.SerializerMethodField()
    source_document_id = serializers.SerializerMethodField()
    source_pdf_path = serializers.SerializerMethodField()

    class Meta:
        model = Reminder
        fields = (
            "id",
            "reminder_title",
            "due_date",
            "customer",
            "customer_name",
            "notes",
            "source_document_type",
            "source_document_id",
            "source_pdf_path",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "customer_name",
            "source_document_type",
            "source_document_id",
            "source_pdf_path",
            "created_at",
            "updated_at",
        )

    def validate_reminder_title(self, value):
        if not value.strip():
            raise serializers.ValidationError("Reminder title cannot be empty.")
        return value.strip()

    def _source_details(self, obj):
        if obj.source_document_id and obj.source_document is not None:
            return "customer-document", obj.source_document_id, "customer-documents:document-pdf"

        source = obj.source_object
        if isinstance(source, SalesInvoiceItem):
            return "sales-invoice", source.invoice_id, "sales:invoice-pdf"
        if isinstance(source, GovernmentInvoiceItem):
            return "government-invoice", source.invoice_id, "government-invoices:invoice-pdf"
        if isinstance(source, QuotationItem):
            return "quotation", source.quotation_id, "quotations:quotation-pdf"
        if isinstance(source, CustomerDocument):
            return "customer-document", source.id, "customer-documents:document-pdf"
        return None, None, None

    def get_source_document_type(self, obj):
        return self._source_details(obj)[0]

    def get_source_document_id(self, obj):
        return self._source_details(obj)[1]

    def get_source_pdf_path(self, obj):
        source_type, source_id, route_name = self._source_details(obj)
        if not source_type or not source_id:
            return None
        return reverse(route_name, kwargs={"pk": source_id})
