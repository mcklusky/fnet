import json
from collections import defaultdict
from decimal import Decimal

from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Count, Sum

from apps.banking.models import Customer
from apps.banking.services import collections_qs
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.staff.models import User

from .models import ImportedDailyTotal
from .services import dashboard_summary

management_required = user_passes_test(lambda u: u.is_authenticated and u.is_management)


def _bay_board(day, today_rows):
    """Each officer as six line bays: customers paid today out of customers on that line."""
    on_line = defaultdict(int)
    for row in Customer.objects.values("officer", "line").annotate(n=Count("id")):
        on_line[(row["officer"], row["line"])] = row["n"]
    paid = defaultdict(int)
    for row in (collections_qs().filter(business_date=day, kind="COLLECTION")
                .values("officer", "account__customer__line").annotate(n=Count("account__customer", distinct=True))):
        paid[(row["officer"], row["account__customer__line"])] = row["n"]
    board = []
    for officer in User.objects.filter(role=User.Role.OFFICER, is_active=True).select_related("team"):
        bays = []
        for line in range(1, 7):
            total, done = on_line[(officer.pk, line)], paid[(officer.pk, line)]
            pct = min(100, round(done * 100 / total)) if total else 0
            bays.append({"line": line, "total": total, "paid": done, "pct": pct})
        row = today_rows.get(officer.pk)
        board.append({"officer": officer, "bays": bays, "total": row["total"] if row else Decimal("0"),
                      "customers": sum(b["total"] for b in bays), "paid": sum(b["paid"] for b in bays),
                      "cashup": row["cashup"] if row else None})
    board.sort(key=lambda r: (-r["total"], r["officer"].team.name if r["officer"].team else "", r["officer"].first_name))
    return board


@login_required
def home(request):
    user = request.user
    if user.is_officer:
        return redirect("field_home")
    if user.role == User.Role.CASHIER:
        return redirect("cashup_list")
    if user.is_management:
        return redirect("dashboard")
    return redirect("loans")


@login_required
@management_required
def dashboard(request):
    today = timezone.localdate()
    context = dashboard_summary(today)
    target = context["target"]

    # daily history imported from the S&L Excel tracker
    history = list(ImportedDailyTotal.objects.values("date").annotate(total=Sum("amount")).order_by("date"))
    month_total = sum((h["total"] for h in history), Decimal("0"))
    days_hit = sum(1 for h in history if h["total"] >= target)
    leaders = (ImportedDailyTotal.objects.values("tracker_name")
               .annotate(total=Sum("amount")).order_by("-total")[:8])

    hour = timezone.localtime().hour
    context.update({
        "digital": (context.get("momo") or 0) + (context.get("calpay") or 0),
        "greeting": "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening",
        "board": _bay_board(today, {row["officer"].pk: row for row in context["officers"]}),
        "history_json": json.dumps([{"date": h["date"].strftime("%d %b"), "total": float(h["total"])}
                                    for h in history]),
        "month_total": month_total, "history_days": len(history), "days_hit": days_hit,
        "leaders": leaders,
    })
    return render(request, "dashboard/index.html", context)


def offline(request):
    """Branded offline page. Public and data-free, so the service worker can keep a copy."""
    return render(request, "offline.html")
