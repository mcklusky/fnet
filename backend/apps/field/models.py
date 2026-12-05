import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class PendingDeposit(models.Model):
    """A promise to pay; it is not money received and never changes an account balance."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Awaiting payment"
        PAID = "PAID", "Paid"
        CANCELLED = "CANCELLED", "Cancelled"

    account = models.ForeignKey("banking.Account", on_delete=models.PROTECT, related_name="pending_deposits")
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pending_deposits")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    client_ref = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    transaction = models.OneToOneField("banking.Transaction", null=True, blank=True, on_delete=models.PROTECT,
                                        related_name="pending_deposit")
    created_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.account.account_no} · GH¢{self.amount} · {self.get_status_display()}"
