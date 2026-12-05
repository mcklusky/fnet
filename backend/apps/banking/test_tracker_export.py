import io
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.banking import services
from apps.banking.models import Account, Customer, Product
from apps.banking.tracker_export import build_tracker
from apps.cashup.models import CashUp
from apps.dashboard.models import ImportedDailyTotal
from apps.dashboard.test_tracker_import import make_tracker
from apps.staff.models import User


class TrackerExportTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.officer = User.objects.create_user("ama", password="x", role=User.Role.OFFICER, first_name="Ama",
                                                last_name="Owusu", commission_rate=Decimal("2.00"))
        self.teller = User.objects.create_user("cash", password="x", role=User.Role.CASHIER)
        self.manager = User.objects.create_user("mgr", password="x", role=User.Role.MANAGER)
        cust = Customer.objects.create(customer_no="C1", full_name="Akosua Mensah", phone="0241234567",
                                       officer=self.officer, line=2)
        self.susu = Account.objects.create(account_no="SU1", customer=cust, daily_amount=Decimal("20"),
                                           product=Product.objects.create(code="SUSU", name="Susu", kind="SUSU"))
        self.oboafo = Account.objects.create(account_no="SV1", customer=cust, product=Product.objects.create(
            code="OBOAFO", name="Oboafo Savings", kind="SAVINGS"))
        services.record_collection(account=self.susu, officer=self.officer, amount="20", method="CASH")
        services.record_collection(account=self.susu, officer=self.officer, amount="30", method="MOMO")
        wrong = services.record_collection(account=self.oboafo, officer=self.officer, amount="50", method="CASH")
        req = services.request_reversal(txn=wrong, maker=self.teller, reason="wrong account")
        services.decide(request=req, checker=self.manager, approve=True)
        CashUp.objects.create(officer=self.officer, business_date=self.today, expected_cash=Decimal("20"),
                              counted_cash=Decimal("15"), difference=Decimal("-5"), status="SHORT",
                              counted_by=self.teller)

    def _cells(self, ws):
        return {c.value for row in ws.iter_rows() for c in row if c.value is not None}

    def test_workbook_has_summary_and_officer_block(self):
        wb = build_tracker(self.today, self.today)
        summary = wb["SUMMARY"]
        rows = [r for r in summary.iter_rows(min_row=5, values_only=True) if r[0] == "Ama Owusu"]
        self.assertEqual(rows[0][-3:], (Decimal("50"), Decimal("2.00"), Decimal("1.00")))  # 20+30+50-50
        day = wb[f"{self.today:%d %b %Y}".upper()] if self.today.weekday() < 6 else None
        if day is None:
            return
        cells = self._cells(day)
        self.assertIn("LINE 2", cells)
        self.assertIn("OBOAFO", cells)
        self.assertTrue(any("AMA OWUSU" in str(v) for v in cells))
        values = [c for row in day.iter_rows() for c in row]
        line2 = next(c.column for c in values if c.value == "LINE 2")
        self.assertEqual([day.cell(r, line2).value for r in (8, 9)], [Decimal("20.00"), Decimal("30.00")])
        labels = {day.cell(c.row, c.column + 4).value for c in values if c.value == "Difference"}
        self.assertEqual(labels, {Decimal("-5")})

    def test_range_limits(self):
        with self.assertRaises(ValueError):
            build_tracker(self.today, self.today - timezone.timedelta(days=1))
        with self.assertRaises(ValueError):
            build_tracker(self.today - timezone.timedelta(days=40), self.today)

    def test_download_and_permissions(self):
        url = reverse("tracker") + f"?format=xlsx&from={self.today}&to={self.today}"
        self.client.login(username="ama", password="x")
        self.assertEqual(self.client.get(url).status_code, 302)  # field officers are sent to login
        self.client.login(username="cash", password="x")
        res = self.client.get(url)
        self.assertEqual(res["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertIn("SUMMARY", load_workbook(io.BytesIO(res.content)).sheetnames)

    def test_only_managers_import(self):
        import tempfile
        from pathlib import Path
        path = Path(tempfile.mkdtemp()) / "t.xlsx"
        make_tracker(path, {"2ND NOVEMBER, 2026": [("OPERATIONS OFFICER (OWUSU AMA)", 100)]})
        upload = lambda: SimpleUploadedFile("t.xlsx", path.read_bytes())  # noqa: E731
        self.client.login(username="cash", password="x")
        self.client.post(reverse("tracker"), {"tracker": upload()})
        self.assertFalse(ImportedDailyTotal.objects.exists())
        self.client.login(username="mgr", password="x")
        self.client.post(reverse("tracker"), {"tracker": upload()})
        row = ImportedDailyTotal.objects.get()
        self.assertEqual((row.officer, row.amount), (self.officer, Decimal("100.00")))
        self.client.post(reverse("tracker"), {"tracker": SimpleUploadedFile("bad.xlsx", b"not excel")})
        self.assertEqual(ImportedDailyTotal.objects.count(), 1)
