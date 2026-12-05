from django.urls import path

from . import views

urlpatterns = [
    path("", views.cashup_list, name="cashup_list"),
    path("<int:officer_id>/", views.cashup_detail, name="cashup_detail"),
]
