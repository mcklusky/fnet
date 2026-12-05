from django.urls import path

from . import views

urlpatterns = [
    path("staff/", views.staff_list, name="staff_list"),
    path("staff/new/", views.staff_form, name="staff_new"),
    path("staff/<int:pk>/edit/", views.staff_form, name="staff_edit"),
    path("staff/<int:pk>/action/", views.staff_action, name="staff_action"),
    path("customers/", views.customer_list, name="customer_list"),
    path("customers/<int:pk>/change/", views.customer_change, name="customer_change"),
    path("registrations/new/", views.register_customer, name="register_customer"),
    path("registrations/check/", views.registration_check, name="registration_check"),
    path("audit/", views.audit_log, name="audit_log"),
    path("settings/", views.settings_view, name="mgmt_settings"),
    path("oversight/", views.oversight, name="oversight"),
]
