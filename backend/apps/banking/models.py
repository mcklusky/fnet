import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum
from django.utils import timezone

MONEY = dict(max_digits=14, decimal_places=2)


class TeamMessage(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="team_messages")
    body = models.CharField(max_length=1000)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.author} · {self.created_at:%Y-%m-%d %H:%M}"


class Product(models.Model):
    class Kind(models.TextChoices):
        SUSU = "SUSU", "Susu"
        SAVINGS = "SAVINGS", "Savings"

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    registration_fee = models.DecimalField(**MONEY, default=Decimal("0"))

    class Meta:
        ordering = ["kind", "name"]

    def __str__(self):
        return self.name


class IdType(models.TextChoices):
    GHANA_CARD = "GHANA_CARD", "Ghana Card"
    VOTER = "VOTER", "Voter ID"
    PASSPORT = "PASSPORT", "Passport"
    DRIVER = "DRIVER", "Driver's licence"
    NHIS = "NHIS", "NHIS card"
    OTHER = "OTHER", "Other ID"


class Gender(models.TextChoices):
    FEMALE = "F", "Female"
    MALE = "M", "Male"


GHANA_REGIONS = ["Greater Accra", "Ashanti", "Central", "Eastern", "Western", "Western North", "Volta", "Oti",
                 "Northern", "Savannah", "North East", "Upper East", "Upper West", "Bono", "Bono East", "Ahafo"]


def mask_id(value: str) -> str:
    """GHA-123456789-0 -> GHA-•••••••89-0. Full numbers stay out of lists, receipts and logs."""
    v = (value or "").strip()
    if v.startswith("GHA-") and len(v) >= 15:
        return f"GHA-•••••••{v[11:13]}-{v[-1]}"
    if len(v) <= 4:
        return v
    return "•" * (len(v) - 4) + v[-4:]


class Customer(models.Model):
    customer_no = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    ghana_card = models.CharField(max_length=20, blank=True)
    business = models.CharField(max_length=120, blank=True, help_text="e.g. Provisions shop, Kenkey seller")
    area = models.CharField(max_length=120, blank=True)
    line = models.PositiveSmallIntegerField(default=1, help_text="Collection line 1–6")
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="customers")
    joined = models.DateField(default=timezone.localdate)
    id_type = models.CharField(max_length=12, choices=IdType.choices, default=IdType.GHANA_CARD, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    region = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["line", "full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.customer_no})"

    @property
    def masked_id(self) -> str:
        return mask_id(self.ghana_card)

    @property
    def initials(self):
        parts = self.full_name.split()
        return (parts[0][:1] + parts[-1][:1]).upper() if parts else "?"


class Complaint(models.Model):
    class Category(models.TextChoices):
        ACCOUNT = "ACCOUNT", "Account or balance"
        COLLECTION = "COLLECTION", "Field collection"
        STAFF = "STAFF", "Staff service"
        SMS = "SMS", "Receipt or SMS"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        RESOLVED = "RESOLVED", "Resolved"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="complaints")
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    details = models.TextField(max_length=2000)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.OPEN, db_index=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="assigned_complaints")
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="opened_complaints")
    resolution_note = models.CharField(max_length=500, blank=True)
    opened_at = models.DateTimeField(default=timezone.now, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_at"]

    def __str__(self):
        return f"{self.customer.full_name} · {self.get_category_display()} · {self.get_status_display()}"


class LoanApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting decision"
        APPROVED = "APPROVED", "Approved"
        DECLINED = "DECLINED", "Declined"

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="loan_applications")
    requested_amount = models.DecimalField(**MONEY)
    term_months = models.PositiveSmallIntegerField(default=1, help_text="Requested term, in months")
    purpose = models.CharField(max_length=500)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    approved_amount = models.DecimalField(**MONEY, null=True, blank=True)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="loan_applications")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name="loan_decisions")
    decision_note = models.CharField(max_length=500, blank=True)
    submitted_at = models.DateTimeField(default=timezone.now, db_index=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.customer.full_name} · GH¢{self.requested_amount} · {self.get_status_display()}"


class CustomerRegistration(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting review"
        APPROVED = "APPROVED", "Approved"
        DECLINED = "DECLINED", "Declined"

    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    ghana_card = models.CharField(max_length=20, blank=True)
    business = models.CharField(max_length=120, blank=True)
    area = models.CharField(max_length=120, blank=True)
    line = models.PositiveSmallIntegerField(default=1)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="registration_requests")
    daily_amount = models.DecimalField(**MONEY, default=Decimal("0"))
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="registration_requests")
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                     related_name="+", help_text="Who filled in the form (the officer if blank)")
    id_type = models.CharField(max_length=12, choices=IdType.choices, default=IdType.GHANA_CARD, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    region = models.CharField(max_length=30, blank=True)
    id_scanned = models.BooleanField(default=False, help_text="Details were read from the ID, then checked by staff")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    submitted_at = models.DateTimeField(default=timezone.now, db_index=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name="registration_decisions")
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=300, blank=True)
    customer = models.OneToOneField(Customer, null=True, blank=True, on_delete=models.PROTECT,
                                    related_name="registration_request")

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.full_name} · {self.get_status_display()}"

    @property
    def maker_id(self):
        return self.submitted_by_id or self.officer_id

    @property
    def masked_id(self) -> str:
        return mask_id(self.ghana_card)


class Account(models.Model):
    account_no = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="accounts")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    daily_amount = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Agreed daily susu amount")
    opened = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["account_no"]

    def __str__(self):
        return f"{self.account_no} · {self.product}"

    @property
    def balance(self):
        return self.transactions.aggregate(total=Sum("amount"))["total"] or Decimal("0")


class TransactionQuerySet(models.QuerySet):
    def delete(self):  # pragma: no cover - guard
        raise ValidationError("Money records cannot be deleted. Post a reversal instead.")

    def update(self, **kwargs):  # pragma: no cover - guard
        raise ValidationError("Money records cannot be edited. Post a reversal instead.")


class Transaction(models.Model):
    """The ledger. Append-only: never edited, never deleted."""

    class Kind(models.TextChoices):
        COLLECTION = "COLLECTION", "Field collection"
        DEPOSIT = "DEPOSIT", "Counter deposit"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal"
        PAYOUT = "PAYOUT", "Susu payout"
        COMMISSION = "COMMISSION", "Susu commission"
        REG_FEE = "REG_FEE", "Registration fee"
        REVERSAL = "REVERSAL", "Reversal"

    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        MOMO = "MOMO", "MoMo"
        CALPAY = "CALPAY", "CAL PAY"

    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="transactions")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    method = models.CharField(max_length=8, choices=Method.choices, default=Method.CASH)
    amount = models.DecimalField(**MONEY, help_text="Positive = money in, negative = money out")
    officer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="transactions")
    business_date = models.DateField(default=timezone.localdate, db_index=True)
    client_ref = models.UUIDField(default=uuid.uuid4, unique=True, editable=False,
                                  help_text="Unique id from the device; stops double posting")
    reverses = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT,
                                    related_name="reversed_by")
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")

    objects = TransactionQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} GH¢{self.amount} · {self.account.account_no}"

    def save(self, *args, **kwargs):
        if self.pk and Transaction.objects.filter(pk=self.pk).exists():
            raise ValidationError("Money records cannot be edited. Post a reversal instead.")
        DayClose.check_open(self.business_date)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Money records cannot be deleted. Post a reversal instead.")


class DayClose(models.Model):
    """The manager's sign-off for a business date. Once locked, nothing can be posted to that date."""

    business_date = models.DateField(unique=True)
    locked = models.BooleanField(default=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    closed_at = models.DateTimeField(default=timezone.now)
    cash_collected = models.DecimalField(**MONEY, default=Decimal("0"))
    total_collected = models.DecimalField(**MONEY, default=Decimal("0"))
    opening_cash = models.DecimalField(**MONEY, default=Decimal("0"))
    expected_cash = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Closing cash the app expects")
    counted_cash = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Closing cash counted in the safe")
    difference = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Counted minus expected")
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-business_date"]

    def __str__(self):
        return f"Day closed {self.business_date:%d %b %Y}"

    @staticmethod
    def check_open(day):
        if DayClose.objects.filter(business_date=day, locked=True).exists():
            raise ValidationError(f"{day:%d %b %Y} is closed. Nothing more can be posted to that day.")


class CashMovement(models.Model):
    """Office cash going to or coming from the bank. Append-only, like the ledger."""

    class Kind(models.TextChoices):
        TO_BANK = "TO_BANK", "Cash taken to the bank"
        FROM_BANK = "FROM_BANK", "Cash brought from the bank"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    amount = models.DecimalField(**MONEY, help_text="Always positive; the kind gives the direction")
    reference = models.CharField(max_length=60, help_text="Bank slip or cheque number")
    business_date = models.DateField(default=timezone.localdate, db_index=True)
    client_ref = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    made_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    objects = TransactionQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} GH¢{self.amount} · {self.reference}"

    @property
    def signed_amount(self):
        return self.amount if self.kind == self.Kind.FROM_BANK else -self.amount

    def save(self, *args, **kwargs):
        if self.pk and CashMovement.objects.filter(pk=self.pk).exists():
            raise ValidationError("Cash movements cannot be edited.")
        DayClose.check_open(self.business_date)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Cash movements cannot be deleted.")


class ApprovalRequest(models.Model):
    """Maker-checker. The person who decides (checker) can never be the person who asked (maker)."""

    class Kind(models.TextChoices):
        WITHDRAWAL = "WITHDRAWAL", "Large withdrawal"
        REVERSAL = "REVERSAL", "Reversal"
        CASH_DIFF = "CASH_DIFF", "Cash-up difference"
        PAYOUT = "PAYOUT", "Susu payout"
        STAFF_ADD = "STAFF_ADD", "New staff member"
        CUSTOMER_EDIT = "CUSTOMER_EDIT", "Customer details change"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Waiting"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    kind = models.CharField(max_length=16, choices=Kind.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    account = models.ForeignKey(Account, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    amount = models.DecimalField(**MONEY, null=True, blank=True)
    target = models.ForeignKey(Transaction, null=True, blank=True, on_delete=models.PROTECT,
                               related_name="reversal_requests", help_text="The transaction to reverse")
    cashup = models.ForeignKey("cashup.CashUp", null=True, blank=True, on_delete=models.PROTECT,
                               related_name="approvals")
    result = models.OneToOneField(Transaction, null=True, blank=True, on_delete=models.PROTECT,
                                  related_name="approval", help_text="What was posted when approved")
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.PROTECT, related_name="change_requests")
    staff = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                              related_name="staff_requests", help_text="Staff member the request is about")
    before = models.JSONField(default=dict, blank=True, help_text="Values when the request was made")
    payload = models.JSONField(default=dict, blank=True, help_text="Requested new values")
    reason = models.CharField(max_length=255)
    client_ref = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    business_date = models.DateField(default=timezone.localdate, db_index=True)
    maker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    checker = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                related_name="+")
    decision_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.get_status_display()}"

    MONEY_KINDS = ("WITHDRAWAL", "REVERSAL", "CASH_DIFF", "PAYOUT")

    @property
    def is_money(self) -> bool:
        return self.kind in self.MONEY_KINDS

    @property
    def changes(self) -> list[tuple[str, str, str]]:
        """(field, before, after) rows for the approval screen; ID numbers are masked."""
        rows = []
        for key, new in self.payload.items():
            if key.startswith("_"):
                continue
            old = self.before.get(key, "")
            if key == "ghana_card":
                old, new = mask_id(old), mask_id(new)
            rows.append((key.replace("_", " ").capitalize(), old if old not in (None, "") else "—",
                         new if new not in (None, "") else "—"))
        return rows

    @property
    def payout_commission(self) -> Decimal:
        """One day's agreed deposit, never more than the balance being paid out."""
        return min(self.account.daily_amount, self.amount) if self.account_id and self.amount else Decimal("0")

    @property
    def summary(self):
        if self.kind == self.Kind.CASH_DIFF:
            c = self.cashup
            return f"{c.officer.display_name}: {c.get_status_display()} GH¢{abs(c.difference):,.2f}"
        if self.kind == self.Kind.REVERSAL:
            t = self.target
            return (f"Reverse {t.get_kind_display().lower()} GH¢{abs(t.amount):,.2f} · "
                    f"{t.account.customer.full_name} ({t.account.account_no}) · {t.business_date:%d %b}")
        if self.kind == self.Kind.PAYOUT:
            fee = self.payout_commission
            return (f"Susu payout GH¢{self.amount - fee:,.2f} (balance GH¢{self.amount:,.2f} less GH¢{fee:,.2f} "
                    f"commission) · {self.account.customer.full_name} ({self.account.account_no})")
        if self.kind == self.Kind.STAFF_ADD:
            return f"Add {self.staff.display_name} as {self.staff.get_role_display()}"
        if self.kind == self.Kind.CUSTOMER_EDIT:
            return f"Change details of {self.customer.full_name} ({self.customer.customer_no})"
        return (f"Withdraw GH¢{self.amount:,.2f} · {self.account.customer.full_name} "
                f"({self.account.account_no})")
