"""Rebuild FNET's S&L Daily Tracker workbook from the ledger: a summary sheet, then one sheet per business day
with a block per officer (susu lines 1-6, savings products, method and cash-up totals)."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Q
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.drawing.image import Image
from openpyxl.utils import get_column_letter

from apps.cashup.models import CashUp

from . import xlsx_brand as xb
from .models import Product, Transaction

K = Transaction.Kind
TRACKED = [K.COLLECTION, K.DEPOSIT, K.REG_FEE]
MAX_DAYS = 31
LINES = 6
GHS = '#,##0.00;[Red]-#,##0.00'

BLUE, DEEP, PALE = "2639B5", "101848", "FBF6EA"
F_BRAND = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
F_HEAD = Font(name="Calibri", bold=True, color="FFFFFF", size=9)
F_BOLD = Font(name="Calibri", bold=True, size=10)
F_SMALL = Font(name="Calibri", size=9, color="4A5470")
FILL_BLUE, FILL_DEEP, FILL_PALE = (PatternFill("solid", fgColor=c) for c in (BLUE, DEEP, PALE))
THIN = Border(bottom=Side(style="thin", color="D9DEEA"))
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _days(start: date, end: date) -> list[date]:
    return [start + timedelta(n) for n in range((end - start).days + 1) if (start + timedelta(n)).weekday() < 6]


def _ledger(start: date, end: date):
    return (Transaction.objects
            .filter(business_date__range=(start, end))
            .filter(Q(kind__in=TRACKED) | Q(kind=K.REVERSAL, reverses__kind__in=TRACKED))
            .select_related("officer__team", "account__customer", "account__product", "reverses")
            .order_by("business_date", "created_at", "pk"))


def _kind(t: Transaction) -> str:
    return t.reverses.kind if t.kind == K.REVERSAL else t.kind


def build_tracker(start: date, end: date) -> Workbook:
    if end < start:
        raise ValueError("The end date is before the start date.")
    if (end - start).days >= MAX_DAYS:
        raise ValueError(f"Choose at most {MAX_DAYS} days.")
    savings = list(Product.objects.filter(kind=Product.Kind.SAVINGS).order_by("code"))
    txns = list(_ledger(start, end))
    cashups = {(c.officer_id, c.business_date): c for c in CashUp.objects.filter(business_date__range=(start, end))}
    by_day = defaultdict(lambda: defaultdict(list))
    for t in txns:
        by_day[t.business_date][t.officer].append(t)

    wb = Workbook()
    _summary(wb.active, start, end, txns)
    for day in _days(start, end):
        _day_sheet(wb.create_sheet(f"{day:%d %b %Y}".upper()), day, by_day.get(day, {}), savings, cashups)
    return wb


def _summary(ws, start, end, txns):
    ws.title = "SUMMARY"
    days = _days(start, end)
    totals = defaultdict(lambda: defaultdict(Decimal))
    officers = {}
    for t in txns:
        if _kind(t) == K.COLLECTION:
            totals[t.officer_id][t.business_date] += t.amount
            officers[t.officer_id] = t.officer
    width = len(days) + 4
    xb.brand_sheet(ws, "S&L Daily Tracker", f"Field collections {start:%d %b %Y} – {end:%d %b %Y} · commission estimate",
                   width, landscape=True)
    head = ["Officer"] + [f"{d:%d %b}" for d in days] + ["Total", "Rate %", "Commission"]
    for c, text in enumerate(head, 1):
        cell = ws.cell(4, c, text)
        cell.font, cell.fill, cell.alignment = F_HEAD, FILL_DEEP, CENTER
    r = 5
    col_sum = defaultdict(Decimal)
    for oid, officer in sorted(officers.items(), key=lambda kv: kv[1].display_name):
        ws.cell(r, 1, officer.display_name).font = F_BOLD
        row_total = Decimal("0")
        for c, d in enumerate(days, 2):
            v = totals[oid].get(d, Decimal("0"))
            if v:
                ws.cell(r, c, v).number_format = GHS
            row_total += v
            col_sum[c] += v
        rate = officer.commission_rate
        fee = (row_total * rate / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        for c, v, fmt in ((len(days) + 2, row_total, GHS), (len(days) + 3, rate, "0.00"), (len(days) + 4, fee, GHS)):
            ws.cell(r, c, v).number_format = fmt
        col_sum[len(days) + 2] += row_total
        col_sum[len(days) + 4] += fee
        if r % 2:
            for c in range(1, width + 1):
                ws.cell(r, c).fill = FILL_PALE
        r += 1
    ws.cell(r, 1, "TOTAL")
    for c, v in col_sum.items():
        ws.cell(r, c, v).number_format = GHS
    for c in range(1, width + 1):
        ws.cell(r, c).font, ws.cell(r, c).fill = F_HEAD, FILL_BLUE
    ws.column_dimensions["A"].width = 28
    for c in range(2, width + 1):
        ws.column_dimensions[get_column_letter(c)].width = 12
    ws.freeze_panes = "B5"


def _day_sheet(ws, day, officers, savings, cashups):
    cols = [f"LINE {n}" for n in range(1, LINES + 1)] + [p.name.replace(" Savings", "").upper() for p in savings] + ["REG. FEE"]
    width = len(cols)
    blocks = sorted(officers.items(), key=lambda kv: (not kv[0].is_officer, kv[0].display_name))
    if not blocks:
        xb.widths(ws, [9, 60])
        xb.brand_sheet(ws, f"{day:%A %d %B %Y}", "No collections or deposits posted for this day.", 2)
        return
    placed = []
    for officer, txns in blocks:
        columns = defaultdict(list)
        for t in txns:
            kind = _kind(t)
            if kind == K.REG_FEE:
                key = width - 1
            elif t.account.product.kind == Product.Kind.SUSU:
                key = min(max(t.account.customer.line, 1), LINES) - 1
            else:
                key = next((LINES + i for i, p in enumerate(savings) if p.pk == t.account.product_id), width - 1)
            columns[key].append(t.amount)
        placed.append((officer, txns, columns))
    depth = max((len(v) for _, _, cols_ in placed for v in cols_.values()), default=0)
    totals_row = 8 + depth + 1

    for b, (officer, txns, columns) in enumerate(placed):
        c0 = 1 + b * (width + 1)
        span = range(c0, c0 + width)
        _band(ws, 1, span, "FNET SUSU ENTERPRISE", FILL_BLUE, F_BRAND)
        title = f"{officer.title or officer.get_role_display()} ({officer.get_full_name() or officer.username})".upper()
        _band(ws, 2, span, title, FILL_DEEP, F_HEAD)
        team = f"{officer.team.name} ({officer.team.areas})".upper() if officer.team else "MAIN OFFICE"
        _band(ws, 3, span, team, None, F_SMALL)
        _band(ws, 4, span, f"{day:%d %B %Y}".upper(), None, F_BOLD)
        for i in range(width):
            ws.cell(5, c0 + i).fill = PatternFill("solid", fgColor="D9A21B")
        ws.row_dimensions[5].height = 5
        if xb.LOGO.exists():
            logo = Image(str(xb.LOGO))
            logo.height, logo.width = 18, 16
            ws.add_image(logo, f"{get_column_letter(c0)}1")
        _band(ws, 6, range(c0, c0 + LINES), "SUSU (SIEFA)", FILL_PALE, F_BOLD)
        _band(ws, 6, range(c0 + LINES, c0 + width - 1), "SAVINGS ACCOUNTS", FILL_PALE, F_BOLD)
        for i, text in enumerate(cols):
            cell = ws.cell(7, c0 + i, text)
            cell.font, cell.fill, cell.alignment = F_HEAD, FILL_BLUE, CENTER
            ws.column_dimensions[get_column_letter(c0 + i)].width = 11
        ws.column_dimensions[get_column_letter(c0 + width)].width = 3
        for key, amounts in columns.items():
            for r, amount in enumerate(amounts, 8):
                cell = ws.cell(r, c0 + key, amount)
                cell.number_format, cell.border = GHS, THIN
        for i in range(width):
            col = get_column_letter(c0 + i)
            cell = ws.cell(totals_row, c0 + i, f"=SUM({col}8:{col}{totals_row - 1})")
            cell.number_format, cell.font, cell.fill = GHS, F_BOLD, FILL_PALE

        def money(kinds, method=None, susu=None):
            return sum((t.amount for t in txns if _kind(t) in kinds and (method is None or t.method == method)
                        and (susu is None or (t.account.product.kind == Product.Kind.SUSU) == susu)), Decimal("0"))

        deposits = [K.COLLECTION, K.DEPOSIT]
        cashup = cashups.get((officer.pk, day))
        rows = [
            ("Total Susu", money(deposits, susu=True)),
            ("Total Savings", money(deposits, susu=False)),
            ("Grand Total", money(deposits)),
            ("MoMo received", money(deposits, Transaction.Method.MOMO)),
            ("CAL PAY received", money(deposits, Transaction.Method.CALPAY)),
            ("Actual cash received", money(deposits, Transaction.Method.CASH)),
            ("Registration fees", money([K.REG_FEE])),
            ("Field money (counted)", cashup.counted_cash if cashup else None),
            ("Difference", cashup.difference if cashup else None),
        ]
        for i, (label, value) in enumerate(rows, totals_row + 2):
            ws.merge_cells(start_row=i, start_column=c0, end_row=i, end_column=c0 + 3)
            ws.cell(i, c0, label).font = F_BOLD
            cell = ws.cell(i, c0 + 4, value if value is not None else "Not counted")
            cell.number_format = GHS
            cell.font = Font(name="Calibri", bold=True, size=10,
                             color="B91C1C" if label == "Difference" and value else "121A3D")
            if label == "Grand Total":
                for c in range(c0, c0 + 5):
                    ws.cell(i, c).fill = FILL_PALE
    ws.freeze_panes = "A8"
    ws.sheet_view.zoomScale = 85
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.oddFooter.left.text = f"{xb.BRAND} · S&L Daily Tracker · {day:%d %b %Y}"
    ws.oddFooter.right.text = "Page &P of &N"


def _band(ws, row, span, text, fill, font):
    span = list(span)
    if len(span) > 1:
        ws.merge_cells(start_row=row, start_column=span[0], end_row=row, end_column=span[-1])
    cell = ws.cell(row, span[0], text)
    cell.font, cell.alignment = font, Alignment(horizontal="center", vertical="center")
    if fill:
        for c in span:
            ws.cell(row, c).fill = fill
