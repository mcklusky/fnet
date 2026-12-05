import json
import urllib.error
import uuid
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings

from apps.banking import services
from apps.banking.models import Account, Customer, Product
from apps.staff.models import User

from .models import SmsMessage
from .services import MAX_ATTEMPTS, send_pending, to_international

BREVO = {"API_KEY": "key-123", "SMS_URL": "https://sms.example/v3/transactionalSMS/sms", "SMS_SENDER": "FNET SUSU"}


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class SmsTests(TestCase):
    def setUp(self):
        self.officer = User.objects.create_user("ama", password="x", role=User.Role.OFFICER, first_name="Ama")
        self.teller = User.objects.create_user("cash", password="x", role=User.Role.CASHIER)
        self.manager = User.objects.create_user("mgr", password="x", role=User.Role.MANAGER)
        self.cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="024 123 4567",
                                            officer=self.officer)
        self.susu = Account.objects.create(account_no="SU1", customer=self.cust,
                                           product=Product.objects.create(code="S", name="Susu", kind="SUSU"))
        self.savings = Account.objects.create(account_no="SV1", customer=self.cust,
                                              product=Product.objects.create(code="O", name="Oboafo", kind="SAVINGS"))

    def test_ghana_numbers(self):
        for raw in ("0241234567", "024 123 4567", "+233 24 123 4567", "233241234567"):
            self.assertEqual(to_international(raw), "233241234567", raw)
        for bad in ("", "12345", "02412345678", "441234567890"):
            self.assertIsNone(to_international(bad), bad)

    def test_each_posting_queues_one_receipt_with_the_new_balance(self):
        ref = uuid.uuid4()
        for _ in range(2):  # offline re-sync must not send the SMS twice
            services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH",
                                       client_ref=ref)
        sms = SmsMessage.objects.get()
        self.assertEqual(sms.to, "233241234567")
        self.assertIn("GH¢20.00 received", sms.body)
        self.assertIn("New balance GH¢20.00", sms.body)
        self.assertEqual(sms.status, SmsMessage.Status.QUEUED)

    def test_withdrawal_says_paid_out_and_reversal_sends_nothing(self):
        services.counter_deposit(account=self.savings, teller=self.teller, amount="100")
        txn = services.request_withdrawal(account=self.savings, teller=self.teller, amount="30")
        self.assertIn("GH¢30.00 paid out", txn.sms.body)
        self.assertIn("New balance GH¢70.00", txn.sms.body)
        req = services.request_reversal(txn=txn, maker=self.teller, reason="wrong")
        services.decide(request=req, checker=self.manager, approve=True)
        self.assertEqual(SmsMessage.objects.count(), 2)

    def test_bad_phone_does_not_block_the_payment(self):
        self.cust.phone = "123"
        self.cust.save()
        txn = services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        self.assertEqual(txn.sms.status, SmsMessage.Status.FAILED)
        self.assertEqual(self.susu.balance, Decimal("20"))

    def test_nothing_is_sent_without_credentials(self):
        services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        with mock.patch("urllib.request.urlopen") as urlopen:
            self.assertEqual(send_pending(), (0, 0))
        urlopen.assert_not_called()
        self.assertEqual(SmsMessage.objects.get().status, SmsMessage.Status.QUEUED)

    @override_settings(BREVO=BREVO)
    def test_send_posts_to_brevo_with_api_key(self):
        services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(b'{"messageId": "abc-1"}')) as urlopen:
            self.assertEqual(send_pending(), (1, 0))
        req = urlopen.call_args.args[0]
        self.assertEqual(req.full_url, BREVO["SMS_URL"])
        self.assertEqual(req.get_header("Api-key"), "key-123")
        body = json.loads(req.data)
        self.assertEqual((body["sender"], body["recipient"], body["type"]), ("FNET SUSU", "233241234567", "transactional"))
        sms = SmsMessage.objects.get()
        self.assertEqual((sms.status, sms.provider_ref), (SmsMessage.Status.SENT, "abc-1"))
        with mock.patch("urllib.request.urlopen") as urlopen:  # already sent: not again
            send_pending()
        urlopen.assert_not_called()

    @override_settings(BREVO=BREVO)
    def test_failures_retry_then_give_up(self):
        services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
            for _ in range(MAX_ATTEMPTS - 1):
                send_pending()
            self.assertEqual(SmsMessage.objects.get().status, SmsMessage.Status.QUEUED)
            send_pending()
        sms = SmsMessage.objects.get()
        self.assertEqual((sms.status, sms.attempts), (SmsMessage.Status.FAILED, MAX_ATTEMPTS))
        self.assertIn("no route", sms.last_error)


@override_settings(BREVO=BREVO, CRON_SECRET="s3cret-for-tests-only")
class ScheduledSendTests(TestCase):
    url = "/internal/send-sms/"

    def test_refuses_without_the_secret(self):
        with mock.patch("apps.notifications.views.send_pending") as send:
            self.assertEqual(self.client.post(self.url).status_code, 401)
            self.assertEqual(self.client.post(self.url, HTTP_AUTHORIZATION="Bearer wrong").status_code, 401)
        send.assert_not_called()

    @override_settings(CRON_SECRET="")
    def test_refuses_when_no_secret_is_configured(self):
        with mock.patch("apps.notifications.views.send_pending") as send:
            self.assertEqual(self.client.post(self.url, HTTP_AUTHORIZATION="Bearer ").status_code, 401)
        send.assert_not_called()

    def test_runs_one_send_pass(self):
        with mock.patch("apps.notifications.views.send_pending", return_value=(3, 1)) as send:
            r = self.client.post(self.url, HTTP_AUTHORIZATION="Bearer s3cret-for-tests-only")
        self.assertEqual((r.status_code, r.json()), (200, {"sent": 3, "failed": 1}))
        send.assert_called_once()
