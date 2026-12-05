from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.banking.models import Account, Transaction
from apps.banking.services import record_collection, to_money

from .models import PendingDeposit


@transaction.atomic
def record_promise(*, account: Account, officer, amount, reason: str = "", client_ref=None) -> PendingDeposit:
    if account.customer.officer_id != officer.id:
        raise ValidationError("This customer is not on your list.")
    if client_ref:
        existing = PendingDeposit.objects.filter(client_ref=client_ref).first()
        if existing:
            return existing
    return PendingDeposit.objects.create(account=account, officer=officer, amount=to_money(amount),
                                         reason=(reason or "").strip()[:200], **({"client_ref": client_ref} if client_ref else {}))


@transaction.atomic
def fulfil_promise(*, pending: PendingDeposit, officer, method: str) -> Transaction:
    pending = PendingDeposit.objects.select_for_update().select_related("account").get(pk=pending.pk)
    if pending.officer_id != officer.id or pending.account.customer.officer_id != officer.id:
        raise ValidationError("This promise is not on your list.")
    if pending.status != PendingDeposit.Status.OPEN:
        raise ValidationError("This promise is already closed.")
    txn = record_collection(account=pending.account, officer=officer, amount=pending.amount, method=method)
    pending.status = PendingDeposit.Status.PAID
    pending.transaction = txn
    pending.resolved_at = timezone.now()
    pending.save(update_fields=["status", "transaction", "resolved_at"])
    return txn


@transaction.atomic
def cancel_promise(*, pending: PendingDeposit, officer):
    pending = PendingDeposit.objects.select_for_update().get(pk=pending.pk)
    if pending.officer_id != officer.id:
        raise ValidationError("This promise is not on your list.")
    if pending.status != PendingDeposit.Status.OPEN:
        raise ValidationError("This promise is already closed.")
    pending.status = PendingDeposit.Status.CANCELLED
    pending.resolved_at = timezone.now()
    pending.save(update_fields=["status", "resolved_at"])
    return pending
