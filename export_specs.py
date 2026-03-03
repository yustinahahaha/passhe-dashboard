"""
export_specs.py - Generate Specs_Updated.xlsx documenting all 5 PASSHE dashboard views.
"""
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

OUT = r"C:\Users\YustinaSaleh\OneDrive - Burning Glass Institute\Documents\Passhe\Specs_Updated.xlsx"

# ── Styles ──────────────────────────────────────────────────────────────
BOLD = Font(bold=True)
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
HEADER_FILL = PatternFill("solid", fgColor="1B3A5C")
SOURCE_FONT = Font(italic=True, color="555555", size=10)
VIEW_FONT = Font(bold=True, size=12)
WRAP = Alignment(wrap_text=True, vertical="top")
THIN = Side(style="thin", color="AAAAAA")
BORDER = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)

# Column layout:
# A = View#   B = View name
# C-J = Regional metrics  (8 cols)
# K-R = State metrics     (8 cols)
REG_START = 3   # col C
REG_END = 10    # col J
ST_START = 11   # col K
ST_END = 18     # col R
TOTAL_COLS = 18

# ── View definitions ────────────────────────────────────────────────────
VIEWS = [
    {
        "num": "View 1",
        "name": "KPI Cards",
        "regional": [
            "Employment",
            "Share of State Emp",
            "Share of State Postings",
            "Median Wages",
            "Unemployment Rate",
            "Projected Growth",
        ],
        "state": [
            "Employment",
            "Share of State Emp",
            "(n/a)",
            "Median Wages",
            "Unemployment Rate",
            "Projected Growth",
        ],
        "sources_reg": [
            "QCEW",
            "QCEW",
            "QCEW (postings 2020-2024)",
            "QCEW",
            "ACS",
            "LTEP (2022-2032)",
        ],
        "sources_st": [
            "QCEW",
            "QCEW",
            "",
            "QCEW",
            "ACS",
            "LTEP (2022-2032)",
        ],
    },
    {
        "num": "View 2",
        "name": "Industry Concentration & Performance Table",
        "regional": [
            "Employment Share",
            "Postings Share",
            "Median Wages",
            "Unemployment Rate",
            "Projected Growth",
            "Combined Index",
        ],
        "state": [
            "Employment Share",
            "Postings Share",
            "Median Wages",
            "Unemployment Rate",
            "Projected Growth",
            "Combined Index",
        ],
        "sources_reg": [
            "QCEW",
            "QCEW (postings 2020-2024)",
            "QCEW",
            "ACS",
            "LTEP (2022-2032)",
            "Calculated (equal-weight avg of 5 metrics)",
        ],
        "sources_st": [
            "QCEW",
            "QCEW",
            "QCEW",
            "ACS",
            "LTEP",
            "Calculated",
        ],
        "note": "Color: quintile deviation of region vs. state industry average",
    },
    {
        "num": "View 3",
        "name": "Industry Landscape (Bubble Chart)",
        "regional": [
            "Projected Growth (y-axis)",
            "Median Wages (x-axis)",
            "Employment (bubble size)",
        ],
        "state": [
            "(median reference lines from regional data)",
        ],
        "sources_reg": [
            "LTEP (2022-2032)",
            "QCEW",
            "QCEW",
        ],
        "sources_st": [
            "",
        ],
        "note": "Quadrant labels: Opportunity Engines, Mobility Gaps, Thinning Launchpads, Redeployment Opportunities",
    },
    {
        "num": "View 4",
        "name": "Talent Mobilization (Scatter Chart)",
        "regional": [
            "Opportunity Percentile (x-axis)",
            "Projected Growth (y-axis)",
            "Employment / Postings (bubble size)",
            "Automation Score",
            "Augmentation Score",
            "AI Quadrant (bubble color)",
        ],
        "state": [
            "(n/a)",
        ],
        "sources_reg": [
            "JTM (jtm_opportunity_score)",
            "JTM (pa_projected_emp_pct_change)",
            "JTM (postings_obs_local / oews_total_employment_local)",
            "Felten (Direct weighted exposure)",
            "Felten (Complementary weighted exposure)",
            "Felten (occ_exposure.xlsx Quadrant)",
        ],
        "sources_st": [
            "",
        ],
        "note": "AI Quadrant colors: Purple=Hi Auto+Hi Aug, Red=Hi Auto+Lo Aug, Gray=Lo Auto+Lo Aug, Blue=Lo Auto+Hi Aug",
    },
    {
        "num": "View 5",
        "name": "Occupation Details Table",
        "regional": [
            "Share of Emp",
            "Share of Postings",
            "Projected Growth",
            "Median Wage",
            "Automation",
            "Augmentation",
            "Opportunity Score",
        ],
        "state": [
            "Share of Emp (for LQ)",
            "Share of Postings (for LQ)",
        ],
        "sources_reg": [
            "JTM (oews_total_employment_local)",
            "JTM (postings_obs_local)",
            "JTM (pa_projected_emp_pct_change)",
            "JTM (oews_weighted_median_salary_local)",
            "Felten (Direct weighted exposure)",
            "Felten (Complementary weighted exposure)",
            "JTM (jtm_opportunity_score, percentile)",
        ],
        "sources_st": [
            "JTM (state share)",
            "JTM (state share)",
        ],
        "note": "Hierarchical: Career Category > SubCategory > SOC. Color: LQ for share cols; percentile quintiles for others. Taxonomy: SOC Revised Taxonomy (20240326).xlsx",
    },
]


def build_workbook():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dashboard Specs"

    # Column widths
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 38
    for c in range(REG_START, TOTAL_COLS + 1):
        ws.column_dimensions[get_column_letter(c)].width = 22

    # ── Title row ───────────────────────────────────────────────────────
    row = 1
    ws.cell(row, 1, "PASSHE Program Strategy Navigator - Dashboard Specifications")
    ws.cell(row, 1).font = Font(bold=True, size=14, color="1B3A5C")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=TOTAL_COLS)

    # ── Column group headers ────────────────────────────────────────────
    row = 3
    ws.cell(row, 1, "View").font = BOLD
    ws.cell(row, 2, "View Name").font = BOLD
    _write_header(ws, row, REG_START, REG_END, "Regional")
    _write_header(ws, row, ST_START, ST_END, "State (Benchmark)")

    # ── Write each view ─────────────────────────────────────────────────
    row = 5
    for v in VIEWS:
        row = _write_view(ws, row, v)
        row += 1  # blank spacer row

    # Freeze panes: keep header rows visible
    ws.freeze_panes = "C5"

    wb.save(OUT)
    print(f"Saved: {OUT}")


def _write_header(ws, row, col_start, col_end, label):
    """Merge and format a group header spanning col_start..col_end."""
    ws.merge_cells(start_row=row, start_column=col_start,
                   end_row=row, end_column=col_end)
    cell = ws.cell(row, col_start, label)
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL
    cell.alignment = Alignment(horizontal="center")
    # Fill remaining merged cells with same fill
    for c in range(col_start, col_end + 1):
        ws.cell(row, c).fill = HEADER_FILL
        ws.cell(row, c).border = BORDER


def _write_view(ws, row, view):
    """Write a view block (metrics row + sources row + optional note). Returns next row."""
    # View number & name
    ws.cell(row, 1, view["num"]).font = VIEW_FONT
    ws.cell(row, 2, view["name"]).font = VIEW_FONT

    # Regional metrics
    for i, m in enumerate(view["regional"]):
        c = REG_START + i
        if c <= REG_END:
            cell = ws.cell(row, c, m)
            cell.font = BOLD
            cell.alignment = WRAP
            cell.border = BORDER

    # State metrics
    for i, m in enumerate(view["state"]):
        c = ST_START + i
        if c <= ST_END:
            cell = ws.cell(row, c, m)
            cell.font = BOLD
            cell.alignment = WRAP
            cell.border = BORDER

    # Sources row
    row += 1
    ws.cell(row, 2, "Source").font = SOURCE_FONT
    for i, s in enumerate(view["sources_reg"]):
        c = REG_START + i
        if c <= REG_END and s:
            cell = ws.cell(row, c, s)
            cell.font = SOURCE_FONT
            cell.alignment = WRAP
            cell.border = BORDER
    for i, s in enumerate(view["sources_st"]):
        c = ST_START + i
        if c <= ST_END and s:
            cell = ws.cell(row, c, s)
            cell.font = SOURCE_FONT
            cell.alignment = WRAP
            cell.border = BORDER

    # Optional note row
    if "note" in view:
        row += 1
        ws.cell(row, 2, view["note"]).font = Font(italic=True, size=9, color="888888")
        ws.cell(row, 2).alignment = WRAP
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=TOTAL_COLS)

    return row + 1


if __name__ == "__main__":
    build_workbook()
