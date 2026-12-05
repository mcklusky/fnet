from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.banking.services import collections_qs, officer_day_totals
from apps.staff.models import User

from .models import COINS, NOTES, CashUp
from .services import save_cashup

cashier_required = user_passes_test(lambda u: u.is_authenticated and u.is_cashier)


def field_officers():
    return User.objects.filter(role=User.Role.OFFICER, is_active=True).select_related("team")


@login_required
@cashier_required
def cashup_list(request):
    today = timezone.localdate()
    done = {c.officer_id: c for c in CashUp.objects.filter(business_date=today)}
    rows = []
    for officer in field_officers():
        totals = officer_day_totals(officer, today)
        if not totals["count"]:
            continue
        rows.append({"officer": officer, "totals": totals, "cashup": done.get(officer.id)})
    rows.sort(key=lambda r: (r["cashup"] is not None, -r["totals"]["cash"]))
    return render(request, "cashup/list.html", {"rows": rows, "today": today})


@login_required
@cashier_required
def cashup_detail(request, officer_id):
    today = timezone.localdate()
    officer = get_object_or_404(User, pk=officer_id, role=User.Role.OFFICER)
    totals = officer_day_totals(officer, today)
    existing = CashUp.objects.filter(officer=officer, business_date=today).first()

    if request.method == "POST" and not existing:
        counts = []
        for kind, denoms in (("NOTE", NOTES), ("COIN", COINS)):
            for d in denoms:
                try:
                    qty = max(0, int(request.POST.get(f"{kind}_{d}", "0") or "0"))
                except ValueError:
                    qty = 0
                counts.append((kind, d, qty))
        try:
            cu = save_cashup(officer=officer, day=today, counts=counts, counted_by=request.user,
                             source=request.POST.get("source", "MANUAL"), reason=request.POST.get("reason", ""))
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            if cu.status == CashUp.Status.BALANCED:
                messages.success(request, f"{officer.display_name} is balanced. GH¢{cu.counted_cash:,.2f} received.")
            else:
                messages.warning(request, f"{officer.display_name} saved as {cu.status.lower()} by "
                                          f"GH¢{abs(cu.difference):,.2f}. Sent to the manager for approval.")
            return redirect("cashup_list")

    collections = collections_qs().filter(officer=officer, business_date=today) \
        .select_related("account__customer", "account__product")
    return render(request, "cashup/detail.html", {
        "officer": officer, "totals": totals, "existing": existing, "today": today,
        "notes": NOTES, "coins": COINS, "collections": collections,
    })
