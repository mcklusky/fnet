from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.banking.models import DayClose, Transaction
from apps.banking.services import close_day, collections_qs, day_close_blockers, office_cash
from apps.staff.models import User

from .models import COINS, NOTES, CashUp
from .serializers import CloseDaySerializer, SaveCashUpSerializer
from .services import save_cashup


class IsCashier(BasePermission):
    message = "Cash-up is available to cashiers and managers only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_cashier)


class IsManagement(BasePermission):
    message = "Only managers can close a business day."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_management)


def _cashup_payload(cashup):
    return {
        "id": cashup.pk,
        "officer_id": cashup.officer_id,
        "officer_name": cashup.officer.display_name,
        "business_date": cashup.business_date.isoformat(),
        "expected_cash": str(cashup.expected_cash),
        "counted_cash": str(cashup.counted_cash),
        "difference": str(cashup.difference),
        "status": cashup.status,
        "status_label": cashup.get_status_display(),
        "source": cashup.source,
        "reason": cashup.reason,
        "counted_by": cashup.counted_by.display_name,
        "counts": [
            {"kind": item.kind, "denomination": str(item.denomination), "quantity": item.quantity,
             "total": str(item.total)}
            for item in sorted(cashup.counts.all(), key=lambda item: (item.kind, -item.denomination))
        ],
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsCashier])
def cashups(request):
    """List today's officer cash-ups or record one through the existing business service."""
    today = timezone.localdate()
    if request.method == "GET":
        completed = {
            item.officer_id: item
            for item in CashUp.objects.filter(business_date=today)
            .select_related("officer", "counted_by")
            .prefetch_related("counts")
        }
        totals = {
            row["officer_id"]: row
            for row in collections_qs()
            .filter(business_date=today)
            .values("officer_id")
            .annotate(
                cash=Sum("amount", filter=Q(method=Transaction.Method.CASH)),
                count=Count("id", filter=Q(kind=Transaction.Kind.COLLECTION)),
            )
        }
        rows = []
        officers = User.objects.filter(pk__in=totals, role=User.Role.OFFICER, is_active=True).select_related("team")
        for officer in officers:
            officer_totals = totals[officer.pk]
            existing = completed.get(officer.pk)
            rows.append(
                {
                    "officer_id": officer.pk,
                    "officer_name": officer.display_name,
                    "team": officer.team.name if officer.team else "",
                    "cash_collected": str(officer_totals["cash"] or Decimal("0")),
                    "collection_count": officer_totals["count"],
                    "cashup": _cashup_payload(existing) if existing else None,
                }
            )
        rows.sort(key=lambda row: (row["cashup"] is not None, -Decimal(row["cash_collected"])))
        return Response({"business_date": today.isoformat(), "results": rows})

    serializer = SaveCashUpSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    officer = User.objects.filter(pk=data["officer_id"], role=User.Role.OFFICER, is_active=True).first()
    if officer is None:
        return Response({"detail": "Field officer not found."}, status=status.HTTP_404_NOT_FOUND)
    counts = [(item["kind"], item["denomination"], item["quantity"]) for item in data["counts"]]
    # Submit every supported denomination so the stored cash-up preserves the full count sheet.
    submitted = {(kind, denomination) for kind, denomination, _ in counts}
    counts.extend(("NOTE", denomination, 0) for denomination in NOTES if ("NOTE", denomination) not in submitted)
    counts.extend(("COIN", denomination, 0) for denomination in COINS if ("COIN", denomination) not in submitted)
    try:
        cashup = save_cashup(
            officer=officer,
            day=today,
            counts=counts,
            counted_by=request.user,
            source=data["source"],
            reason=data["reason"],
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    cashup = CashUp.objects.select_related("officer", "counted_by").get(pk=cashup.pk)
    return Response(_cashup_payload(cashup), status=status.HTTP_201_CREATED)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsManagement])
def day_close(request):
    """Show day-close readiness or close the current business day."""
    today = timezone.localdate()
    closed = DayClose.objects.filter(business_date=today).select_related("closed_by").first()
    if request.method == "GET":
        expected = office_cash(today)
        return Response(
            {
                "business_date": today.isoformat(),
                "closed": bool(closed and closed.locked),
                "expected_cash": str(closed.expected_cash if closed else expected),
                "counted_cash": str(closed.counted_cash) if closed else None,
                "difference": str(closed.difference) if closed else None,
                "cash_cap": str(settings.FNET["CASH_CAP"]),
                "over_cash_cap": expected > Decimal(settings.FNET["CASH_CAP"]),
                "blockers": [] if closed else day_close_blockers(today),
                "closed_by": closed.closed_by.display_name if closed else None,
                "note": closed.note if closed else "",
            }
        )

    if closed:
        return Response({"detail": "This business day is already closed."}, status=status.HTTP_409_CONFLICT)
    serializer = CloseDaySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        result = close_day(
            day=today,
            user=request.user,
            counted_cash=serializer.validated_data["counted_cash"],
            note=serializer.validated_data["note"],
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response(
        {
            "business_date": result.business_date.isoformat(),
            "closed": result.locked,
            "expected_cash": str(result.expected_cash),
            "counted_cash": str(result.counted_cash),
            "difference": str(result.difference),
            "closed_by": result.closed_by.display_name,
            "note": result.note,
            "blockers": [],
            "cash_cap": str(settings.FNET["CASH_CAP"]),
            "over_cash_cap": result.expected_cash > Decimal(settings.FNET["CASH_CAP"]),
        },
        status=status.HTTP_201_CREATED,
    )
