from datetime import date

from django.utils import timezone
from rest_framework.authentication import BasicAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import get_daily_report, get_monthly_profit_report, get_pending_payment_report, get_report_overview


class ReportsAdminMixin:
    authentication_classes = (BasicAuthentication, SessionAuthentication)
    permission_classes = (IsAdminUser,)


def parse_date(value, field_name):
    if not value:
        return timezone.localdate()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format.")


def parse_month(value):
    if not value:
        today = timezone.localdate()
        return today.replace(day=1)
    try:
        month = date.fromisoformat(f"{value}-01")
    except ValueError:
        raise ValueError("month must use YYYY-MM format.")
    if month.strftime("%Y-%m") != value:
        raise ValueError("month must use YYYY-MM format.")
    return month


class DailyReportView(ReportsAdminMixin, APIView):
    def get(self, request):
        try:
            report_date = parse_date(request.query_params.get("date"), "date")
        except ValueError as error:
            return Response({"date": [str(error)]}, status=400)
        return Response(get_daily_report(report_date))


class PendingPaymentReportView(ReportsAdminMixin, APIView):
    def get(self, request):
        try:
            as_of = parse_date(request.query_params.get("as_of"), "as_of")
        except ValueError as error:
            return Response({"as_of": [str(error)]}, status=400)
        return Response(get_pending_payment_report(as_of, request.query_params.get("search", "")))


class ReportOverviewView(ReportsAdminMixin, APIView):
    def get(self, request):
        try:
            days = max(3, min(31, int(request.query_params.get("days", "7"))))
        except ValueError:
            return Response({"days": ["days must be an integer."]}, status=400)
        return Response(get_report_overview(timezone.localdate(), days))


class MonthlyProfitReportView(ReportsAdminMixin, APIView):
    def get(self, request):
        try:
            month = parse_month(request.query_params.get("month"))
        except ValueError as error:
            return Response({"month": [str(error)]}, status=400)
        return Response(get_monthly_profit_report(month))
