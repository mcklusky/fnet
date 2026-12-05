from django.db import models
from django.utils import timezone


class SmsMessage(models.Model):
    """Outbox. Rows are written in the same database transaction as the money they report on."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Waiting to send"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"

    to = models.CharField(max_length=20, help_text="International format, e.g. 233241234567")
    body = models.TextField()
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.QUEUED, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=255, blank=True)
    provider_ref = models.CharField(max_length=80, blank=True)
    transaction = models.OneToOneField("banking.Transaction", null=True, blank=True, on_delete=models.PROTECT,
                                       related_name="sms")
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"SMS to {self.to} · {self.get_status_display()}"
