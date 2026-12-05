from django.shortcuts import redirect
from django.urls import reverse

ALLOWED = ("/password/change/", "/logout/", "/static/", "/sw.js")


class PasswordChangeRequired:
    """New staff and anyone whose password was reset must choose their own password first."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (user is not None and user.is_authenticated and getattr(user, "must_change_password", False)
                and not request.path.startswith(ALLOWED) and not request.path.startswith("/api/")):
            return redirect(reverse("password_change"))
        return self.get_response(request)
