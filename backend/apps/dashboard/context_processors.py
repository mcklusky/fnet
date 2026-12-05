from django.conf import settings

PAGE_NAMES = {
    "dashboard": "Overview", "field_home": "My route", "field_record": "Record payment", "field_receipt": "Receipt",
    "field_offline_pay": "Record payment", "cashup_list": "Cash-up", "cashup_detail": "Cash-up", "teller": "Teller",
    "teller_account": "Teller", "teller_receipt": "Receipt", "cash_report": "Cash position", "approvals": "Approvals",
    "day_close": "Day close", "registrations": "New customer", "complaints": "Complaints", "loans": "Loan applications",
    "commissions": "Commission", "customer_detail": "Customer", "customer_statement": "Statement",
    "tracker": "S&L Daily Tracker", "team_chat": "Team chat", "profile": "My profile",
    "password_change": "Change password", "password_change_done": "Change password",
    "staff_list": "Staff", "staff_new": "Add staff", "staff_edit": "Edit staff", "customer_list": "Customers",
    "register_customer": "Register customer", "audit_log": "Audit log", "mgmt_settings": "Settings",
    "oversight": "Oversight",
}


def brand(request):
    match = getattr(request, "resolver_match", None)
    return {"BRAND": settings.FNET, "PAGE_NAME": PAGE_NAMES.get(match.url_name if match else "", "Operations")}
