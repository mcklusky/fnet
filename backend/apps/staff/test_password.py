import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from apps.staff.models import User


class PasswordTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ama", email="ama@example.com", password="start-pass-1",
                                             role=User.Role.OFFICER, first_name="Ama")

    def test_change_password(self):
        self.client.login(username="ama", password="start-pass-1")
        self.assertContains(self.client.get(reverse("profile")), reverse("password_change"))
        res = self.client.post(reverse("password_change"), {
            "old_password": "start-pass-1", "new_password1": "Lashibi-2026!", "new_password2": "Lashibi-2026!"})
        self.assertRedirects(res, reverse("password_change_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Lashibi-2026!"))

    def test_reset_by_email(self):
        self.assertContains(self.client.get(reverse("login")), reverse("password_reset"))
        self.client.post(reverse("password_reset"), {"email": "ama@example.com"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "FNET Susu: reset your password")
        link = re.search(r"https?://[^/]+(/password/reset/\S+/)", mail.outbox[0].body).group(1)
        form_url = self.client.get(link).url  # Django swaps the token for a session marker
        res = self.client.post(form_url, {"new_password1": "Lashibi-2026!", "new_password2": "Lashibi-2026!"})
        self.assertRedirects(res, reverse("password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Lashibi-2026!"))

    def test_unknown_email_sends_nothing(self):
        self.client.post(reverse("password_reset"), {"email": "nobody@example.com"})
        self.assertEqual(len(mail.outbox), 0)
