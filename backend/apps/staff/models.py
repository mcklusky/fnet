from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse


class Team(models.Model):
    """A collection team, e.g. Team Earth, and the areas it covers."""

    name = models.CharField(max_length=60)
    areas = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.areas})" if self.areas else self.name

    @property
    def key(self) -> str:
        """Colour key for the UI: "Team Air Ashaiman" -> "air"."""
        words = self.name.lower().replace("team", "").split()
        return words[0] if words else "white"


class User(AbstractUser):
    class Role(models.TextChoices):
        CEO = "CEO", "CEO / Owner"
        MANAGER = "MANAGER", "Retail Banking Manager"
        CASHIER = "CASHIER", "Cashier / Teller"
        OFFICER = "OFFICER", "Field Banker"
        LOAN_OFFICER = "LOAN_OFFICER", "Loan Officer"

    class Rank(models.TextChoices):
        JUNIOR = "JNR", "Jnr. Associate Field Banker"
        SENIOR = "SNR", "Snr. Associate Field Banker"
        EXECUTIVE = "EXEC", "Executive Field Banker"
        OTHER = "OTHER", "Other"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.OFFICER)
    rank = models.CharField(max_length=10, choices=Rank.choices, default=Rank.OTHER)
    title = models.CharField(max_length=80, blank=True, help_text="Job title as used at FNET")
    phone = models.CharField(max_length=20, blank=True)
    team = models.ForeignKey(Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="members")
    tracker_name = models.CharField(
        max_length=60, blank=True, help_text="Name used in the Excel tracker, for importing history"
    )
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1.50"),
                                          help_text="Percent of collections")
    must_change_password = models.BooleanField(default=False, help_text="Set for new staff and after a password reset")
    photo_updated = models.DateTimeField(null=True, blank=True, editable=False,
                                         help_text="Set when the profile photo changes; the photo bytes live in StaffPhoto")

    @property
    def initials(self) -> str:
        if self.first_name:
            return (self.first_name[:1] + self.last_name[:1]).upper()
        return self.username[:2].upper()

    @property
    def photo_url(self) -> str:
        """Versioned URL so browsers can cache the photo until it changes."""
        if not self.photo_updated:
            return ""
        return f"{reverse('staff_photo', args=[self.pk])}?v={int(self.photo_updated.timestamp())}"

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def is_officer(self):
        return self.role == self.Role.OFFICER

    @property
    def is_management(self):
        return self.role in (self.Role.CEO, self.Role.MANAGER)

    @property
    def is_cashier(self):
        return self.role in (self.Role.CASHIER, self.Role.MANAGER, self.Role.CEO)

    def __str__(self):
        return self.display_name


class StaffPhoto(models.Model):
    """Profile photo, kept apart from User so the bytes never load with request.user."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="photo", primary_key=True)
    image = models.BinaryField()  # 320x320 JPEG, made by staff.services.set_photo
    updated_at = models.DateTimeField(auto_now=True)
