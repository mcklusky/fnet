from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.banking.models import Transaction
from apps.banking.services import collections_qs

from .models import ImportedDailyTotal
from .services import dashboard_summary


class IsManagement(BasePermission):
    message = "Dashboard and reports are available to managers only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_management)


class DailyReportFilterSerializer(serializers.Serializer):
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)

    def validate(self, attrs):
        today = timezone.localdate()
        end = attrs.get("to_date", today)
        start = attrs.get("from_date", end - timedelta(days=29))
        if start > end:
            raise serializers.ValidationError("Start date must be on or before end date.")
        if (end - start).days > 89:
            raise serializers.ValidationError("Choose a date range of 90 days or less.")
        attrs.update(from_date=start, to_date=end)
        return attrs


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsManagement])
def dashboard_overview(request):
    """Current FNET dashboard totals, using the same service as the Django dashboard."""
    data = dashboard_summary(timezone.localdate())
    history = ImportedDailyTotal.objects.values("date").annotate(total=Sum("amount")).order_by("date")
    month_total = sum((row["total"] for row in history), Decimal("0"))
    target = data["target"]
    return Response(
        {
            "business_date": data["today"].isoformat(),
            "daily_target": str(target),
            "collections": {
                "total": str(data["total"]),
                "cash": str(data["cash"]),
                "momo": str(data["momo"]),
                "calpay": str(data["calpay"]),
                "customers": data["customers_today"],
                "target_progress_percent": data["progress"],
            },
            "office_cash": {
                "expected": str(data["cash_in_office"]),
                "cap": str(data["cap"]),
                "cap_percent": data["cap_pct"],
                "over_cap": data["over_cap"],
            },
            "cashups": {
                "balanced": data["balanced"],
                "completed": data["cashed_up"],
                "officers_with_collections": data["to_cash_up"],
            },
            "pending_approvals": len(data["pending"]),
            "active_customers": data["active_customers"],
            "day_closed": bool(data["day_closed"]),
            "imported_tracker_history": {
                "total": str(month_total),
                "active_days": len(history),
                "days_at_target": sum(1 for row in history if row["total"] >= target),
            },
            "officers": [
                {
                    "name": row["officer"].display_name,
                    "team": row["officer"].team.name if row["officer"].team else "",
                    "collections": str(row["total"]),
                    "cash": str(row["cash"]),
                    "momo_and_calpay": str(row["momo"]),
                    "customers": row["customers"],
                    "cashup_status": row["cashup"].status if row["cashup"] else None,
                }
                for row in data["officers"]
            ],
        }
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsManagement])
def daily_report(request):
    """Daily collection totals for a bounded period, calculated from the transaction ledger."""
    serializer = DailyReportFilterSerializer(data=request.query_params)
    serializer.is_valid(raise_exception=True)
    start = serializer.validated_data["from_date"]
    end = serializer.validated_data["to_date"]
    rows = collections_qs().filter(business_date__range=(start, end)).values("business_date").annotate(
        total=Sum("amount"),
        cash=Sum("amount", filter=Q(method=Transaction.Method.CASH)),
        momo=Sum("amount", filter=Q(method=Transaction.Method.MOMO)),
        calpay=Sum("amount", filter=Q(method=Transaction.Method.CALPAY)),
        customers=Count("account__customer", distinct=True),
        collection_count=Count("id", filter=Q(kind=Transaction.Kind.COLLECTION)),
    )
    by_day = {row["business_date"]: row for row in rows}
    results = []
    day = start
    while day <= end:
        item = by_day.get(day, {})
        results.append(
            {
                "business_date": day.isoformat(),
                "total": str(item.get("total") or Decimal("0")),
                "cash": str(item.get("cash") or Decimal("0")),
                "momo": str(item.get("momo") or Decimal("0")),
                "calpay": str(item.get("calpay") or Decimal("0")),
                "customers": item.get("customers", 0),
                "collection_count": item.get("collection_count", 0),
            }
        )
        day += timedelta(days=1)
    return Response(
        {
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "reporting_currency": "GHS",
            "totals": {
                key: str(sum((Decimal(row[key]) for row in results), Decimal("0")))
                for key in ("total", "cash", "momo", "calpay")
            },
            "results": results,
        }
    )
