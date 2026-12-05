from django.contrib import admin

from .models import ImportedDailyTotal


@admin.register(ImportedDailyTotal)
class ImportedDailyTotalAdmin(admin.ModelAdmin):
    list_display = ("date", "tracker_name", "officer", "amount")
    list_filter = ("date", "tracker_name")
