from rest_framework import serializers

from .models import Complaint, CustomerRegistration, LoanApplication, Transaction


class TellerPaymentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    method = serializers.ChoiceField(choices=Transaction.Method.choices, default=Transaction.Method.CASH)
    client_ref = serializers.UUIDField()
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class ReversalRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, allow_blank=False, trim_whitespace=True)


class ApprovalDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "reject"])
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class RegistrationSubmitSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=20)
    ghana_card = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    business = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    area = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    line = serializers.IntegerField(min_value=1, max_value=6, default=1)
    product_id = serializers.IntegerField(min_value=1)
    daily_amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0, default=0)


class RegistrationDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "decline"])
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class LoanSubmitSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField(min_value=1)
    requested_amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    term_months = serializers.IntegerField(min_value=1, max_value=60, default=1)
    purpose = serializers.CharField(max_length=500)


class LoanDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "decline"])
    approved_amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class ComplaintOpenSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField(min_value=1)
    category = serializers.ChoiceField(choices=Complaint.Category.choices)
    details = serializers.CharField(max_length=2000)


class ComplaintUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Complaint.Status.choices)
    assigned_to_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    resolution_note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
