from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from . import services
from .complaint_services import open_complaint, update_complaint
from .loan_services import decide_application, submit_application
from .models import (
    Account,
    ApprovalRequest,
    Complaint,
    Customer,
    CustomerRegistration,
    LoanApplication,
    Product,
    Transaction,
)
from .registration_services import decide_registration, submit_registration
from .serializers import (
    ApprovalDecisionSerializer,
    ComplaintOpenSerializer,
    ComplaintUpdateSerializer,
    LoanDecisionSerializer,
    LoanSubmitSerializer,
    RegistrationDecisionSerializer,
    RegistrationSubmitSerializer,
    ReversalRequestSerializer,
    TellerPaymentSerializer,
)
from apps.staff.models import User


class IsCashier(BasePermission):
    message = "Teller operations are available to cashiers and managers only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_cashier)


class IsManagement(BasePermission):
    message = "Only managers can review approval requests."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_management)


class IsServiceUser(BasePermission):
    message = "This workflow is available to field bankers and office staff."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and (request.user.is_officer or request.user.is_cashier))


def _account_payload(account):
    balance = account.balance_snapshot if hasattr(account, "balance_snapshot") else account.balance
    return {
        "id": account.pk,
        "customer_id": account.customer_id,
        "account_no": account.account_no,
        "customer_no": account.customer.customer_no,
        "customer_name": account.customer.full_name,
        "phone": account.customer.phone,
        "officer": account.customer.officer.display_name,
        "product": account.product.name,
        "product_kind": account.product.kind,
        "balance": str(balance),
    }


def _payment_payload(txn):
    return {
        "id": txn.pk,
        "kind": txn.kind,
        "kind_label": txn.get_kind_display(),
        "amount": str(txn.amount),
        "method": txn.method,
        "method_label": txn.get_method_display(),
        "business_date": txn.business_date.isoformat(),
        "created_at": txn.created_at.isoformat(),
        "note": txn.note,
        "receipt_url": reverse("teller_receipt", args=[txn.pk])
        if txn.kind in (Transaction.Kind.DEPOSIT, Transaction.Kind.WITHDRAWAL)
        else None,
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsCashier])
def teller_accounts(request):
    query = request.query_params.get("q", "").strip()
    accounts = Account.objects.select_related("customer__officer", "product").annotate(
        balance_snapshot=Coalesce(
            Sum("transactions__amount"),
            Value(0),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
    )
    if not query:
        return Response({"results": []})
    accounts = accounts.filter(
        Q(account_no__icontains=query)
        | Q(customer__full_name__icontains=query)
        | Q(customer__phone__icontains=query)
        | Q(customer__customer_no__iexact=query)
    )
    return Response({"results": [_account_payload(account) for account in accounts.order_by("account_no")[:25]]})


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsCashier])
def teller_account(request, account_id):
    account = get_object_or_404(
        Account.objects.select_related("customer__officer", "product").annotate(
            balance_snapshot=Coalesce(
                Sum("transactions__amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        ), pk=account_id
    )
    txns = list(account.transactions.select_related("officer").order_by("-created_at", "-pk")[:30])
    reversed_ids = set(Transaction.objects.filter(reverses__in=txns).values_list("reverses_id", flat=True))
    pending_targets = set(
        ApprovalRequest.objects.filter(
            target__in=txns, status=ApprovalRequest.Status.PENDING
        ).values_list("target_id", flat=True)
    )
    payload = _account_payload(account)
    payload.update(
        {
            "approval_limit": str(settings.FNET["APPROVAL_LIMIT"]),
            "day_closed": services.DayClose.objects.filter(
                business_date=timezone.localdate(), locked=True
            ).exists(),
            "transactions": [
                {
                    **_payment_payload(txn),
                    "reversed": txn.pk in reversed_ids,
                    "reversal_pending": txn.pk in pending_targets,
                }
                for txn in txns
            ],
        }
    )
    return Response(payload)


def _post_teller_result(request, account_id, serializer_class, service, expected_kind, default_method=None):
    account = get_object_or_404(Account.objects.select_related("customer", "product"), pk=account_id)
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        kwargs = {
            "account": account,
            "teller": request.user,
            "amount": data["amount"],
            "client_ref": data["client_ref"],
        }
        if default_method is not None:
            kwargs["method"] = data.get("method", default_method)
        if "note" in data:
            kwargs["note"] = data["note"]
        result = service(**kwargs)
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

    if isinstance(result, ApprovalRequest):
        if (result.account_id != account.pk or result.maker_id != request.user.pk
                or result.kind != ApprovalRequest.Kind.WITHDRAWAL):
            return Response({"detail": "This reference has already been used."}, status=status.HTTP_409_CONFLICT)
        return Response(
            {
                "status": "pending_approval",
                "approval_id": result.pk,
                "amount": str(result.amount),
                "message": "Request sent to a manager. Do not pay out until it is approved.",
            },
            status=status.HTTP_202_ACCEPTED,
        )
    if result.account_id != account.pk or result.officer_id != request.user.pk or result.kind != expected_kind:
        return Response({"detail": "This reference has already been used."}, status=status.HTTP_409_CONFLICT)
    return Response(
        {
            "status": "posted",
            "transaction": _payment_payload(result),
            "balance": str(result.account.balance),
            "over_cash_cap": services.over_cash_cap(timezone.localdate()),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsCashier])
def teller_deposit(request, account_id):
    return _post_teller_result(request, account_id, TellerPaymentSerializer, services.counter_deposit,
                               expected_kind=Transaction.Kind.DEPOSIT, default_method=Transaction.Method.CASH)


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsCashier])
def teller_withdrawal(request, account_id):
    return _post_teller_result(request, account_id, TellerPaymentSerializer, services.request_withdrawal,
                               expected_kind=Transaction.Kind.WITHDRAWAL)


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsCashier])
def request_transaction_reversal(request, transaction_id):
    serializer = ReversalRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    txn = get_object_or_404(Transaction.objects.select_related("account"), pk=transaction_id)
    try:
        approval = services.request_reversal(txn=txn, maker=request.user, reason=serializer.validated_data["reason"])
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response({"approval_id": approval.pk, "status": approval.status}, status=status.HTTP_201_CREATED)


def _approval_payload(item):
    account = item.account
    target = item.target
    if target:
        account = target.account
    return {
        "id": item.pk,
        "kind": item.kind,
        "kind_label": item.get_kind_display(),
        "status": item.status,
        "summary": item.summary,
        "reason": item.reason,
        "amount": str(item.amount) if item.amount is not None else None,
        "business_date": item.business_date.isoformat(),
        "maker_id": item.maker_id,
        "maker": item.maker.display_name,
        "checker": item.checker.display_name if item.checker else None,
        "account_no": account.account_no if account else None,
        "customer_name": account.customer.full_name if account else None,
        "decision_note": item.decision_note,
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsManagement])
def approval_requests(request):
    related = ("maker", "checker", "account__customer", "target__account__customer", "cashup__officer")
    pending = ApprovalRequest.objects.filter(status=ApprovalRequest.Status.PENDING).select_related(*related)
    recent = ApprovalRequest.objects.exclude(status=ApprovalRequest.Status.PENDING).select_related(*related)[:20]
    return Response({"pending": [_approval_payload(item) for item in pending],
                     "recent": [_approval_payload(item) for item in recent]})


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsManagement])
def decide_approval(request, approval_id):
    serializer = ApprovalDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    item = get_object_or_404(ApprovalRequest, pk=approval_id)
    try:
        item = services.decide(
            request=item,
            checker=request.user,
            approve=serializer.validated_data["decision"] == "approve",
            note=serializer.validated_data["note"],
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response(_approval_payload(item))


def _registration_payload(item):
    return {
        "id": item.pk,
        "full_name": item.full_name,
        "phone": item.phone,
        "business": item.business,
        "area": item.area,
        "line": item.line,
        "product": item.product.name,
        "product_kind": item.product.kind,
        "daily_amount": str(item.daily_amount),
        "status": item.status,
        "status_label": item.get_status_display(),
        "officer_id": item.officer_id,
        "officer": item.officer.display_name,
        "submitted_at": item.submitted_at.isoformat(),
        "decision_note": item.decision_note,
        "decided_by": item.decided_by.display_name if item.decided_by else None,
        "customer_no": item.customer.customer_no if item.customer else None,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsServiceUser])
def registrations_api(request):
    if request.method == "POST":
        if not request.user.is_officer:
            return Response({"detail": "Only field bankers can submit registrations."}, status=status.HTTP_403_FORBIDDEN)
        serializer = RegistrationSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        product = get_object_or_404(Product, pk=data["product_id"])
        try:
            item = submit_registration(
                officer=request.user,
                product=product,
                full_name=data["full_name"],
                phone=data["phone"],
                ghana_card=data["ghana_card"],
                business=data["business"],
                area=data["area"],
                line=data["line"],
                daily_amount=data["daily_amount"],
            )
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        return Response(_registration_payload(item), status=status.HTTP_201_CREATED)

    items = CustomerRegistration.objects.select_related("product", "officer", "decided_by", "customer")
    if request.user.is_officer:
        items = items.filter(officer=request.user)
    status_filter = request.query_params.get("status")
    if status_filter in CustomerRegistration.Status.values:
        items = items.filter(status=status_filter)
    products = Product.objects.all().order_by("kind", "name")
    return Response({
        "results": [_registration_payload(item) for item in items[:100]],
        "products": [{"id": p.pk, "name": p.name, "kind": p.kind, "kind_label": p.get_kind_display()} for p in products],
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsManagement])
def decide_registration_api(request, registration_id):
    serializer = RegistrationDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    item = get_object_or_404(CustomerRegistration, pk=registration_id)
    try:
        item = decide_registration(
            registration=item,
            checker=request.user,
            approve=serializer.validated_data["decision"] == "approve",
            note=serializer.validated_data["note"],
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response(_registration_payload(item))


def _loan_payload(item):
    return {
        "id": item.pk,
        "customer_name": item.customer.full_name,
        "customer_no": item.customer.customer_no,
        "requested_amount": str(item.requested_amount),
        "term_months": item.term_months,
        "purpose": item.purpose,
        "status": item.status,
        "status_label": item.get_status_display(),
        "submitted_by_id": item.submitted_by_id,
        "submitted_by": item.submitted_by.display_name,
        "submitted_at": item.submitted_at.isoformat(),
        "approved_amount": str(item.approved_amount) if item.approved_amount is not None else None,
        "decision_note": item.decision_note,
        "decided_by": item.decided_by.display_name if item.decided_by else None,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsCashier])
def loan_applications_api(request):
    if request.method == "POST":
        serializer = LoanSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        customer = get_object_or_404(Customer, pk=data["customer_id"])
        try:
            item = submit_application(
                customer=customer,
                requested_amount=data["requested_amount"],
                term_months=data["term_months"],
                purpose=data["purpose"],
                submitted_by=request.user,
            )
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        return Response(_loan_payload(item), status=status.HTTP_201_CREATED)
    items = LoanApplication.objects.select_related("customer", "submitted_by", "decided_by")[:100]
    return Response({"results": [_loan_payload(item) for item in items]})


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsManagement])
def decide_loan_api(request, application_id):
    serializer = LoanDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    item = get_object_or_404(LoanApplication, pk=application_id)
    try:
        item = decide_application(
            application=item,
            checker=request.user,
            approve=data["decision"] == "approve",
            approved_amount=data.get("approved_amount"),
            note=data["note"],
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    return Response(_loan_payload(item))


def _complaint_payload(item):
    return {
        "id": item.pk,
        "customer_name": item.customer.full_name,
        "customer_no": item.customer.customer_no,
        "category": item.category,
        "category_label": item.get_category_display(),
        "details": item.details,
        "status": item.status,
        "status_label": item.get_status_display(),
        "opened_by": item.opened_by.display_name,
        "assigned_to_id": item.assigned_to_id,
        "assigned_to": item.assigned_to.display_name if item.assigned_to else None,
        "opened_at": item.opened_at.isoformat(),
        "resolution_note": item.resolution_note,
        "resolved_at": item.resolved_at.isoformat() if item.resolved_at else None,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, IsServiceUser])
def complaints_api(request):
    if request.method == "POST":
        serializer = ComplaintOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        customers = Customer.objects.all()
        if request.user.is_officer:
            customers = customers.filter(officer=request.user)
        customer = get_object_or_404(customers, pk=data["customer_id"])
        try:
            item = open_complaint(
                customer=customer, category=data["category"], details=data["details"], opened_by=request.user
            )
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        return Response(_complaint_payload(item), status=status.HTTP_201_CREATED)

    items = Complaint.objects.select_related("customer", "opened_by", "assigned_to")
    if request.user.is_officer:
        items = items.filter(customer__officer=request.user)
    status_filter = request.query_params.get("status")
    if status_filter in Complaint.Status.values:
        items = items.filter(status=status_filter)
    staff = User.objects.filter(is_active=True).order_by("first_name", "username") if request.user.is_cashier else []
    return Response({
        "results": [_complaint_payload(item) for item in items[:100]],
        "staff": [{"id": user.pk, "name": user.display_name} for user in staff],
    })


@api_view(["PATCH"])
@permission_classes([IsAuthenticated, IsCashier])
def update_complaint_api(request, complaint_id):
    serializer = ComplaintUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    assigned_id = data.get("assigned_to_id")
    assigned = User.objects.filter(pk=assigned_id, is_active=True).first() if assigned_id else None
    if assigned_id and assigned is None:
        return Response({"detail": "Choose an active staff member."}, status=status.HTTP_400_BAD_REQUEST)
    item = get_object_or_404(Complaint, pk=complaint_id)
    try:
        item = update_complaint(
            complaint=item,
            status=data["status"],
            assigned_to=assigned,
            resolution_note=data["resolution_note"],
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    item = Complaint.objects.select_related("customer", "opened_by", "assigned_to").get(pk=item.pk)
    return Response(_complaint_payload(item))
