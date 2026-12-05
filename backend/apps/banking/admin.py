from django.contrib import admin

from .models import Account, ApprovalRequest, CashMovement, Complaint, Customer, CustomerRegistration, DayClose, LoanApplication, Product, Transaction


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "kind", "registration_fee")


class AccountInline(admin.TabularInline):
    model = Account
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("customer_no", "full_name", "phone", "area", "line", "officer")
    list_filter = ("officer", "line")
    search_fields = ("full_name", "phone", "customer_no", "ghana_card")
    inlines = [AccountInline]


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("account_no", "customer", "product", "daily_amount")
    search_fields = ("account_no", "customer__full_name")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    """Read-only: money records are never edited or deleted here."""

    list_display = ("created_at", "kind", "method", "amount", "account", "officer", "business_date")
    list_filter = ("kind", "method", "business_date", "officer")
    search_fields = ("account__account_no", "account__customer__full_name")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyAdmin(admin.ModelAdmin):
    """Created only through the app's services, so the maker-checker and day-lock rules always apply."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ApprovalRequest)
class ApprovalRequestAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "kind", "status", "amount", "maker", "checker", "decided_at")
    list_filter = ("kind", "status", "business_date")


@admin.register(DayClose)
class DayCloseAdmin(ReadOnlyAdmin):
    list_display = ("business_date", "locked", "closed_by", "closed_at", "total_collected", "cash_collected")


@admin.register(CashMovement)
class CashMovementAdmin(ReadOnlyAdmin):
    list_display = ("business_date", "kind", "amount", "reference", "made_by", "created_at")
    list_filter = ("kind", "business_date")


@admin.register(Complaint)
class ComplaintAdmin(ReadOnlyAdmin):
    list_display = ("opened_at", "customer", "category", "status", "assigned_to", "opened_by", "resolved_at")
    list_filter = ("category", "status", "opened_at")
    search_fields = ("customer__full_name", "customer__customer_no", "details")


@admin.register(LoanApplication)
class LoanApplicationAdmin(ReadOnlyAdmin):
    list_display = ("submitted_at", "customer", "requested_amount", "term_months", "status", "submitted_by", "decided_by")
    list_filter = ("status", "submitted_at")
    search_fields = ("customer__full_name", "customer__customer_no", "purpose")


@admin.register(CustomerRegistration)
class CustomerRegistrationAdmin(ReadOnlyAdmin):
    list_display = ("submitted_at", "full_name", "phone", "product", "status", "officer", "decided_by")
    list_filter = ("status", "product", "submitted_at")
    search_fields = ("full_name", "phone", "ghana_card", "officer__username")
