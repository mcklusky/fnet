from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.dashboard import views as dashboard_views
from apps.dashboard.api import daily_report, dashboard_overview
from apps.banking.api import (
    approval_requests,
    complaints_api,
    decide_approval,
    decide_loan_api,
    decide_registration_api,
    loan_applications_api,
    request_transaction_reversal,
    registrations_api,
    teller_account as teller_api_account,
    teller_accounts,
    teller_deposit,
    teller_withdrawal,
    update_complaint_api,
)
from apps.cashup.api import cashups, day_close
from apps.field import views as field_views
from apps.field.api import field_accounts, post_collection
from apps.staff.api import current_user
from apps.staff import views as staff_views
from apps.management import views as mgmt_views
from apps.notifications.views import scheduled_send_sms

admin.site.site_header = "FNET Susu Enterprise — Back Office"
admin.site.site_title = "FNET Back Office"
admin.site.index_title = "Administration"


@api_view(["GET"])
@permission_classes([AllowAny])
def api_health(request):
    """Minimal readiness endpoint for the React client and deployment checks."""
    return Response({"status": "ok", "service": "fnet-api", "api_version": "v1"})

# Back office is for technical administrators only; the CEO and managers use the management portal.
admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser

urlpatterns = [
    path("api/v1/health/", api_health, name="api-health"),
    path("internal/send-sms/", scheduled_send_sms, name="scheduled-send-sms"),
    path("api/v1/auth/me/", current_user, name="api-current-user"),
    path("api/v1/field/accounts/", field_accounts, name="api-field-accounts"),
    path("api/v1/field/collections/", post_collection, name="api-field-collections"),
    path("api/v1/cashups/", cashups, name="api-cashups"),
    path("api/v1/day-close/", day_close, name="api-day-close"),
    path("api/v1/dashboard/overview/", dashboard_overview, name="api-dashboard-overview"),
    path("api/v1/reports/daily/", daily_report, name="api-daily-report"),
    path("api/v1/teller/accounts/", teller_accounts, name="api-teller-accounts"),
    path("api/v1/teller/accounts/<int:account_id>/", teller_api_account, name="api-teller-account"),
    path("api/v1/teller/accounts/<int:account_id>/deposits/", teller_deposit, name="api-teller-deposit"),
    path("api/v1/teller/accounts/<int:account_id>/withdrawals/", teller_withdrawal, name="api-teller-withdrawal"),
    path("api/v1/teller/transactions/<int:transaction_id>/reversals/", request_transaction_reversal,
         name="api-teller-reversal"),
    path("api/v1/approvals/", approval_requests, name="api-approvals"),
    path("api/v1/approvals/<int:approval_id>/decision/", decide_approval, name="api-approval-decision"),
    path("api/v1/registrations/", registrations_api, name="api-registrations"),
    path("api/v1/registrations/<int:registration_id>/decision/", decide_registration_api,
         name="api-registration-decision"),
    path("api/v1/loan-applications/", loan_applications_api, name="api-loan-applications"),
    path("api/v1/loan-applications/<int:application_id>/decision/", decide_loan_api,
         name="api-loan-decision"),
    path("api/v1/complaints/", complaints_api, name="api-complaints"),
    path("api/v1/complaints/<int:complaint_id>/", update_complaint_api, name="api-complaint-update"),
    path("", dashboard_views.home, name="home"),
    path("sw.js", field_views.service_worker, name="service_worker"),
    path("offline/", dashboard_views.offline, name="offline"),
    path("staff/<int:pk>/photo/", staff_views.staff_photo, name="staff_photo"),
    path("profile/photo/", staff_views.profile_photo, name="profile_photo"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password/change/", mgmt_views.PasswordChange.as_view(
        template_name="registration/form_page.html", success_url="/password/change/done/",
        extra_context={"title": "Change password", "button": "Change password",
                       "intro": "Use at least 8 characters. Do not reuse the starting password."}), name="password_change"),
    path("password/change/done/", auth_views.PasswordChangeDoneView.as_view(
        template_name="registration/form_page.html",
        extra_context={"title": "Password changed", "intro": "Your new password is active."}), name="password_change_done"),
    path("password/reset/", auth_views.PasswordResetView.as_view(
        template_name="registration/form_page.html", email_template_name="registration/password_reset_email.txt",
        subject_template_name="registration/password_reset_subject.txt", success_url="/password/reset/sent/",
        extra_context={"title": "Reset password", "button": "Email me a reset link",
                       "intro": "Enter the email on your staff profile. Ask your manager if none is set."}),
         name="password_reset"),
    path("password/reset/sent/", auth_views.PasswordResetDoneView.as_view(
        template_name="registration/form_page.html",
        extra_context={"title": "Check your email", "intro": "If that email is on a staff profile, a reset link is on its way."}),
         name="password_reset_done"),
    path("password/reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="registration/form_page.html", success_url="/password/reset/complete/",
        extra_context={"title": "Choose a new password", "button": "Set password"}), name="password_reset_confirm"),
    path("password/reset/complete/", auth_views.PasswordResetCompleteView.as_view(
        template_name="registration/form_page.html",
        extra_context={"title": "Password set", "intro": "You can now sign in with your new password."}),
         name="password_reset_complete"),
    path("dashboard/", include("apps.dashboard.urls")),
    path("field/", include("apps.field.urls")),
    path("cashup/", include("apps.cashup.urls")),
    path("", include("apps.management.urls")),
    path("", include("apps.banking.urls")),
    path("admin/", admin.site.urls),
]
