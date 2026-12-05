import io
import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.banking import services
from apps.banking.models import Account, ApprovalRequest, CashMovement, Customer, Product, Transaction
from apps.banking.services import officer_day_totals, record_collection
from apps.cashup.models import CashUp
from apps.cashup.services import save_cashup
from apps.staff.models import User


class MoneyRulesTests(TestCase):
    def setUp(self):
        self.officer = User.objects.create_user("ama", password="x", role=User.Role.OFFICER)
        self.other = User.objects.create_user("kofi", password="x", role=User.Role.OFFICER)
        self.cashier = User.objects.create_user("cash", password="x", role=User.Role.CASHIER)
        susu = Product.objects.create(code="SUSU", name="Susu", kind="SUSU")
        cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0240000000",
                                       officer=self.officer)
        self.account = Account.objects.create(account_no="A1", customer=cust, product=susu,
                                              daily_amount=Decimal("20"))

    def test_collection_updates_balance(self):
        record_collection(account=self.account, officer=self.officer, amount="20", method="CASH")
        record_collection(account=self.account, officer=self.officer, amount="10.50", method="MOMO")
        self.assertEqual(self.account.balance, Decimal("30.50"))

    def test_transactions_cannot_be_edited_or_deleted(self):
        txn = record_collection(account=self.account, officer=self.officer, amount="20", method="CASH")
        txn.amount = Decimal("2000")
        with self.assertRaises(ValidationError):
            txn.save()
        with self.assertRaises(ValidationError):
            txn.delete()

    def test_offline_resync_does_not_double_post(self):
        ref = uuid.uuid4()
        record_collection(account=self.account, officer=self.officer, amount="20", method="CASH", client_ref=ref)
        record_collection(account=self.account, officer=self.officer, amount="20", method="CASH", client_ref=ref)
        self.assertEqual(Transaction.objects.count(), 1)

    def test_officer_cannot_collect_for_another_officers_customer(self):
        with self.assertRaises(ValidationError):
            record_collection(account=self.account, officer=self.other, amount="20", method="CASH")

    def test_bad_amounts_rejected(self):
        for bad in ("0", "-5", "abc", "1000000"):
            with self.assertRaises(ValidationError):
                record_collection(account=self.account, officer=self.officer, amount=bad, method="CASH")

    def test_officer_cannot_open_another_officers_customer_page(self):
        self.client.login(username="kofi", password="x")
        res = self.client.get(reverse("customer_detail", args=[self.account.customer.pk]))
        self.assertEqual(res.status_code, 404)

    def test_cashup_balanced_and_short(self):
        record_collection(account=self.account, officer=self.officer, amount="20", method="CASH")
        record_collection(account=self.account, officer=self.officer, amount="50", method="MOMO")
        self.assertEqual(officer_day_totals(self.officer, self.account.opened)["cash"], Decimal("20"))
        self.client.login(username="cash", password="x")
        url = reverse("cashup_detail", args=[self.officer.pk])
        # short without a reason is refused
        self.client.post(url, {"NOTE_10": "1"})
        self.assertFalse(CashUp.objects.exists())
        # balanced is saved
        self.client.post(url, {"NOTE_20": "1"})
        cu = CashUp.objects.get()
        self.assertEqual(cu.status, CashUp.Status.BALANCED)
        self.assertEqual(cu.difference, Decimal("0"))
        self.assertFalse(ApprovalRequest.objects.exists())

    def test_short_cashup_goes_to_approval(self):
        record_collection(account=self.account, officer=self.officer, amount="20", method="CASH")
        self.client.login(username="cash", password="x")
        self.client.post(reverse("cashup_detail", args=[self.officer.pk]), {"NOTE_10": "1", "reason": "10 missing"})
        req = ApprovalRequest.objects.get()
        self.assertEqual((req.kind, req.amount, req.cashup.status), ("CASH_DIFF", Decimal("-10"), "SHORT"))


class LedgerTestCase(TestCase):
    """Staff, one customer with a savings and a susu account."""

    def setUp(self):
        self.officer = User.objects.create_user("ama", password="x", role=User.Role.OFFICER)
        self.teller = User.objects.create_user("cash", password="x", role=User.Role.CASHIER)
        self.manager = User.objects.create_user("mgr", password="x", role=User.Role.MANAGER)
        self.ceo = User.objects.create_user("ceo", password="x", role=User.Role.CEO)
        cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0240000000",
                                       officer=self.officer)
        savings = Product.objects.create(code="OBOAFO", name="Oboafo", kind="SAVINGS")
        susu = Product.objects.create(code="SUSU", name="Susu", kind="SUSU")
        self.savings = Account.objects.create(account_no="SV1", customer=cust, product=savings)
        self.susu = Account.objects.create(account_no="SU1", customer=cust, product=susu)
        self.today = timezone.localdate()

    def deposit(self, amount, **kw):
        return services.counter_deposit(account=self.savings, teller=self.teller, amount=amount, **kw)


class TellerApprovalsDayCloseTests(LedgerTestCase):
    """Phase 2 money rules: counter, maker-checker, reversals, Day Close, cash cap."""

    # ---- counter
    def test_counter_deposit_is_idempotent(self):
        ref = uuid.uuid4()
        self.deposit("500", client_ref=ref)
        self.deposit("500", client_ref=ref)
        self.assertEqual(self.savings.balance, Decimal("500"))

    def test_small_withdrawal_posts_at_once(self):
        self.deposit("500")
        txn = services.request_withdrawal(account=self.savings, teller=self.teller, amount="200")
        self.assertIsInstance(txn, Transaction)
        self.assertEqual(self.savings.balance, Decimal("300"))

    def test_withdrawal_offline_duplicate_does_not_double_pay(self):
        self.deposit("500")
        ref = uuid.uuid4()
        for _ in range(2):
            services.request_withdrawal(account=self.savings, teller=self.teller, amount="200", client_ref=ref)
        self.assertEqual(self.savings.balance, Decimal("300"))

    def test_withdrawal_over_balance_and_from_susu_refused(self):
        self.deposit("100")
        with self.assertRaises(ValidationError):
            services.request_withdrawal(account=self.savings, teller=self.teller, amount="100.01")
        services.counter_deposit(account=self.susu, teller=self.teller, amount="100")
        with self.assertRaises(ValidationError):
            services.request_withdrawal(account=self.susu, teller=self.teller, amount="10")

    @override_settings(FNET={**settings.FNET, "APPROVAL_LIMIT": 1000})
    def test_large_withdrawal_waits_for_a_manager(self):
        self.deposit("5000")
        req = services.request_withdrawal(account=self.savings, teller=self.teller, amount="1500")
        self.assertIsInstance(req, ApprovalRequest)
        self.assertEqual(self.savings.balance, Decimal("5000"))  # nothing paid yet
        with self.assertRaises(ValidationError):  # a cashier is not a checker
            services.decide(request=req, checker=self.teller, approve=True)
        services.decide(request=req, checker=self.manager, approve=True)
        self.assertEqual(self.savings.balance, Decimal("3500"))
        with self.assertRaises(ValidationError):  # no double approval
            services.decide(request=req, checker=self.ceo, approve=True)
        self.assertEqual(self.savings.balance, Decimal("3500"))

    def test_checker_cannot_be_maker(self):
        txn = self.deposit("50")
        req = services.request_reversal(txn=txn, maker=self.manager, reason="Typed wrong amount")
        with self.assertRaises(ValidationError):
            services.decide(request=req, checker=self.manager, approve=True)
        services.decide(request=req, checker=self.ceo, approve=True)
        self.assertEqual(self.savings.balance, Decimal("0"))

    @override_settings(FNET={**settings.FNET, "APPROVAL_LIMIT": 1000})
    def test_approval_rechecks_balance(self):
        self.deposit("2000")
        req = services.request_withdrawal(account=self.savings, teller=self.teller, amount="1500")
        services.request_withdrawal(account=self.savings, teller=self.teller, amount="800")
        with self.assertRaises(ValidationError):
            services.decide(request=req, checker=self.manager, approve=True)
        self.assertEqual(self.savings.balance, Decimal("1200"))

    # ---- reversals
    def test_reversal_needs_approval_and_keeps_the_original(self):
        txn = record_collection(account=self.susu, officer=self.officer, amount="200", method="CASH")
        req = services.request_reversal(txn=txn, maker=self.teller, reason="Customer paid 20, not 200")
        self.assertEqual(self.susu.balance, Decimal("200"))
        req = services.decide(request=req, checker=self.manager, approve=True)
        self.assertEqual(self.susu.balance, Decimal("0"))
        self.assertTrue(Transaction.objects.filter(pk=txn.pk, amount=Decimal("200")).exists())
        self.assertEqual(req.result.reverses, txn)
        # the officer's expected cash for the cash-up drops too
        self.assertEqual(officer_day_totals(self.officer, self.today)["cash"], Decimal("0"))

    def test_rejected_reversal_posts_nothing(self):
        txn = self.deposit("50")
        req = services.request_reversal(txn=txn, maker=self.teller, reason="oops")
        services.decide(request=req, checker=self.manager, approve=False)
        self.assertEqual(self.savings.balance, Decimal("50"))

    def test_cannot_reverse_twice_or_reverse_a_reversal(self):
        txn = self.deposit("50")
        with self.assertRaises(ValidationError):
            services.request_reversal(txn=txn, maker=self.teller, reason="  ")
        req = services.request_reversal(txn=txn, maker=self.teller, reason="wrong account")
        with self.assertRaises(ValidationError):  # already waiting
            services.request_reversal(txn=txn, maker=self.teller, reason="again")
        req = services.decide(request=req, checker=self.manager, approve=True)
        with self.assertRaises(ValidationError):
            services.request_reversal(txn=txn, maker=self.teller, reason="again")
        with self.assertRaises(ValidationError):
            services.request_reversal(txn=req.result, maker=self.teller, reason="undo")

    # ---- Day Close
    def test_day_close_waits_for_cashups_and_approvals(self):
        record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        self.assertEqual(len(services.day_close_blockers(self.today)), 1)
        with self.assertRaises(ValidationError):
            services.close_day(day=self.today, user=self.manager, counted_cash="10")
        save_cashup(officer=self.officer, day=self.today, counts=[("NOTE", Decimal("10"), 1)],
                    counted_by=self.teller, reason="10 short")
        self.assertEqual(services.day_close_blockers(self.today), ["1 approval still waiting."])
        services.decide(request=ApprovalRequest.objects.get(), checker=self.manager, approve=True)
        with self.assertRaises(ValidationError):  # cashiers cannot close
            services.close_day(day=self.today, user=self.teller, counted_cash="10")
        closed = services.close_day(day=self.today, user=self.manager, counted_cash="10")
        self.assertTrue(closed.locked)
        self.assertEqual(closed.total_collected, Decimal("20"))

    def test_nothing_posts_to_a_locked_day(self):
        services.close_day(day=self.today, user=self.manager, counted_cash="0")
        with self.assertRaises(ValidationError):
            record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        with self.assertRaises(ValidationError):
            self.deposit("20")
        with self.assertRaises(ValidationError):
            save_cashup(officer=self.officer, day=self.today, counts=[], counted_by=self.teller)
        with self.assertRaises(ValidationError):
            services.close_day(day=self.today, user=self.ceo, counted_cash="0")
        self.assertFalse(Transaction.objects.exists())

    def test_reversal_of_a_closed_day_posts_on_an_open_day(self):
        yesterday = self.today - timedelta(days=1)
        old = Transaction.objects.create(account=self.savings, kind="DEPOSIT", amount=Decimal("80"),
                                         officer=self.teller, created_by=self.teller, business_date=yesterday)
        services.close_day(day=yesterday, user=self.manager, counted_cash="80")
        req = services.request_reversal(txn=old, maker=self.teller, reason="Wrong customer")
        req = services.decide(request=req, checker=self.manager, approve=True)
        self.assertEqual(req.result.business_date, self.today)
        self.assertEqual(self.savings.balance, Decimal("0"))

    # ---- cash cap
    @override_settings(FNET={**settings.FNET, "CASH_CAP": 1000})
    def test_cash_cap_breach_is_detected(self):
        self.deposit("1000")
        self.assertFalse(services.over_cash_cap(self.today))
        self.deposit("0.01")
        self.assertTrue(services.over_cash_cap(self.today))
        self.deposit("500", method="MOMO")  # MoMo is not cash in the office
        self.assertEqual(services.office_cash(self.today), Decimal("1000.01"))

    # ---- access
    def test_officers_cannot_use_teller_approvals_or_day_close(self):
        self.client.login(username="ama", password="x")
        for url in (reverse("teller"), reverse("teller_account", args=[self.savings.pk]),
                    reverse("approvals"), reverse("day_close")):
            self.assertEqual(self.client.get(url).status_code, 302, url)
        self.client.login(username="cash", password="x")
        self.assertEqual(self.client.get(reverse("approvals")).status_code, 302)
        self.assertEqual(self.client.get(reverse("teller_account", args=[self.savings.pk])).status_code, 200)

    def test_pages_render(self):
        txn = self.deposit("50")
        services.request_reversal(txn=txn, maker=self.teller, reason="wrong")
        self.client.login(username="mgr", password="x")
        for url in (reverse("teller") + "?q=Akosua", reverse("teller_account", args=[self.savings.pk]),
                    reverse("approvals"), reverse("day_close"), reverse("dashboard")):
            self.assertEqual(self.client.get(url).status_code, 200, url)


class CashPositionTests(LedgerTestCase):
    """Bank movements, opening/closing cash, Day Close count, daily report, receipts."""

    def bank(self, amount, kind="TO_BANK", **kw):
        return services.record_bank_movement(kind=kind, amount=amount, reference="SLIP1", user=self.teller, **kw)

    def test_bank_deposit_lowers_office_cash_and_is_idempotent(self):
        self.deposit("5000")
        ref = uuid.uuid4()
        self.bank("3000", client_ref=ref)
        self.bank("3000", client_ref=ref)
        self.assertEqual(services.office_cash(self.today), Decimal("2000"))
        self.bank("500", kind="FROM_BANK")
        self.assertEqual(services.office_cash(self.today), Decimal("2500"))

    def test_bank_movement_rules(self):
        self.deposit("100")
        with self.assertRaises(ValidationError):  # more than the office holds
            self.bank("100.01")
        with self.assertRaises(ValidationError):  # slip number required
            services.record_bank_movement(kind="TO_BANK", amount="50", reference=" ", user=self.teller)
        with self.assertRaises(ValidationError):  # field officers cannot
            services.record_bank_movement(kind="TO_BANK", amount="50", reference="S", user=self.officer)
        m = self.bank("50")
        m.amount = Decimal("1")
        with self.assertRaises(ValidationError):
            m.save()
        with self.assertRaises(ValidationError):
            m.delete()

    def test_no_bank_movement_on_a_locked_day(self):
        self.deposit("100")
        services.close_day(day=self.today, user=self.manager, counted_cash="100")
        with self.assertRaises(ValidationError):
            self.bank("50")

    def test_opening_cash_is_last_count_plus_later_days(self):
        d1, d2 = self.today - timedelta(days=2), self.today - timedelta(days=1)
        Transaction.objects.create(account=self.savings, kind="DEPOSIT", amount=Decimal("1000"),
                                   officer=self.teller, created_by=self.teller, business_date=d1)
        services.close_day(day=d1, user=self.manager, counted_cash="990", note="GH¢10 note missing")
        Transaction.objects.create(account=self.savings, kind="DEPOSIT", amount=Decimal("200"),
                                   officer=self.teller, created_by=self.teller, business_date=d2)  # d2 never closed
        self.assertEqual(services.opening_cash(d2), Decimal("990"))  # the count, not what was expected
        self.assertEqual(services.opening_cash(self.today), Decimal("1190"))
        self.deposit("10")
        self.assertEqual(services.office_cash(self.today), Decimal("1200"))

    def test_day_close_records_the_count(self):
        self.deposit("500")
        with self.assertRaises(ValidationError):  # difference without a note
            services.close_day(day=self.today, user=self.manager, counted_cash="480")
        with self.assertRaises(ValidationError):
            services.close_day(day=self.today, user=self.manager, counted_cash="abc")
        closed = services.close_day(day=self.today, user=self.manager, counted_cash="480", note="Recount tomorrow")
        self.assertEqual((closed.expected_cash, closed.counted_cash, closed.difference),
                         (Decimal("500"), Decimal("480"), Decimal("-20")))

    def test_day_report_adds_up(self):
        record_collection(account=self.susu, officer=self.officer, amount="300", method="CASH")
        record_collection(account=self.susu, officer=self.officer, amount="40", method="MOMO")
        save_cashup(officer=self.officer, day=self.today, counts=[("NOTE", Decimal("100"), 3)], counted_by=self.teller)
        self.deposit("1000")
        services.request_withdrawal(account=self.savings, teller=self.teller, amount="200")
        self.bank("900")
        r = services.day_report(self.today)
        self.assertEqual(dict(r["lines"]), {
            "Field cash counted at cash-up": Decimal("300"), "Counter deposits (cash)": Decimal("1000"),
            "Counter withdrawals (cash)": Decimal("-200"), "Taken to the bank": Decimal("-900"),
            "Brought from the bank": Decimal("0")})
        self.assertEqual(r["expected_closing"], Decimal("200"))
        self.assertEqual(r["expected_closing"], services.office_cash(self.today))
        self.assertEqual(r["momo"], Decimal("40"))

    def test_report_page_csv_and_receipts(self):
        self.client.login(username="cash", password="x")
        res = self.client.post(reverse("teller_account", args=[self.savings.pk]),
                               {"action": "deposit", "amount": "250", "method": "CASH", "client_ref": str(uuid.uuid4())})
        txn = Transaction.objects.get(kind="DEPOSIT")
        self.assertRedirects(res, reverse("teller_receipt", args=[txn.pk]))
        self.assertContains(self.client.get(res.url), "GH¢250.00 received")
        self.client.post(reverse("cash_report"), {"kind": "TO_BANK", "amount": "100", "reference": "CAL-77"})
        self.assertEqual(CashMovement.objects.get().reference, "CAL-77")
        self.assertContains(self.client.get(reverse("cash_report")), "CAL-77")
        xlsx_res = self.client.get(reverse("cash_report") + "?format=xlsx")
        self.assertEqual(xlsx_res["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        from openpyxl import load_workbook
        rows = list(load_workbook(io.BytesIO(xlsx_res.content)).active.values)
        closing = next(r[1] for r in rows if r and r[0] == "Expected closing cash")
        self.assertEqual(Decimal(str(closing)), Decimal("150.00"))
        # field officers cannot see the cash report or counter receipts
        self.client.login(username="ama", password="x")
        self.assertEqual(self.client.get(reverse("cash_report")).status_code, 302)
        self.assertEqual(self.client.get(reverse("teller_receipt", args=[txn.pk])).status_code, 302)
