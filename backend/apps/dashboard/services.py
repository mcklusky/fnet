from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum

from apps.banking.models import ApprovalRequest, Customer, DayClose, Transaction
from apps.banking.services import collections_qs, office_cash
from apps.cashup.models import CashUp
from apps.staff.models import User


def dashboard_summary(day):
    """Shared FNET dashboard calculations for the server-rendered and React dashboards."""
    target = Decimal(settings.FNET["DAILY_TARGET"])
    cap = Decimal(settings.FNET["CASH_CAP"])
    today_qs = collections_qs().filter(business_date=day)
    aggregate = today_qs.aggregate(
        total=Sum("amount"),
        cash=Sum("amount", filter=Q(method=Transaction.Method.CASH)),
        momo=Sum("amount", filter=Q(method=Transaction.Method.MOMO)),
        calpay=Sum("amount", filter=Q(method=Transaction.Method.CALPAY)),
        customers=Count("account__customer", distinct=True),
    )

    def value_or_zero(value):
        return value or Decimal("0")

    total = value_or_zero(aggregate["total"])
    cashups = {item.officer_id: item for item in CashUp.objects.filter(business_date=day)}
    per_officer = today_qs.values("officer").annotate(
        total=Sum("amount"),
        cash=Sum("amount", filter=Q(method=Transaction.Method.CASH)),
        momo=Sum("amount", filter=Q(method__in=[Transaction.Method.MOMO, Transaction.Method.CALPAY])),
        customers=Count("account__customer", distinct=True),
    )
    by_id = {row["officer"]: row for row in per_officer}
    officers = []
    for officer in User.objects.filter(role=User.Role.OFFICER).select_related("team"):
        row = by_id.get(officer.pk)
        if row is None:
            continue
        officers.append(
            {
                "officer": officer,
                "total": value_or_zero(row["total"]),
                "cash": value_or_zero(row["cash"]),
                "momo": value_or_zero(row["momo"]),
                "customers": row["customers"],
                "cashup": cashups.get(officer.pk),
            }
        )
    officers.sort(key=lambda row: -row["total"])
    pending = list(
        ApprovalRequest.objects.filter(status=ApprovalRequest.Status.PENDING).select_related(
            "cashup__officer", "target__account__customer", "account__customer"
        )
    )
    cash_in_office = office_cash(day)
    return {
        "today": day,
        "target": target,
        "cap": cap,
        "total": total,
        "cash": value_or_zero(aggregate["cash"]),
        "momo": value_or_zero(aggregate["momo"]),
        "calpay": value_or_zero(aggregate["calpay"]),
        "customers_today": aggregate["customers"],
        "progress": min(100, int(total / target * 100)) if target else 0,
        "cash_in_office": cash_in_office,
        "cap_pct": min(100, int(cash_in_office / cap * 100)) if cap else 0,
        "over_cap": cash_in_office > cap,
        "officers": officers,
        "balanced": sum(1 for item in cashups.values() if item.status == CashUp.Status.BALANCED),
        "cashed_up": len(cashups),
        "to_cash_up": len(officers),
        "pending": pending,
        "active_customers": Customer.objects.count(),
        "day_closed": DayClose.objects.filter(business_date=day, locked=True).first(),
    }
