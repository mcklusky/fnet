"""FNET look for every Excel export: logo banner, line-colour strip, styled headers, print setup."""
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BLUE, DEEP, PALE, INK, MUTED = "2639B5", "101848", "FBF6EA", "15183A", "6A6658"
LOGO = Path(settings.BASE_DIR) / "static" / "img" / "fnet-logo.png"
GHS = '"GH¢"#,##0.00;[Red]-"GH¢"#,##0.00'
FONT = "Calibri"
BRAND = "FNET Susu Enterprise"
LINE = Side(style="thin", color="D9DEEA")


def _fill(color):
    return PatternFill("solid", fgColor=color)


def brand_sheet(ws, title: str, subtitle: str, width: int, landscape: bool = False) -> int:
    """Draw the banner across `width` columns; returns the first free row."""
    ws.sheet_view.showGridLines = False
    for r, h in ((1, 26), (2, 20), (3, 6)):
        ws.row_dimensions[r].height = h
    for c in range(1, width + 1):
        ws.cell(1, c).fill = ws.cell(2, c).fill = _fill(DEEP)
        ws.cell(3, c).fill = _fill("D9A21B")  # single gold rule under the banner
    ws.cell(1, 2, title).font = Font(name=FONT, bold=True, size=15, color="FFFFFF")
    ws.cell(2, 2, subtitle).font = Font(name=FONT, size=10, color="C9D1F5")
    stamp = timezone.localtime().strftime("%d %b %Y %H:%M")
    right = ws.cell(1, width, BRAND)
    right.font, right.alignment = Font(name=FONT, bold=True, size=10, color="FFFFFF"), Alignment(horizontal="right")
    gen = ws.cell(2, width, f"Generated {stamp}")
    gen.font, gen.alignment = Font(name=FONT, size=9, color="C9D1F5"), Alignment(horizontal="right")
    for r in (1, 2):
        ws.cell(r, 2).alignment = Alignment(vertical="center")
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 0, 9)
    if LOGO.exists():
        img = Image(str(LOGO))
        img.height, img.width = 40, 36
        ws.add_image(img, "A1")
    # print: fit to one page wide, repeat banner, branded footer
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.oddFooter.left.text = f"{BRAND} · Lashibi, Accra"
    ws.oddFooter.right.text = "Page &P of &N"
    ws.oddFooter.left.size = ws.oddFooter.right.size = 8
    return 5


def header_row(ws, row: int, headers: list[str], start_col: int = 1):
    for i, text in enumerate(headers):
        c = ws.cell(row, start_col + i, text)
        c.font = Font(name=FONT, bold=True, color="FFFFFF", size=10)
        c.fill = _fill(BLUE)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 22
    ws.print_title_rows = f"{row}:{row}"


def body_row(ws, row: int, width: int, striped: bool):
    for c in range(1, width + 1):
        cell = ws.cell(row, c)
        cell.border = Border(bottom=LINE)
        if cell.font is None or not cell.font.b:
            cell.font = Font(name=FONT, size=10, color=INK)
        if striped:
            cell.fill = _fill(PALE)


def total_row(ws, row: int, width: int):
    for c in range(1, width + 1):
        cell = ws.cell(row, c)
        cell.font = Font(name=FONT, bold=True, size=11, color=DEEP)
        cell.fill = PatternFill("solid", fgColor="FAEFCF")  # Kente gold tint marks the total
        cell.border = Border(top=Side(style="medium", color="D9A21B"), bottom=Side(style="double", color=BLUE))


def label_value(ws, row: int, label: str, value, bold: bool = False, money: bool = True):
    ws.cell(row, 1, label).font = Font(name=FONT, bold=bold, size=10, color=INK if bold else MUTED)
    v = ws.cell(row, 2, value)
    v.font = Font(name=FONT, bold=True, size=11 if bold else 10, color=DEEP)
    if money:
        v.number_format = GHS
    v.alignment = Alignment(horizontal="right")


def widths(ws, sizes: list[int]):
    for i, w in enumerate(sizes, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
