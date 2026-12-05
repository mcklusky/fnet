from django.test import TestCase
from django.urls import reverse

from apps.staff.models import User


class HomeRedirectTests(TestCase):
    def test_each_role_lands_on_a_page_it_can_open(self):
        for role in User.Role.values:
            user = User.objects.create_user(username=f"u-{role}", password="x" * 12, role=role)
            self.client.force_login(user)
            r = self.client.get(reverse("home"), follow=True)
            self.assertEqual(r.status_code, 200, role)
            self.assertNotIn("/login/", r.redirect_chain[-1][0], role)
