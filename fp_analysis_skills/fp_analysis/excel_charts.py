"""Excel output of the regular-update chart skills.

* ``fill_block_template``: writes statistics blocks into a copy of a team Excel template whose chart
  already points at fixed cells (the Global Debt Trend template: blocks of year + 9 statistics
  starting at B2, N2, Z2, ...). Only the sheet's cell data, the chart ranges' last row and the
  charts' cached values are rewritten, by editing the workbook XML directly, so every chart
  format (colours, dashes, invisible base series, axes) stays exactly as the economist designed it.
  openpyxl is not used here because it does not round-trip chart formatting.
* ``write_fiscal_indicator_workbook``: builds the Figure 1.4 workbook (data sheet + 3 x 3 native
  Excel charts) with openpyxl.
"""

from __future__ import annotations

import math
import posixpath
import re
import zipfile
from pathlib import Path
from typing import Any, Sequence
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd

from .trends import STAT_COLUMNS

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
GLOBAL_DEBT_TREND_TEMPLATE = TEMPLATE_DIR / "global_debt_trend_template.xlsx"
BLOCK_GAP = 2   # empty columns between two statistics blocks, as in export_agg_detail


# --------------------------------------------------------------------------------------------
# Cell helpers
# --------------------------------------------------------------------------------------------
def col_letter(index: int) -> str:
    """1 -> A, 27 -> AA."""
    letters = ""
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def col_index(letters: str) -> int:
    value = 0
    for char in letters.upper():
        value = value * 26 + ord(char) - 64
    return value


def _split(cell: str) -> tuple[int, int]:
    match = re.fullmatch(r"([A-Z]+)(\d+)", cell.upper())
    if not match:
        raise ValueError(f"Not a cell reference: {cell!r}")
    return col_index(match.group(1)), int(match.group(2))


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value)) or (
        not isinstance(value, str) and pd.isna(value))


def _cell_xml(ref: str, value: Any) -> str:
    if _is_blank(value):
        return ""
    if isinstance(value, str):
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
    if isinstance(value, (int, np.integer)) and not isinstance(value, bool):
        return f'<c r="{ref}"><v>{int(value)}</v></c>'
    return f'<c r="{ref}"><v>{float(value)!r}</v></c>'


# --------------------------------------------------------------------------------------------
# Template filling (XML level)
# --------------------------------------------------------------------------------------------
def _sheet_part(archive: zipfile.ZipFile, sheet_name: str) -> str:
    workbook = archive.read("xl/workbook.xml").decode("utf-8")
    match = re.search(rf'<sheet [^>]*name="{re.escape(sheet_name)}"[^>]*r:id="([^"]+)"', workbook)
    if not match:
        raise ValueError(f"Sheet {sheet_name!r} not found in the template.")
    rels = archive.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    target = re.search(rf'<Relationship [^>]*Id="{match.group(1)}"[^>]*Target="([^"]+)"', rels) or \
        re.search(rf'<Relationship [^>]*Target="([^"]+)"[^>]*Id="{match.group(1)}"', rels)
    path = target.group(1).lstrip("/")
    return path if path.startswith("xl/") else posixpath.normpath(posixpath.join("xl", path))


def build_grid(blocks: Sequence[tuple[str, pd.DataFrame]], start_cell: str = "B2",
               columns: Sequence[str] = STAT_COLUMNS, notes: Sequence[str] = ()) -> tuple[dict[tuple[int, int], Any], int]:
    """Cells {(col, row): value} for the blocks, laid out like ImfFrame.export_agg_detail.

    Group label one row above the header, header row, then one row per year; the next block starts
    BLOCK_GAP columns to the right. ``notes`` go in column of the first block, two rows below the data.
    Returns (grid, last data row).
    """
    first_col, header_row = _split(start_cell)
    grid: dict[tuple[int, int], Any] = {}
    last_row = header_row
    col = first_col
    for label, frame in blocks:
        grid[(col, header_row - 1)] = label
        for offset, name in enumerate(columns):
            grid[(col + offset, header_row)] = name
            for row_offset, value in enumerate(frame[name].tolist(), start=1):
                grid[(col + offset, header_row + row_offset)] = value
        last_row = max(last_row, header_row + len(frame))
        col += len(columns) + BLOCK_GAP
    for offset, note in enumerate(notes):
        grid[(first_col, last_row + 2 + offset)] = note
    return grid, last_row


def _sheet_data_xml(grid: dict[tuple[int, int], Any]) -> tuple[str, str]:
    rows: dict[int, list[tuple[int, Any]]] = {}
    for (col, row), value in grid.items():
        if not _is_blank(value):
            rows.setdefault(row, []).append((col, value))
    parts = []
    for row in sorted(rows):
        cells = "".join(_cell_xml(f"{col_letter(col)}{row}", value) for col, value in sorted(rows[row]))
        parts.append(f'<row r="{row}">{cells}</row>')
    cols = [col for col, _ in grid]
    row_numbers = [row for _, row in grid]
    dimension = f"{col_letter(min(cols))}{min(row_numbers)}:{col_letter(max(cols))}{max(row_numbers)}"
    return "<sheetData>" + "".join(parts) + "</sheetData>", dimension


_RANGE = re.compile(r"^(?P<sheet>'[^']+'|[^!]+)!\$(?P<c1>[A-Z]+)\$(?P<r1>\d+)(?::\$(?P<c2>[A-Z]+)\$(?P<r2>\d+))?$")


def _sheet_of(ref_sheet: str) -> str:
    return ref_sheet[1:-1].replace("''", "'") if ref_sheet.startswith("'") else ref_sheet


def _refresh_chart(xml: str, sheet_name: str, grid: dict[tuple[int, int], Any], first_data_row: int,
                   last_row: int) -> str:
    """Extend data ranges that start on the first data row to ``last_row`` and rebuild cached values."""

    def new_formula(formula: str) -> str:
        match = _RANGE.match(formula)
        if not match or _sheet_of(match.group("sheet")) != sheet_name or not match.group("c2"):
            return formula
        if int(match.group("r1")) != first_data_row:
            return formula
        return f"{match.group('sheet')}!${match.group('c1')}${match.group('r1')}:${match.group('c2')}${last_row}"

    def values(formula: str) -> list[Any]:
        match = _RANGE.match(formula)
        if not match or _sheet_of(match.group("sheet")) != sheet_name:
            return []
        c1, r1 = col_index(match.group("c1")), int(match.group("r1"))
        c2 = col_index(match.group("c2") or match.group("c1"))
        r2 = int(match.group("r2") or match.group("r1"))
        return [grid.get((col, row)) for row in range(r1, r2 + 1) for col in range(c1, c2 + 1)]

    def num_ref(match: re.Match) -> str:
        formula = new_formula(match.group(1))
        cache = match.group(2) or ""
        code = re.search(r"<c:formatCode>(.*?)</c:formatCode>", cache)
        points = "".join(f'<c:pt idx="{i}"><c:v>{float(v)!r}</c:v></c:pt>'
                         for i, v in enumerate(values(formula))
                         if not _is_blank(v) and not isinstance(v, str))
        count = len(values(formula))
        return (f"<c:numRef><c:f>{formula}</c:f><c:numCache><c:formatCode>{code.group(1) if code else 'General'}"
                f'</c:formatCode><c:ptCount val="{count}"/>{points}</c:numCache></c:numRef>')

    def str_ref(match: re.Match) -> str:
        formula = new_formula(match.group(1))
        cells = values(formula)
        points = "".join(f'<c:pt idx="{i}"><c:v>{escape(str(v))}</c:v></c:pt>'
                         for i, v in enumerate(cells) if not _is_blank(v))
        return (f'<c:strRef><c:f>{formula}</c:f><c:strCache><c:ptCount val="{len(cells)}"/>{points}'
                "</c:strCache></c:strRef>")

    xml = re.sub(r"<c:numRef><c:f>([^<]+)</c:f>(<c:numCache>.*?</c:numCache>)?</c:numRef>", num_ref, xml, flags=re.S)
    xml = re.sub(r"<c:strRef><c:f>([^<]+)</c:f>(<c:strCache>.*?</c:strCache>)?</c:strRef>", str_ref, xml, flags=re.S)
    return xml


def fill_block_template(blocks: Sequence[tuple[str, pd.DataFrame]], out_path: str | Path,
                        template: str | Path = GLOBAL_DEBT_TREND_TEMPLATE, sheet_name: str = "chart",
                        start_cell: str = "B2", notes: Sequence[str] = ()) -> Path:
    """Copy ``template`` to ``out_path`` with the blocks written into ``sheet_name``.

    The chart keeps its design; its series ranges that start on the first data row are extended
    or shortened to the last year written, and its cached values are refreshed so previews show the
    new numbers before Excel recalculates.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    grid, last_row = build_grid(blocks, start_cell, notes=notes)
    first_data_row = _split(start_cell)[1] + 1
    with zipfile.ZipFile(template) as source:
        sheet_path = _sheet_part(source, sheet_name)
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as target:
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename == sheet_path:
                    xml = data.decode("utf-8")
                    sheet_data, dimension = _sheet_data_xml(grid)
                    xml = re.sub(r"<sheetData>.*?</sheetData>|<sheetData/>", lambda _: sheet_data, xml, flags=re.S)
                    xml = re.sub(r'<dimension ref="[^"]*"/>', f'<dimension ref="{dimension}"/>', xml)
                    xml = re.sub(r'\stopLeftCell="[^"]*"', "", xml)
                    data = xml.encode("utf-8")
                elif re.fullmatch(r"xl/charts/chart\d+\.xml", item.filename):
                    data = _refresh_chart(data.decode("utf-8"), sheet_name, grid, first_data_row,
                                          last_row).encode("utf-8")
                elif item.filename == "xl/workbook.xml":
                    xml = data.decode("utf-8")
                    xml = re.sub(r"<mc:AlternateContent[^>]*><mc:Choice[^>]*><x15ac:absPath[^>]*/></mc:Choice>"
                                 r"</mc:AlternateContent>", "", xml)  # the template author's folder path
                    xml = re.sub(r"<calcPr([^>]*)/>", lambda m: "<calcPr" + re.sub(r'\sfullCalcOnLoad="[^"]*"', "",
                                 m.group(1)) + ' fullCalcOnLoad="1"/>', xml)
                    data = xml.encode("utf-8")
                elif item.filename == "xl/calcChain.xml":
                    continue
                target.writestr(item, data)
    return out_path


# --------------------------------------------------------------------------------------------
# Figure 1.4 workbook (openpyxl)
# --------------------------------------------------------------------------------------------
GROUP_STYLE = {   # FM "Academic Slate" palette
    "ae": ("Advanced economies", "4682B4", "AE excl. US (weighted avg.)", "United States"),
    "em": ("Emerging markets", "FFA000", "EM excl. China (weighted avg.)", "China"),
    "lic": ("Low-income developing countries", "C62828", "LIDC (weighted avg.)", None),
}
VARIABLE_TITLES = {"debt": "Government debt", "interest": "Interest payments",
                   "primary_balance": "Primary balance"}


def _band_tint(hex_color: str, share: float = 0.3) -> str:
    """Opaque light tint of a colour (the FM chart uses the colour at 25% opacity on white)."""
    rgb = [int(hex_color[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(255 - (255 - c) * share):02X}" for c in rgb)


def _small_title(text: str, size: int = 1000):
    """Chart title in a 10-point font (openpyxl's default title is 14-point)."""
    from openpyxl.chart.text import RichText, Text
    from openpyxl.chart.title import Title
    from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties, RegularTextRun

    props = CharacterProperties(sz=size, b=True)
    paragraph = Paragraph(pPr=ParagraphProperties(defRPr=props), r=[RegularTextRun(rPr=props, t=text)])
    return Title(tx=Text(rich=RichText(p=[paragraph])), overlay=False)


def write_fiscal_indicator_workbook(figure: pd.DataFrame, long: pd.DataFrame, out_path: str | Path,
                                    notes: Sequence[str] = ()) -> Path:
    """Sheets: chart (3 x 3 panels: variable x group), data (FM CSV layout), detail (long), notes."""
    from openpyxl import Workbook
    from openpyxl.chart import AreaChart, LineChart, Reference
    from openpyxl.chart.legend import LegendEntry
    from openpyxl.chart.series import SeriesLabel
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    chart_sheet = book.active
    chart_sheet.title = "chart"
    data = book.create_sheet("data")

    # Data sheet: year + for every panel: p25, IQR (band height), group avg, country, global.
    data.cell(row=1, column=1, value="year")
    for row, year in enumerate(figure["year"].tolist(), start=2):
        data.cell(row=row, column=1, value=int(year))
    last = len(figure) + 1
    col = 2
    panels: dict[tuple[str, str], dict[str, int]] = {}
    for var in VARIABLE_TITLES:
        for key in GROUP_STYLE:
            columns = {"p25": f"{var}_{key}_p25", "iqr": None, "wavg": f"{var}_{key}_wavg",
                       "country": f"{var}_{'usa' if key == 'ae' else 'chn'}" if key != "lic" else None,
                       "global": f"{var}_global"}
            positions = {}
            for part, source in columns.items():
                if part == "iqr":
                    series = figure[f"{var}_{key}_p75"] - figure[f"{var}_{key}_p25"]
                    header = f"{var}_{key}_iqr"
                elif source is None:
                    continue
                else:
                    series, header = figure[source], source
                data.cell(row=1, column=col, value=header)
                for row, value in enumerate(series.tolist(), start=2):
                    if not _is_blank(value):
                        data.cell(row=row, column=col, value=float(value))
                positions[part] = col
                col += 1
            panels[(var, key)] = positions
    for row in data.iter_rows(min_row=2, min_col=2):
        for cell in row:
            cell.number_format = "0.0"

    categories = Reference(data, min_col=1, min_row=2, max_row=last)
    width, height = 11.5, 8.5
    for r, var in enumerate(VARIABLE_TITLES):
        for c, (key, (group_name, color, line_name, country_name)) in enumerate(GROUP_STYLE.items()):
            pos = panels[(var, key)]
            band = AreaChart(grouping="stacked")
            band.add_data(Reference(data, min_col=pos["p25"], min_row=2, max_row=last))
            band.add_data(Reference(data, min_col=pos["iqr"], min_row=2, max_row=last))
            band.set_categories(categories)
            base, iqr = band.series
            base.tx = SeriesLabel(v="p25")
            base.graphicalProperties = GraphicalProperties(noFill=True)
            base.graphicalProperties.line = LineProperties(noFill=True)
            iqr.tx = SeriesLabel(v="Interquartile range")
            iqr.graphicalProperties = GraphicalProperties(solidFill=_band_tint(color))
            iqr.graphicalProperties.line = LineProperties(noFill=True)
            lines = LineChart()
            specs = [("wavg", color, "solid", line_name), ("country", color, "sysDot", country_name),
                     ("global", "757575", "solid", "Global (weighted avg.)")]
            for part, line_color, dash, name in specs:
                if part not in pos:
                    continue
                lines.add_data(Reference(data, min_col=pos[part], min_row=2, max_row=last))
                series = lines.series[-1]
                series.tx = SeriesLabel(v=name)
                series.smooth = False
                series.graphicalProperties.line.solidFill = line_color
                series.graphicalProperties.line.width = 28575 if part != "global" else 22225
                series.graphicalProperties.line.dashStyle = dash
            lines.set_categories(categories)
            band += lines
            band.title = _small_title(f"{VARIABLE_TITLES[var]}: {group_name}")
            if c == 0:
                band.y_axis.title = "Percent of GDP"
            band.x_axis.tickLblPos = "low"            # keep year labels below negative values
            band.y_axis.majorGridlines = None
            band.x_axis.tickLblSkip = 5
            band.x_axis.delete = False
            band.y_axis.delete = False
            band.legend.position = "b"
            band.legend.legendEntry = [LegendEntry(idx=0, delete=True)]   # hide the invisible p25 base
            band.width, band.height = width, height
            anchor = f"{col_letter(1 + c * 8)}{1 + r * 18}"
            chart_sheet.add_chart(band, anchor)

    detail = book.create_sheet("detail")
    detail.append(list(long.columns))
    for record in long.itertuples(index=False):
        detail.append([None if _is_blank(value) else value for value in record])
    info = book.create_sheet("notes")
    for row, note in enumerate(notes, start=1):
        info.cell(row=row, column=1, value=note)
    info.column_dimensions["A"].width = 120
    book.save(out_path)
    return out_path
