from django.conf import settings
from django.db import models

MONEY = dict(max_digits=14, decimal_places=2)


class ImportedDailyTotal(models.Model):
    """Daily collection totals per officer imported from the old Excel tracker."""

    officer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    tracker_name = models.CharField(max_length=60)
    date = models.DateField(db_index=True)
    amount = models.DecimalField(**MONEY)
    source = models.CharField(max_length=120, default="SL Daily Tracker (11-NOVEMBER 2026) RBM.xlsx")

    class Meta:
        ordering = ["date", "tracker_name"]
        unique_together = [("tracker_name", "date")]

    def __str__(self):
        return f"{self.tracker_name} {self.date}: {self.amount}"
