from django.urls import path

from .views import (
    SalesInvoiceDetailView,
    SalesInvoiceListCreateView,
    SalesInvoicePdfView,
    StaffListView,
)


app_name = "sales"

urlpatterns = [
    path("staff/", StaffListView.as_view(), name="staff-list"),
    path("", SalesInvoiceListCreateView.as_view(), name="invoice-list-create"),
    path("<int:pk>/pdf/", SalesInvoicePdfView.as_view(), name="invoice-pdf"),
    path("<int:pk>/", SalesInvoiceDetailView.as_view(), name="invoice-detail"),
]
