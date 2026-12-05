from django.contrib import admin

from .models import CashUp, DenominationCount


class CountInline(admin.TabularInline):
    model = DenominationCount
    extra = 0
    readonly_fields = ("kind", "denomination", "quantity")
    can_delete = False


@admin.register(CashUp)
class CashUpAdmin(admin.ModelAdmin):
    list_display = ("business_date", "officer", "expected_cash", "counted_cash", "difference", "status", "source")
    list_filter = ("business_date", "status", "source")
    inlines = [CountInline]
    readonly_fields = ("officer", "business_date", "expected_cash", "counted_cash", "difference", "status",
                       "source", "counted_by", "created_at")
