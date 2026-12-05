from django.urls import path

from . import views

urlpatterns = [
    path("chat/", views.team_chat, name="team_chat"),
    path("chat/updates/", views.team_chat_updates, name="team_chat_updates"),
    path("chat/send/", views.team_chat_send, name="team_chat_send"),
    path("profile/", views.profile, name="profile"),
    path("alerts/summary/", views.alerts_summary, name="alerts_summary"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),
    path("customers/<int:pk>/statement/", views.customer_statement, name="customer_statement"),
    path("complaints/", views.complaints, name="complaints"),
    path("loans/", views.loans, name="loans"),
    path("commissions/", views.commissions, name="commissions"),
    path("registrations/", views.registrations, name="registrations"),
    path("teller/", views.teller, name="teller"),
    path("teller/<int:account_id>/", views.teller_account, name="teller_account"),
    path("teller/receipt/<int:txn_id>/", views.teller_receipt, name="teller_receipt"),
    path("cash/", views.cash_report, name="cash_report"),
    path("reports/tracker/", views.tracker, name="tracker"),
    path("approvals/", views.approvals, name="approvals"),
    path("day-close/", views.day_close, name="day_close"),
]
