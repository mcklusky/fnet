"""Management portal services: staff, customer change requests, rules and the audit trail.

Money still posts only through apps.banking.services; nothing here touches the ledger.
"""
import secrets
from decimal import Decimal, InvalidOperation

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.banking.models import ApprovalRequest, Customer, GHANA_REGIONS, mask_id
from apps.staff.models import Team, User

from .models import AuditEvent, BusinessRules

R = User.Role
MANAGER_CAN_ADD = (R.OFFICER, R.CASHIER, R.LOAN_OFFICER)
CUSTOMER_FIELDS = ("full_name", "phone", "ghana_card", "business", "area", "region", "line", "officer")


def client_ip(request):
    if request is None:
        return None
    return (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")) or None


def audit(actor, action: str, summary: str, *, target: str = "", ip=None, **data) -> AuditEvent:
    return AuditEvent.objects.create(actor=actor if getattr(actor, "pk", None) else None, action=action,
                                     summary=summary[:300], target=target[:120], data=data, ip=ip)


# ------------------------------------------------------------------ staff
def can_manage(actor: User, target_role: str) -> bool:
    """CEO manages everyone; a manager manages field bankers, cashiers and loan officers only."""
    if actor.role == R.CEO:
        return True
    return actor.role == R.MANAGER and target_role in MANAGER_CAN_ADD


def temp_password() -> str:
    return f"{secrets.token_hex(2).upper()}-{secrets.token_hex(3)}"  # e.g. 4F2A-9c1b7e, shown once


def _staff_fields(data: dict, actor: User) -> dict:
    out = {k: (data.get(k) or "").strip() for k in ("first_name", "last_name", "phone", "email", "title", "tracker_name")}
    if not out["first_name"]:
        raise ValidationError("Enter the first name.")
    role = data.get("role") or R.OFFICER
    if role not in R.values:
        raise ValidationError("Choose a role.")
    out["role"] = role
    rank = data.get("rank") or User.Rank.OTHER
    out["rank"] = rank if rank in User.Rank.values else User.Rank.OTHER
    team_id = data.get("team") or ""
    out["team"] = Team.objects.filter(pk=team_id).first() if str(team_id).isdigit() else None
    if "commission_rate" in data and data.get("commission_rate") not in (None, ""):
        if actor.role != R.CEO:
            raise ValidationError("Only the CEO can set commission rates.")
        try:
            rate = Decimal(str(data["commission_rate"]))
        except InvalidOperation:
            raise ValidationError("Commission rate must be a number.")
        if not Decimal("0") <= rate <= Decimal("20"):
            raise ValidationError("Commission rate must be between 0 and 20%.")
        out["commission_rate"] = rate
    return out


@transaction.atomic
def create_staff(*, actor: User, data: dict, ip=None) -> tuple[User, str, ApprovalRequest | None]:
    fields = _staff_fields(data, actor)
    if not can_manage(actor, fields["role"]):
        raise ValidationError("You cannot add staff with that role. Only the CEO adds managers.")
    username = (data.get("username") or "").strip().lower()
    if not username or not username.replace(".", "").replace("_", "").isalnum():
        raise ValidationError("Choose a username of letters and numbers (dots and underscores allowed).")
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError("That username is taken. Choose another.")
    password = temp_password()
    needs_ceo = actor.role != R.CEO and BusinessRules.get().staff_by_manager_needs_ceo
    user = User(username=username, is_active=not needs_ceo, must_change_password=True, **fields)
    user.set_password(password)
    user.save()
    req = None
    if needs_ceo:
        req = ApprovalRequest.objects.create(kind=ApprovalRequest.Kind.STAFF_ADD, staff=user, maker=actor,
                                             reason=(data.get("reason") or "New staff member").strip()[:255],
                                             payload={"role": user.get_role_display(), "team": user.team.name if user.team else "Main office"})
    audit(actor, "staff_add", f"Added {user.display_name} ({user.get_role_display()})"
          + (" · waiting for CEO approval" if needs_ceo else ""), target=f"User {user.username}", ip=ip)
    return user, password, req


@transaction.atomic
def update_staff(*, actor: User, user: User, data: dict, ip=None) -> User:
    user = User.objects.select_for_update().get(pk=user.pk)
    if user.pk == actor.pk and data.get("role") and data.get("role") != user.role:
        raise ValidationError("You cannot change your own role.")
    if not can_manage(actor, user.role):
        raise ValidationError("You cannot edit this staff member.")
    fields = _staff_fields(data, actor)
    if not can_manage(actor, fields["role"]):
        raise ValidationError("You cannot give that role. Only the CEO appoints managers.")
    before = {k: str(getattr(user, k) or "") for k in fields}
    for k, v in fields.items():
        setattr(user, k, v)
    user.save()
    changed = {k: str(getattr(user, k) or "") for k in fields if str(getattr(user, k) or "") != before[k]}
    if changed:
        audit(actor, "staff_edit", f"Edited {user.display_name}: {', '.join(changed)}", target=f"User {user.username}",
              ip=ip, before={k: before[k] for k in changed}, after=changed)
    return user


@transaction.atomic
def set_staff_active(*, actor: User, user: User, active: bool, ip=None) -> User:
    user = User.objects.select_for_update().get(pk=user.pk)
    if user.pk == actor.pk:
        raise ValidationError("You cannot deactivate yourself.")
    if not can_manage(actor, user.role):
        raise ValidationError("You cannot change this staff member.")
    if active and ApprovalRequest.objects.filter(staff=user, kind=ApprovalRequest.Kind.STAFF_ADD,
                                                 status=ApprovalRequest.Status.PENDING).exists():
        raise ValidationError("This person is waiting for CEO approval.")
    user.is_active = active
    user.save(update_fields=["is_active"])
    audit(actor, "staff_activate" if active else "staff_deactivate",
          f"{'Reactivated' if active else 'Deactivated'} {user.display_name}", target=f"User {user.username}", ip=ip)
    return user


@transaction.atomic
def reset_staff_password(*, actor: User, user: User, ip=None) -> str:
    if user.pk == actor.pk:
        raise ValidationError("Use Change password for your own account.")
    if not can_manage(actor, user.role):
        raise ValidationError("You cannot reset this staff member's password.")
    password = temp_password()
    user.set_password(password)
    user.must_change_password = True
    user.save(update_fields=["password", "must_change_password"])
    audit(actor, "staff_password_reset", f"Reset the password of {user.display_name}", target=f"User {user.username}", ip=ip)
    return password


# ------------------------------------------------------------ customers
def _clean_customer_value(key: str, value):
    value = (str(value) if value is not None else "").strip()
    if key == "line":
        if not value.isdigit() or not 1 <= int(value) <= 6:
            raise ValidationError("Choose a line from 1 to 6.")
        return int(value)
    if key == "officer":
        officer = User.objects.filter(pk=value, role=R.OFFICER, is_active=True).first() if value.isdigit() else None
        if not officer:
            raise ValidationError("Choose an active field banker.")
        return officer.pk
    if key == "region" and value and value not in GHANA_REGIONS:
        raise ValidationError("Choose a region from the list.")
    if key == "full_name" and not value:
        raise ValidationError("The customer's name cannot be empty.")
    if key == "phone":
        from apps.banking.registration_services import normalise_phone
        return normalise_phone(value)
    if key == "ghana_card" and value:
        from apps.banking.registration_services import normalise_id
        return normalise_id(value)
    return value[:120]


@transaction.atomic
def request_customer_change(*, actor: User, customer: Customer, data: dict, reason: str, ip=None) -> ApprovalRequest:
    """Nothing changes until a checker approves. The request keeps the old values for comparison."""
    if not actor.is_cashier:
        raise ValidationError("Only office staff can request customer changes.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError("Say why the details are changing.")
    if ApprovalRequest.objects.filter(customer=customer, kind=ApprovalRequest.Kind.CUSTOMER_EDIT,
                                      status=ApprovalRequest.Status.PENDING).exists():
        raise ValidationError("A change for this customer is already waiting for approval.")
    before, payload = {}, {}
    for key in CUSTOMER_FIELDS:
        if key not in data:
            continue
        new = _clean_customer_value(key, data[key])
        old = customer.officer_id if key == "officer" else getattr(customer, key)
        if str(new) != str(old or ""):
            if key == "ghana_card" and new and Customer.objects.filter(ghana_card__iexact=new).exclude(pk=customer.pk).exists():
                raise ValidationError("Another customer already has that ID number.")
            payload[key] = new
            before[key] = old
    if not payload:
        raise ValidationError("Nothing was changed.")
    shown = lambda d: {k: (User.objects.get(pk=v).display_name if k == "officer" and v else v) for k, v in d.items()}
    req = ApprovalRequest.objects.create(kind=ApprovalRequest.Kind.CUSTOMER_EDIT, customer=customer, maker=actor,
                                         reason=reason[:255], before=shown(before),
                                         payload={**shown(payload), "_raw": payload})
    audit(actor, "customer_change_request", f"Asked to change {', '.join(payload)} for {customer.full_name}",
          target=f"Customer {customer.customer_no}", ip=ip)
    return req


def apply_customer_change(req: ApprovalRequest) -> None:
    customer = Customer.objects.select_for_update().get(pk=req.customer_id)
    for key, value in req.payload.get("_raw", {}).items():
        if key == "officer":
            customer.officer_id = value
        else:
            setattr(customer, key, value)
    customer.save()


# ---------------------------------------------------------------- rules
@transaction.atomic
def update_rules(*, actor: User, data: dict, ip=None) -> BusinessRules:
    if actor.role != R.CEO:
        raise ValidationError("Only the CEO can change business rules.")
    rules = BusinessRules.get()
    before = {f: str(getattr(rules, f)) for f in ("registration_checker", "customer_edit_checker",
                                                   "staff_by_manager_needs_ceo", "quick_amounts")}
    if data.get("registration_checker") in ("MANAGER", "CEO"):
        rules.registration_checker = data["registration_checker"]
    if data.get("customer_edit_checker") in ("MANAGER", "CEO"):
        rules.customer_edit_checker = data["customer_edit_checker"]
    rules.staff_by_manager_needs_ceo = data.get("staff_by_manager_needs_ceo") in ("on", "true", "1", True)
    amounts = ",".join(p.strip() for p in (data.get("quick_amounts") or "").split(",") if p.strip().isdigit())
    if amounts:
        rules.quick_amounts = amounts[:120]
    rules.updated_by = actor
    rules.save()
    after = {f: str(getattr(rules, f)) for f in before}
    changed = [f for f in before if before[f] != after[f]]
    if changed:
        audit(actor, "rules_change", f"Changed business rules: {', '.join(changed)}", target="Business rules",
              ip=ip, before={f: before[f] for f in changed}, after={f: after[f] for f in changed})
    return rules


def checker_allowed(req: ApprovalRequest, checker: User) -> bool:
    """Who may decide this kind of request, from the CEO's rules."""
    if req.kind == ApprovalRequest.Kind.STAFF_ADD:
        return checker.role == R.CEO
    if req.kind == ApprovalRequest.Kind.CUSTOMER_EDIT:
        return checker.role == R.CEO or BusinessRules.get().customer_edit_checker == "MANAGER"
    return checker.is_management

