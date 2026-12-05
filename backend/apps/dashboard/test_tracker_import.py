import tempfile
from decimal import Decimal
from pathlib import Path

from django.test import TestCase
from openpyxl import Workbook

from apps.dashboard.models import ImportedDailyTotal
from apps.dashboard.tracker_import import import_tracker
from apps.staff.models import User


def make_tracker(path, sheets):
    wb = Workbook()
    wb.remove(wb.active)
    for title, blocks in sheets.items():
        ws = wb.create_sheet(title)
        for i, (header, amount) in enumerate(blocks):
            col = 2 + i * 27
            ws.cell(2, col, header)
            ws.cell(96, col + 1, "Field Money")
            ws.cell(96, col + 12, "Difference")
            ws.cell(96, col + 15, amount)
    ws = wb.create_sheet("cOMMISSION @ (11)- NOV. 2026")
    ws.cell(1, 1, "Field Money")
    wb.save(path)


class TrackerImportTests(TestCase):
    def setUp(self):
        self.diana = User.objects.create(username="diana", first_name="Diana", last_name="Sebi-Mawelerdeye",
                                         role=User.Role.OFFICER, tracker_name="DIANA")
        User.objects.create(username="faustina.c", first_name="Faustina", last_name="Cudjoe", role=User.Role.OFFICER,
                            tracker_name="FAUSTINA")
        User.objects.create(username="faustina.s", first_name="Faustina", last_name="", role=User.Role.OFFICER,
                            tracker_name="SPINTEX/CRISBERRY")
        self.path = Path(tempfile.mkdtemp()) / "tracker.xlsx"

    def test_imports_field_money_per_officer_and_is_idempotent(self):
        make_tracker(self.path, {
            "2ND NOVEMBER, 2026": [("OPERATIONS OFFICER (SEBI-MAWELERDEYE DIANA  )", 24140),
                                   ("SNR. Associate Field Banker (CUDJOE FAUSTINA)", 1930),
                                   ("SNR. ASSOCIATE FIELD BANKER (FAUSTINA )", 6300),
                                   ("BUSINESS DEVELOMENT MANAGER (MINGLE)", 1900),
                                   ("EMPTY BLOCK (NOBODY)", 0)],
            "3RD NOVEMBER, 2026": [("OPERATIONS OFFICER (SEBI-MAWELERDEYE DIANA  )", 100.5)],
        })
        result = import_tracker(self.path)
        self.assertEqual(result["created"], 5)
        self.assertEqual(result["unmatched"], ["MINGLE"])
        row = ImportedDailyTotal.objects.get(tracker_name="DIANA", date="2026-11-02")
        self.assertEqual((row.officer, row.amount), (self.diana, Decimal("24140.00")))
        self.assertEqual(ImportedDailyTotal.objects.get(tracker_name="FAUSTINA").amount, Decimal("1930.00"))
        self.assertEqual(ImportedDailyTotal.objects.get(tracker_name="SPINTEX/CRISBERRY").amount, Decimal("6300.00"))
        self.assertEqual(ImportedDailyTotal.objects.get(tracker_name="DIANA", date="2026-11-03").amount, Decimal("100.50"))

        again = import_tracker(self.path)
        self.assertEqual((again["created"], again["updated"]), (0, 5))
        self.assertEqual(ImportedDailyTotal.objects.count(), 5)
