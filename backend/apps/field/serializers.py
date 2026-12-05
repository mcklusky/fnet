from rest_framework import serializers

from apps.banking.models import Transaction


class CollectionPostSerializer(serializers.Serializer):
    account_id = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    method = serializers.ChoiceField(choices=Transaction.Method.choices)
    client_ref = serializers.UUIDField()
    collected_on = serializers.DateField(required=False)
    reference = serializers.CharField(required=False, allow_blank=True, max_length=60)
