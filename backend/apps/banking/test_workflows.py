import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.field.models import PendingDeposit
from apps.field.services import cancel_promise, fulfil_promise, record_promise
from apps.staff.models import User

from . import services
from .complaint_services import open_complaint
from .loan_services import decide_application, submit_application
from .models import Account, Complaint, Customer, CustomerRegistration, LoanApplication, Product, Transaction
from .registration_services import decide_registration, submit_registration


class WorkflowTestCase(TestCase):
    def setUp(self):
        mk = lambda name, role: User.objects.create_user(name, password="x", role=role)
        self.officer, self.other = mk("ama", User.Role.OFFICER), mk("kofi", User.Role.OFFICER)
        self.cashier, self.manager, self.ceo = mk("cash", User.Role.CASHIER), mk("mgr", User.Role.MANAGER), mk("ceo", User.Role.CEO)
        self.susu = Product.objects.create(code="SUSU", name="Susu", kind="SUSU")
        self.cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0240000000",
                                            officer=self.officer)
        self.account = Account.objects.create(account_no="SU1", customer=self.cust, product=self.susu,
                                              daily_amount=Decimal("20"))
        self.others = Account.objects.create(account_no="SU2", product=self.susu, customer=Customer.objects.create(
            customer_no="C2", full_name="Yaw Boateng", phone="0240000001", officer=self.other))


class PromiseTests(WorkflowTestCase):
    def test_promise_never_touches_the_balance_until_paid(self):
        p = record_promise(account=self.account, officer=self.officer, amount="20")
        self.assertEqual(self.account.balance, 0)
        fulfil_promise(pending=p, officer=self.officer, method="CASH")
        self.assertEqual(self.account.balance, Decimal("20"))
        with self.assertRaises(ValidationError):  # paying twice must not post twice
            fulfil_promise(pending=p, officer=self.officer, method="CASH")
        self.assertEqual(Transaction.objects.count(), 1)

    def test_same_client_ref_saves_one_promise(self):
        p = record_promise(account=self.account, officer=self.officer, amount="20", client_ref=uuid.uuid4())
        self.assertEqual(record_promise(account=self.account, officer=self.officer, amount="20",
                                        client_ref=p.client_ref), p)
        self.assertEqual(PendingDeposit.objects.count(), 1)


    def test_only_own_customers_and_valid_amounts(self):
        for bad in (dict(account=self.others, amount="20"), dict(account=self.account, amount="0")):
            with self.assertRaises(ValidationError):
                record_promise(officer=self.officer, **bad)
        p = record_promise(account=self.account, officer=self.officer, amount="20")
        for fn in (lambda: fulfil_promise(pending=p, officer=self.other, method="CASH"),
                   lambda: cancel_promise(pending=p, officer=self.other)):
            with self.assertRaises(ValidationError):
                fn()

    def test_cancelled_promise_cannot_be_paid(self):
        p = record_promise(account=self.account, officer=self.officer, amount="20")
        cancel_promise(pending=p, officer=self.officer)
        with self.assertRaises(ValidationError):
            fulfil_promise(pending=p, officer=self.officer, method="CASH")
        self.assertFalse(Transaction.objects.exists())

    def test_closed_day_refuses_payment_and_keeps_promise_open(self):
        p = record_promise(account=self.account, officer=self.officer, amount="20")
        services.close_day(day=timezone.localdate(), user=self.manager, counted_cash="0")
        with self.assertRaises(ValidationError):
            fulfil_promise(pending=p, officer=self.officer, method="CASH")
        p.refresh_from_db()
        self.assertEqual(p.status, PendingDeposit.Status.OPEN)


class RegistrationLoanComplaintTests(WorkflowTestCase):
    def test_registration_creates_account_only_when_approved(self):
        reg = submit_registration(officer=self.officer, full_name="Efua Ansah", phone="0241111111",
                                  product=self.susu, daily_amount="15")
        self.assertFalse(Customer.objects.filter(full_name="Efua Ansah").exists())
        with self.assertRaises(ValidationError):
            decide_registration(registration=reg, checker=self.cashier, approve=True)
        reg = decide_registration(registration=reg, checker=self.manager, approve=True)
        self.assertEqual(reg.customer.officer, self.officer)
        self.assertEqual(reg.customer.accounts.get().daily_amount, Decimal("15"))
        with self.assertRaises(ValidationError):
            decide_registration(registration=reg, checker=self.ceo, approve=True)
        self.assertEqual(Customer.objects.filter(full_name="Efua Ansah").count(), 1)

    def test_registration_validation(self):
        for bad in (dict(full_name=""), dict(phone=""), dict(line=9), dict(daily_amount="-1")):
            kw = dict(officer=self.officer, full_name="X", phone="1", product=self.susu, daily_amount="5")
            kw.update(bad)
            with self.assertRaises(ValidationError):
                submit_registration(**kw)
        with self.assertRaises(ValidationError):
            submit_registration(officer=self.cashier, full_name="X", phone="1", product=self.susu)

    def test_loan_maker_checker(self):
        app = submit_application(customer=self.cust, requested_amount="500", term_months=6, purpose="Stock",
                                 submitted_by=self.manager)
        with self.assertRaises(ValidationError):  # cannot decide your own
            decide_application(application=app, checker=self.manager, approve=True)
        with self.assertRaises(ValidationError):  # cannot approve more than asked
            decide_application(application=app, checker=self.ceo, approve=True, approved_amount="600")
        app = decide_application(application=app, checker=self.ceo, approve=True, approved_amount="400")
        self.assertEqual((app.status, app.approved_amount), (LoanApplication.Status.APPROVED, Decimal("400")))
        with self.assertRaises(ValidationError):
            submit_application(customer=self.cust, requested_amount="500", term_months=0, purpose="x",
                               submitted_by=self.cashier)

    def test_officer_complaints_only_for_own_customers(self):
        open_complaint(customer=self.cust, category="OTHER", details="Late visit", opened_by=self.officer)
        with self.assertRaises(ValidationError):
            open_complaint(customer=self.others.customer, category="OTHER", details="x", opened_by=self.officer)
        Complaint.objects.create(customer=self.others.customer, details="Hidden", opened_by=self.other)
        self.client.login(username="ama", password="x")
        page = self.client.get(reverse("complaints"))
        self.assertContains(page, "Late visit")
        self.assertNotContains(page, "Hidden")


class PageTests(WorkflowTestCase):
    def test_every_page_renders_for_its_roles(self):
        record_promise(account=self.account, officer=self.officer, amount="20")
        services.record_collection(account=self.account, officer=self.officer, amount="20", method="CASH")
        pages = {
            "ama": [reverse("field_home"), reverse("field_record", args=[self.account.pk]), reverse("complaints"),
                    reverse("registrations"), reverse("customer_statement", args=[self.cust.pk])],
            "mgr": [reverse("dashboard"), reverse("loans"), reverse("commissions"), reverse("commissions") + "?month=bad",
                    reverse("registrations"), reverse("complaints"), reverse("approvals"), reverse("day_close"),
                    reverse("cash_report"), reverse("customer_detail", args=[self.cust.pk]),
                    reverse("customer_statement", args=[self.cust.pk]) + "?account=abc&from=2026-01-01",
                    reverse("customer_statement", args=[self.cust.pk]) + "?format=xlsx"],
        }
        for user, urls in pages.items():
            self.client.login(username=user, password="x")
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 200, f"{user} {url}")

    def test_officer_cannot_open_back_office_pages_or_other_statements(self):
        self.client.login(username="ama", password="x")
        self.assertEqual(self.client.get(reverse("customer_statement", args=[self.others.customer.pk])).status_code, 404)
        for name in ("loans", "commissions", "approvals"):
            self.assertNotEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_statement_running_balance(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        services.record_collection(account=self.account, officer=self.officer, amount="20", method="CASH",
                                   collected_on=yesterday)
        services.record_collection(account=self.account, officer=self.officer, amount="30", method="CASH")
        self.client.login(username="mgr", password="x")
        page = self.client.get(reverse("customer_statement", args=[self.cust.pk]) + f"?from={timezone.localdate()}")
        self.assertEqual((page.context["opening"], page.context["closing"]), (Decimal("20"), Decimal("50")))
