from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.banking import services as banking
from apps.banking.models import Account, ApprovalRequest, Customer, CustomerRegistration, Product
from apps.banking.registration_services import decide_registration, submit_registration
from apps.staff.models import User

from . import services
from .models import AuditEvent, BusinessRules


class PortalTestCase(TestCase):
    def setUp(self):
        mk = lambda name, role: User.objects.create_user(name, password="pw-12345678", role=role, first_name=name.title())
        self.officer, self.other = mk("ama", User.Role.OFFICER), mk("kofi", User.Role.OFFICER)
        self.cashier, self.manager, self.manager2 = mk("cash", User.Role.CASHIER), mk("mgr", User.Role.MANAGER), mk("mgr2", User.Role.MANAGER)
        self.ceo = mk("ceo", User.Role.CEO)
        self.susu = Product.objects.create(code="SUSU", name="Susu", kind="SUSU")
        self.cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0240000000",
                                            ghana_card="GHA-123456789-0", officer=self.officer)
        Account.objects.create(account_no="SU1", customer=self.cust, product=self.susu, daily_amount=Decimal("20"))
        self.theirs = Customer.objects.create(customer_no="C2", full_name="Yaw Boateng", phone="0240000001", officer=self.other)


class StaffTests(PortalTestCase):
    def staff(self, actor, **kw):
        data = {"first_name": "Esi", "username": "esi", "role": User.Role.OFFICER, **kw}
        return services.create_staff(actor=actor, data=data)

    def test_manager_cannot_add_manager_or_ceo(self):
        for role in (User.Role.MANAGER, User.Role.CEO):
            with self.assertRaises(ValidationError):
                self.staff(self.manager, role=role, username=f"x{role.lower()}")

    def test_staff_added_by_manager_wait_for_the_ceo(self):
        user, password, req = self.staff(self.manager)
        self.assertFalse(user.is_active)
        self.assertTrue(user.must_change_password)
        self.assertFalse(self.client.login(username="esi", password=password))
        with self.assertRaises(ValidationError):  # managers cannot approve staff, even other managers' requests
            banking.decide(request=req, checker=self.manager2, approve=True)
        banking.decide(request=req, checker=self.ceo, approve=True)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertNotIn(req.kind, ApprovalRequest.MONEY_KINDS)  # does not block day close

    def test_ceo_adds_active_staff(self):
        user, _, req = self.staff(self.ceo, role=User.Role.MANAGER)
        self.assertTrue(user.is_active)
        self.assertIsNone(req)

    def test_only_ceo_sets_commission(self):
        with self.assertRaises(ValidationError):
            self.staff(self.manager, commission_rate="5")

    def test_no_self_role_change_and_no_editing_managers(self):
        with self.assertRaises(ValidationError):
            services.update_staff(actor=self.manager, user=self.manager, data={"first_name": "M", "role": User.Role.CEO})
        with self.assertRaises(ValidationError):
            services.update_staff(actor=self.manager, user=self.manager2, data={"first_name": "M2", "role": User.Role.MANAGER})
        with self.assertRaises(ValidationError):  # cannot promote a field banker to manager
            services.update_staff(actor=self.manager, user=self.officer, data={"first_name": "Ama", "role": User.Role.MANAGER})

    def test_reset_forces_password_change(self):
        password = services.reset_staff_password(actor=self.manager, user=self.officer)
        self.assertTrue(self.client.login(username="ama", password=password))
        r = self.client.get(reverse("field_home"))
        self.assertRedirects(r, reverse("password_change"), fetch_redirect_response=False)
        r = self.client.post(reverse("password_change"), {"old_password": password, "new_password1": "Kenkey-and-fish-77",
                                                          "new_password2": "Kenkey-and-fish-77"})
        self.officer.refresh_from_db()
        self.assertFalse(self.officer.must_change_password)
        self.assertEqual(self.client.get(reverse("field_home")).status_code, 200)

    def test_staff_never_deleted_only_deactivated(self):
        services.set_staff_active(actor=self.manager, user=self.officer, active=False)
        self.officer.refresh_from_db()
        self.assertFalse(self.officer.is_active)
        with self.assertRaises(ValidationError):
            services.set_staff_active(actor=self.manager, user=self.manager, active=False)


class CustomerChangeTests(PortalTestCase):
    def ask(self, actor=None, **data):
        return services.request_customer_change(actor=actor or self.cashier, customer=self.cust,
                                                data=data or {"phone": "0551234567"}, reason="New phone, seen in person")

    def test_pending_change_does_not_touch_the_record(self):
        req = self.ask()
        self.cust.refresh_from_db()
        self.assertEqual(self.cust.phone, "0240000000")
        self.assertEqual(req.changes[0][1:], ("0240000000", "0551234567"))
        with self.assertRaises(ValidationError):  # one pending change at a time
            self.ask()

    def test_approve_applies_and_reject_leaves_unchanged(self):
        req = self.ask()
        banking.decide(request=req, checker=self.ceo, approve=False)
        self.cust.refresh_from_db()
        self.assertEqual(self.cust.phone, "0240000000")
        req = self.ask(full_name="Akosua Mensah Owusu", officer=str(self.other.pk))
        banking.decide(request=req, checker=self.ceo, approve=True)
        self.cust.refresh_from_db()
        self.assertEqual((self.cust.full_name, self.cust.officer_id), ("Akosua Mensah Owusu", self.other.pk))
        with self.assertRaises(ValidationError):  # no double decision
            banking.decide(request=req, checker=self.ceo, approve=True)

    def test_ceo_only_by_default_and_maker_never_decides(self):
        req = self.ask(actor=self.manager)
        with self.assertRaises(ValidationError):
            banking.decide(request=req, checker=self.manager2, approve=True)
        BusinessRules.objects.filter(pk=BusinessRules.get().pk).update(customer_edit_checker="MANAGER")
        with self.assertRaises(ValidationError):
            banking.decide(request=req, checker=self.manager, approve=True)
        banking.decide(request=req, checker=self.manager2, approve=True)

    def test_ids_masked_and_duplicates_refused(self):
        self.theirs.ghana_card = "GHA-999999999-9"
        self.theirs.save()
        with self.assertRaises(ValidationError):
            self.ask(ghana_card="GHA-999999999-9")
        req = self.ask(ghana_card="GHA-111111111-1")
        self.assertNotIn("111111111", str(req.changes))
        with self.assertRaises(ValidationError):  # officers cannot ask
            services.request_customer_change(actor=self.officer, customer=self.cust, data={"phone": "0551234567"}, reason="x")


class RegistrationTests(PortalTestCase):
    def reg(self, **kw):
        data = {"officer": self.officer, "full_name": "Abena Asante", "phone": "0201112222", "product": self.susu,
                "daily_amount": "10", "line": 2, **kw}
        return submit_registration(**data)

    def test_duplicate_id_blocked_and_phone_needs_acceptance(self):
        with self.assertRaises(ValidationError):
            self.reg(ghana_card="gha 123456789 0")
        with self.assertRaises(ValidationError):
            self.reg(phone="+233 24 000 0000")
        r = self.reg(phone="0240000000", accept_phone_duplicate=True)
        self.assertEqual(r.phone, "0240000000")

    def test_cashier_registers_for_officer_and_officer_only_for_self(self):
        r = self.reg(submitted_by=self.cashier)
        self.assertEqual((r.officer, r.maker_id), (self.officer, self.cashier.pk))
        with self.assertRaises(ValidationError):
            self.reg(submitted_by=self.other)

    def test_maker_never_approves_and_ceo_rule(self):
        r = self.reg(submitted_by=self.manager, ghana_card="GHA-222222222-2")
        with self.assertRaises(ValidationError):
            decide_registration(registration=r, checker=self.manager, approve=True)
        BusinessRules.objects.filter(pk=BusinessRules.get().pk).update(registration_checker="CEO")
        with self.assertRaises(ValidationError):
            decide_registration(registration=r, checker=self.manager2, approve=True)
        decide_registration(registration=r, checker=self.ceo, approve=True)
        r.refresh_from_db()
        self.assertEqual(r.status, CustomerRegistration.Status.APPROVED)
        self.assertEqual(r.customer.ghana_card, "GHA-222222222-2")

    def test_live_check_returns_names_only(self):
        self.client.force_login(self.cashier)
        d = self.client.get(reverse("registration_check"), {"id": "GHA-123456789-0", "phone": "024 000 0000"}).json()
        self.assertTrue(d["id"] and d["phone"])
        self.assertNotIn("123456789", str(d))


class AccessAndAuditTests(PortalTestCase):
    def test_audit_rows_are_immutable(self):
        e = services.audit(self.ceo, "test", "Something happened")
        with self.assertRaises(ValidationError):
            e.save()
        with self.assertRaises(ValidationError):
            e.delete()
        self.assertEqual(AuditEvent.objects.count(), 1)

    def test_roles_are_blocked_on_the_backend(self):
        ceo_only = [reverse("audit_log"), reverse("mgmt_settings")]
        management = [reverse("staff_list"), reverse("staff_new"), reverse("oversight")]
        for user, blocked in ((self.officer, ceo_only + management), (self.cashier, ceo_only + management),
                              (self.manager, ceo_only)):
            self.client.force_login(user)
            for url in blocked:
                self.assertIn(self.client.get(url).status_code, (302, 403), (user.username, url))
        self.client.force_login(self.ceo)
        for url in ceo_only + management + [reverse("customer_list"), reverse("register_customer")]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_officer_sees_only_own_customers(self):
        self.client.force_login(self.officer)
        r = self.client.get(reverse("customer_list"))
        self.assertContains(r, "Akosua Mensah")
        self.assertNotContains(r, "Yaw Boateng")
        self.assertNotContains(r, "123456789")  # masked
        self.assertEqual(self.client.get(reverse("customer_detail", args=[self.theirs.pk])).status_code, 404)

    def test_back_office_is_for_superusers_only(self):
        self.ceo.is_staff = True
        self.ceo.save()
        self.client.force_login(self.ceo)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_settings_change_is_audited(self):
        services.update_rules(actor=self.ceo, data={"registration_checker": "CEO", "quick_amounts": "5, 10, x, 20"})
        rules = BusinessRules.get()
        self.assertEqual((rules.registration_checker, rules.quick_amount_list), ("CEO", [5, 10, 20]))
        self.assertTrue(AuditEvent.objects.filter(action="rules_change").exists())
        with self.assertRaises(ValidationError):
            services.update_rules(actor=self.manager, data={})


class ElectronicPaymentTests(PortalTestCase):
    def test_momo_reference_is_kept_but_never_verified(self):
        acc = self.cust.accounts.first()
        t = banking.record_collection(account=acc, officer=self.officer, amount="20", method="MOMO", reference="48291<script>")
        self.assertIn("ref 48291script", t.note)
        self.assertIn("not verified", t.note)
        c = banking.record_collection(account=acc, officer=self.officer, amount="20", method="CASH", reference="ignored")
        self.assertEqual(c.note, "")
