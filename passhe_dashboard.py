"""
PASSHE Program Strategy Navigator
==================================
Plotly Dash dashboard for PA workforce development analysis.

Usage:
  python passhe_dashboard.py

Requirements:
  pip install dash dash-bootstrap-components pandas plotly openpyxl
"""

import os
import dash
from dash import dcc, html, callback, Input, Output, State, no_update, ALL, MATCH
import dash_bootstrap_components as dbc
import numpy as np
import pandas as pd
import plotly.graph_objects as go

# ============== DATA LOADING ==============

DATA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "ED_PASSHE", "Data Analysis",
    "industry_insights_2026_02_23.xlsx",
)

df = pd.read_excel(DATA_PATH, sheet_name="All WDA x Industry Data")

# Treat zero unemployment as missing
df.loc[df["total_unemployment_rate_2024_acs"] == 0, "total_unemployment_rate_2024_acs"] = np.nan

REGIONS = sorted(df["wda_region"].unique().tolist())

# ---- JTM occupation data ----
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))

_JTM_PATH = os.path.join(
    r"C:\Users\YustinaSaleh\Downloads",
    "PASSHE_JTM_Full_Analysis_No_Filters_2026_02_26.xlsx",
)
_XWALK_PATH = os.path.join(
    _BASE_DIR, "ED_PASSHE", "Data Analysis",
    "Industry_Occupation_Xwalk.xlsx",
)
_OCC_EXP_PATH = os.path.join(
    _BASE_DIR, "ED_PASSHE", "Data Analysis",
    "occ_exposure.xlsx",
)

_df_subba = pd.read_excel(_JTM_PATH, sheet_name="SubBA_Analysis")
_df_subba["edu_flag"] = "SubBA"
_df_ba = pd.read_excel(_JTM_PATH, sheet_name="BA_Analysis")
_df_ba["edu_flag"] = "BA+"
df_jtm = pd.concat([_df_subba, _df_ba], ignore_index=True)

# ---- Occupation AI exposure data ----
_df_occ_exp = pd.read_excel(_OCC_EXP_PATH, sheet_name="occ_exposure",
                            usecols=["SOC_5", "Direct weighted exposure",
                                     "Complementary weighted exposure", "Quadrant"])
_df_occ_exp = _df_occ_exp.rename(columns={
    "Direct weighted exposure": "ai_automation",
    "Complementary weighted exposure": "ai_augmentation",
    "Quadrant": "ai_quadrant",
})
# Deduplicate: keep first row per SOC_5 (many SOC_6 map to same SOC_5 group)
_df_occ_exp = _df_occ_exp.drop_duplicates(subset=["SOC_5"], keep="first")
# Merge into JTM: JTM soc_5 is 6-digit (xx-xxxx), exposure SOC_5 is 5-digit group (xx-xxx0)
df_jtm["soc_5_group"] = df_jtm["soc_5"].str[:6] + "0"
df_jtm = df_jtm.merge(_df_occ_exp, left_on="soc_5_group", right_on="SOC_5", how="left")
# Assign quadrant label based on 0.5 threshold
_Q_LABELS = {
    1.0: "High Automation, High Augmentation",
    2.0: "High Automation, Low Augmentation",
    3.0: "Low Automation, Low Augmentation",
    4.0: "Low Automation, High Augmentation",
}
_Q_COLORS = {
    1.0: "#7B2D8E",   # purple - high both
    2.0: "#C0392B",   # red    - high auto, low aug
    3.0: "#D6D6D6",   # gray   - low both
    4.0: "#2980B9",   # blue   - low auto, high aug
}
df_jtm["ai_quadrant_label"] = df_jtm["ai_quadrant"].map(_Q_LABELS).fillna("Unknown")
df_jtm["ai_quadrant_color"] = df_jtm["ai_quadrant"].map(_Q_COLORS).fillna("#999")

# ---- SOC Taxonomy (career subcategories) ----
_SOC_TAX_PATH = os.path.join(
    _BASE_DIR, "ED_PASSHE", "Data Analysis",
    "SOC Revised Taxonomy (20240326).xlsx",
)
_df_soc_tax = pd.read_excel(_SOC_TAX_PATH, sheet_name="SOC Taxonomy Final",
                            usecols=["SOC", "Career_Category_Name", "Career_SubCategory_Name"])
_df_soc_tax = _df_soc_tax.drop_duplicates(subset=["SOC"], keep="first")
# Manual mappings for SOC codes missing from taxonomy
_manual_tax = pd.DataFrame([
    ("13-1028", "Business and Management", "Logistics and Supply Chain Specialists"),
    ("13-2028", "Business and Management", "Banking, Insurance, and Lending Specialists"),
    ("21-1018", "Law and Community", "Mental and Behavioral Counselors"),
    ("25-1099", "Education, Curation, and Library Services", "Postsecondary Teachers"),
    ("25-2052", "Education, Curation, and Library Services", "K-12 Special Education Teachers"),
    ("25-9045", "Education, Curation, and Library Services", "Teaching Support and Enrichment Workers"),
    ("29-2018", "Healthcare", "Clinical Laboratory Technologists and Technicians"),
    ("31-1128", "Healthcare", "Healthcare Patient Support Workers"),
    ("39-7018", "Hospitality, Recreation, and Personal Services", "Hospitality and Travel Workers"),
    ("47-4098", "Construction and Excavation", "Construction Trades Workers"),
    ("51-2028", "Production and Manufacturing", "Production Technicians and Assistants"),
    ("51-2098", "Production and Manufacturing", "Production Technicians and Assistants"),
    ("53-1047", "Transportation and Warehousing", "Logistics and Operational Managers"),
    ("55-9999", "Military", "Military Personnel"),
], columns=["SOC", "Career_Category_Name", "Career_SubCategory_Name"])
_df_soc_tax = pd.concat([_df_soc_tax, _manual_tax], ignore_index=True)
df_jtm = df_jtm.merge(_df_soc_tax, left_on="soc_5", right_on="SOC", how="left")

# ---- Pre-compute PA statewide occupation shares (for comparison coloring) ----
# Deduplicate to one row per SOC per region (use SubBA as base)
_state_occ = df_jtm.drop_duplicates(subset=["wda_region", "soc_5"], keep="first").copy()
_state_total_emp_jtm = _state_occ["oews_total_employment_local"].fillna(0).sum()
_state_total_post_jtm = _state_occ["postings_obs_local"].fillna(0).sum()
# State share by SOC
_state_occ_shares = _state_occ.groupby("soc_5").agg(
    state_emp=("oews_total_employment_local", lambda x: x.fillna(0).sum()),
    state_post=("postings_obs_local", lambda x: x.fillna(0).sum()),
).reset_index()
_state_occ_shares["state_emp_share"] = _state_occ_shares["state_emp"] / max(_state_total_emp_jtm, 1) * 100
_state_occ_shares["state_post_share"] = _state_occ_shares["state_post"] / max(_state_total_post_jtm, 1) * 100
# State share by Career Category
_state_cat_shares = _state_occ.dropna(subset=["Career_Category_Name"]).groupby("Career_Category_Name").agg(
    state_emp=("oews_total_employment_local", lambda x: x.fillna(0).sum()),
    state_post=("postings_obs_local", lambda x: x.fillna(0).sum()),
).reset_index()
_state_cat_shares["state_emp_share"] = _state_cat_shares["state_emp"] / max(_state_total_emp_jtm, 1) * 100
_state_cat_shares["state_post_share"] = _state_cat_shares["state_post"] / max(_state_total_post_jtm, 1) * 100
STATE_CAT_SHARES = dict(zip(_state_cat_shares["Career_Category_Name"],
                            zip(_state_cat_shares["state_emp_share"], _state_cat_shares["state_post_share"])))
# State share by Career SubCategory
_state_subcat_shares = _state_occ.dropna(subset=["Career_SubCategory_Name"]).groupby("Career_SubCategory_Name").agg(
    state_emp=("oews_total_employment_local", lambda x: x.fillna(0).sum()),
    state_post=("postings_obs_local", lambda x: x.fillna(0).sum()),
).reset_index()
_state_subcat_shares["state_emp_share"] = _state_subcat_shares["state_emp"] / max(_state_total_emp_jtm, 1) * 100
_state_subcat_shares["state_post_share"] = _state_subcat_shares["state_post"] / max(_state_total_post_jtm, 1) * 100
STATE_SUBCAT_SHARES = dict(zip(_state_subcat_shares["Career_SubCategory_Name"],
                               zip(_state_subcat_shares["state_emp_share"], _state_subcat_shares["state_post_share"])))
# State share by individual SOC
STATE_SOC_SHARES = dict(zip(_state_occ_shares["soc_5"],
                            zip(_state_occ_shares["state_emp_share"], _state_occ_shares["state_post_share"])))

# Industry-occupation crosswalk (filter >= 1% share)
df_xwalk = pd.read_excel(
    _XWALK_PATH,
    sheet_name="emp_ind_occ_national_xwalked (2",
)
df_xwalk = df_xwalk[df_xwalk["share_ind"] >= 0.01].copy()

# Map SOC -> industries via crosswalk
# Creates a lookup: {soc_code: [industry1, industry2, ...]}
_soc_to_industries = df_xwalk.groupby("soc_2019_5")["industry_description"].apply(list).to_dict()

# Get unique industries that appear in the crosswalk
XWALK_INDUSTRIES = sorted(df_xwalk["industry_description"].dropna().unique().tolist())

# ============== COLUMN ALIASES ==============

_emp_col = "annual_avg_employed_2024_qcew"
_pay_col = "avg_annual_pay_2024_qcew"
_unemp_col = "total_unemployment_rate_2024_acs"
_emp2022_col = "employment_2022_ltep"
_emp2032_col = "employment_2032_ltep"
_pct_change_col = "percent_change_ltep"
_postings_col = "N_postings_2020_to_2024"

# ============== STATE-LEVEL OVERALL AVERAGES (for KPI cards) ==============

STATE_TOTAL_EMP = df[_emp_col].sum()
STATE_TOTAL_POSTINGS = df[_postings_col].sum()

_vw = df[[_pay_col, _emp_col]].dropna()
STATE_AVG_WAGE = (_vw[_pay_col] * _vw[_emp_col]).sum() / _vw[_emp_col].sum()

_vu = df[[_unemp_col, _emp_col]].dropna()
STATE_AVG_UNEMP = (_vu[_unemp_col] * _vu[_emp_col]).sum() / _vu[_emp_col].sum()

_vp = df[[_emp2022_col, _emp2032_col]].dropna()
STATE_PROJ_GROWTH = (
    (_vp[_emp2032_col].sum() - _vp[_emp2022_col].sum())
    / _vp[_emp2022_col].sum() * 100
)

# ============== STATE AVERAGES PER INDUSTRY (for table benchmarking) ==============
# For each industry: what % of statewide employment is in this industry?
# Then compare region's share to the state share.

def _build_state_industry_avgs():
    avgs = {}
    for naics_name, grp in df.groupby("naics2_name"):
        # Employment share: industry's share of total state employment
        ind_state_emp = grp[_emp_col].sum()
        state_emp_share = ind_state_emp / STATE_TOTAL_EMP * 100

        # Postings share: industry's share of total state postings
        ind_state_postings = grp[_postings_col].sum()
        state_postings_share = ind_state_postings / STATE_TOTAL_POSTINGS * 100

        # Wages: employment-weighted average across all regions
        vw = grp[[_pay_col, _emp_col]].dropna()
        avg_wage = (
            (vw[_pay_col] * vw[_emp_col]).sum() / vw[_emp_col].sum()
            if len(vw) and vw[_emp_col].sum() > 0 else np.nan
        )

        # Unemployment: employment-weighted average across all regions
        vu = grp[[_unemp_col, _emp_col]].dropna()
        avg_unemp = (
            (vu[_unemp_col] * vu[_emp_col]).sum() / vu[_emp_col].sum()
            if len(vu) and vu[_emp_col].sum() > 0 else np.nan
        )

        # Growth: aggregate from base/projected employment
        vp = grp[[_emp2022_col, _emp2032_col]].dropna()
        avg_growth = (
            (vp[_emp2032_col].sum() - vp[_emp2022_col].sum())
            / vp[_emp2022_col].sum() * 100
            if len(vp) and vp[_emp2022_col].sum() > 0 else np.nan
        )

        avgs[naics_name] = {
            "emp_share": state_emp_share,
            "postings_share": state_postings_share,
            "wages": avg_wage,
            "unemp": avg_unemp,
            "growth": avg_growth,
        }
    return avgs


STATE_IND_AVGS = _build_state_industry_avgs()

# ============== COLOR / QUINTILE LOGIC ==============

BLUE = "#1B3A5C"
GRAY = "#9E9E9E"
RED = "#C44B2B"
TOLERANCE = 0.05

QUINTILE_COLORS = {
    "sig-below": "#C47A2B",
    "below": "#D9B88C",
    "on-par": "#D6D6D6",
    "above": "#5B8FA8",
    "sig-above": "#1B3A5C",
}
QUINTILE_TEXT = {
    "sig-below": "#FFFFFF",
    "below": "#333333",
    "on-par": "#333333",
    "above": "#FFFFFF",
    "sig-above": "#FFFFFF",
}


def compare_color(value, state_avg, higher_is_better=True):
    if pd.isna(value) or pd.isna(state_avg) or state_avg == 0:
        return GRAY
    ratio = value / state_avg
    if abs(ratio - 1.0) <= TOLERANCE:
        return GRAY
    if higher_is_better:
        return BLUE if value > state_avg else RED
    else:
        return BLUE if value < state_avg else RED


def deviation_quintile(value, state_avg, higher_is_better=True):
    """Quintile based on % deviation from state industry average.
    >20% better=sig-above, 5-20%=above, within 5%=on-par,
    5-20% worse=below, >20% worse=sig-below.
    """
    if pd.isna(value) or pd.isna(state_avg) or state_avg == 0:
        return "on-par"
    ratio = value / state_avg if higher_is_better else state_avg / value
    if ratio >= 1.20:
        return "sig-above"
    if ratio >= 1.05:
        return "above"
    if ratio >= 0.95:
        return "on-par"
    if ratio >= 0.80:
        return "below"
    return "sig-below"


def deviation_score(value, state_avg, higher_is_better=True):
    """0-100 score from deviation. ratio 0.6->0, 1.0->50, 1.4+->100."""
    if pd.isna(value) or pd.isna(state_avg) or state_avg == 0:
        return np.nan
    ratio = value / state_avg if higher_is_better else state_avg / value
    return max(0, min(100, ((ratio - 0.6) / 0.8) * 100))


# ============== KPI METRICS ==============

def calc_region_metrics(region):
    rd = df[df["wda_region"] == region]
    total_emp = rd[_emp_col].sum()
    share_of_state = total_emp / STATE_TOTAL_EMP * 100 if STATE_TOTAL_EMP else 0

    vw = rd[[_pay_col, _emp_col]].dropna()
    median_wage = (
        (vw[_pay_col] * vw[_emp_col]).sum() / vw[_emp_col].sum()
        if len(vw) and vw[_emp_col].sum() > 0 else np.nan
    )

    vu = rd[[_unemp_col, _emp_col]].dropna()
    unemp_rate = (
        (vu[_unemp_col] * vu[_emp_col]).sum() / vu[_emp_col].sum()
        if len(vu) and vu[_emp_col].sum() > 0 else np.nan
    )

    vp = rd[[_emp2022_col, _emp2032_col]].dropna()
    proj_growth = (
        (vp[_emp2032_col].sum() - vp[_emp2022_col].sum())
        / vp[_emp2022_col].sum() * 100
        if len(vp) and vp[_emp2022_col].sum() > 0 else np.nan
    )

    region_postings = rd[_postings_col].sum()
    postings_share = region_postings / STATE_TOTAL_POSTINGS * 100 if STATE_TOTAL_POSTINGS else 0

    return {
        "total_emp": total_emp, "share_of_state": share_of_state,
        "median_wage": median_wage, "unemp_rate": unemp_rate,
        "proj_growth": proj_growth, "postings_share": postings_share,
    }


# ============== INDUSTRY TABLE DATA ==============

def calc_industry_table(region):
    rd = df[df["wda_region"] == region].copy()
    rd = rd[rd[_emp_col] >= 50]  # exclude industries with < 50 employment
    region_total_emp = rd[_emp_col].sum()

    # Employment share: what % of THIS region's employment is in this industry
    rd["emp_share"] = rd[_emp_col] / region_total_emp * 100 if region_total_emp else 0

    # Postings share: what % of THIS region's postings are in this industry
    region_total_postings = rd[_postings_col].sum()
    rd["postings_share"] = rd[_postings_col] / region_total_postings * 100 if region_total_postings else 0

    rd["wages"] = rd[_pay_col]
    rd["unemp"] = rd[_unemp_col]
    rd["growth"] = rd[_pct_change_col]

    # Quintile classes: compare region's industry share/metric to state industry avg
    def _q(row, metric, higher_is_better):
        sa = STATE_IND_AVGS.get(row["naics2_name"], {}).get(metric)
        return deviation_quintile(row[metric], sa, higher_is_better)

    def _s(row, metric, higher_is_better):
        sa = STATE_IND_AVGS.get(row["naics2_name"], {}).get(metric)
        return deviation_score(row[metric], sa, higher_is_better)

    rd["q_emp_share"] = rd.apply(lambda r: _q(r, "emp_share", True), axis=1)
    rd["q_postings_share"] = rd.apply(lambda r: _q(r, "postings_share", True), axis=1)
    rd["q_wages"] = rd.apply(lambda r: _q(r, "wages", True), axis=1)
    rd["q_unemp"] = rd.apply(lambda r: _q(r, "unemp", False), axis=1)
    rd["q_growth"] = rd.apply(lambda r: _q(r, "growth", True), axis=1)

    # Combined index (5 metrics, equal weight)
    rd["s_emp_share"] = rd.apply(lambda r: _s(r, "emp_share", True), axis=1)
    rd["s_postings_share"] = rd.apply(lambda r: _s(r, "postings_share", True), axis=1)
    rd["s_wages"] = rd.apply(lambda r: _s(r, "wages", True), axis=1)
    rd["s_unemp"] = rd.apply(lambda r: _s(r, "unemp", False), axis=1)
    rd["s_growth"] = rd.apply(lambda r: _s(r, "growth", True), axis=1)

    score_cols = ["s_emp_share", "s_postings_share", "s_wages", "s_unemp", "s_growth"]
    rd["combined_index"] = rd[score_cols].mean(axis=1, skipna=True)
    rd["q_index"] = rd["combined_index"].apply(
        lambda v: (
            "sig-above" if v >= 70 else
            "above" if v >= 57 else
            "on-par" if v >= 43 else
            "below" if v >= 30 else
            "sig-below"
        ) if not pd.isna(v) else "on-par"
    )

    return rd[
        ["naics2_name", "emp_share", "postings_share", "wages", "unemp", "growth",
         "q_emp_share", "q_postings_share", "q_wages", "q_unemp", "q_growth",
         "combined_index", "q_index"]
    ].reset_index(drop=True)


# ============== APP SETUP ==============

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    suppress_callback_exceptions=True,
)
app.title = "PASSHE Program Strategy Navigator"

# Inject CSS to force pointer cursor on Plotly chart drag areas
app.index_string = app.index_string.replace(
    "</head>",
    """<style>
    .js-plotly-plot .plotly .drag,
    .js-plotly-plot .plotly .nsewdrag,
    .js-plotly-plot .plotly .nsdrag,
    .js-plotly-plot .plotly .ewdrag {
        cursor: pointer !important;
    }
    .toggle-container {
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .toggle-option {
        font-size: 14px;
        color: #999;
        font-weight: 500;
        transition: color 0.2s;
        cursor: pointer;
        white-space: nowrap;
    }
    .toggle-option.active {
        color: #1B3A5C;
        font-weight: 700;
    }
    .form-switch .form-check-input {
        width: 44px;
        height: 22px;
        cursor: pointer;
        background-color: #5B8FA8;
        border: none;
        background-image: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='white'/%3e%3c/svg%3e");
    }
    .form-switch .form-check-input:checked {
        background-color: #5B8FA8;
        background-image: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='white'/%3e%3c/svg%3e");
    }
    .form-switch .form-check-input:focus {
        box-shadow: none;
        background-image: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' viewBox='-4 -4 8 8'%3e%3ccircle r='3' fill='white'/%3e%3c/svg%3e");
    }
    </style></head>""",
)

# ============== TABLE CONFIG ==============

TABLE_COLS = [
    {"key": "naics2_name", "label": "Industry", "sortable": True},
    {"key": "emp_share", "label": "Employment Share", "sortable": True},
    {"key": "postings_share", "label": "Postings Share", "sortable": True},
    {"key": "wages", "label": "Median Wages", "sortable": True},
    {"key": "unemp", "label": "Unemployment Rate", "sortable": True},
    {"key": "growth", "label": "Projected Growth", "sortable": True},
    {"key": "combined_index", "label": "Combined Index", "sortable": True},
]

SORT_ARROWS = {"asc": " \u25B2", "desc": " \u25BC"}
CELL_GAP = "3px solid #eee"

# ============== LAYOUT ==============

def make_kpi_card(card_id):
    """Placeholder div; content filled by callback."""
    return html.Div(id=card_id, style={
        "flex": "1 1 0", "minWidth": "0",
        "borderRight": "1px solid #eee",
    })


# ============== SIDEBAR ==============

SIDEBAR_STYLE = {
    "position": "fixed",
    "top": 0, "left": 0, "bottom": 0,
    "width": "220px",
    "padding": "20px 0",
    "backgroundColor": "#f9f9fb",
    "borderRight": "1px solid #e0e0e0",
    "overflowY": "auto",
    "zIndex": "100",
}

SIDEBAR_LINK = {
    "display": "block", "padding": "8px 20px", "fontSize": "13px",
    "color": "#555", "textDecoration": "none", "cursor": "pointer",
}
SIDEBAR_LINK_ACTIVE = {
    **SIDEBAR_LINK,
    "color": "#1B3A5C", "fontWeight": "600",
    "borderLeft": "3px solid #C47A2B",
    "backgroundColor": "#f0f0f5",
    "paddingLeft": "17px",
}
SIDEBAR_SECTION = {
    "padding": "10px 20px 4px", "fontSize": "13px",
    "fontWeight": "700", "color": "#1B3A5C",
    "display": "flex", "alignItems": "center", "gap": "8px",
}

sidebar = html.Div(
    [
        # Branding
        html.Div(
            [
                html.Div("PASSHE", style={
                    "fontSize": "18px", "fontWeight": "800", "color": "#1B3A5C",
                }),
                html.Div("Program Strategy", style={
                    "fontSize": "13px", "color": "#555", "lineHeight": "1.2",
                }),
                html.Div("Navigator", style={
                    "fontSize": "13px", "color": "#555", "lineHeight": "1.2",
                }),
            ],
            style={"padding": "0 20px 16px", "borderBottom": "1px solid #e0e0e0", "marginBottom": "12px"},
        ),

        # Regional Workforce section
        html.Div(
            [html.Span("\u2302", style={"fontSize": "14px"}), " Regional Workforce"],
            style=SIDEBAR_SECTION,
        ),
        html.A("Understand Workforce", href="#section-workforce", id="nav-tab1",
               n_clicks=0, style=SIDEBAR_LINK_ACTIVE),
        html.A("Economic Mobility Drivers", href="#section-drivers", id="nav-tab2",
               n_clicks=0, style=SIDEBAR_LINK),
        html.A("Talent Mobilization", href="#section-talent", id="nav-tab3",
               n_clicks=0, style=SIDEBAR_LINK),

        # Program Outcomes section
        html.Div(
            [html.Span("\u2261", style={"fontSize": "14px"}), " Program Outcomes"],
            style={**SIDEBAR_SECTION, "marginTop": "16px"},
        ),
        html.Div("Performance Overview", style={**SIDEBAR_LINK, "color": "#aaa", "cursor": "default"}),
        html.Div("Program Action Plan", style={**SIDEBAR_LINK, "color": "#aaa", "cursor": "default"}),
    ],
    style=SIDEBAR_STYLE,
)


# ============== TOP NAVIGATION STEPPER ==============

_NAV_STEPS = [
    {"id": "step-workforce", "label": "Opportunities and\nChallenges", "section": "section-workforce"},
    {"id": "step-drivers", "label": "Economic Mobility\nDrivers", "section": "section-drivers"},
    {"id": "step-talent", "label": "Mobilize Talent", "section": "section-talent"},
    {"id": "step-roles", "label": "High-Mobility Roles", "section": "section-roles"},
]


def build_top_nav():
    """Stepper-style top navigation bar."""
    steps = []
    for i, s in enumerate(_NAV_STEPS):
        is_first = i == 0
        # Dot
        dot_style = {
            "width": "12px", "height": "12px", "borderRadius": "50%",
            "backgroundColor": "#C47A2B" if is_first else "#ccc",
            "flexShrink": "0",
        }
        # Label
        label_style = {
            "fontSize": "11px", "textAlign": "center", "lineHeight": "1.3",
            "color": "#1B3A5C" if is_first else "#888",
            "fontWeight": "600" if is_first else "400",
            "marginTop": "6px", "whiteSpace": "pre-line",
        }
        if is_first:
            label_style["textDecoration"] = "underline"
            label_style["textUnderlineOffset"] = "3px"

        step_div = html.Div(
            [html.Div(style=dot_style), html.Div(s["label"], style=label_style)],
            style={
                "display": "flex", "flexDirection": "column",
                "alignItems": "center", "zIndex": "1", "cursor": "pointer",
            },
            id=s["id"],
        )

        if i > 0:
            # Connecting line before this dot
            steps.append(html.Div(style={
                "flex": "1", "height": "2px", "backgroundColor": "#ddd",
                "alignSelf": "flex-start", "marginTop": "5px",
            }))
        steps.append(step_div)

    return html.Div(
        html.Div(
            steps,
            style={
                "display": "flex", "alignItems": "flex-start",
                "justifyContent": "center", "gap": "0",
                "maxWidth": "700px", "margin": "0 auto",
            },
        ),
        style={
            "padding": "14px 20px", "marginBottom": "24px",
            "borderBottom": "1px solid #e0e0e0",
            "backgroundColor": "#fafafa", "borderRadius": "8px 8px 0 0",
        },
    )


# ============== TAB CONTENT ==============

# Tab 1: Understand Workforce (current content)
tab1_content = html.Div([
    # Top navigation stepper
    build_top_nav(),

    # Section header
    html.Div(id="section-workforce"),
    html.H5(
        id="title-workforce",
        style={"color": "#1B3A5C", "fontWeight": "600", "marginBottom": "4px"},
    ),
    html.P(
        "Understand workforce composition across Western PA regions",
        style={"color": "#666", "fontSize": "14px", "marginBottom": "16px"},
    ),

    # Region dropdown
    dbc.Row(
        dbc.Col(
            [
                html.Label("Region", style={
                    "fontSize": "13px", "color": "#666", "marginBottom": "4px",
                }),
                dcc.Dropdown(
                    id="region-dropdown",
                    options=[{"label": r, "value": r} for r in REGIONS],
                    value="Three Rivers",
                    clearable=False,
                    style={"width": "300px"},
                ),
            ],
            width=4,
        ),
        style={"marginBottom": "24px"},
    ),

    # KPI Cards - single continuous container
    html.Div(
        html.Div(
            [
                make_kpi_card("card-employment"),
                make_kpi_card("card-emp-share"),
                make_kpi_card("card-postings"),
                make_kpi_card("card-wages"),
                make_kpi_card("card-unemployment"),
                make_kpi_card("card-growth"),
            ],
            style={
                "display": "flex", "flexDirection": "row",
                "alignItems": "stretch",
            },
        ),
        style={
            "border": "1px solid #e0e0e0", "borderRadius": "8px",
            "backgroundColor": "white", "marginBottom": "30px",
            "boxShadow": "0 1px 3px rgba(0,0,0,0.08)",
            "overflow": "hidden",
        },
    ),

    # Industry table
    html.H5(
        id="title-table",
        style={"color": "#1B3A5C", "fontWeight": "600", "marginBottom": "4px"},
    ),
    html.P(
        "Compared against statewide average for each industry. Click any column header to sort.",
        style={"color": "#888", "fontSize": "13px", "marginBottom": "4px"},
    ),
    html.P(
        html.A(
            ["\u261E  Click an industry to view its occupations below  \u25BC"],
            href="#section-talent",
            style={
                "color": "#C47A2B", "fontSize": "12px", "fontWeight": "600",
                "textDecoration": "none", "cursor": "pointer",
            },
        ),
        style={"marginBottom": "16px"},
    ),
    html.Div(id="industry-table"),

    # ---- Economic Drivers bubble chart ----
    html.Div(id="section-drivers", style={"paddingTop": "40px"}),
    html.H5(
        id="title-bubble",
        style={"color": "#1B3A5C", "fontWeight": "600", "marginBottom": "4px"},
    ),
    html.P(
        "Bubble size reflects employment. Dashed lines show regional median. Click a bubble to drill down.",
        style={"color": "#888", "fontSize": "13px", "marginBottom": "8px"},
    ),
    html.Div(
        [
            html.Label("Region", style={
                "fontSize": "12px", "color": "#666", "marginBottom": "4px",
            }),
            dcc.Dropdown(
                id="bubble-region-dropdown",
                options=[{"label": r, "value": r} for r in REGIONS],
                value="Three Rivers",
                clearable=False,
                style={"width": "220px"},
            ),
        ],
        style={"marginBottom": "16px"},
    ),
    html.Div(
        dcc.Graph(
            id="bubble-chart",
            config={"displayModeBar": False},
            style={"cursor": "pointer"},
        ),
        style={
            "border": "1px solid #e0e0e0", "borderRadius": "8px",
            "backgroundColor": "white", "padding": "16px",
            "boxShadow": "0 1px 4px rgba(0,0,0,0.08)",
        },
    ),
    html.Div(
        html.A(
            "\u25BC  View Occupation Details Below",
            href="#section-talent",
            style={
                "color": "#C47A2B", "fontSize": "12px", "fontWeight": "600",
                "textDecoration": "none", "cursor": "pointer",
            },
        ),
        style={"textAlign": "center", "padding": "12px 0"},
    ),

    # ---- Talent Mobilization section ----
    html.Div(id="section-talent", style={"paddingTop": "40px"}),
    html.H5(
        id="title-talent",
        style={"color": "#1B3A5C", "fontWeight": "600", "marginBottom": "4px"},
    ),
    html.P(
        "Occupations with \u22651% share in selected industry. Click a table row or pick an industry.",
        style={"color": "#888", "fontSize": "13px", "marginBottom": "16px"},
    ),

    # Controls row: region + industry dropdown + education toggle
    html.Div(
        [
            html.Div(
                [
                    html.Label("Region", style={
                        "fontSize": "12px", "color": "#666", "marginBottom": "4px",
                    }),
                    dcc.Dropdown(
                        id="talent-region-dropdown",
                        options=[{"label": r, "value": r} for r in REGIONS],
                        value="Three Rivers",
                        clearable=False,
                        style={"width": "220px"},
                    ),
                ],
                style={"marginRight": "16px"},
            ),
            html.Div(
                [
                    html.Label("Industry", style={
                        "fontSize": "12px", "color": "#666", "marginBottom": "4px",
                    }),
                    dcc.Dropdown(
                        id="talent-industry-dropdown",
                        options=[{"label": "All Industries", "value": "All Industries"}]
                            + [{"label": i, "value": i} for i in XWALK_INDUSTRIES],
                        value="All Industries",
                        clearable=False,
                        style={"width": "300px"},
                    ),
                ],
                style={"marginRight": "16px"},
            ),
            html.Div([
                html.Span("All Jobs", id="edu-label-left", className="toggle-option active"),
                dbc.Switch(id="edu-switch", value=False, className="mx-2"),
                html.Span("BA+ Jobs", id="edu-label-right", className="toggle-option"),
            ], className="toggle-container", style={"marginRight": "30px"}),
            html.Div([
                html.Span("Career Fields", id="view-label-left", className="toggle-option active"),
                dbc.Switch(id="view-switch", value=False, className="mx-2"),
                html.Span("Detailed Occupations", id="view-label-right", className="toggle-option"),
            ], className="toggle-container"),
        ],
        style={"display": "flex", "alignItems": "flex-end", "marginBottom": "20px"},
    ),

    # Store for selected industry (from table click or dropdown)
    dcc.Store(id="selected-industry", data="All Industries"),
    dcc.Store(id="edu-toggle", data="all"),
    dcc.Store(id="view-toggle", data="career"),

    html.Div(
        dcc.Graph(id="talent-chart", config={"displayModeBar": False}),
        style={
            "border": "1px solid #e0e0e0", "borderRadius": "8px",
            "backgroundColor": "white", "padding": "16px",
            "boxShadow": "0 1px 4px rgba(0,0,0,0.08)",
        },
    ),

    # Occupation table (hierarchical: Category -> Subcategory -> Occupation)
    html.Div(style={"height": "30px"}),
    html.H6(id="occ-table-title", style={"color": "#1B3A5C", "fontWeight": "600", "marginBottom": "12px"}),
    dcc.Store(id="occ-expanded-rows", data=[]),
    dcc.Store(id="occ-sort-state", data={"col": "emp_share", "dir": "desc"}),
    html.Div(id="occ-table-container"),
])


# ============== MAIN LAYOUT ==============

app.layout = html.Div([
    dcc.Store(id="sort-state", data={"col": "combined_index", "dir": "desc"}),
    html.Div(id="scroll-dummy", style={"display": "none"}),

    sidebar,

    # Main content area (offset for sidebar)
    html.Div(
        [
            # Dashboard title bar
            html.Div(
                html.H4(
                    "PASSHE Program Strategy Navigator",
                    style={
                        "color": "#1B3A5C", "fontWeight": "700", "margin": "0",
                        "fontSize": "22px",
                    },
                ),
                style={
                    "padding": "16px 0", "borderBottom": "2px solid #1B3A5C",
                    "marginBottom": "24px",
                },
            ),

            # All content directly in layout (single scrollable page)
            tab1_content,
        ],
        style={
            "marginLeft": "220px", "padding": "0 32px",
            "paddingBottom": "60px", "maxWidth": "1200px",
        },
    ),
])

# ============== CLIENTSIDE AUTO-SCROLL ==============
# When selected-industry changes (from table/bubble click), scroll to talent section

app.clientside_callback(
    """
    function(industry) {
        var el = document.getElementById('section-talent');
        if (el) {
            el.scrollIntoView({behavior: 'smooth', block: 'start'});
        }
        return '';
    }
    """,
    Output("scroll-dummy", "children"),
    Input("selected-industry", "data"),
    prevent_initial_call=True,
)

# Stepper clicks -> scroll to section
app.clientside_callback(
    """
    function(n1, n2, n3, n4) {
        var ctx = dash_clientside.callback_context;
        if (!ctx.triggered.length) return '';
        var mapping = {
            'step-workforce': 'section-workforce',
            'step-drivers': 'section-drivers',
            'step-talent': 'section-talent',
            'step-roles': 'section-roles'
        };
        var btn = ctx.triggered[0].prop_id.split('.')[0];
        var target = mapping[btn];
        if (target) {
            var el = document.getElementById(target);
            if (el) el.scrollIntoView({behavior: 'smooth', block: 'start'});
        }
        return '';
    }
    """,
    Output("scroll-dummy", "children", allow_duplicate=True),
    Input("step-workforce", "n_clicks"),
    Input("step-drivers", "n_clicks"),
    Input("step-talent", "n_clicks"),
    Input("step-roles", "n_clicks"),
    prevent_initial_call=True,
)

# Sidebar nav clicks -> scroll to section
app.clientside_callback(
    """
    function(n1, n2, n3) {
        var ctx = dash_clientside.callback_context;
        if (!ctx.triggered.length) return '';
        var mapping = {
            'nav-tab1': 'section-workforce',
            'nav-tab2': 'section-drivers',
            'nav-tab3': 'section-talent'
        };
        var btn = ctx.triggered[0].prop_id.split('.')[0];
        var target = mapping[btn];
        if (target) {
            var el = document.getElementById(target);
            if (el) el.scrollIntoView({behavior: 'smooth', block: 'start'});
        }
        return '';
    }
    """,
    Output("scroll-dummy", "children", allow_duplicate=True),
    Input("nav-tab1", "n_clicks"),
    Input("nav-tab2", "n_clicks"),
    Input("nav-tab3", "n_clicks"),
    prevent_initial_call=True,
)

# ============== CALLBACKS ==============

# ---- Sidebar highlighting ----

@callback(
    Output("nav-tab1", "style"),
    Output("nav-tab2", "style"),
    Output("nav-tab3", "style"),
    Input("nav-tab1", "n_clicks"),
    Input("nav-tab2", "n_clicks"),
    Input("nav-tab3", "n_clicks"),
    prevent_initial_call=True,
)
def highlight_nav(n1, n2, n3):
    ctx = dash.callback_context
    if not ctx.triggered:
        return no_update, no_update, no_update
    btn = ctx.triggered[0]["prop_id"].split(".")[0]
    return tuple(
        SIDEBAR_LINK_ACTIVE if t == btn else SIDEBAR_LINK
        for t in ["nav-tab1", "nav-tab2", "nav-tab3"]
    )


# ---- Sync region dropdowns ----

@callback(
    Output("region-dropdown", "value"),
    Output("bubble-region-dropdown", "value"),
    Output("talent-region-dropdown", "value"),
    Input("region-dropdown", "value"),
    Input("bubble-region-dropdown", "value"),
    Input("talent-region-dropdown", "value"),
    prevent_initial_call=True,
)
def sync_region_dropdowns(main_val, bubble_val, talent_val):
    ctx = dash.callback_context
    if not ctx.triggered:
        return no_update, no_update, no_update
    trigger = ctx.triggered[0]["prop_id"].split(".")[0]
    if trigger == "bubble-region-dropdown":
        return bubble_val, bubble_val, bubble_val
    if trigger == "talent-region-dropdown":
        return talent_val, talent_val, talent_val
    return main_val, main_val, main_val


def _pill_color(accent_color):
    """Return (bg, text) for the title pill based on comparison result."""
    if accent_color == RED:      # worse than benchmark
        return ("#C47A2B", "#FFFFFF")
    if accent_color == BLUE:     # better than benchmark
        return ("#5B8FA8", "#FFFFFF")
    return ("#E8E8E8", "#666")   # on-par or no comparison


def build_card_content(title, main_value, accent_color,
                       benchmark_label=None, is_first=False):
    """Build a single KPI cell matching the reference style.

    - title shown as a colored pill/badge
    - main_value large bold text, colored by comparison
    - benchmark_label e.g. 'State Benchmark: 3.5%'
    - is_first: show left orange accent bar
    """
    pill_bg, pill_fg = _pill_color(accent_color)

    # Value text color: orange when worse, dark navy otherwise
    value_color = "#C47A2B" if accent_color == RED else "#1B3A5C"

    children = []
    # Left accent bar (first card only)
    if is_first:
        children.append(html.Div(style={
            "position": "absolute", "left": "0", "top": "0", "bottom": "0",
            "width": "5px", "backgroundColor": "#C47A2B",
        }))

    children.append(html.Div(
        [
            # Title pill
            html.Span(title, style={
                "display": "inline-block",
                "padding": "3px 10px", "borderRadius": "10px",
                "fontSize": "11px", "fontWeight": "600",
                "backgroundColor": pill_bg, "color": pill_fg,
                "marginBottom": "10px", "letterSpacing": "0.3px",
            }),
            # Main value
            html.Div(main_value, style={
                "fontSize": "26px", "fontWeight": "700",
                "color": value_color, "lineHeight": "1.1",
                "marginBottom": "6px",
            }),
            # Benchmark (always render to keep card heights equal)
            html.Div(benchmark_label if benchmark_label else "\u00A0", style={
                "fontSize": "11px", "color": "#999",
            }),
        ],
        style={"padding": "16px 18px 16px 22px"},
    ))

    return html.Div(
        children,
        style={"position": "relative", "height": "100%"},
    )


@callback(
    Output("card-employment", "children"),
    Output("card-emp-share", "children"),
    Output("card-postings", "children"),
    Output("card-wages", "children"),
    Output("card-unemployment", "children"),
    Output("card-growth", "children"),
    Input("region-dropdown", "value"),
)
def update_cards(region):
    m = calc_region_metrics(region)

    emp_card = build_card_content(
        "Employment", f"{m['total_emp']:,.0f}",
        GRAY,
        is_first=True,
    )
    emp_share_card = build_card_content(
        "Share of State Employment",
        f"{m['share_of_state']:.1f}%",
        GRAY,
    )
    postings_card = build_card_content(
        "Share of State Postings",
        f"{m['postings_share']:.1f}%",
        GRAY,
        "Job postings 2020\u20132024",
    )
    wages_card = build_card_content(
        "Median Wages",
        f"${m['median_wage']:,.0f}" if not pd.isna(m["median_wage"]) else "N/A",
        compare_color(m["median_wage"], STATE_AVG_WAGE, True),
        f"State Benchmark: ${STATE_AVG_WAGE:,.0f}",
    )
    unemp_card = build_card_content(
        "Unemployment Rate",
        f"{m['unemp_rate']:.1f}%" if not pd.isna(m["unemp_rate"]) else "N/A",
        compare_color(m["unemp_rate"], STATE_AVG_UNEMP, False),
        f"State Benchmark: {STATE_AVG_UNEMP:.1f}%",
    )
    growth_card = build_card_content(
        "Projected Growth",
        f"{m['proj_growth']:.1f}%" if not pd.isna(m["proj_growth"]) else "N/A",
        compare_color(m["proj_growth"], STATE_PROJ_GROWTH, True),
        f"State Benchmark: {STATE_PROJ_GROWTH:.1f}%",
    )
    return emp_card, emp_share_card, postings_card, wages_card, unemp_card, growth_card


# ---- Dynamic section titles ----

@callback(
    Output("title-workforce", "children"),
    Output("title-table", "children"),
    Output("title-bubble", "children"),
    Output("title-talent", "children"),
    Input("region-dropdown", "value"),
)
def update_section_titles(region):
    return (
        f"Regional Workforce Indicators in {region}",
        f"Industry Concentration & Performance in {region}",
        f"Industry Landscape in {region}",
        f"Talent Mobilization in {region}",
    )


# ---- Sort callback ----

@callback(
    Output("sort-state", "data"),
    [Input(f"sort-{c['key']}", "n_clicks") for c in TABLE_COLS],
    State("sort-state", "data"),
    prevent_initial_call=True,
)
def update_sort(*args):
    ctx = dash.callback_context
    if not ctx.triggered:
        return no_update
    btn_id = ctx.triggered[0]["prop_id"].split(".")[0]
    col_key = btn_id.replace("sort-", "")
    current = args[-1]
    if current["col"] == col_key:
        new_dir = "asc" if current["dir"] == "desc" else "desc"
    else:
        new_dir = "asc" if col_key == "naics2_name" else "desc"
    return {"col": col_key, "dir": new_dir}


# ---- Table rendering ----

def fmt_share(v):
    return f"{v:.1f}%" if not pd.isna(v) else "N/A"

def fmt_wages(v):
    return f"${v:,.0f}" if not pd.isna(v) else "N/A"

def fmt_pct(v):
    return f"{v:.1f}%" if not pd.isna(v) else "N/A"

def fmt_index(v):
    return f"{v:.0f}" if not pd.isna(v) else "N/A"


def make_shaded_cell(value, qclass, fmt_func):
    bg = QUINTILE_COLORS[qclass]
    fg = QUINTILE_TEXT[qclass]

    if pd.isna(value):
        return html.Td("N/A", style={
            "textAlign": "center", "color": "#aaa", "fontSize": "13px",
            "padding": "12px 10px", "verticalAlign": "middle",
            "borderRight": CELL_GAP, "borderBottom": CELL_GAP,
            "backgroundColor": "#f8f8f8",
        })

    return html.Td(fmt_func(value), style={
        "backgroundColor": bg, "color": fg,
        "padding": "12px 10px", "fontSize": "13px", "fontWeight": "600",
        "textAlign": "center", "verticalAlign": "middle",
        "borderRight": CELL_GAP, "borderBottom": CELL_GAP,
        "whiteSpace": "nowrap",
    })


def build_legend():
    items = [
        ("Significantly Below State Average", QUINTILE_COLORS["sig-below"]),
        ("Below State Average", QUINTILE_COLORS["below"]),
        ("On Par with State Average", QUINTILE_COLORS["on-par"]),
        ("Above State Average", QUINTILE_COLORS["above"]),
        ("Significantly Above State Average", QUINTILE_COLORS["sig-above"]),
    ]
    return html.Div(
        [
            html.Div(
                [
                    html.Span(style={
                        "width": "16px", "height": "16px", "borderRadius": "50%",
                        "backgroundColor": c, "display": "inline-block",
                        "marginRight": "6px", "verticalAlign": "middle",
                        "border": "1px solid #ccc" if c == "#D6D6D6" else "none",
                    }),
                    html.Span(l, style={
                        "fontSize": "12px", "color": "#555", "verticalAlign": "middle",
                    }),
                ],
                style={
                    "display": "inline-flex", "alignItems": "center",
                    "marginRight": "24px",
                },
            )
            for l, c in items
        ],
        style={
            "display": "flex", "flexWrap": "wrap", "gap": "6px",
            "justifyContent": "center",
        },
    )


@callback(
    Output("industry-table", "children"),
    Input("region-dropdown", "value"),
    Input("sort-state", "data"),
)
def update_industry_table(region, sort_state):
    tbl = calc_industry_table(region)

    sort_col = sort_state.get("col", "combined_index")
    sort_dir = sort_state.get("dir", "desc")
    tbl = tbl.sort_values(sort_col, ascending=(sort_dir == "asc"), na_position="last")

    # Header
    header_cells = []
    for col_def in TABLE_COLS:
        key = col_def["key"]
        label = col_def["label"]
        is_active = sort_state["col"] == key
        is_industry = key == "naics2_name"
        arrow = SORT_ARROWS[sort_state["dir"]] if is_active else ""

        header_cells.append(
            html.Th(
                html.Div(
                    [
                        html.Span(label),
                        html.Span(
                            arrow if arrow else " \u25B2\u25BC",
                            style={
                                "fontSize": "9px", "marginLeft": "4px",
                                "color": "#1B3A5C" if is_active else "#bbb",
                            },
                        ),
                    ],
                    id=f"sort-{key}",
                    n_clicks=0,
                    style={
                        "cursor": "pointer", "userSelect": "none",
                        "display": "inline-flex", "alignItems": "center",
                        "color": "#1B3A5C" if is_active else "#555",
                        "fontWeight": "700" if is_active else "500",
                    },
                ),
                style={
                    "padding": "12px 10px", "fontSize": "12px",
                    "letterSpacing": "0.3px",
                    "textAlign": "left" if is_industry else "center",
                    "backgroundColor": "white",
                    "position": "sticky", "top": "0", "zIndex": "1",
                    "borderBottom": "3px solid #1B3A5C" if is_active else "2px solid #ddd",
                    "borderRight": CELL_GAP,
                },
            )
        )

    # Rows (clickable: sets selected industry for talent chart)
    body_rows = []
    for idx, row in tbl.iterrows():
        ind_name = row["naics2_name"]
        cells = [
            html.Td(
                html.Span(ind_name, style={
                    "fontWeight": "600", "color": "#1B3A5C",
                    "cursor": "pointer",
                }),
                id={"type": "industry-row", "index": ind_name},
                n_clicks=0,
                style={
                    "padding": "12px 10px", "fontSize": "13px",
                    "verticalAlign": "middle", "backgroundColor": "white",
                    "borderRight": CELL_GAP, "borderBottom": CELL_GAP,
                },
            ),
            make_shaded_cell(row["emp_share"], row["q_emp_share"], fmt_share),
            make_shaded_cell(row["postings_share"], row["q_postings_share"], fmt_share),
            make_shaded_cell(row["wages"], row["q_wages"], fmt_wages),
            make_shaded_cell(row["unemp"], row["q_unemp"], fmt_pct),
            make_shaded_cell(row["growth"], row["q_growth"], fmt_pct),
            make_shaded_cell(row["combined_index"], row["q_index"], fmt_index),
        ]
        body_rows.append(html.Tr(cells))

    # Column widths: wider industry, equal metric columns
    col_group = html.Colgroup([
        html.Col(style={"width": "22%"}),     # Industry
        html.Col(style={"width": "13%"}),     # Employment Share
        html.Col(style={"width": "13%"}),     # Postings Share
        html.Col(style={"width": "13%"}),     # Median Wages
        html.Col(style={"width": "13%"}),     # Unemployment Rate
        html.Col(style={"width": "13%"}),     # Projected Growth
        html.Col(style={"width": "13%"}),     # Combined Index
    ])

    table = html.Table(
        [col_group, html.Thead(html.Tr(header_cells)), html.Tbody(body_rows)],
        style={
            "width": "100%", "borderCollapse": "collapse",
            "backgroundColor": "white", "tableLayout": "fixed",
        },
    )

    return html.Div(
        [
            html.Div(build_legend(), style={"padding": "16px 16px 12px"}),
            html.Div(table, style={
                "overflowY": "auto", "overflowX": "auto", "maxHeight": "450px",
            }),
            html.Div(build_legend(), style={"padding": "12px 16px 16px"}),
        ],
        style={
            "border": "1px solid #e0e0e0", "borderRadius": "8px",
            "backgroundColor": "white",
            "boxShadow": "0 1px 4px rgba(0,0,0,0.08)",
        },
    )


# ---- Bubble chart callback ----

@callback(
    Output("bubble-chart", "figure"),
    Input("region-dropdown", "value"),
)
def update_bubble_chart(region):
    rd = df[df["wda_region"] == region].copy()
    rd = rd[["naics2_name", _emp_col, _pay_col, _pct_change_col]].dropna()
    rd = rd[rd[_emp_col] >= 50]  # exclude industries with < 50 employment

    wages = rd[_pay_col]
    growth = rd[_pct_change_col]
    emp = rd[_emp_col]

    # Median lines for quadrants
    med_wages = wages.median()
    med_growth = growth.median()

    # Scale bubble sizes (min 8, max 55)
    if emp.max() > emp.min():
        sizes = 8 + (emp - emp.min()) / (emp.max() - emp.min()) * 47
    else:
        sizes = pd.Series([25] * len(emp), index=emp.index)

    fig = go.Figure()

    # Bubbles (customdata stores industry name for click selection)
    fig.add_trace(go.Scatter(
        x=wages, y=growth,
        mode="markers+text",
        marker=dict(
            size=sizes,
            color="rgba(180,160,140,0.45)",
            line=dict(width=1, color="#999"),
        ),
        text=rd["naics2_name"],
        customdata=rd["naics2_name"],
        textposition="top center",
        textfont=dict(size=9, color="#444"),
        hovertemplate=(
            "<b>%{text}</b><br>"
            "Median Wages: $%{x:,.0f}<br>"
            "Projected Growth: %{y:.1f}%<br>"
            "<i>\u25BC Click to view occupations</i>"
            "<extra></extra>"
        ),
    ))

    # Dashed median reference lines
    fig.add_hline(
        y=med_growth, line_dash="dash", line_color="#555", line_width=1,
    )
    fig.add_vline(
        x=med_wages, line_dash="dash", line_color="#555", line_width=1,
    )

    # Quadrant labels
    x_min, x_max = wages.min(), wages.max()
    y_min, y_max = growth.min(), growth.max()
    x_pad = (x_max - x_min) * 0.08
    y_pad = (y_max - y_min) * 0.08

    quadrant_labels = [
        (x_min - x_pad, y_max + y_pad, "Mobility Gaps", "left"),
        (x_max + x_pad, y_max + y_pad, "Opportunity Engines", "right"),
        (x_min - x_pad, y_min - y_pad, "Redeployment Opportunities", "left"),
        (x_max + x_pad, y_min - y_pad, "Thinning Launchpads", "right"),
    ]
    for qx, qy, qlabel, anchor in quadrant_labels:
        fig.add_annotation(
            x=qx, y=qy, text=f"<b>{qlabel}</b>",
            showarrow=False, font=dict(size=11, color="#8B4513"),
            xanchor=anchor, yanchor="middle",
        )

    fig.update_layout(
        showlegend=False,
        plot_bgcolor="white",
        dragmode=False,
        margin=dict(l=60, r=30, t=30, b=60),
        height=520,
        xaxis=dict(
            title="Median Wages",
            tickprefix="$", tickformat=",",
            showgrid=False, zeroline=False,
            linecolor="#333", linewidth=2,
            title_font=dict(size=12, color="#555"),
        ),
        yaxis=dict(
            title="Projected Growth (%)",
            ticksuffix="%",
            showgrid=False, zeroline=False,
            linecolor="#333", linewidth=2,
            title_font=dict(size=12, color="#555"),
        ),
    )

    return fig


# ---- Education toggle callback ----

@callback(
    Output("edu-toggle", "data"),
    Output("edu-label-left", "className"),
    Output("edu-label-right", "className"),
    Input("edu-switch", "value"),
)
def toggle_edu(is_ba):
    left_cls = "toggle-option" if is_ba else "toggle-option active"
    right_cls = "toggle-option active" if is_ba else "toggle-option"
    return ("ba" if is_ba else "all"), left_cls, right_cls


# ---- View toggle callback ----

@callback(
    Output("view-toggle", "data"),
    Output("view-label-left", "className"),
    Output("view-label-right", "className"),
    Input("view-switch", "value"),
)
def toggle_view(is_detail):
    left_cls = "toggle-option" if is_detail else "toggle-option active"
    right_cls = "toggle-option active" if is_detail else "toggle-option"
    return ("detail" if is_detail else "career"), left_cls, right_cls


# ---- Industry selection (from table click or dropdown) ----

@callback(
    Output("selected-industry", "data"),
    Output("talent-industry-dropdown", "value"),
    Input("talent-industry-dropdown", "value"),
    Input({"type": "industry-row", "index": ALL}, "n_clicks"),
    Input("bubble-chart", "clickData"),
    State("selected-industry", "data"),
    prevent_initial_call=True,
)
def select_industry(dropdown_val, row_clicks, bubble_click, current):
    ctx = dash.callback_context
    if not ctx.triggered:
        return no_update, no_update
    trigger = ctx.triggered[0]["prop_id"]

    # Check if a bubble was clicked
    if "bubble-chart" in trigger and bubble_click:
        point = bubble_click["points"][0]
        clicked_industry = point.get("customdata", "")
        if clicked_industry:
            return clicked_industry, clicked_industry
        return no_update, no_update

    # Check if a table row was clicked
    if "industry-row" in trigger:
        import json
        for t in ctx.triggered:
            if t["value"] and t["value"] > 0:
                prop_id = t["prop_id"].rsplit(".", 1)[0]
                idx_info = json.loads(prop_id)
                clicked_industry = idx_info["index"]
                return clicked_industry, clicked_industry
        return no_update, no_update

    # Dropdown changed
    return dropdown_val, dropdown_val


# ---- Talent mobilization chart ----

@callback(
    Output("talent-chart", "figure"),
    Input("region-dropdown", "value"),
    Input("selected-industry", "data"),
    Input("edu-toggle", "data"),
    Input("view-toggle", "data"),
)
def update_talent_chart(region, industry, edu_filter, view_mode):
    # Compute percentile of opportunity score across all occs in region+edu
    region_all = df_jtm[df_jtm["wda_region"] == region].copy()
    if edu_filter == "ba":
        region_all = region_all[region_all["edu_flag"] == "BA+"]
    region_all["opp_percentile"] = region_all["jtm_opportunity_score"].rank(pct=True) * 100

    # Filter to selected industry
    if industry == "All Industries":
        subset = region_all.copy()
    else:
        ind_socs = df_xwalk[df_xwalk["industry_description"] == industry]["soc_2019_5"].tolist()
        subset = region_all[region_all["soc_5"].isin(ind_socs)].copy()

    # Exclude occupations with < 30 local postings
    if "postings_obs_local" in subset.columns:
        subset = subset[subset["postings_obs_local"] >= 30]

    # Drop rows missing key columns
    subset = subset.dropna(subset=["jtm_opportunity_score", "pa_projected_emp_pct_change"])

    # Aggregate by career subcategory if "career" view
    if view_mode == "career" and "Career_SubCategory_Name" in subset.columns:
        subset = subset.dropna(subset=["Career_SubCategory_Name"])
        if len(subset) > 0:
            # Employment-weighted averages for scores; sum postings for bubble size
            emp = subset["oews_total_employment_local"].fillna(0)
            def _wavg(col):
                vals = subset[col].fillna(0)
                total_w = emp.sum()
                if total_w > 0:
                    return (vals * emp).sum() / total_w
                return vals.mean()

            grouped = subset.groupby("Career_SubCategory_Name")
            rows = []
            for name, grp in grouped:
                w = grp["oews_total_employment_local"].fillna(0)
                tw = w.sum()
                if tw > 0:
                    wavg = lambda c: (grp[c].fillna(0) * w).sum() / tw
                else:
                    wavg = lambda c: grp[c].fillna(0).mean()
                rows.append({
                    "Career_SubCategory_Name": name,
                    "opp_percentile": wavg("opp_percentile"),
                    "pa_projected_emp_pct_change": wavg("pa_projected_emp_pct_change"),
                    "postings_total": grp["postings_obs_local"].fillna(0).sum(),
                    "oews_total_employment_local": tw,
                    "ai_automation": wavg("ai_automation"),
                    "ai_augmentation": wavg("ai_augmentation"),
                    "ai_quadrant": grp["ai_quadrant"].mode().iloc[0] if len(grp["ai_quadrant"].mode()) > 0 else grp["ai_quadrant"].iloc[0],
                    "n_occs": grp["soc_5"].nunique(),
                })
            agg = pd.DataFrame(rows)
            agg["display_name"] = agg["Career_SubCategory_Name"]
            subset = agg

    if len(subset) == 0:
        fig = go.Figure()
        fig.add_annotation(
            text="No occupations found for this industry/region/education combination.",
            xref="paper", yref="paper", x=0.5, y=0.5,
            showarrow=False, font=dict(size=14, color="#888"),
        )
        fig.update_layout(
            plot_bgcolor="white", height=480,
            xaxis=dict(visible=False), yaxis=dict(visible=False),
        )
        return fig

    x_vals = subset["opp_percentile"]
    y_vals = subset["pa_projected_emp_pct_change"]
    emp_vals = subset["oews_total_employment_local"].fillna(0)
    auto_vals = subset["ai_automation"].fillna(0)
    aug_vals = subset["ai_augmentation"].fillna(0)
    name_col = "display_name" if "display_name" in subset.columns else "soc_5_name"

    # Bubble size: postings for career view, employment for detailed view
    if view_mode == "career" and "postings_total" in subset.columns:
        size_vals = subset["postings_total"].fillna(0)
        size_label = "Total Postings"
    else:
        size_vals = emp_vals
        size_label = "Local Employment"

    # Median reference lines
    med_x = x_vals.median()
    med_y = y_vals.median()

    # Bubble sizes scaled (min 16, max 100)
    if size_vals.max() > size_vals.min():
        sizes = 16 + (size_vals - size_vals.min()) / (size_vals.max() - size_vals.min()) * 84
    else:
        sizes = pd.Series([40] * len(emp_vals), index=emp_vals.index)

    fig = go.Figure()

    # Plot one trace per quadrant for discrete legend
    for q_num, q_label in _Q_LABELS.items():
        mask = subset["ai_quadrant"] == q_num
        if not mask.any():
            continue
        if view_mode == "career" and "n_occs" in subset.columns:
            hover_tpl = (
                "<b>%{text}</b><br>"
                "Opportunity Percentile: %{x:.0f}th<br>"
                "Projected Growth: %{y:.1f}%<br>"
                "Total Postings: %{customdata[0]:,.0f}<br>"
                "Employment: %{customdata[1]:,.0f}<br>"
                "Automation: %{customdata[2]:.2f}<br>"
                "Augmentation: %{customdata[3]:.2f}<br>"
                "Occupations: %{customdata[4]:.0f}<br>"
            )
            cd = np.column_stack([
                size_vals[mask], emp_vals[mask],
                auto_vals[mask], aug_vals[mask],
                subset.loc[mask, "n_occs"],
            ])
        else:
            hover_tpl = (
                "<b>%{text}</b><br>"
                "Opportunity Percentile: %{x:.0f}th<br>"
                "Projected Growth: %{y:.1f}%<br>"
                "Local Employment: %{customdata[0]:,.0f}<br>"
                "Automation: %{customdata[1]:.2f}<br>"
                "Augmentation: %{customdata[2]:.2f}<br>"
            )
            cd = np.column_stack([
                emp_vals[mask], auto_vals[mask], aug_vals[mask],
            ])
        hover_tpl += "<extra></extra>"

        fig.add_trace(go.Scatter(
            x=x_vals[mask], y=y_vals[mask],
            mode="markers+text",
            name=q_label,
            marker=dict(
                size=sizes[mask],
                color=_Q_COLORS[q_num],
                line=dict(width=0.5, color="#999"),
                opacity=0.8,
            ),
            text=subset.loc[mask, name_col],
            textposition="top center",
            textfont=dict(size=8, color="#444"),
            hovertemplate=hover_tpl,
            customdata=cd,
        ))

    # Dashed median reference lines
    fig.add_hline(y=med_y, line_dash="dash", line_color="#555", line_width=1)
    fig.add_vline(x=med_x, line_dash="dash", line_color="#555", line_width=1)

    # Quadrant labels pinned to corners outside the plot frame
    quadrant_labels = [
        (-0.02, 1.06, "Address Opportunity Gaps", "left", "bottom"),
        (1.02, 1.06, "Mobilize Now", "right", "bottom"),
        (-0.02, -0.06, "Redeploy", "left", "top"),
        (1.02, -0.06, "Build On Strengths", "right", "top"),
    ]
    for qx, qy, qlabel, xa, ya in quadrant_labels:
        fig.add_annotation(
            x=qx, y=qy, text=f"<b>{qlabel}</b>",
            xref="paper", yref="paper",
            showarrow=False, font=dict(size=13, color="#8B4513"),
            xanchor=xa, yanchor=ya,
        )

    fig.update_layout(
        showlegend=True,
        legend=dict(
            orientation="h", yanchor="top", y=-0.12,
            xanchor="center", x=0.5,
            font=dict(size=12, family="Arial Black"),
            entrywidth=0.45,
            entrywidthmode="fraction",
        ),
        plot_bgcolor="white",
        dragmode=False,
        margin=dict(l=60, r=40, t=80, b=90),
        height=520,
        xaxis=dict(
            title="Opportunity Percentile",
            showgrid=False, zeroline=False,
            linecolor="#333", linewidth=2,
            title_font=dict(size=12, color="#555"),
        ),
        yaxis=dict(
            title="Projected Employment Growth (%)",
            ticksuffix="%",
            showgrid=False, zeroline=False,
            linecolor="#333", linewidth=2,
            title_font=dict(size=12, color="#555"),
        ),
    )

    return fig


# ============== OCCUPATION TABLE (hierarchical) ==============

_OCC_TABLE_COLS = [
    ("name", "Name"),
    ("emp_share", "Share of Emp"),
    ("post_share", "Share of Postings"),
    ("growth", "Growth"),
    ("median_wage", "Median Wage"),
    ("automation", "Automation"),
    ("augmentation", "Augmentation"),
    ("opp_pctl", "Opportunity Score"),
]
_OCC_METRICS = [c[0] for c in _OCC_TABLE_COLS if c[0] != "name"]

_FMT = {
    "emp_share": lambda v: f"{v:.1f}%" if pd.notna(v) else "\u2014",
    "post_share": lambda v: f"{v:.1f}%" if pd.notna(v) else "\u2014",
    "growth": lambda v: f"{v:.1f}%" if pd.notna(v) else "\u2014",
    "median_wage": lambda v: f"${v:,.0f}" if pd.notna(v) else "\u2014",
    "automation": lambda v: f"{v:.2f}" if pd.notna(v) else "\u2014",
    "augmentation": lambda v: f"{v:.2f}" if pd.notna(v) else "\u2014",
    "opp_pctl": lambda v: f"{v:.0f}" if pd.notna(v) else "\u2014",
}


def _pctl_quintile(val, series):
    """Assign quintile class based on percentile rank in series."""
    if pd.isna(val) or len(series.dropna()) == 0:
        return "on-par"
    rank = (series.dropna() <= val).mean()
    if rank >= 0.80:
        return "sig-above"
    if rank >= 0.60:
        return "above"
    if rank >= 0.40:
        return "on-par"
    if rank >= 0.20:
        return "below"
    return "sig-below"


def _agg_occ_group(grp, total_emp=1, total_post=1):
    """Employment-weighted aggregation for a group of occupations."""
    w = grp["oews_total_employment_local"].fillna(0)
    tw = w.sum()
    def wavg(col):
        vals = grp[col].fillna(0)
        return (vals * w).sum() / tw if tw > 0 else vals.mean()
    return {
        "emp_share": (tw / total_emp * 100) if total_emp > 0 else 0,
        "post_share": (grp["postings_obs_local"].fillna(0).sum() / total_post * 100) if total_post > 0 else 0,
        "growth": wavg("pa_projected_emp_pct_change"),
        "median_wage": wavg("oews_weighted_median_salary_local"),
        "automation": wavg("ai_automation"),
        "augmentation": wavg("ai_augmentation"),
        "opp_pctl": wavg("opp_percentile"),
    }


def _occ_shaded_cell(val, qclass, key):
    """Render a color-shaded metric cell."""
    fmt = _FMT.get(key, lambda v: f"{v}")
    if pd.isna(val):
        return html.Td("\u2014", style={
            "textAlign": "center", "color": "#aaa", "fontSize": "12px",
            "padding": "8px 6px", "backgroundColor": "#f8f8f8",
            "borderRight": "2px solid white", "borderBottom": "2px solid white",
        })
    bg = QUINTILE_COLORS[qclass]
    fg = QUINTILE_TEXT[qclass]
    return html.Td(fmt(val), style={
        "backgroundColor": bg, "color": fg,
        "padding": "8px 6px", "fontSize": "12px", "fontWeight": "600",
        "textAlign": "center", "whiteSpace": "nowrap",
        "borderRight": "2px solid white", "borderBottom": "2px solid white",
    })


def _share_quintile(name, key, value, level):
    """Quintile for share columns using Location Quotient (region/state).
    LQ >= 1.3 sig-above, 1.1-1.3 above, 0.9-1.1 on-par,
    0.7-0.9 below, < 0.7 sig-below.
    """
    if pd.isna(value):
        return "on-par"
    lookup = {"cat": STATE_CAT_SHARES, "subcat": STATE_SUBCAT_SHARES, "soc": STATE_SOC_SHARES}
    shares = lookup.get(level, {}).get(name, (None, None))
    state_val = shares[0] if key == "emp_share" else shares[1]
    if state_val is None or state_val == 0:
        return "on-par"
    lq = value / state_val
    if lq >= 1.3:
        return "sig-above"
    if lq >= 1.1:
        return "above"
    if lq >= 0.9:
        return "on-par"
    if lq >= 0.7:
        return "below"
    return "sig-below"


def _build_occ_table(subset, expanded_rows, sort_col, sort_asc, ref_series,
                     total_emp=1, total_post=1):
    """Build hierarchical table: Category -> Subcategory -> Occupation."""
    # Sort header with arrows (all columns sortable)
    header_cells = []
    for i, (key, label) in enumerate(_OCC_TABLE_COLS):
        is_active = sort_col == key
        arrow = ""
        if is_active:
            arrow = " \u25B2" if sort_asc else " \u25BC"
        header_cells.append(html.Th(
            html.Div(
                [
                    html.Span(label),
                    html.Span(
                        arrow if arrow else " \u25B2\u25BC",
                        style={
                            "fontSize": "9px", "marginLeft": "4px",
                            "color": "#1B3A5C" if is_active else "#bbb",
                        },
                    ),
                ],
                id={"type": "occ-sort-btn", "index": key},
                n_clicks=0,
                style={
                    "cursor": "pointer", "userSelect": "none",
                    "display": "inline-flex", "alignItems": "center",
                    "color": "#1B3A5C" if is_active else "#888",
                    "fontWeight": "700" if is_active else "600",
                },
            ),
            style={
                "padding": "10px 6px", "fontSize": "11px",
                "borderBottom": "3px solid #1B3A5C" if is_active else "2px solid #e0e0e0",
                "whiteSpace": "nowrap",
                "cursor": "pointer", "position": "sticky", "top": "0",
                "backgroundColor": "white", "zIndex": "10",
                "textAlign": "left" if key == "name" else "center",
                "boxShadow": "0 2px 4px rgba(0,0,0,0.08)",
            },
        ))
    header = html.Thead(html.Tr(header_cells))

    # Compute category-level metrics for sorting
    cats = sorted(subset["Career_Category_Name"].dropna().unique())
    cat_rows_data = []
    for cat in cats:
        cat_data = subset[subset["Career_Category_Name"] == cat]
        cat_metrics = _agg_occ_group(cat_data, total_emp, total_post)
        cat_metrics["name"] = cat
        cat_rows_data.append((cat, cat_data, cat_metrics))

    # Sort categories
    if sort_col == "name":
        cat_rows_data.sort(key=lambda x: x[0].lower(), reverse=not sort_asc)
    elif sort_col in _OCC_METRICS:
        cat_rows_data.sort(key=lambda x: x[2].get(sort_col, 0) or 0, reverse=not sort_asc)

    rows = []
    for cat, cat_data, cat_metrics in cat_rows_data:
        cat_id = f"cat:{cat}"
        is_expanded = cat_id in expanded_rows

        name_cell = html.Td(html.Div([
            html.Button(
                "\u25BC" if is_expanded else "\u25B6",
                id={"type": "occ-expand-btn", "index": cat_id},
                n_clicks=0, style={
                    "background": "none", "border": "none", "cursor": "pointer",
                    "fontSize": "10px", "color": "#666", "width": "20px", "padding": "0",
                },
            ),
            html.Span(cat, style={"fontWeight": "600", "fontSize": "12px", "color": "#1B3A5C"}),
        ], style={"display": "flex", "alignItems": "center", "gap": "6px"}))

        metric_cells = []
        for m in _OCC_METRICS:
            if m in ("emp_share", "post_share"):
                qc = _share_quintile(cat, m, cat_metrics[m], "cat")
            else:
                qc = _pctl_quintile(cat_metrics[m], ref_series[m])
            metric_cells.append(_occ_shaded_cell(cat_metrics[m], qc, m))
        cells = [name_cell] + metric_cells
        rows.append(html.Tr(cells, style={"cursor": "pointer"}))

        if is_expanded:
            # Subcategory rows
            subcats = sorted(cat_data["Career_SubCategory_Name"].dropna().unique())
            sub_rows_data = []
            for subcat in subcats:
                sub_data = cat_data[cat_data["Career_SubCategory_Name"] == subcat]
                sub_metrics = _agg_occ_group(sub_data, total_emp, total_post)
                sub_rows_data.append((subcat, sub_data, sub_metrics))
            if sort_col == "name":
                sub_rows_data.sort(key=lambda x: x[0].lower(), reverse=not sort_asc)
            elif sort_col in _OCC_METRICS:
                sub_rows_data.sort(key=lambda x: x[2].get(sort_col, 0) or 0, reverse=not sort_asc)

            for subcat, sub_data, sub_metrics in sub_rows_data:
                sub_id = f"sub:{cat}|{subcat}"
                sub_expanded = sub_id in expanded_rows

                name_cell = html.Td(html.Div([
                    html.Span("", style={"display": "inline-block", "width": "12px"}),
                    html.Button(
                        "\u25BC" if sub_expanded else "\u25B6",
                        id={"type": "occ-expand-btn", "index": sub_id},
                        n_clicks=0, style={
                            "background": "none", "border": "none", "cursor": "pointer",
                            "fontSize": "10px", "color": "#666", "width": "20px", "padding": "0",
                        },
                    ),
                    html.Span(subcat, style={"fontWeight": "500", "fontSize": "12px", "color": "#333"}),
                ], style={"display": "flex", "alignItems": "center", "gap": "4px"}))

                sub_metric_cells = []
                for m in _OCC_METRICS:
                    if m in ("emp_share", "post_share"):
                        qc = _share_quintile(subcat, m, sub_metrics[m], "subcat")
                    else:
                        qc = _pctl_quintile(sub_metrics[m], ref_series[m])
                    sub_metric_cells.append(_occ_shaded_cell(sub_metrics[m], qc, m))
                cells = [name_cell] + sub_metric_cells
                rows.append(html.Tr(cells, style={"cursor": "pointer", "backgroundColor": "#fafafa"}))

                if sub_expanded:
                    occ_list = sub_data.copy()
                    col_map = {"emp_share": "oews_total_employment_local",
                               "post_share": "postings_obs_local",
                               "growth": "pa_projected_emp_pct_change",
                               "median_wage": "oews_weighted_median_salary_local",
                               "automation": "ai_automation",
                               "augmentation": "ai_augmentation",
                               "opp_pctl": "opp_percentile",
                               "name": "soc_5_name"}
                    real_col = col_map.get(sort_col, "oews_total_employment_local")
                    if real_col in occ_list.columns:
                        occ_list = occ_list.sort_values(real_col, ascending=sort_asc, na_position="last")

                    for _, occ in occ_list.iterrows():
                        raw_emp = occ.get("oews_total_employment_local", 0) or 0
                        raw_post = occ.get("postings_obs_local", 0) or 0
                        occ_metrics = {
                            "emp_share": (raw_emp / total_emp * 100) if total_emp > 0 else 0,
                            "post_share": (raw_post / total_post * 100) if total_post > 0 else 0,
                            "growth": occ.get("pa_projected_emp_pct_change"),
                            "median_wage": occ.get("oews_weighted_median_salary_local"),
                            "automation": occ.get("ai_automation"),
                            "augmentation": occ.get("ai_augmentation"),
                            "opp_pctl": occ.get("opp_percentile"),
                        }
                        name_cell = html.Td(html.Div([
                            html.Span("", style={"display": "inline-block", "width": "36px"}),
                            html.Span(occ.get("soc_5_name", ""), style={
                                "fontSize": "11px", "color": "#555",
                            }),
                        ], style={"display": "flex", "alignItems": "center"}))

                        occ_metric_cells = []
                        soc_code = occ.get("soc_5", "")
                        for m in _OCC_METRICS:
                            if m in ("emp_share", "post_share"):
                                qc = _share_quintile(soc_code, m, occ_metrics[m], "soc")
                            else:
                                qc = _pctl_quintile(occ_metrics[m], ref_series[m])
                            occ_metric_cells.append(_occ_shaded_cell(occ_metrics[m], qc, m))
                        cells = [name_cell] + occ_metric_cells
                        rows.append(html.Tr(cells, style={"backgroundColor": "#f5f5f5"}))

    table = html.Table([header, html.Tbody(rows)], style={
        "width": "100%", "borderCollapse": "separate", "borderSpacing": "0",
    })
    return html.Div(table, style={
        "border": "1px solid #e0e0e0", "borderRadius": "8px",
        "backgroundColor": "white",
        "boxShadow": "0 1px 4px rgba(0,0,0,0.08)",
        "overflowY": "auto", "overflowX": "auto",
        "maxHeight": "550px",
    })


# ---- Sort callback for occ table ----

@callback(
    Output("occ-sort-state", "data"),
    Input({"type": "occ-sort-btn", "index": ALL}, "n_clicks"),
    State("occ-sort-state", "data"),
    prevent_initial_call=True,
)
def sort_occ_table(n_clicks_list, sort_state):
    triggered_id = dash.ctx.triggered_id
    if not triggered_id:
        return no_update
    col = triggered_id["index"]
    if sort_state.get("col") == col:
        sort_state["dir"] = "asc" if sort_state.get("dir") == "desc" else "desc"
    else:
        sort_state["col"] = col
        sort_state["dir"] = "desc"
    return sort_state


# ---- Expand/collapse callback for occ table ----

@callback(
    Output("occ-expanded-rows", "data"),
    Input({"type": "occ-expand-btn", "index": ALL}, "n_clicks"),
    State("occ-expanded-rows", "data"),
    prevent_initial_call=True,
)
def toggle_occ_expand(n_clicks_list, expanded):
    ctx = dash.callback_context
    if not ctx.triggered:
        return no_update
    import json
    for t in ctx.triggered:
        if t["value"] and t["value"] > 0:
            prop_id = t["prop_id"].rsplit(".", 1)[0]
            idx_info = json.loads(prop_id)
            row_id = idx_info["index"]
            if row_id in expanded:
                expanded.remove(row_id)
            else:
                expanded.append(row_id)
    return expanded


# ---- Render occ table ----

@callback(
    Output("occ-table-container", "children"),
    Output("occ-table-title", "children"),
    Input("region-dropdown", "value"),
    Input("selected-industry", "data"),
    Input("edu-toggle", "data"),
    Input("occ-expanded-rows", "data"),
    Input("occ-sort-state", "data"),
)
def render_occ_table(region, industry, edu_filter, expanded_rows, sort_state):
    title = f"Occupation Details in {region}"

    # Filter by region
    region_all = df_jtm[df_jtm["wda_region"] == region].copy()

    # Deduplicate: when "all", average the SubBA and BA+ rows per SOC
    if edu_filter == "ba":
        region_all = region_all[region_all["edu_flag"] == "BA+"]
    else:
        # Keep one row per SOC (use SubBA as base, same values for most cols)
        region_all = region_all.drop_duplicates(subset=["soc_5"], keep="first")

    region_all["opp_percentile"] = region_all["jtm_opportunity_score"].rank(pct=True) * 100

    if industry == "All Industries":
        subset = region_all.copy()
    else:
        ind_socs = df_xwalk[df_xwalk["industry_description"] == industry]["soc_2019_5"].tolist()
        subset = region_all[region_all["soc_5"].isin(ind_socs)].copy()

    if "postings_obs_local" in subset.columns:
        subset = subset[subset["postings_obs_local"] >= 30]

    subset = subset.dropna(subset=["jtm_opportunity_score", "pa_projected_emp_pct_change"])
    subset = subset.dropna(subset=["Career_Category_Name", "Career_SubCategory_Name"])

    if len(subset) == 0:
        return html.P("No data available.", style={"color": "#888", "padding": "20px"}), title

    # Compute totals for share calculation
    total_emp = subset["oews_total_employment_local"].fillna(0).sum()
    total_post = subset["postings_obs_local"].fillna(0).sum()
    total_emp = max(total_emp, 1)
    total_post = max(total_post, 1)

    # Build reference series for quintile classification (non-share metrics)
    # Share columns use _share_quintile() directly (deviation from state share)
    ref_series = {
        "emp_share": pd.Series(dtype=float),     # not used; _share_quintile handles it
        "post_share": pd.Series(dtype=float),    # not used; _share_quintile handles it
        "growth": subset["pa_projected_emp_pct_change"].fillna(0),
        "median_wage": subset["oews_weighted_median_salary_local"].fillna(0),
        "automation": subset["ai_automation"].fillna(0),
        "augmentation": subset["ai_augmentation"].fillna(0),
        "opp_pctl": subset["opp_percentile"].fillna(0),
    }

    sort_col = sort_state.get("col", "emp_share") if sort_state else "emp_share"
    sort_asc = (sort_state.get("dir", "desc") == "asc") if sort_state else False

    return _build_occ_table(subset, expanded_rows or [], sort_col, sort_asc, ref_series,
                            total_emp, total_post), title


# ============== RUN ==============

if __name__ == "__main__":
    print("Starting PASSHE Program Strategy Navigator at http://127.0.0.1:8070/")
    app.run(debug=True, port=8070)
