from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from .services import audit, client_ip


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    audit(user, "login", f"{user.display_name} signed in", target=f"User {user.username}", ip=client_ip(request))


@receiver(user_login_failed)
def on_login_failed(sender, credentials, request=None, **kwargs):
    name = str(credentials.get("username", ""))[:60]
    audit(None, "login_failed", f"Failed sign-in for “{name}”", target=f"User {name}", ip=client_ip(request))
