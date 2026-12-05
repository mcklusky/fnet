from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction

from apps.banking.models import ApprovalRequest, DayClose
from apps.banking.services import officer_day_totals

from .models import CashUp, DenominationCount


@db_transaction.atomic
def save_cashup(*, officer, day, counts: list[tuple[str, Decimal, int]], counted_by, source: str = "MANUAL",
                reason: str = "") -> CashUp:
    """Record an officer's cash-up. A difference needs a reason and goes to a manager for approval."""
    DayClose.check_open(day)
    if CashUp.objects.filter(officer=officer, business_date=day).exists():
        raise ValidationError(f"{officer.display_name} is already cashed up for this day.")
    expected = officer_day_totals(officer, day)["cash"]
    counted = sum((d * q for _, d, q in counts), Decimal("0"))
    difference = counted - expected
    status = CashUp.status_for(difference)
    reason = reason.strip()
    if status != CashUp.Status.BALANCED and not reason:
        raise ValidationError("Cash does not balance. Enter a reason before saving.")
    cu = CashUp.objects.create(officer=officer, business_date=day, expected_cash=expected, counted_cash=counted,
                               difference=difference, status=status, source=source, reason=reason,
                               counted_by=counted_by)
    DenominationCount.objects.bulk_create(
        [DenominationCount(cashup=cu, kind=k, denomination=d, quantity=q) for k, d, q in counts if q])
    if status != CashUp.Status.BALANCED:
        ApprovalRequest.objects.create(kind=ApprovalRequest.Kind.CASH_DIFF, cashup=cu, amount=difference,
                                       maker=counted_by, reason=reason, business_date=day)
    return cu
