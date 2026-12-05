from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.banking.models import (ApprovalRequest, Customer, CustomerRegistration, GHANA_REGIONS, Gender, IdType,
                                 Product, Transaction)
from apps.banking.registration_services import find_duplicates, normalise_id, normalise_phone, submit_registration
from apps.banking.services import collections_qs
from apps.staff.models import Team, User

from . import services
from .models import AuditEvent, BusinessRules

management_required = user_passes_test(lambda u: u.is_authenticated and u.is_management)
ceo_required = user_passes_test(lambda u: u.is_authenticated and u.role == User.Role.CEO)
service_user_required = user_passes_test(lambda u: u.is_authenticated and (u.is_officer or u.is_cashier))
ip = services.client_ip


class PasswordChange(auth_views.PasswordChangeView):
    """Clears the 'choose your own password' flag once the new password is saved."""

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.request.user.must_change_password:
            self.request.user.must_change_password = False
            self.request.user.save(update_fields=["must_change_password"])
        services.audit(self.request.user, "password_change", f"{self.request.user.display_name} changed their password",
                       target=f"User {self.request.user.username}", ip=ip(self.request))
        return response


# ------------------------------------------------------------------ staff
@login_required
@management_required
def staff_list(request):
    people = User.objects.select_related("team").annotate(n_customers=Count("customers")).order_by("-is_active", "role", "first_name")
    q = request.GET.get("q", "").strip()
    if q:
        people = people.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(username__icontains=q) | Q(phone__icontains=q))
    role = request.GET.get("role", "")
    if role in User.Role.values:
        people = people.filter(role=role)
    pending = set(ApprovalRequest.objects.filter(kind=ApprovalRequest.Kind.STAFF_ADD, status=ApprovalRequest.Status.PENDING)
                  .values_list("staff_id", flat=True))
    counts = {r["role"]: r["n"] for r in User.objects.filter(is_active=True).values("role").annotate(n=Count("id"))}
    rows = [{"u": u, "can_manage": services.can_manage(request.user, u.role) and u.pk != request.user.pk,
             "pending": u.pk in pending} for u in people]
    return render(request, "management/staff_list.html", {
        "rows": rows, "q": q, "role": role, "roles": User.Role.choices,
        "role_counts": [(label, counts.get(value, 0)) for value, label in User.Role.choices],
        "new_password": request.session.pop("new_password", None),
    })


def _roles_for(actor):
    return [(v, l) for v, l in User.Role.choices if services.can_manage(actor, v)]


@login_required
@management_required
def staff_form(request, pk=None):
    person = get_object_or_404(User, pk=pk) if pk else None
    if person and (person.pk == request.user.pk or not services.can_manage(request.user, person.role)):
        messages.error(request, "You cannot edit this staff member here.")
        return redirect("staff_list")
    if request.method == "POST":
        try:
            if person:
                services.update_staff(actor=request.user, user=person, data=request.POST, ip=ip(request))
                messages.success(request, f"Saved {person.display_name}.")
            else:
                person, password, req = services.create_staff(actor=request.user, data=request.POST, ip=ip(request))
                request.session["new_password"] = {"name": person.display_name, "username": person.username,
                                                   "password": password, "pending": bool(req)}
            return redirect("staff_list")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
    return render(request, "management/staff_form.html", {
        "person": person, "roles": _roles_for(request.user), "ranks": User.Rank.choices, "teams": Team.objects.all(),
        "is_ceo": request.user.role == User.Role.CEO, "data": request.POST if request.method == "POST" else None,
    })


@login_required
@management_required
@require_POST
def staff_action(request, pk):
    person = get_object_or_404(User, pk=pk)
    action = request.POST.get("action")
    try:
        if action in ("deactivate", "activate"):
            services.set_staff_active(actor=request.user, user=person, active=action == "activate", ip=ip(request))
            messages.success(request, f"{person.display_name} is now {'active' if action == 'activate' else 'deactivated'}.")
        elif action == "reset":
            password = services.reset_staff_password(actor=request.user, user=person, ip=ip(request))
            request.session["new_password"] = {"name": person.display_name, "username": person.username,
                                               "password": password, "reset": True}
        else:
            messages.error(request, "Unknown action.")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("staff_list")


# -------------------------------------------------------------- customers
def _customer_scope(user):
    qs = Customer.objects.select_related("officer", "officer__team")
    return qs.filter(officer=user) if user.is_officer else qs  # rule 6: field bankers see only their own


@login_required
@service_user_required
def customer_list(request):
    qs = _customer_scope(request.user)
    q = request.GET.get("q", "").strip()
    if q:
        digits = "".join(ch for ch in q if ch.isdigit())
        cond = Q(full_name__icontains=q) | Q(customer_no__icontains=q) | Q(accounts__account_no__icontains=q)
        if len(digits) >= 4:
            cond |= Q(phone__contains=digits[-9:])
        qs = qs.filter(cond).distinct()
    officer = request.GET.get("officer", "")
    if officer.isdigit() and not request.user.is_officer:
        qs = qs.filter(officer_id=officer)
    line = request.GET.get("line", "")
    if line.isdigit():
        qs = qs.filter(line=int(line))
    # filter first, then sum: joining accounts for the search must not double the balances
    qs = (_customer_scope(request.user).filter(pk__in=qs.values("pk"))
          .annotate(balance=Sum("accounts__transactions__amount")))
    page = Paginator(qs.order_by("full_name"), 50).get_page(request.GET.get("page"))
    return render(request, "management/customer_list.html", {
        "page": page, "q": q, "officer": officer, "line": line, "lines": range(1, 7),
        "officers": User.objects.filter(role=User.Role.OFFICER, is_active=True) if not request.user.is_officer else [],
        "total": qs.count(),
    })


@login_required
@require_POST
def customer_change(request, pk):
    customer = get_object_or_404(_customer_scope(request.user), pk=pk)
    data = {k: request.POST[k] for k in services.CUSTOMER_FIELDS if k in request.POST}
    if not data.get("ghana_card", "").strip():  # the form never shows the full ID; blank means keep it
        data.pop("ghana_card", None)
    try:
        services.request_customer_change(actor=request.user, customer=customer, data=data,
                                         reason=request.POST.get("reason", ""), ip=ip(request))
        messages.success(request, "Change sent for approval. The customer's details stay the same until it is approved.")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("customer_detail", pk=customer.pk)


# ----------------------------------------------------------- registration
@login_required
@service_user_required
def register_customer(request):
    officers = User.objects.filter(role=User.Role.OFFICER, is_active=True).order_by("first_name")
    if request.method == "POST":
        p = request.POST
        officer = request.user if request.user.is_officer else officers.filter(pk=p.get("officer") or 0).first()
        try:
            if not officer:
                raise ValidationError("Choose the field banker who will collect from this customer.")
            product = get_object_or_404(Product, pk=p.get("product") or 0)
            reg = submit_registration(
                officer=officer, submitted_by=request.user, product=product, full_name=p.get("full_name"),
                phone=p.get("phone"), ghana_card=p.get("id_number"), id_type=p.get("id_type"),
                date_of_birth=p.get("date_of_birth") or None, gender=p.get("gender", ""), region=p.get("region", ""),
                business=p.get("occupation_other") if p.get("occupation") == "Other" else p.get("occupation", ""),
                area=p.get("area"), line=p.get("line"), daily_amount=p.get("daily_amount") or "0",
                id_scanned=p.get("id_scanned") == "1", accept_phone_duplicate=p.get("accept_phone_duplicate") == "on")
            messages.success(request, f"{reg.full_name} is registered and waiting for approval. No account is active yet.")
            return redirect("registrations")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
    areas = (Customer.objects.exclude(area="").values_list("area", flat=True).distinct().order_by("area")[:300])
    return render(request, "management/register.html", {
        "products": Product.objects.all(), "officers": officers, "lines": range(1, 7), "regions": GHANA_REGIONS,
        "id_types": IdType.choices, "genders": Gender.choices, "areas": areas, "data": request.POST or None,
        "occupations": ["Trader", "Provisions shop", "Market seller", "Food vendor", "Hairdresser", "Seamstress / tailor",
                        "Artisan", "Driver", "Farmer", "Teacher", "Civil servant", "Student", "Other"],
    })


@login_required
@service_user_required
@require_GET
def registration_check(request):
    """Live duplicate warning while the form is filled in. Names only; never full ID numbers."""
    out = {"id": [], "phone": [], "phone_ok": None}
    try:
        phone = normalise_phone(request.GET.get("phone", "")) if request.GET.get("phone") else ""
        out["phone_ok"] = bool(phone)
    except ValidationError:
        phone, out["phone_ok"] = "", False
    id_number = normalise_id(request.GET.get("id", "")) if request.GET.get("id") else ""
    out.update(find_duplicates(ghana_card=id_number, phone=phone))
    return JsonResponse(out)


# ------------------------------------------------------------- audit log
@login_required
@ceo_required
def audit_log(request):
    events = AuditEvent.objects.select_related("actor")
    action = request.GET.get("action", "")
    if action:
        events = events.filter(action__startswith=action)
    who = request.GET.get("who", "")
    if who.isdigit():
        events = events.filter(actor_id=who)
    page = Paginator(events, 50).get_page(request.GET.get("page"))
    return render(request, "management/audit.html", {
        "page": page, "action": action, "who": who, "people": User.objects.order_by("first_name"),
        "actions": [("login", "Sign-ins"), ("staff", "Staff changes"), ("approval", "Approval decisions"),
                    ("registration", "Registrations"), ("customer", "Customer changes"), ("rules", "Settings")],
    })


# --------------------------------------------------------------- settings
@login_required
@ceo_required
def settings_view(request):
    if request.method == "POST":
        try:
            services.update_rules(actor=request.user, data=request.POST, ip=ip(request))
            messages.success(request, "Settings saved.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("mgmt_settings")
    return render(request, "management/settings.html", {"rules": BusinessRules.get()})


# --------------------------------------------------------- CEO overview
@login_required
@management_required
def oversight(request):
    """Collections, cash-up differences and approvals by manager team and field banker, last 30 days."""
    from apps.cashup.models import CashUp

    today = timezone.localdate()
    start = today - timedelta(days=29)
    by_officer = (collections_qs().filter(business_date__gte=start).values("officer", "officer__first_name",
                  "officer__last_name", "officer__team__name").annotate(total=Sum("amount"), n=Count("id")).order_by("-total"))
    diffs = CashUp.objects.filter(business_date__gte=start).exclude(difference=0).select_related("officer").order_by("-business_date")[:30]
    cashed = set(CashUp.objects.filter(business_date__gte=start).values_list("officer_id", "business_date"))
    unreconciled = [r for r in collections_qs().filter(business_date__gte=start, method=Transaction.Method.CASH)
                    .values("officer", "officer__first_name", "officer__last_name", "business_date")
                    .annotate(total=Sum("amount")).order_by("-business_date")
                    if (r["officer"], r["business_date"]) not in cashed and r["business_date"] < today]
    return render(request, "management/oversight.html", {
        "start": start, "today": today, "by_officer": by_officer, "diffs": diffs, "unreconciled": unreconciled,
        "total": sum((r["total"] for r in by_officer), 0),
        "pending": ApprovalRequest.objects.filter(status=ApprovalRequest.Status.PENDING).count(),
        "pending_regs": CustomerRegistration.objects.filter(status=CustomerRegistration.Status.PENDING).count(),
        "staff_active": User.objects.filter(is_active=True).count(),
        "customers": Customer.objects.count(),
    })
