from rest_framework import serializers

from .models import COINS, NOTES, CashUp


class DenominationCountSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=[("NOTE", "Note"), ("COIN", "Coin")])
    denomination = serializers.DecimalField(max_digits=6, decimal_places=2)
    quantity = serializers.IntegerField(min_value=0, max_value=100_000)

    def validate(self, attrs):
        allowed = NOTES if attrs["kind"] == "NOTE" else COINS
        if attrs["denomination"] not in allowed:
            raise serializers.ValidationError("That denomination is not supported.")
        return attrs


class SaveCashUpSerializer(serializers.Serializer):
    officer_id = serializers.IntegerField(min_value=1)
    counts = DenominationCountSerializer(many=True, max_length=14)
    source = serializers.ChoiceField(choices=CashUp.Source.choices, default=CashUp.Source.MANUAL)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")


class CloseDaySerializer(serializers.Serializer):
    counted_cash = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
