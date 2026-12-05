import datetime as dt
import re
from decimal import Decimal
from pathlib import Path

from django.db import transaction
from openpyxl import load_workbook

from apps.staff.models import User

from .models import ImportedDailyTotal

BLOCK_WIDTH = 27  # each officer block in the S&L daily tracker spans 27 columns
LABEL = "field money"


def _words(text: str) -> set[str]:
    return set(re.findall(r"[A-Z]+", (text or "").upper()))


def _match_officer(header: str, officers) -> User | None:
    words = _words(header)
    for o in officers:
        first, last = _words(o.first_name), _words(o.last_name)
        if first and first <= words and (not last or last <= words):
            return o
    return None


def _tracker_name(header: str) -> str:
    inside = re.search(r"\(([^)]*)\)", header or "")
    name = inside.group(1).strip() if inside else ""
    return " ".join((name or re.sub(r"\(.*?\)", "", header or "") or "UNKNOWN").split()).upper()[:60]


def _sheet_date(title: str) -> dt.date | None:
    m = re.match(r"\s*(\d{1,2})(?:ST|ND|RD|TH)?\s+([A-Z]+),?\s*(\d{4})", title.upper())
    if not m:
        return None
    try:
        return dt.datetime.strptime(f"{m[1]} {m[2][:3]} {m[3]}", "%d %b %Y").date()
    except ValueError:
        return None


def parse_tracker(path) -> list[dict]:
    """Return one row per officer per day: {date, header, amount} from each daily sheet's Field Money cell."""
    wb = load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        sheet_day = _sheet_date(ws.title)
        if not sheet_day:
            continue
        grid = [list(r) for r in ws.iter_rows(values_only=True)]
        if len(grid) < 2:
            continue
        for ri, row in enumerate(grid):
            for ci, cell in enumerate(row):
                if not (isinstance(cell, str) and cell.strip().lower() == LABEL):
                    continue
                start = max(0, ci - BLOCK_WIDTH + 1)
                header = next((grid[1][c] for c in range(ci, start - 1, -1)
                               if c < len(grid[1]) and isinstance(grid[1][c], str) and grid[1][c].strip()), "")
                amount = next((v for v in row[ci + 1:ci + BLOCK_WIDTH]
                               if isinstance(v, (int, float)) and not isinstance(v, bool)), None)
                if header and amount:
                    out.append({"date": sheet_day, "header": header, "amount": Decimal(str(amount)).quantize(Decimal("0.01"))})
    wb.close()
    return out


@transaction.atomic
def import_tracker(path) -> dict:
    # officers with a surname first, so "Faustina Cudjoe" wins over a first-name-only "Faustina"
    officers = sorted(User.objects.exclude(first_name=""), key=lambda o: -len(_words(o.last_name)))
    created = updated = 0
    unmatched = set()
    for r in parse_tracker(path):
        officer = _match_officer(r["header"], officers)
        name = officer.tracker_name if officer and officer.tracker_name else _tracker_name(r["header"])
        if not officer:
            unmatched.add(name)
        _, made = ImportedDailyTotal.objects.update_or_create(
            tracker_name=name, date=r["date"],
            defaults={"officer": officer, "amount": r["amount"], "source": Path(path).name[:120]})
        created += made
        updated += not made
    return {"created": created, "updated": updated, "unmatched": sorted(unmatched)}
