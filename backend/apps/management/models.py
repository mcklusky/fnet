from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class AuditEvent(models.Model):
    """Append-only record of who did what. Never edited or deleted from the app."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    action = models.CharField(max_length=40, db_index=True)
    target = models.CharField(max_length=120, blank=True, help_text="e.g. Customer FN…, User ama")
    summary = models.CharField(max_length=300)
    data = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-at", "-id"]

    def __str__(self):
        return f"{self.at:%d %b %H:%M} · {self.action} · {self.summary}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Audit events cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Audit events cannot be deleted.")


class BusinessRules(models.Model):
    """One row of approval policy, set by the CEO in Settings. Kept in the database, not in code."""

    registration_checker = models.CharField(
        max_length=10, default="MANAGER", choices=[("MANAGER", "Any manager or the CEO"), ("CEO", "Only the CEO")],
        help_text="Who approves new customer registrations")
    customer_edit_checker = models.CharField(
        max_length=10, default="CEO", choices=[("MANAGER", "Any other manager or the CEO"), ("CEO", "Only the CEO")],
        help_text="Who approves changes to customer details")
    staff_by_manager_needs_ceo = models.BooleanField(
        default=True, help_text="Staff added by a manager stay inactive until the CEO approves")
    quick_amounts = models.CharField(max_length=120, default="5,10,20,50,100,200",
                                     help_text="Quick amount buttons on the field collection screen, in GH¢")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "business rules"

    def __str__(self):
        return "Business rules"

    @classmethod
    def get(cls) -> "BusinessRules":
        return cls.objects.get_or_create(pk=1)[0]

    @property
    def quick_amount_list(self) -> list[int]:
        out = []
        for part in self.quick_amounts.split(","):
            try:
                n = int(part.strip())
            except ValueError:
                continue
            if 0 < n <= 100000:
                out.append(n)
        return out[:8]
