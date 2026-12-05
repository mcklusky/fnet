"""Money operations. All money changes go through these functions."""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.notifications.services import queue_sms

from .models import Account, ApprovalRequest, CashMovement, DayClose, Product, Transaction

K = Transaction.Kind


def to_money(value) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError):
        raise ValidationError("Enter a valid amount.")
    if amount <= 0:
        raise ValidationError("Amount must be more than zero.")
    if amount > Decimal("100000"):
        raise ValidationError("Amount is too large for a single transaction.")
    return amount


def _already_posted(client_ref):
    return Transaction.objects.filter(client_ref=client_ref).first() if client_ref else None


def _lock(account: Account) -> Account:
    return Account.objects.select_for_update().select_related("product", "customer").get(pk=account.pk)


SMS_KINDS = {K.COLLECTION, K.DEPOSIT, K.WITHDRAWAL, K.PAYOUT}


def _post(**kwargs) -> Transaction:
    if not kwargs.get("client_ref"):
        kwargs.pop("client_ref", None)
    txn = Transaction.objects.create(**kwargs)
    if txn.kind in SMS_KINDS:
        queue_sms(phone=txn.account.customer.phone, body=receipt_sms(txn, txn.account.balance), transaction=txn)
    return txn


OFFLINE_MAX_DAYS = 1  # an offline payment may be synced up to the next day


@db_transaction.atomic
def record_collection(*, account: Account, officer, amount, method: str, client_ref=None,
                      collected_on=None, reference: str = "") -> Transaction:
    """Field collection by an officer. Idempotent on client_ref (offline re-sync safe).

    `collected_on` is the date the phone recorded it (offline sync). It must be today or yesterday,
    and that day must still be open.
    """
    if account.customer.officer_id != officer.id:
        raise ValidationError("This customer is not on your list.")
    if existing := _already_posted(client_ref):
        return existing
    if method not in Transaction.Method.values:
        raise ValidationError("Choose Cash, MoMo or CAL PAY.")
    today = timezone.localdate()
    day = collected_on or today
    if day > today or (today - day).days > OFFLINE_MAX_DAYS:
        raise ValidationError(f"Payment dated {day:%d %b} is too old to sync. Take it to the office.")
    notes = [] if day == today and not collected_on else [f"Recorded offline on {day:%d %b}"]
    if method != Transaction.Method.CASH:
        # a typed reference is the agent's word, not proof: the office confirms against the MoMo / CalBank statement
        ref = "".join(ch for ch in (reference or "") if ch.isalnum() or ch in "-/ ").strip()[:40]
        notes.append(f"{Transaction.Method(method).label} ref {ref or 'not given'} · not verified")
    _lock(account)
    return _post(account=account, kind=K.COLLECTION, method=method, amount=to_money(amount),
                 officer=officer, created_by=officer, client_ref=client_ref, business_date=day,
                 note=" · ".join(notes)[:200])


@db_transaction.atomic
def counter_deposit(*, account: Account, teller, amount, method: str = "CASH", client_ref=None,
                    note: str = "") -> Transaction:
    """Deposit at the office counter. Idempotent on client_ref."""
    if existing := _already_posted(client_ref):
        return existing
    _lock(account)
    return _post(account=account, kind=K.DEPOSIT, method=method, amount=to_money(amount), officer=teller,
                 created_by=teller, client_ref=client_ref, note=note)


@db_transaction.atomic
def request_withdrawal(*, account: Account, teller, amount, client_ref=None, note: str = ""):
    """Cash withdrawal at the counter.

    Up to APPROVAL_LIMIT it is paid at once (returns the Transaction). Above it, a manager must approve
    first (returns a pending ApprovalRequest; nothing is posted yet). Idempotent on client_ref.
    """
    if existing := _already_posted(client_ref):
        return existing
    if client_ref and (pending := ApprovalRequest.objects.filter(client_ref=client_ref).first()):
        return pending
    amount = to_money(amount)
    account = _lock(account)
    if account.product.kind != Product.Kind.SAVINGS:
        raise ValidationError("Susu is paid out at month end, not withdrawn at the counter.")
    if amount > account.balance:
        raise ValidationError(f"Not enough money. Balance is GH¢{account.balance:,.2f}.")
    if amount > Decimal(settings.FNET["APPROVAL_LIMIT"]):
        kwargs = dict(kind=ApprovalRequest.Kind.WITHDRAWAL, account=account, amount=amount, maker=teller,
                      reason=note or "Counter withdrawal above the limit")
        if client_ref:
            kwargs["client_ref"] = client_ref
        return ApprovalRequest.objects.create(**kwargs)
    return _post(account=account, kind=K.WITHDRAWAL, method=Transaction.Method.CASH, amount=-amount,
                 officer=teller, created_by=teller, client_ref=client_ref, note=note)


@db_transaction.atomic
def request_reversal(*, txn: Transaction, maker, reason: str) -> ApprovalRequest:
    """Ask for a wrong entry to be reversed. Nothing is posted until a manager approves."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Say why this entry is wrong.")
    if txn.kind == K.REVERSAL:
        raise ValidationError("A reversal cannot be reversed. Post a new entry instead.")
    if Transaction.objects.filter(reverses=txn).exists():
        raise ValidationError("This entry has already been reversed.")
    if txn.reversal_requests.filter(status=ApprovalRequest.Status.PENDING).exists():
        raise ValidationError("A reversal for this entry is already waiting for approval.")
    return ApprovalRequest.objects.create(kind=ApprovalRequest.Kind.REVERSAL, target=txn, account=txn.account,
                                          amount=abs(txn.amount), maker=maker, reason=reason)


@db_transaction.atomic
def request_payout(*, account: Account, teller, client_ref=None, note: str = "") -> ApprovalRequest:
    """Month-end susu payout: the whole balance less one day's deposit as commission. A manager must approve."""
    if client_ref and (pending := ApprovalRequest.objects.filter(client_ref=client_ref).first()):
        return pending
    if not teller.is_cashier:
        raise ValidationError("Only office staff can request a susu payout.")
    account = _lock(account)
    if account.product.kind != Product.Kind.SUSU:
        raise ValidationError("Payouts are for susu accounts. Use a withdrawal for savings.")
    balance = account.balance
    if balance <= 0:
        raise ValidationError("There is nothing to pay out on this account.")
    if account.daily_amount <= 0:
        raise ValidationError("Set the agreed daily amount on this account first; it decides the commission.")
    if ApprovalRequest.objects.filter(kind=ApprovalRequest.Kind.PAYOUT, account=account,
                                      status=ApprovalRequest.Status.PENDING).exists():
        raise ValidationError("A payout for this account is already waiting for approval.")
    DayClose.check_open(timezone.localdate())
    kwargs = dict(kind=ApprovalRequest.Kind.PAYOUT, account=account, amount=balance, maker=teller,
                  reason=note or "Month-end susu payout")
    if client_ref:
        kwargs["client_ref"] = client_ref
    return ApprovalRequest.objects.create(**kwargs)


@db_transaction.atomic
def decide(*, request: ApprovalRequest, checker, approve: bool, note: str = "") -> ApprovalRequest:
    """Approve or reject. The checker must be management and must not be the maker."""
    req = ApprovalRequest.objects.select_for_update().get(pk=request.pk)
    if req.status != ApprovalRequest.Status.PENDING:
        raise ValidationError("This request has already been decided.")
    from apps.management.services import apply_customer_change, audit, checker_allowed

    if not checker.is_management:
        raise ValidationError("Only a manager can approve or reject.")
    if req.maker_id == checker.id:
        raise ValidationError("You cannot approve your own request. Another manager must check it.")
    if not checker_allowed(req, checker):
        raise ValidationError("Only the CEO can decide this request.")

    if approve and req.kind == ApprovalRequest.Kind.WITHDRAWAL:
        account = _lock(req.account)
        if req.amount > account.balance:
            raise ValidationError(f"Balance is now GH¢{account.balance:,.2f}; it no longer covers this withdrawal.")
        req.result = _post(account=account, kind=K.WITHDRAWAL, method=Transaction.Method.CASH,
                           amount=-req.amount, officer=req.maker, created_by=checker,
                           client_ref=req.client_ref, note=f"Approved by {checker.display_name}")
    elif approve and req.kind == ApprovalRequest.Kind.PAYOUT:
        account = _lock(req.account)
        if account.balance != req.amount:
            raise ValidationError(f"Balance changed to GH¢{account.balance:,.2f} since this was requested. "
                                  "Reject it and request the payout again.")
        fee = req.payout_commission
        _post(account=account, kind=K.COMMISSION, method=Transaction.Method.CASH, amount=-fee, officer=req.maker,
              created_by=checker, note="One day's deposit, susu commission")
        req.result = None
        if req.amount - fee > 0:
            req.result = _post(account=account, kind=K.PAYOUT, method=Transaction.Method.CASH,
                               amount=-(req.amount - fee), officer=req.maker, created_by=checker,
                               client_ref=req.client_ref, note=f"Approved by {checker.display_name}")
    elif approve and req.kind == ApprovalRequest.Kind.REVERSAL:
        original = req.target
        _lock(original.account)
        if Transaction.objects.filter(reverses=original).exists():
            raise ValidationError("This entry has already been reversed.")
        req.result = _post(account=original.account, kind=K.REVERSAL, method=original.method,
                           amount=-original.amount, officer=original.officer, created_by=checker,
                           reverses=original, note=req.reason[:200])
    elif req.kind == ApprovalRequest.Kind.STAFF_ADD:
        staff = type(req.staff).objects.select_for_update().get(pk=req.staff_id)
        staff.is_active = approve  # a rejected new starter stays inactive and cannot sign in
        staff.save(update_fields=["is_active"])
    elif approve and req.kind == ApprovalRequest.Kind.CUSTOMER_EDIT:
        apply_customer_change(req)

    req.status = ApprovalRequest.Status.APPROVED if approve else ApprovalRequest.Status.REJECTED
    req.checker = checker
    req.decision_note = note
    req.decided_at = timezone.now()
    req.save()
    audit(checker, "approval_" + ("approve" if approve else "reject"),
          f"{'Approved' if approve else 'Rejected'}: {req.summary}"[:300], target=f"Request {req.pk}",
          kind=req.kind, maker=req.maker.username, note=note[:200])
    return req


def collections_qs():
    """Field collections, net of any reversals of them."""
    return Transaction.objects.filter(Q(kind=K.COLLECTION) | Q(kind=K.REVERSAL, reverses__kind=K.COLLECTION))


def officer_day_totals(officer, day):
    qs = collections_qs().filter(officer=officer, business_date=day)
    agg = qs.aggregate(
        total=Sum("amount"),
        cash=Sum("amount", filter=Q(method=Transaction.Method.CASH)),
        momo=Sum("amount", filter=Q(method=Transaction.Method.MOMO)),
        calpay=Sum("amount", filter=Q(method=Transaction.Method.CALPAY)),
        count=Count("id", filter=Q(kind=K.COLLECTION)),
        customers=Count("account__customer", distinct=True),
    )
    for key in ("total", "cash", "momo", "calpay"):
        agg[key] = agg[key] or Decimal("0")
    return agg


COUNTER_CASH = Q(method=Transaction.Method.CASH) & (
    Q(kind__in=[K.DEPOSIT, K.WITHDRAWAL, K.PAYOUT])
    | Q(kind=K.REVERSAL, reverses__kind__in=[K.DEPOSIT, K.WITHDRAWAL, K.PAYOUT]))


def _sum(qs, field="amount") -> Decimal:
    return qs.aggregate(s=Sum(field))["s"] or Decimal("0")


def cash_flows(*, after=None, upto) -> Decimal:
    """Net cash into the office for business dates in (after, upto]."""
    from apps.cashup.models import CashUp

    def dated(qs):
        qs = qs.filter(business_date__lte=upto)
        return qs.filter(business_date__gt=after) if after else qs

    moves = dated(CashMovement.objects.all())
    return (_sum(dated(CashUp.objects.all()), "counted_cash")
            + _sum(dated(Transaction.objects.filter(COUNTER_CASH)))
            + _sum(moves.filter(kind=CashMovement.Kind.FROM_BANK)) - _sum(moves.filter(kind=CashMovement.Kind.TO_BANK)))


def opening_cash(day) -> Decimal:
    """What was counted at the last Day Close before `day`, plus anything posted to unclosed days since."""
    last = DayClose.objects.filter(business_date__lt=day, locked=True).order_by("-business_date").first()
    if not last:
        return cash_flows(upto=day - timedelta(days=1))
    return last.counted_cash + cash_flows(after=last.business_date, upto=day - timedelta(days=1))


def office_cash(day) -> Decimal:
    """Cash that should be in the office at the end of `day` (so far, if the day is still open)."""
    return opening_cash(day) + cash_flows(after=day - timedelta(days=1), upto=day)


def over_cash_cap(day) -> bool:
    return office_cash(day) > Decimal(settings.FNET["CASH_CAP"])


def day_close_blockers(day) -> list[str]:
    """Everything that must be done before a day can be closed. Empty list = ready."""
    from apps.cashup.models import CashUp
    from apps.staff.models import User

    blockers = []
    cashed_up = set(CashUp.objects.filter(business_date=day).values_list("officer_id", flat=True))
    collected = collections_qs().filter(business_date=day).values_list("officer_id", flat=True).distinct()
    for officer in User.objects.filter(pk__in=collected).exclude(pk__in=cashed_up).order_by("first_name"):
        blockers.append(f"{officer.display_name} has not been cashed up.")
    pending = ApprovalRequest.objects.filter(status=ApprovalRequest.Status.PENDING, business_date__lte=day,
                                             kind__in=ApprovalRequest.MONEY_KINDS).count()
    if pending:
        blockers.append(f"{pending} approval{'s' if pending > 1 else ''} still waiting.")
    return blockers


@db_transaction.atomic
def close_day(*, day, user, counted_cash, note: str = "") -> DayClose:
    """Lock the day. The manager counts the cash in the safe; any difference needs a note."""
    if not user.is_management:
        raise ValidationError("Only a manager can close the day.")
    if DayClose.objects.filter(business_date=day).exists():
        raise ValidationError(f"{day:%d %b %Y} is already closed.")
    if blockers := day_close_blockers(day):
        raise ValidationError(blockers)
    try:
        counted = Decimal(str(counted_cash)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError):
        raise ValidationError("Enter the cash counted in the safe.")
    if counted < 0:
        raise ValidationError("Counted cash cannot be negative.")
    expected = office_cash(day)
    if counted != expected and not note.strip():
        raise ValidationError(f"The safe is {'short' if counted < expected else 'over'} by "
                              f"GH¢{abs(counted - expected):,.2f}. Write a note explaining it.")
    totals = collections_qs().filter(business_date=day).aggregate(
        total=Sum("amount"), cash=Sum("amount", filter=Q(method=Transaction.Method.CASH)))
    return DayClose.objects.create(business_date=day, closed_by=user, note=note.strip(),
                                   total_collected=totals["total"] or Decimal("0"),
                                   cash_collected=totals["cash"] or Decimal("0"),
                                   opening_cash=opening_cash(day), expected_cash=expected,
                                   counted_cash=counted, difference=counted - expected)


@db_transaction.atomic
def record_bank_movement(*, kind: str, amount, reference: str, user, client_ref=None) -> CashMovement:
    """Cash taken to (or brought from) the bank today. Idempotent on client_ref."""
    if client_ref and (existing := CashMovement.objects.filter(client_ref=client_ref).first()):
        return existing
    if not user.is_cashier:
        raise ValidationError("Only office staff can record bank movements.")
    if kind not in CashMovement.Kind.values:
        raise ValidationError("Choose to bank or from bank.")
    reference = (reference or "").strip()
    if not reference:
        raise ValidationError("Enter the bank slip number.")
    amount = to_money(amount)
    today = timezone.localdate()
    if kind == CashMovement.Kind.TO_BANK and amount > office_cash(today):
        raise ValidationError(f"Only GH¢{office_cash(today):,.2f} cash is in the office.")
    kwargs = dict(kind=kind, amount=amount, reference=reference, made_by=user, business_date=today)
    if client_ref:
        kwargs["client_ref"] = client_ref
    return CashMovement.objects.create(**kwargs)


def day_report(day) -> dict:
    """Everything for the daily cash report. opening + every flow = expected closing."""
    from apps.cashup.models import CashUp

    cashups = list(CashUp.objects.filter(business_date=day).select_related("officer", "counted_by")
                   .order_by("officer__first_name"))
    counter = Transaction.objects.filter(COUNTER_CASH, business_date=day)
    moves = list(CashMovement.objects.filter(business_date=day).select_related("made_by").order_by("created_at"))
    coll = collections_qs().filter(business_date=day)
    lines = [
        ("Field cash counted at cash-up", sum((c.counted_cash for c in cashups), Decimal("0"))),
        ("Counter deposits (cash)", _sum(counter.filter(amount__gt=0))),
        ("Counter withdrawals (cash)", _sum(counter.filter(amount__lt=0))),
        ("Taken to the bank", -sum((m.amount for m in moves if m.kind == CashMovement.Kind.TO_BANK), Decimal("0"))),
        ("Brought from the bank", sum((m.amount for m in moves if m.kind == CashMovement.Kind.FROM_BANK), Decimal("0"))),
    ]
    opening = opening_cash(day)
    return {
        "day": day, "opening": opening, "lines": lines, "expected_closing": opening + sum(v for _, v in lines),
        "cashups": cashups, "moves": moves,
        "expected_field_cash": _sum(coll.filter(method=Transaction.Method.CASH)),
        "momo": _sum(coll.filter(method=Transaction.Method.MOMO)),
        "calpay": _sum(coll.filter(method=Transaction.Method.CALPAY)),
        "closed": DayClose.objects.filter(business_date=day, locked=True).select_related("closed_by").first(),
    }


def receipt_sms(txn: Transaction, balance: Decimal) -> str:
    verb = "received" if txn.amount > 0 else "paid out"
    return (f"{settings.FNET['SMS_SENDER']}: Dear {txn.account.customer.full_name.split()[0]}, "
            f"GH¢{abs(txn.amount):,.2f} {verb} ({txn.get_method_display()}) for {txn.account.product.name} "
            f"a/c {txn.account.account_no}. New balance GH¢{balance:,.2f}. "
            f"Officer: {txn.officer.display_name}. Ref {str(txn.client_ref)[:8].upper()}. Thank you!")
