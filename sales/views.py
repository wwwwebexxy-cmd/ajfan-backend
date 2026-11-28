from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import generics
from rest_framework.authentication import BasicAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.views import APIView

from config.pdf_documents import PDFRenderer, build_sales_invoice_pdf, pdf_response
from .models import SalesInvoice
from .serializers import SalesInvoiceSerializer, StaffSerializer


User = get_user_model()


class AdminOnlyMixin:
    permission_classes = (IsAdminUser,)
    authentication_classes = (BasicAuthentication, SessionAuthentication)


class StaffListView(AdminOnlyMixin, generics.ListAPIView):
    queryset = User.objects.filter(is_staff=True, is_active=True).order_by("email")
    serializer_class = StaffSerializer


class SalesInvoiceListCreateView(AdminOnlyMixin, generics.ListCreateAPIView):
    serializer_class = SalesInvoiceSerializer

    def get_queryset(self):
        queryset = (
            SalesInvoice.objects.filter(is_deleted=False)
            .select_related("customer", "staff")
            .prefetch_related("items__service")
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(customer__name__icontains=search)
                | Q(customer__email__icontains=search)
            )
        return queryset


class SalesInvoiceDetailView(AdminOnlyMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = (
        SalesInvoice.objects.filter(is_deleted=False)
        .select_related("customer", "staff")
        .prefetch_related("items__service")
    )
    serializer_class = SalesInvoiceSerializer

    def perform_destroy(self, instance):
        instance.soft_delete()


class SalesInvoicePdfView(AdminOnlyMixin, APIView):
    renderer_classes = (PDFRenderer,)

    def get(self, request, pk):
        invoice = get_object_or_404(
            SalesInvoice.objects.filter(is_deleted=False)
            .select_related("customer")
            .prefetch_related("items__service"),
            pk=pk,
        )
        return pdf_response(
            build_sales_invoice_pdf(invoice),
            f"sales-invoice-{invoice.invoice_number}.pdf",
        )
