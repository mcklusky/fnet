from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.staff.models import User

from .models import Complaint, Customer


@transaction.atomic
def open_complaint(*, customer: Customer, category: str, details: str, opened_by) -> Complaint:
    details = (details or "").strip()
    if not details:
        raise ValidationError("Describe what happened.")
    if customer.officer_id != opened_by.id and opened_by.is_officer:
        raise ValidationError("This customer is not on your list.")
    if category not in Complaint.Category.values:
        raise ValidationError("Choose a complaint type.")
    return Complaint.objects.create(customer=customer, category=category, details=details,
                                    opened_by=opened_by)


@transaction.atomic
def update_complaint(*, complaint: Complaint, status: str, assigned_to=None, resolution_note: str = ""):
    complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
    if status not in Complaint.Status.values:
        raise ValidationError("Choose a valid status.")
    if assigned_to and not User.objects.filter(pk=assigned_to.pk, is_active=True).exists():
        raise ValidationError("Choose an active staff member.")
    complaint.status = status
    complaint.assigned_to = assigned_to
    complaint.resolution_note = (resolution_note or "").strip()[:500]
    complaint.resolved_at = timezone.now() if status == Complaint.Status.RESOLVED else None
    complaint.save(update_fields=["status", "assigned_to", "resolution_note", "resolved_at"])
    return complaint
