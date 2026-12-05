from django.apps import AppConfig


class ManagementConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.management"
    verbose_name = "Management portal"

    def ready(self):
        from . import signals  # noqa: F401  login audit
