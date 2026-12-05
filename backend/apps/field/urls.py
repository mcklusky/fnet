from django.urls import path

from . import views

urlpatterns = [
    path("", views.field_home, name="field_home"),
    path("pay/<int:account_id>/", views.record_payment, name="field_record"),
    path("pending/<int:pending_id>/fulfil/", views.fulfil_pending, name="field_fulfil_pending"),
    path("pending/<int:pending_id>/cancel/", views.cancel_pending, name="field_cancel_pending"),
    path("receipt/<int:txn_id>/", views.receipt, name="field_receipt"),
    path("offline-pay/", views.offline_pay, name="field_offline_pay"),
    path("accounts.json", views.accounts_json, name="field_accounts_json"),
    path("api/collections/", views.api_collect, name="field_api_collect"),
]
