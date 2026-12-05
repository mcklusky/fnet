from django.contrib import admin

from .models import PendingDeposit


@admin.register(PendingDeposit)
class PendingDepositAdmin(admin.ModelAdmin):
    list_display = ("account", "officer", "amount", "status", "created_at", "resolved_at")
    list_filter = ("status", "created_at")
    search_fields = ("account__customer__full_name", "account__account_no", "officer__username")
    readonly_fields = tuple(field.name for field in PendingDeposit._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
