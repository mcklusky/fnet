import json
import uuid
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.management.models import BusinessRules
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.banking.models import Account, Transaction
from apps.banking.services import officer_day_totals, receipt_sms, record_collection
from .models import PendingDeposit
from .services import cancel_promise, fulfil_promise, record_promise

officer_required = user_passes_test(lambda u: u.is_authenticated and u.is_officer)


@login_required
@officer_required
def field_home(request):
    today = timezone.localdate()
    q = request.GET.get("q", "").strip()
    accounts = Account.objects.filter(customer__officer=request.user).select_related("customer", "product")
    if q:
        accounts = accounts.filter(Q(customer__full_name__icontains=q) | Q(account_no__icontains=q)
                                   | Q(customer__phone__icontains=q))
    paid_today = set(Transaction.objects.filter(officer=request.user, business_date=today,
                                                kind=Transaction.Kind.COLLECTION)
                     .values_list("account_id", flat=True))
    lines = {}
    for acc in accounts.order_by("customer__line", "customer__full_name"):
        lines.setdefault(acc.customer.line, []).append({"acc": acc, "paid": acc.id in paid_today})
    return render(request, "field/home.html", {
        "lines": sorted(lines.items()), "totals": officer_day_totals(request.user, today),
        "q": q, "today": today, "visited": len(paid_today), "account_count": accounts.count(),
        "pending_deposits": PendingDeposit.objects.filter(officer=request.user, status=PendingDeposit.Status.OPEN)
            .select_related("account__customer", "account__product"),
    })


@login_required
@officer_required
def record_payment(request, account_id):
    account = get_object_or_404(Account.objects.select_related("customer", "product"),
                                pk=account_id, customer__officer=request.user)
    if request.method == "POST":
        try:
            if request.POST.get("action") == "promise":
                record_promise(account=account, officer=request.user, amount=request.POST.get("amount"),
                               reason=request.POST.get("reason", ""),
                               client_ref=request.POST.get("client_ref") or None)
                messages.success(request, "Promise saved. It is not counted as a payment until received.")
                return redirect("field_home")
            txn = record_collection(account=account, officer=request.user,
                                    amount=request.POST.get("amount"),
                                    method=request.POST.get("method", Transaction.Method.CASH),
                                    client_ref=request.POST.get("client_ref") or None,
                                    reference=request.POST.get("reference", ""))
            return redirect("field_receipt", txn_id=txn.pk)
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
    return render(request, "field/record.html", {
        "account": account, "client_ref": uuid.uuid4(), "promise_ref": uuid.uuid4(), "methods": Transaction.Method.choices,
        "quick": sorted(({account.daily_amount, account.daily_amount * 2} | set(BusinessRules.get().quick_amount_list)) - {0})[:6],
    })


@login_required
@officer_required
@require_POST
def fulfil_pending(request, pending_id):
    pending = get_object_or_404(PendingDeposit.objects.select_related("account"), pk=pending_id,
                                officer=request.user)
    try:
        txn = fulfil_promise(pending=pending, officer=request.user,
                             method=request.POST.get("method", Transaction.Method.CASH))
        return redirect("field_receipt", txn_id=txn.pk)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
        return redirect("field_home")


@login_required
@officer_required
@require_POST
def cancel_pending(request, pending_id):
    pending = get_object_or_404(PendingDeposit, pk=pending_id, officer=request.user)
    try:
        cancel_promise(pending=pending, officer=request.user)
        messages.success(request, "Promise cancelled. No account balance changed.")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("field_home")


@login_required
@officer_required
def receipt(request, txn_id):
    txn = get_object_or_404(Transaction.objects.select_related("account__customer", "account__product"),
                            pk=txn_id, officer=request.user)
    balance = txn.account.balance
    return render(request, "field/receipt.html", {
        "txn": txn, "amount": abs(txn.amount), "balance": balance, "sms": receipt_sms(txn, balance),
        "next_url": reverse("field_home"), "next_label": "Next customer"})


# ------------------------------------------------------------- offline
@login_required
@officer_required
def offline_pay(request):
    """Payment screen shell. The service worker shows it for any customer when the phone is offline."""
    return render(request, "field/record.html", {"account": None, "methods": Transaction.Method.choices})


@login_required
@officer_required
def accounts_json(request):
    """The officer's own customers, cached on the phone so payments can be recorded offline."""
    rows = Account.objects.filter(customer__officer=request.user).select_related("customer", "product")
    return JsonResponse({"accounts": [
        {"id": a.pk, "name": a.customer.full_name, "initials": a.customer.initials, "account_no": a.account_no,
         "product": a.product.name, "phone": a.customer.phone, "daily": str(a.daily_amount)} for a in rows]})


@require_POST
def api_collect(request):
    """Sync one payment saved on the phone. Safe to send many times: client_ref makes it idempotent."""
    if not (request.user.is_authenticated and request.user.is_officer):
        return JsonResponse({"error": "Log in again to send saved payments."}, status=401)
    try:
        data = json.loads(request.body)
        client_ref = uuid.UUID(str(data["client_ref"]))
        account_id = int(data["account_id"])
        collected = datetime.fromisoformat(str(data["collected_at"]).replace("Z", "+00:00"))
        if timezone.is_naive(collected):
            collected = timezone.make_aware(collected)
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Bad payment data."}, status=400)
    account = Account.objects.filter(pk=account_id, customer__officer=request.user).select_related("customer").first()
    if not account:
        return JsonResponse({"error": "This customer is not on your list."}, status=404)
    try:
        txn = record_collection(account=account, officer=request.user, amount=data.get("amount"),
                                method=str(data.get("method", "")), client_ref=client_ref,
                                collected_on=timezone.localdate(collected), reference=str(data.get("reference", "")))
    except ValidationError as e:
        return JsonResponse({"error": " ".join(e.messages)}, status=422)
    return JsonResponse({"id": txn.pk, "receipt_url": reverse("field_receipt", args=[txn.pk])}, status=201)


def service_worker(request):
    # served from the site root so it can control /field/
    # read fresh each time (no template cache) so a deploy that changes it is picked up at once
    from pathlib import Path
    from django.conf import settings
    from django.template import engines
    source = (Path(settings.BASE_DIR) / "templates" / "sw.js").read_text(encoding="utf-8")
    response = HttpResponse(engines["django"].from_string(source).render({}, request), content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    return response
