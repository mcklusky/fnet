from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

MONEY = dict(max_digits=14, decimal_places=2)

NOTES = [Decimal(v) for v in ("200", "100", "50", "20", "10", "5", "2", "1")]
COINS = [Decimal(v) for v in ("2", "1", "0.50", "0.20", "0.10", "0.05")]


class CashUp(models.Model):
    class Status(models.TextChoices):
        BALANCED = "BALANCED", "Balanced"
        SHORT = "SHORT", "Short"
        OVER = "OVER", "Over"

    class Source(models.TextChoices):
        MANUAL = "MANUAL", "Typed by cashier"
        MACHINE = "MACHINE", "Counting machine"

    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cashups")
    business_date = models.DateField(default=timezone.localdate)
    expected_cash = models.DecimalField(**MONEY)
    counted_cash = models.DecimalField(**MONEY)
    difference = models.DecimalField(**MONEY)
    status = models.CharField(max_length=10, choices=Status.choices)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUAL)
    reason = models.CharField(max_length=255, blank=True)
    counted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("officer", "business_date")]
        ordering = ["-business_date", "officer__first_name"]

    def __str__(self):
        return f"{self.officer} · {self.business_date} · {self.get_status_display()}"

    @staticmethod
    def status_for(difference: Decimal) -> str:
        if difference == 0:
            return CashUp.Status.BALANCED
        return CashUp.Status.SHORT if difference < 0 else CashUp.Status.OVER


class DenominationCount(models.Model):
    class Kind(models.TextChoices):
        NOTE = "NOTE", "Note"
        COIN = "COIN", "Coin"

    cashup = models.ForeignKey(CashUp, on_delete=models.CASCADE, related_name="counts")
    kind = models.CharField(max_length=4, choices=Kind.choices)
    denomination = models.DecimalField(max_digits=6, decimal_places=2)
    quantity = models.PositiveIntegerField(default=0)

    @property
    def total(self):
        return self.denomination * self.quantity
