import json
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.banking import services
from apps.banking.models import Account, Customer, Product, Transaction
from apps.staff.models import User


class OfflineSyncTests(TestCase):
    def setUp(self):
        self.officer = User.objects.create_user("ama", password="x", role=User.Role.OFFICER)
        self.other = User.objects.create_user("kofi", password="x", role=User.Role.OFFICER)
        self.cashier = User.objects.create_user("cash", password="x", role=User.Role.CASHIER)
        self.manager = User.objects.create_user("mgr", password="x", role=User.Role.MANAGER)
        susu = Product.objects.create(code="SUSU", name="Susu", kind="SUSU")
        self.account = Account.objects.create(
            account_no="SU1", product=susu, daily_amount=Decimal("20"),
            customer=Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0240000000",
                                             officer=self.officer))
        self.others = Account.objects.create(
            account_no="SU2", product=susu,
            customer=Customer.objects.create(customer_no="C2", full_name="Yaw Boateng", phone="0240000001",
                                             officer=self.other))
        self.today = timezone.localdate()
        self.client.login(username="ama", password="x")

    def payload(self, **kw):
        at = timezone.make_aware(datetime.combine(kw.pop("day", self.today), time(9, 30)))
        return {"client_ref": str(uuid.uuid4()), "account_id": self.account.pk, "amount": "20.00",
                "method": "CASH", "collected_at": at.isoformat(), **kw}

    def post(self, data, client=None):
        return (client or self.client).post(reverse("field_api_collect"), json.dumps(data),
                                            content_type="application/json")

    def test_sync_is_idempotent(self):
        data = self.payload()
        first, second = self.post(data), self.post(data)
        self.assertEqual((first.status_code, second.status_code), (201, 201))
        self.assertEqual(first.json()["id"], second.json()["id"])
        self.assertEqual(Transaction.objects.count(), 1)
        self.assertEqual(self.account.balance, Decimal("20"))

    def test_yesterdays_offline_payment_keeps_its_date(self):
        yesterday = self.today - timedelta(days=1)
        self.assertEqual(self.post(self.payload(day=yesterday)).status_code, 201)
        txn = Transaction.objects.get()
        self.assertEqual(txn.business_date, yesterday)
        self.assertIn("offline", txn.note)

    def test_too_old_or_closed_day_is_refused(self):
        self.assertEqual(self.post(self.payload(day=self.today - timedelta(days=2))).status_code, 422)
        self.assertEqual(self.post(self.payload(day=self.today + timedelta(days=1))).status_code, 422)
        yesterday = self.today - timedelta(days=1)
        services.close_day(day=yesterday, user=self.manager, counted_cash="0")
        res = self.post(self.payload(day=yesterday))
        self.assertEqual(res.status_code, 422)
        self.assertIn("closed", res.json()["error"])
        self.assertFalse(Transaction.objects.exists())

    def test_only_own_customers(self):
        self.assertEqual(self.post(self.payload(account_id=self.others.pk)).status_code, 404)
        ids = [a["id"] for a in self.client.get(reverse("field_accounts_json")).json()["accounts"]]
        self.assertEqual(ids, [self.account.pk])

    def test_bad_input(self):
        self.assertEqual(self.client.post(reverse("field_api_collect"), "not json",
                                          content_type="application/json").status_code, 400)
        self.assertEqual(self.post(self.payload(client_ref="x")).status_code, 400)
        self.assertEqual(self.post(self.payload(method="BITCOIN")).status_code, 422)
        self.assertEqual(self.post(self.payload(amount="-5")).status_code, 422)
        self.assertFalse(Transaction.objects.exists())

    def test_must_be_a_logged_in_officer(self):
        self.assertEqual(self.post(self.payload(), client=Client()).status_code, 401)
        cashier = Client()
        cashier.login(username="cash", password="x")
        self.assertEqual(self.post(self.payload(), client=cashier).status_code, 401)

    def test_csrf_is_enforced(self):
        strict = Client(enforce_csrf_checks=True)
        strict.login(username="ama", password="x")
        self.assertEqual(self.post(self.payload(), client=strict).status_code, 403)

    def test_offline_pages(self):
        self.assertContains(self.client.get(reverse("field_offline_pay")), 'data-shell="1"')
        sw = self.client.get("/sw.js")
        self.assertEqual(sw["Content-Type"], "application/javascript")
        self.assertContains(sw, "/field/offline-pay/")
        self.assertContains(self.client.get(reverse("field_home")), "js/field.js")
