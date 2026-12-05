from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Customer, LoanApplication
from .services import to_money


@transaction.atomic
def submit_application(*, customer: Customer, requested_amount, term_months, purpose: str, submitted_by):
    if not submitted_by.is_cashier:
        raise ValidationError("Only office staff can submit a loan application.")
    try:
        term = int(term_months)
    except (ValueError, TypeError):
        raise ValidationError("Enter a requested term from 1 to 60 months.")
    if not 1 <= term <= 60:
        raise ValidationError("Enter a requested term from 1 to 60 months.")
    purpose = (purpose or "").strip()
    if not purpose:
        raise ValidationError("Enter the reason for the loan.")
    return LoanApplication.objects.create(customer=customer, requested_amount=to_money(requested_amount),
                                          term_months=term, purpose=purpose[:500], submitted_by=submitted_by)


@transaction.atomic
def decide_application(*, application: LoanApplication, checker, approve: bool, approved_amount=None, note=""):
    application = LoanApplication.objects.select_for_update().get(pk=application.pk)
    if not checker.is_management:
        raise ValidationError("Only a manager can decide a loan application.")
    if application.submitted_by_id == checker.id:
        raise ValidationError("You cannot decide your own application.")
    if application.status != LoanApplication.Status.PENDING:
        raise ValidationError("This application already has a decision.")
    amount = None
    if approve:
        amount = to_money(approved_amount if approved_amount not in (None, "") else application.requested_amount)
        if amount > application.requested_amount:
            raise ValidationError("Approved amount cannot exceed the amount requested.")
    application.status = LoanApplication.Status.APPROVED if approve else LoanApplication.Status.DECLINED
    application.approved_amount = amount
    application.decided_by = checker
    application.decision_note = (note or "").strip()[:500]
    application.decided_at = timezone.now()
    application.save(update_fields=["status", "approved_amount", "decided_by", "decision_note", "decided_at"])
    return application
