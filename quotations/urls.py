from django.urls import path

from .views import QuotationDetailView, QuotationListCreateView, QuotationPdfView


app_name = "quotations"

urlpatterns = [
    path("", QuotationListCreateView.as_view(), name="quotation-list-create"),
    path("<int:pk>/pdf/", QuotationPdfView.as_view(), name="quotation-pdf"),
    path("<int:pk>/", QuotationDetailView.as_view(), name="quotation-detail"),
]
