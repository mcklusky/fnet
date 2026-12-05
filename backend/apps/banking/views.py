import csv
import io
import uuid
import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from . import xlsx_brand as xb
from openpyxl.utils import get_column_letter

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from apps.staff.models import User

from . import services
from .services import collections_qs
from .models import Account, ApprovalRequest, CashMovement, Complaint, Customer, CustomerRegistration, DayClose, LoanApplication, Product, TeamMessage, Transaction
from .complaint_services import open_complaint, update_complaint
from apps.dashboard.models import ImportedDailyTotal
from .loan_services import decide_application, submit_application
from .registration_services import decide_registration, submit_registration

cashier_required = user_passes_test(lambda u: u.is_authenticated and u.is_cashier)
management_required = user_passes_test(lambda u: u.is_authenticated and u.is_management)
service_user_required = user_passes_test(lambda u: u.is_authenticated and (u.is_officer or u.is_cashier))


@login_required
@service_user_required
def complaints(request):
    if request.method == "POST":
        if request.POST.get("action") == "update" and request.user.is_cashier:
            complaint = get_object_or_404(Complaint, pk=request.POST.get("complaint_id"))
            assigned = None
            assigned_id = request.POST.get("assigned_to")
            if assigned_id:
                assigned = get_object_or_404(User, pk=assigned_id, is_active=True)
            try:
                update_complaint(complaint=complaint, status=request.POST.get("status"),
                                 assigned_to=assigned, resolution_note=request.POST.get("resolution_note", ""))
                messages.success(request, "Complaint updated.")
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
        elif request.POST.get("action") == "open":
            customer_qs = Customer.objects.all()
            if request.user.is_officer:
                customer_qs = customer_qs.filter(officer=request.user)
            customer = get_object_or_404(customer_qs, pk=request.POST.get("customer"))
            try:
                open_complaint(customer=customer, category=request.POST.get("category"),
                               details=request.POST.get("details", ""), opened_by=request.user)
                messages.success(request, "Complaint logged for follow-up.")
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
        else:
            messages.error(request, "You cannot update this complaint.")
        return redirect("complaints")

    items = Complaint.objects.select_related("customer", "customer__officer", "opened_by", "assigned_to")
    customers = Customer.objects.select_related("officer")
    if request.user.is_officer:
        items = items.filter(customer__officer=request.user)
        customers = customers.filter(officer=request.user)
    status_filter = request.GET.get("status", "")
    if status_filter in Complaint.Status.values:
        items = items.filter(status=status_filter)
    return render(request, "banking/complaints.html", {
        "complaints": items[:100], "customers": customers, "staff": User.objects.filter(is_active=True).order_by("first_name", "username"),
        "categories": Complaint.Category.choices, "statuses": Complaint.Status.choices,
        "selected_status": status_filter,
    })


@login_required
def team_chat(request):
    if request.method == "POST":
        body = request.POST.get("body", "").strip()
        if body:
            TeamMessage.objects.create(author=request.user, body=body[:1000])
        return redirect("team_chat")

    messages = list(TeamMessage.objects.select_related("author", "author__team").order_by("-created_at", "-id")[:100])
    messages.reverse()
    return render(request, "banking/chat.html", {"chat_messages": messages, "latest_message_id": messages[-1].id if messages else 0})


@login_required
def team_chat_updates(request):
    try:
        after_id = max(0, int(request.GET.get("after", "0")))
    except (TypeError, ValueError):
        after_id = 0
    updates = TeamMessage.objects.select_related("author")
    if after_id:
        updates = updates.filter(id__gt=after_id).order_by("id")[:100]
    else:
        updates = list(updates.order_by("-id")[:50])
        updates.reverse()
    return JsonResponse({"messages": [{
        "id": item.id,
        "body": item.body,
        "author": item.author.display_name,
        "initial": item.author.initials,
        "photo": item.author.photo_url,
        "role": item.author.get_role_display(),
        "created_at": timezone.localtime(item.created_at).strftime("%b %d · %H:%M"),
        "own": item.author_id == request.user.id,
    } for item in updates]})


@login_required
@require_POST
def team_chat_send(request):
    body = request.POST.get("body", "").strip()
    if not body:
        return JsonResponse({"error": "Write a message before sending."}, status=400)
    message = TeamMessage.objects.create(author=request.user, body=body[:1000])
    return JsonResponse({"id": message.id})


@login_required
def profile(request):
    return render(request, "banking/profile.html", {"profile_user": request.user})


@login_required
def alerts_summary(request):
    items = []
    user = request.user
    if user.is_management:
        approvals = ApprovalRequest.objects.filter(status=ApprovalRequest.Status.PENDING).count()
        if approvals:
            items.append({"title": "Approvals waiting", "detail": f"{approvals} request{'s' if approvals != 1 else ''} need a decision.", "url": reverse("approvals"), "level": "warning", "count": approvals})
        registrations = CustomerRegistration.objects.filter(status=CustomerRegistration.Status.PENDING).count()
        if registrations:
            items.append({"title": "New customers to review", "detail": f"{registrations} registration{'s' if registrations != 1 else ''} waiting for review.", "url": reverse("registrations"), "level": "info", "count": registrations})
        loan_decisions = LoanApplication.objects.filter(status=LoanApplication.Status.PENDING).count()
        if loan_decisions:
            items.append({"title": "Loan decisions", "detail": f"{loan_decisions} application{'s' if loan_decisions != 1 else ''} awaiting a decision.", "url": reverse("loans"), "level": "warning", "count": loan_decisions})
    if user.is_cashier or user.is_officer:
        complaints = Complaint.objects.filter(status__in=[Complaint.Status.OPEN, Complaint.Status.IN_PROGRESS])
        if user.is_officer:
            complaints = complaints.filter(customer__officer=user)
        open_complaints = complaints.count()
        if open_complaints:
            items.append({"title": "Complaints to follow up", "detail": f"{open_complaints} complaint{'s' if open_complaints != 1 else ''} still open.", "url": reverse("complaints"), "level": "warning", "count": open_complaints})
    return JsonResponse({"count": sum(item["count"] for item in items), "items": items})


@login_required
@user_passes_test(lambda u: u.is_authenticated and (u.is_cashier or u.role == u.Role.LOAN_OFFICER))
def loans(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "submit":
                customer = get_object_or_404(Customer, pk=request.POST.get("customer"))
                submit_application(customer=customer, requested_amount=request.POST.get("requested_amount"),
                                   term_months=request.POST.get("term_months"), purpose=request.POST.get("purpose", ""),
                                   submitted_by=request.user)
                messages.success(request, "Loan application submitted for a separate manager decision.")
            elif action == "decide" and request.user.is_management:
                application = get_object_or_404(LoanApplication, pk=request.POST.get("application_id"))
                decide_application(application=application, checker=request.user,
                                   approve=request.POST.get("decision") == "approve",
                                   approved_amount=request.POST.get("approved_amount"),
                                   note=request.POST.get("decision_note", ""))
                messages.success(request, "Loan application decision recorded.")
            else:
                messages.error(request, "You cannot perform that action.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("loans")

    applications = LoanApplication.objects.select_related("customer", "submitted_by", "decided_by")
    return render(request, "banking/loans.html", {
        "applications": applications[:100], "customers": Customer.objects.select_related("officer"),
    })


@login_required
@cashier_required
def commissions(request):
    today = timezone.localdate()
    month_key = request.GET.get("month", today.strftime("%Y-%m"))
    try:
        month_start = date.fromisoformat(f"{month_key}-01")
        if month_start.strftime("%Y-%m") != month_key:
            raise ValueError
    except ValueError:
        month_start = today.replace(day=1)
        month_key = month_start.strftime("%Y-%m")
    month_end = date(month_start.year, month_start.month, calendar.monthrange(month_start.year, month_start.month)[1])

    ledger_rows = list(collections_qs().filter(business_date__range=(month_start, month_end))
                        .values("officer_id").annotate(total=Sum("amount")))
    lines = []
    source = "Posted ledger collections"
    if ledger_rows:
        staff = {u.pk: u for u in User.objects.filter(pk__in=[r["officer_id"] for r in ledger_rows])}
        for row in ledger_rows:
            officer = staff.get(row["officer_id"])
            if officer:
                total = row["total"] or Decimal("0")
                rate = officer.commission_rate
                lines.append({"name": officer.display_name, "total": total, "rate": rate,
                              "commission": (total * rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)})
    else:
        source = "Imported tracker history"
        history = list(ImportedDailyTotal.objects.filter(date__range=(month_start, month_end))
                       .values("tracker_name", "officer_id").annotate(total=Sum("amount")))
        staff = {u.pk: u for u in User.objects.filter(pk__in=[r["officer_id"] for r in history if r["officer_id"]])}
        for row in history:
            officer = staff.get(row["officer_id"])
            if not officer:
                officer = User.objects.filter(tracker_name__iexact=row["tracker_name"]).first()
            total = row["total"] or Decimal("0")
            rate = officer.commission_rate if officer else None
            lines.append({"name": officer.display_name if officer else row["tracker_name"], "total": total, "rate": rate,
                          "commission": (total * rate / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                          if rate is not None else None})
    lines.sort(key=lambda row: row["total"], reverse=True)
    if request.GET.get("format") == "xlsx":
        return _commission_xlsx(lines, month_key, source)
    return render(request, "banking/commissions.html", {
        "month": month_key, "source": source, "lines": lines,
        "total_collections": sum((r["total"] for r in lines), Decimal("0")),
        "total_commission": sum((r["commission"] or Decimal("0") for r in lines), Decimal("0")),
        "unmapped": sum(r["rate"] is None for r in lines),
    })


@login_required
@service_user_required
def registrations(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "submit" and request.user.is_officer:
                product = get_object_or_404(Product, pk=request.POST.get("product"))
                submit_registration(officer=request.user, product=product,
                                    full_name=request.POST.get("full_name"), phone=request.POST.get("phone"),
                                    ghana_card=request.POST.get("ghana_card"), business=request.POST.get("business"),
                                    area=request.POST.get("area"), line=request.POST.get("line"),
                                    daily_amount=request.POST.get("daily_amount", "0"))
                messages.success(request, "Registration sent for manager approval. No account is active yet.")
            elif action == "decide" and request.user.is_management:
                registration = get_object_or_404(CustomerRegistration, pk=request.POST.get("registration_id"))
                decide_registration(registration=registration, checker=request.user,
                                    approve=request.POST.get("decision") == "approve",
                                    note=request.POST.get("decision_note", ""))
                messages.success(request, "Registration decision recorded.")
            else:
                messages.error(request, "You cannot perform that action.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("registrations")

    from apps.management.models import BusinessRules

    applications = CustomerRegistration.objects.select_related("product", "officer", "decided_by", "customer", "submitted_by")
    if request.user.is_officer:
        applications = applications.filter(officer=request.user)
    rules_ok = request.user.is_management and (
        BusinessRules.get().registration_checker != "CEO" or request.user.role == User.Role.CEO)
    rows = list(applications[:100])
    for item in rows:  # same rule as decide_registration, so the buttons never promise what the server refuses
        item.own = request.user.id in (item.officer_id, item.maker_id)
        item.can_decide = item.status == CustomerRegistration.Status.PENDING and rules_ok and not item.own
    return render(request, "banking/registrations.html", {
        "registrations": rows, "ceo_only": request.user.is_management and not rules_ok,
    })


@login_required
def customer_detail(request, pk):
    qs = Customer.objects.select_related("officer")
    if request.user.is_officer:  # officers only see their own customers
        qs = qs.filter(officer=request.user)
    customer = get_object_or_404(qs, pk=pk)
    accounts = customer.accounts.select_related("product")
    txns = Transaction.objects.filter(account__customer=customer).select_related("account__product", "officer")[:50]
    ctx = {"customer": customer, "accounts": accounts, "txns": txns}
    if request.user.is_cashier:
        from .models import GHANA_REGIONS
        ctx.update(regions=GHANA_REGIONS, lines=range(1, 7),
                   officers=User.objects.filter(role=User.Role.OFFICER, is_active=True).order_by("first_name"),
                   pending_change=ApprovalRequest.objects.filter(customer=customer, kind=ApprovalRequest.Kind.CUSTOMER_EDIT,
                                                                 status=ApprovalRequest.Status.PENDING).first())
    return render(request, "banking/customer.html", ctx)


@login_required
def customer_statement(request, pk):
    customers = Customer.objects.select_related("officer")
    if request.user.is_officer:
        customers = customers.filter(officer=request.user)
    customer = get_object_or_404(customers, pk=pk)
    accounts = customer.accounts.select_related("product")
    account_id = request.GET.get("account")
    account = accounts.filter(pk=account_id).first() if account_id and account_id.isdigit() else accounts.first()
    if not account:
        messages.error(request, "This customer has no account to show.")
        return redirect("customer_detail", pk=customer.pk)
    def parse_day(value):
        try:
            return date.fromisoformat(value) if value else None
        except ValueError:
            return None
    from_day, to_day = parse_day(request.GET.get("from")), parse_day(request.GET.get("to"))
    if from_day and to_day and from_day > to_day:
        messages.error(request, "The statement start date must be before the end date.")
        return redirect("customer_statement", pk=customer.pk)
    txns = account.transactions.select_related("officer").order_by("business_date", "created_at", "pk")
    opening = Decimal("0")
    if from_day:
        opening = txns.filter(business_date__lt=from_day).aggregate(total=Sum("amount"))["total"] or Decimal("0")
        txns = txns.filter(business_date__gte=from_day)
    if to_day:
        txns = txns.filter(business_date__lte=to_day)
    rows = []
    running = opening
    for txn in txns:
        running += txn.amount
        rows.append({"txn": txn, "balance": running})
    if request.GET.get("format") == "xlsx":
        return _statement_xlsx(account, rows, opening, running, from_day, to_day)
    return render(request, "banking/statement.html", {
        "customer": customer, "accounts": accounts, "account": account, "rows": rows,
        "opening": opening, "closing": running, "from_day": from_day, "to_day": to_day,
    })


# ------------------------------------------------------------------ teller
@login_required
@cashier_required
def teller(request):
    q = request.GET.get("q", "").strip()
    accounts = []
    if q:
        accounts = (Account.objects.select_related("customer", "product")
                    .filter(Q(account_no__icontains=q) | Q(customer__full_name__icontains=q)
                            | Q(customer__phone__icontains=q) | Q(customer__customer_no__iexact=q))[:25])
    return render(request, "banking/teller.html", {"q": q, "accounts": accounts})


@login_required
@cashier_required
def teller_account(request, account_id):
    account = get_object_or_404(Account.objects.select_related("customer__officer", "product"), pk=account_id)
    today = timezone.localdate()
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "deposit":
                txn = services.counter_deposit(account=account, teller=request.user,
                                               amount=request.POST.get("amount"),
                                               method=request.POST.get("method", "CASH"),
                                               client_ref=request.POST.get("client_ref") or None)
                if services.over_cash_cap(today):
                    messages.warning(request, f"Cash in office is over the GH¢{settings.FNET['CASH_CAP']:,} cap. "
                                              "Take cash to the bank.")
                return redirect("teller_receipt", txn_id=txn.pk)
            elif action == "withdraw":
                result = services.request_withdrawal(account=account, teller=request.user,
                                                     amount=request.POST.get("amount"),
                                                     client_ref=request.POST.get("client_ref") or None,
                                                     note=request.POST.get("note", ""))
                if isinstance(result, ApprovalRequest):
                    messages.warning(request, f"GH¢{result.amount:,.2f} is above the approval limit. "
                                              "Sent to a manager. Do not pay out until it is approved.")
                else:
                    messages.success(request, f"Pay the customer GH¢{-result.amount:,.2f} cash.")
                    return redirect("teller_receipt", txn_id=result.pk)
            elif action == "payout":
                req = services.request_payout(account=account, teller=request.user,
                                              client_ref=request.POST.get("client_ref") or None,
                                              note=request.POST.get("note", ""))
                messages.warning(request, f"Payout sent to a manager: {req.summary}. Do not pay until it is approved.")
            elif action == "reverse":
                txn = get_object_or_404(Transaction, pk=request.POST.get("txn"), account=account)
                services.request_reversal(txn=txn, maker=request.user, reason=request.POST.get("reason", ""))
                messages.warning(request, "Reversal sent to a manager for approval.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("teller_account", account_id=account.pk)

    txns = list(account.transactions.select_related("officer")[:20])
    reversed_ids = set(Transaction.objects.filter(reverses__in=txns).values_list("reverses_id", flat=True))
    waiting_ids = set(ApprovalRequest.objects.filter(target__in=txns, status=ApprovalRequest.Status.PENDING)
                      .values_list("target_id", flat=True))
    balance = account.balance
    payout_waiting = ApprovalRequest.objects.filter(kind=ApprovalRequest.Kind.PAYOUT, account=account,
                                                    status=ApprovalRequest.Status.PENDING).exists()
    commission = min(account.daily_amount, balance) if balance > 0 else Decimal("0")
    return render(request, "banking/teller_account.html", {
        "account": account, "txns": txns, "balance": balance, "payout_waiting": payout_waiting,
        "commission": commission, "net_payout": balance - commission, "reversed_ids": reversed_ids, "waiting_ids": waiting_ids,
        "client_ref": uuid.uuid4(), "methods": Transaction.Method.choices,
        "limit": settings.FNET["APPROVAL_LIMIT"], "day_closed": DayClose.objects.filter(
            business_date=today, locked=True).exists(),
    })


@login_required
@cashier_required
def teller_receipt(request, txn_id):
    txn = get_object_or_404(Transaction.objects.select_related("account__customer", "account__product", "officer"),
                            pk=txn_id, kind__in=[Transaction.Kind.DEPOSIT, Transaction.Kind.WITHDRAWAL,
                                                     Transaction.Kind.PAYOUT])
    balance = txn.account.balance
    return render(request, "field/receipt.html", {
        "txn": txn, "amount": abs(txn.amount), "balance": balance, "sms": services.receipt_sms(txn, balance),
        "next_url": reverse("teller"), "next_label": "Next customer"})


# --------------------------------------------------------------- approvals
@login_required
@management_required
def approvals(request):
    if request.method == "POST":
        req = get_object_or_404(ApprovalRequest, pk=request.POST.get("id"))
        approve = request.POST.get("decision") == "approve"
        try:
            services.decide(request=req, checker=request.user, approve=approve,
                            note=request.POST.get("note", ""))
            messages.success(request, f"{'Approved' if approve else 'Rejected'}: {req.summary}")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("approvals")
    from apps.management.services import checker_allowed

    related = ("maker", "checker", "account__customer", "target__account__customer", "cashup__officer", "customer", "staff")
    pending = list(ApprovalRequest.objects.filter(status=ApprovalRequest.Status.PENDING).select_related(*related))
    for a in pending:
        a.ceo_only = not checker_allowed(a, request.user)
    return render(request, "banking/approvals.html", {
        "pending": pending,
        "recent": ApprovalRequest.objects.exclude(status=ApprovalRequest.Status.PENDING)
                                         .select_related(*related)[:20],
        "mine": ApprovalRequest.objects.filter(maker=request.user).select_related(*related)[:10],
    })


# --------------------------------------------------------------- day close
@login_required
@management_required
def day_close(request):
    today = timezone.localdate()
    if request.method == "POST":
        try:
            services.close_day(day=today, user=request.user, counted_cash=request.POST.get("counted_cash"),
                               note=request.POST.get("note", ""))
            messages.success(request, f"{today:%d %b %Y} is closed and locked.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("day_close")
    return render(request, "banking/day_close.html", {
        "today": today, "closed": DayClose.objects.filter(business_date=today, locked=True).first(),
        "blockers": services.day_close_blockers(today), "office_cash": services.office_cash(today),
        "opening": services.opening_cash(today),
        "history": DayClose.objects.select_related("closed_by")[:10],
    })


# ------------------------------------------------------- cash and report
@login_required
@cashier_required
def cash_report(request):
    today = timezone.localdate()
    try:
        day = min(date.fromisoformat(request.GET["day"]), today) if request.GET.get("day") else today
    except ValueError:
        day = today
    if request.method == "POST":
        try:
            m = services.record_bank_movement(kind=request.POST.get("kind"), amount=request.POST.get("amount"),
                                              reference=request.POST.get("reference"), user=request.user,
                                              client_ref=request.POST.get("client_ref") or None)
            messages.success(request, f"{m.get_kind_display()}: GH¢{m.amount:,.2f} (slip {m.reference}) saved.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("cash_report")
    report = services.day_report(day)
    if request.GET.get("format") == "xlsx":
        return _report_xlsx(report)
    return render(request, "banking/cash_report.html", {
        **report, "today": today, "is_today": day == today, "client_ref": uuid.uuid4(),
        "kinds": CashMovement.Kind.choices, "cap": settings.FNET["CASH_CAP"],
        "prev_day": day - timedelta(days=1), "next_day": day + timedelta(days=1) if day < today else None,
    })


@login_required
@cashier_required
def tracker(request):
    """Download the S&L Daily Tracker rebuilt from the ledger; managers can also import an old tracker file."""
    import tempfile
    from pathlib import Path

    from apps.dashboard.tracker_import import import_tracker
    from .tracker_export import build_tracker

    today = timezone.localdate()
    if request.method == "POST":
        upload = request.FILES.get("tracker")
        if not request.user.is_management:
            messages.error(request, "Only a manager can import a tracker file.")
        elif not upload or not upload.name.lower().endswith(".xlsx") or upload.size > 25 * 1024 * 1024:
            messages.error(request, "Choose the tracker as an .xlsx file (25 MB at most).")
        else:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "tracker.xlsx"
                path.write_bytes(upload.read())
                try:
                    result = import_tracker(path)
                except Exception:  # a damaged or unexpected workbook must not take the page down
                    messages.error(request, "That file could not be read as an S&L Daily Tracker.")
                    return redirect("tracker")
            messages.success(request, f"Imported {result['created']} new and {result['updated']} updated daily totals "
                                      f"from {upload.name}.")
            if result["unmatched"]:
                messages.warning(request, "Not linked to a staff login: " + ", ".join(result["unmatched"]))
        return redirect("tracker")

    def parse(value, default):
        try:
            return date.fromisoformat(value) if value else default
        except ValueError:
            return default

    start = parse(request.GET.get("from"), today.replace(day=1))
    end = parse(request.GET.get("to"), today)
    if request.GET.get("format") == "xlsx":
        try:
            wb = build_tracker(start, end)
        except ValueError as e:
            messages.error(request, str(e))
            return redirect(f"{reverse('tracker')}?from={start}&to={end}")
        return _xlsx_response(wb, f"FNET S&L Daily Tracker {start:%d %b} - {end:%d %b %Y}.xlsx")
    imports = (ImportedDailyTotal.objects.values("source").annotate(days=Count("date", distinct=True), total=Sum("amount"))
               .order_by("source"))
    return render(request, "banking/tracker.html", {"start": start, "end": end, "imports": imports})


def _xlsx_response(wb, filename: str) -> HttpResponse:
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    response = HttpResponse(buf.read(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _commission_xlsx(lines, month_key: str, source: str) -> HttpResponse:
    wb = Workbook()
    ws = wb.active
    ws.title = "Commission"
    xb.widths(ws, [32, 22, 12, 24])
    r = xb.brand_sheet(ws, f"Commission · {month_key}", f"Source: {source}", 4)
    xb.header_row(ws, r, ["Officer", "Collections", "Rate %", "Commission"])
    total_c, total_f = Decimal("0"), Decimal("0")
    for i, row in enumerate(lines):
        r += 1
        ws.cell(r, 1, row["name"])
        ws.cell(r, 2, row["total"]).number_format = xb.GHS
        ws.cell(r, 3, row["rate"] if row["rate"] is not None else "Unmapped")
        ws.cell(r, 4, row["commission"] if row["commission"] is not None else "Rate required")
        if row["commission"] is not None:
            ws.cell(r, 4).number_format = xb.GHS
            total_f += Decimal(str(row["commission"]))
        total_c += Decimal(str(row["total"] or 0))
        xb.body_row(ws, r, 4, i % 2 == 1)
    r += 1
    ws.cell(r, 1, "Total")
    ws.cell(r, 2, total_c).number_format = xb.GHS
    ws.cell(r, 4, total_f).number_format = xb.GHS
    xb.total_row(ws, r, 4)
    ws.freeze_panes = ws.cell(6, 1)
    return _xlsx_response(wb, f"FNET Commission {month_key}.xlsx")


def _statement_xlsx(account, rows, opening, closing, from_day, to_day) -> HttpResponse:
    wb = Workbook()
    ws = wb.active
    ws.title = "Statement"
    xb.widths(ws, [16, 22, 14, 13, 16, 16, 18])
    c = account.customer
    period = f"{from_day:%d %b %Y} – " if from_day else "From opening – "
    period += f"{to_day:%d %b %Y}" if to_day else "today"
    r = xb.brand_sheet(ws, "Account Statement", f"{c.full_name} · {account.account_no} · {account.product.name}", 7)
    for label, value in (("Customer", c.full_name), ("Phone", c.phone), ("Account", f"{account.account_no} · {account.product.name}"),
                         ("Period", period)):
        xb.label_value(ws, r, label, value, money=False)
        ws.cell(r, 2).alignment = Alignment(horizontal="left")
        r += 1
    xb.label_value(ws, r, "Opening balance", opening, bold=True)
    r += 2
    xb.header_row(ws, r, ["Date", "Entry", "Method", "Reference", "Money in", "Money out", "Balance"])
    head = r
    for i, row in enumerate(rows):
        r += 1
        t = row["txn"]
        values = [t.business_date, t.get_kind_display(), t.get_method_display(), str(t.client_ref)[:8].upper(),
                  t.amount if t.amount > 0 else None, -t.amount if t.amount < 0 else None, row["balance"]]
        for col, v in enumerate(values, 1):
            ws.cell(r, col, v)
        ws.cell(r, 1).number_format = "dd mmm yyyy"
        for col in (5, 6, 7):
            ws.cell(r, col).number_format = xb.GHS
        xb.body_row(ws, r, 7, i % 2 == 1)
        if t.kind == "REVERSAL":
            ws.cell(r, 2).font = Font(name="Calibri", size=10, bold=True, color="B91C1C")
    r += 1
    ws.cell(r, 1, "Closing balance")
    ws.cell(r, 7, closing).number_format = xb.GHS
    xb.total_row(ws, r, 7)
    ws.freeze_panes = ws.cell(head + 1, 1)
    return _xlsx_response(wb, f"FNET Statement {account.account_no}.xlsx")


def _report_xlsx(r) -> HttpResponse:
    wb = Workbook()
    ws = wb.active
    ws.title = "Cash Report"
    xb.widths(ws, [32, 18, 18, 16, 14, 28])
    status = f"Closed by {r['closed'].closed_by.display_name}" if r["closed"] else "Day still open"
    row = xb.brand_sheet(ws, f"Daily Cash Report · {r['day']:%A %d %b %Y}", status, 6)
    xb.label_value(ws, row, "Opening cash", r["opening"]); row += 1
    for label, value in r["lines"]:
        xb.label_value(ws, row, label, value); row += 1
    xb.label_value(ws, row, "Expected closing cash", r["expected_closing"], bold=True)
    xb.total_row(ws, row, 2); row += 1
    if r["closed"]:
        xb.label_value(ws, row, "Counted closing cash", r["closed"].counted_cash); row += 1
        xb.label_value(ws, row, "Difference", r["closed"].difference, bold=True); row += 1
    row += 1
    xb.header_row(ws, row, ["Officer", "Expected cash", "Counted cash", "Difference", "Status", "Reason"])
    for i, c in enumerate(r["cashups"]):
        row += 1
        for col, v in enumerate([c.officer.display_name, c.expected_cash, c.counted_cash, c.difference,
                                 c.get_status_display(), c.reason], 1):
            ws.cell(row, col, v)
        for col in (2, 3, 4):
            ws.cell(row, col).number_format = xb.GHS
        xb.body_row(ws, row, 6, i % 2 == 1)
        if c.difference:
            ws.cell(row, 4).font = Font(name="Calibri", size=10, bold=True, color="B91C1C")
    row += 2
    xb.header_row(ws, row, ["Bank movement", "Amount", "Slip", "By", "Time"])
    for i, m in enumerate(r["moves"]):
        row += 1
        for col, v in enumerate([m.get_kind_display(), m.signed_amount, m.reference, m.made_by.display_name,
                                 timezone.localtime(m.created_at).strftime("%H:%M")], 1):
            ws.cell(row, col, v)
        ws.cell(row, 2).number_format = xb.GHS
        xb.body_row(ws, row, 5, i % 2 == 1)
    return _xlsx_response(wb, f"FNET Cash Report {r['day']:%Y-%m-%d}.xlsx")
