from django.core.exceptions import ValidationError
from django.db.models import DecimalField, Exists, OuterRef, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.banking.models import Account, Transaction
from apps.banking.services import record_collection

from .serializers import CollectionPostSerializer


class IsFieldOfficer(BasePermission):
    message = "Field collection tools are available to field bankers only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_officer)


@api_view(["GET"])
@permission_classes([IsAuthenticated, IsFieldOfficer])
def field_accounts(request):
    """Return only the signed-in field officer's customer accounts."""
    today = timezone.localdate()
    accounts = Account.objects.filter(customer__officer=request.user).select_related("customer", "product")
    accounts = accounts.annotate(
        current_balance=Coalesce(
            Sum("transactions__amount"),
            Value(0),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ),
        paid_today=Exists(
            Transaction.objects.filter(
                account_id=OuterRef("pk"),
                officer=request.user,
                business_date=today,
                kind=Transaction.Kind.COLLECTION,
            )
        ),
    )
    query = request.query_params.get("q", "").strip()
    if query:
        accounts = accounts.filter(
            Q(customer__full_name__icontains=query)
            | Q(customer__customer_no__icontains=query)
            | Q(customer__phone__icontains=query)
            | Q(account_no__icontains=query)
        )
    rows = [
        {
            "id": account.pk,
            "customer_id": account.customer_id,
            "account_no": account.account_no,
            "customer_no": account.customer.customer_no,
            "customer_name": account.customer.full_name,
            "phone": account.customer.phone,
            "area": account.customer.area,
            "line": account.customer.line,
            "product": account.product.name,
            "daily_amount": str(account.daily_amount),
            "balance": str(account.current_balance),
            "paid_today": account.paid_today,
        }
        for account in accounts.order_by("customer__line", "customer__full_name", "account_no")[:500]
    ]
    return Response({"results": rows, "business_date": today.isoformat()})


@api_view(["POST"])
@permission_classes([IsAuthenticated, IsFieldOfficer])
def post_collection(request):
    """Validate and post a field collection using FNET's ledger service."""
    serializer = CollectionPostSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    account = (
        Account.objects.filter(pk=data["account_id"], customer__officer=request.user)
        .select_related("customer")
        .first()
    )
    if account is None:
        return Response({"detail": "Customer account not found on your route."}, status=status.HTTP_404_NOT_FOUND)

    try:
        txn = record_collection(
            account=account,
            officer=request.user,
            amount=data["amount"],
            method=data["method"],
            client_ref=data["client_ref"],
            collected_on=data.get("collected_on"),
            reference=data.get("reference", ""),
        )
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

    # Idempotency references are global. Do not disclose another officer's transaction if a
    # device retries a reference already used for a different account.
    if txn.officer_id != request.user.pk or txn.account_id != account.pk:
        return Response({"detail": "This collection reference has already been used."}, status=status.HTTP_409_CONFLICT)

    return Response(
        {
            "id": txn.pk,
            "account_no": txn.account.account_no,
            "customer_name": txn.account.customer.full_name,
            "amount": str(txn.amount),
            "balance": str(txn.account.balance),
            "method": txn.get_method_display(),
            "business_date": txn.business_date.isoformat(),
            "receipt_url": reverse("field_receipt", args=[txn.pk]),
        },
        status=status.HTTP_201_CREATED,
    )
