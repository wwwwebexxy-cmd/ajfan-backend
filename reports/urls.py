from django.urls import path

from .views import DailyReportView, PendingPaymentReportView, ReportOverviewView


app_name = "reports"

urlpatterns = [
    path("daily/", DailyReportView.as_view(), name="daily"),
    path("pending-payments/", PendingPaymentReportView.as_view(), name="pending-payments"),
    path("overview/", ReportOverviewView.as_view(), name="overview"),
]
