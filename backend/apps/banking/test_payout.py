from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.banking import services
from apps.banking.models import Account, ApprovalRequest, Customer, DayClose, Product, Transaction
from apps.staff.models import User


class SusuPayoutTests(TestCase):
    def setUp(self):
        self.officer = User.objects.create_user("ama", password="x", role=User.Role.OFFICER)
        self.teller = User.objects.create_user("cash", password="x", role=User.Role.CASHIER)
        self.manager = User.objects.create_user("mgr", password="x", role=User.Role.MANAGER)
        cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0241234567",
                                       officer=self.officer)
        self.susu = Account.objects.create(account_no="SU1", customer=cust, daily_amount=Decimal("20"),
                                           product=Product.objects.create(code="S", name="Susu", kind="SUSU"))
        self.savings = Account.objects.create(account_no="SV1", customer=cust,
                                              product=Product.objects.create(code="O", name="Oboafo", kind="SAVINGS"))
        for _ in range(5):
            services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")

    def test_approved_payout_posts_commission_and_payout_and_empties_account(self):
        req = services.request_payout(account=self.susu, teller=self.teller)
        self.assertEqual((req.amount, req.payout_commission), (Decimal("100"), Decimal("20")))
        self.assertEqual(self.susu.balance, Decimal("100"))  # nothing posted before approval
        services.decide(request=req, checker=self.manager, approve=True)
        self.assertEqual(self.susu.balance, Decimal("0"))
        kinds = dict(self.susu.transactions.filter(kind__in=["PAYOUT", "COMMISSION"]).values_list("kind", "amount"))
        self.assertEqual(kinds, {"PAYOUT": Decimal("-80"), "COMMISSION": Decimal("-20")})
        req.refresh_from_db()
        self.assertEqual(req.result.kind, Transaction.Kind.PAYOUT)
        self.assertIn("paid out", req.result.sms.body)

    def test_maker_cannot_check_and_only_one_pending(self):
        boss = User.objects.create_user("boss", password="x", role=User.Role.MANAGER)
        req = services.request_payout(account=self.susu, teller=boss)
        with self.assertRaises(ValidationError):
            services.decide(request=req, checker=boss, approve=True)
        with self.assertRaises(ValidationError):
            services.request_payout(account=self.susu, teller=self.teller)

    def test_balance_changed_after_request_blocks_approval(self):
        req = services.request_payout(account=self.susu, teller=self.teller)
        services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        with self.assertRaises(ValidationError):
            services.decide(request=req, checker=self.manager, approve=True)
        self.assertFalse(self.susu.transactions.filter(kind="PAYOUT").exists())

    def test_rejected_payout_posts_nothing(self):
        req = services.request_payout(account=self.susu, teller=self.teller)
        services.decide(request=req, checker=self.manager, approve=False)
        self.assertEqual(self.susu.balance, Decimal("100"))

    def test_rules(self):
        with self.assertRaises(ValidationError):  # savings use withdrawals
            services.request_payout(account=self.savings, teller=self.teller)
        with self.assertRaises(ValidationError):  # field officers cannot request
            services.request_payout(account=self.susu, teller=self.officer)
        DayClose.objects.create(business_date=timezone.localdate(), closed_by=self.manager)
        with self.assertRaises(ValidationError):  # locked day
            services.request_payout(account=self.susu, teller=self.teller)

    def test_idempotent_on_client_ref(self):
        import uuid
        ref = uuid.uuid4()
        a = services.request_payout(account=self.susu, teller=self.teller, client_ref=ref)
        b = services.request_payout(account=self.susu, teller=self.teller, client_ref=ref)
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(ApprovalRequest.objects.count(), 1)

    def test_teller_screen_requests_payout(self):
        self.client.login(username="cash", password="x")
        page = self.client.get(reverse("teller_account", args=[self.susu.pk]))
        self.assertContains(page, "Customer receives")
        self.client.post(reverse("teller_account", args=[self.susu.pk]), {"action": "payout"})
        self.assertTrue(ApprovalRequest.objects.filter(kind="PAYOUT", account=self.susu).exists())
