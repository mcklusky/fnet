import re
import uuid
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Account, Customer, CustomerRegistration, Gender, GHANA_REGIONS, IdType, Product
from .services import to_money

GHANA_CARD = re.compile(r"^GHA-\d{9}-\d$")


def normalise_phone(value: str) -> str:
    """Ghana numbers to 0XXXXXXXXX: '+233 24 123 4567', '233241234567' and '0241234567' are the same customer."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("233") and len(digits) == 12:
        digits = "0" + digits[3:]
    elif len(digits) == 9:
        digits = "0" + digits
    if not re.fullmatch(r"0[2-5]\d{8}", digits):
        raise ValidationError("Enter a Ghana phone number, e.g. 024 123 4567.")
    return digits


def normalise_id(value: str) -> str:
    v = re.sub(r"\s+", "", (value or "").upper())
    m = re.fullmatch(r"GHA-?(\d{9})-?(\d)", v)
    return f"GHA-{m.group(1)}-{m.group(2)}" if m else v[:20]


def find_duplicates(*, ghana_card: str = "", phone: str = "", exclude_registration=None) -> dict:
    """Customers or pending registrations that look like the same person."""
    out = {"id": [], "phone": []}
    if ghana_card:
        out["id"] = [c.full_name for c in Customer.objects.filter(ghana_card__iexact=ghana_card)[:3]]
        pend = CustomerRegistration.objects.filter(ghana_card__iexact=ghana_card, status=CustomerRegistration.Status.PENDING)
        if exclude_registration:
            pend = pend.exclude(pk=exclude_registration)
        out["id"] += [f"{r.full_name} (waiting for approval)" for r in pend[:3]]
    if phone:
        out["phone"] = [c.full_name for c in Customer.objects.filter(phone=phone)[:3]]
        pend = CustomerRegistration.objects.filter(phone=phone, status=CustomerRegistration.Status.PENDING)
        if exclude_registration:
            pend = pend.exclude(pk=exclude_registration)
        out["phone"] += [f"{r.full_name} (waiting for approval)" for r in pend[:3]]
    return out


def _parse_dob(value) -> date | None:
    if not value:
        return None
    try:
        dob = date.fromisoformat(str(value))
    except ValueError:
        raise ValidationError("Enter the date of birth as a date.")
    today = timezone.localdate()
    if not date(1900, 1, 1) <= dob <= today.replace(year=today.year - 12):
        raise ValidationError("Check the date of birth; the customer must be at least 12.")
    return dob


@transaction.atomic
def submit_registration(*, officer, full_name, phone, ghana_card="", business="", area="", line=1,
                        product: Product, daily_amount="0", submitted_by=None, id_type=IdType.GHANA_CARD,
                        date_of_birth=None, gender="", region="", id_scanned=False,
                        accept_phone_duplicate=False) -> CustomerRegistration:
    """A field banker registers their own customer; office staff register for a chosen field banker."""
    submitter = submitted_by or officer
    if submitter.is_officer and submitter.pk != officer.pk:
        raise ValidationError("A field banker can only register customers on their own route.")
    if not (submitter.is_officer or submitter.is_cashier):
        raise ValidationError("You cannot register customers.")
    if not officer.is_officer or not officer.is_active:
        raise ValidationError("Choose an active field banker for this customer.")
    full_name = " ".join((full_name or "").split())
    if not full_name:
        raise ValidationError("Enter the customer's full name.")
    phone = normalise_phone(phone)
    id_type = id_type if id_type in IdType.values else IdType.OTHER
    ghana_card = normalise_id(ghana_card)
    if id_type == IdType.GHANA_CARD and ghana_card and not GHANA_CARD.match(ghana_card):
        raise ValidationError("A Ghana Card number looks like GHA-123456789-0.")
    if gender and gender not in Gender.values:
        raise ValidationError("Choose female or male.")
    if region and region not in GHANA_REGIONS:
        raise ValidationError("Choose a region from the list.")
    try:
        line_no = int(line)
    except (TypeError, ValueError):
        raise ValidationError("Choose a line from 1 to 6.")
    if not 1 <= line_no <= 6:
        raise ValidationError("Choose a line from 1 to 6.")
    dupes = find_duplicates(ghana_card=ghana_card, phone=phone)
    if dupes["id"]:
        raise ValidationError(f"This ID number is already registered to {dupes['id'][0]}. Do not open a second account.")
    if dupes["phone"] and not accept_phone_duplicate:
        raise ValidationError(f"This phone number is already used by {dupes['phone'][0]}. Tick the box if they share a phone.")
    amount = to_money(daily_amount) if product.kind == Product.Kind.SUSU else Decimal("0")
    reg = CustomerRegistration.objects.create(
        full_name=full_name[:120], phone=phone, ghana_card=ghana_card, business=(business or "").strip()[:120],
        area=(area or "").strip()[:120], line=line_no, product=product, daily_amount=amount, officer=officer,
        submitted_by=submitter if submitter.pk != officer.pk else None, id_type=id_type,
        date_of_birth=_parse_dob(date_of_birth), gender=gender or "", region=region or "", id_scanned=bool(id_scanned))
    from apps.management.services import audit
    audit(submitter, "registration_submit", f"Registered {reg.full_name} for {officer.display_name} (waiting for approval)",
          target=f"Registration {reg.pk}", id_scanned=reg.id_scanned)
    return reg


@transaction.atomic
def decide_registration(*, registration: CustomerRegistration, checker, approve: bool, note=""):
    from apps.management.models import BusinessRules
    from apps.management.services import audit

    registration = CustomerRegistration.objects.select_for_update().select_related("product", "officer").get(pk=registration.pk)
    if not checker.is_management:
        raise ValidationError("Only a manager can review registrations.")
    if BusinessRules.get().registration_checker == "CEO" and checker.role != checker.Role.CEO:
        raise ValidationError("Only the CEO approves new customers.")
    if checker.id in (registration.officer_id, registration.maker_id):
        raise ValidationError("You cannot approve your own registration.")
    if registration.status != CustomerRegistration.Status.PENDING:
        raise ValidationError("This registration already has a decision.")
    if approve and registration.ghana_card and Customer.objects.filter(ghana_card__iexact=registration.ghana_card).exists():
        raise ValidationError("A customer with this ID number already exists. Decline this registration.")
    registration.status = CustomerRegistration.Status.APPROVED if approve else CustomerRegistration.Status.DECLINED
    registration.decided_by = checker
    registration.decided_at = timezone.now()
    registration.decision_note = (note or "").strip()[:300]
    if approve:
        customer_suffix = uuid.uuid4().hex[:12].upper()
        prefix = "SU" if registration.product.kind == Product.Kind.SUSU else "SV"
        account_suffix = uuid.uuid4().hex[:12].upper()
        customer = Customer.objects.create(
            customer_no=f"FN{customer_suffix}", full_name=registration.full_name, phone=registration.phone,
            ghana_card=registration.ghana_card, business=registration.business, area=registration.area,
            line=registration.line, officer=registration.officer, id_type=registration.id_type,
            date_of_birth=registration.date_of_birth, gender=registration.gender, region=registration.region)
        Account.objects.create(account_no=f"{prefix}{account_suffix}", customer=customer,
                               product=registration.product, daily_amount=registration.daily_amount)
        registration.customer = customer
    registration.save(update_fields=["status", "decided_by", "decided_at", "decision_note", "customer"])
    audit(checker, "registration_" + ("approve" if approve else "decline"),
          f"{'Approved' if approve else 'Declined'} registration of {registration.full_name}",
          target=f"Registration {registration.pk}")
    return registration
