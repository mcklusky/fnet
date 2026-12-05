from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Team, User


@admin.register(User)
class FnetUserAdmin(UserAdmin):
    list_display = ("username", "display_name", "role", "rank", "team", "phone", "is_active")
    list_filter = ("role", "rank", "team", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("FNET", {"fields": ("role", "rank", "title", "phone", "team", "tracker_name", "commission_rate")}),
    )


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "areas")
