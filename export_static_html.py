"""
Export PASSHE Dashboard to a self-contained HTML file.
Imports data/logic from passhe_dashboard.py to stay in sync.

Usage:
    python export_static_html.py                  # All regions
    python export_static_html.py "South Central"  # Single region
"""

import os
import sys
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from datetime import datetime

# Import everything from the dashboard module
import passhe_dashboard as D

# ============== CHARTS ==============

def make_bubble_chart(region):
    rd = D.df[D.df["wda_region"] == region].copy()
    rd = rd[["naics2_name", D._emp_col, D._pay_col, D._pct_change_col]].dropna()
    rd = rd[rd[D._emp_col] >= 50]
    wages, growth, emp = rd[D._pay_col], rd[D._pct_change_col], rd[D._emp_col]
    med_wages, med_growth = wages.median(), growth.median()
    if emp.max() > emp.min():
        sizes = 8 + (emp - emp.min()) / (emp.max() - emp.min()) * 47
    else:
        sizes = pd.Series([25] * len(emp), index=emp.index)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=wages, y=growth, mode="markers+text",
        marker=dict(size=sizes, color="rgba(180,160,140,0.45)", line=dict(width=1, color="#999")),
        text=rd["naics2_name"], textposition="top center", textfont=dict(size=9, color="#444"),
        hovertemplate="<b>%{text}</b><br>Median Wages: $%{x:,.0f}<br>Projected Growth: %{y:.1f}%<extra></extra>",
    ))
    fig.add_hline(y=med_growth, line_dash="dash", line_color="#555", line_width=1)
    fig.add_vline(x=med_wages, line_dash="dash", line_color="#555", line_width=1)
    x_min, x_max = wages.min(), wages.max()
    y_min, y_max = growth.min(), growth.max()
    x_pad, y_pad = (x_max - x_min) * 0.08, (y_max - y_min) * 0.08
    for qx, qy, ql, anchor in [
        (x_min - x_pad, y_max + y_pad, "Mobility Gaps", "left"),
        (x_max + x_pad, y_max + y_pad, "Opportunity Engines", "right"),
        (x_min - x_pad, y_min - y_pad, "Redeployment Opportunities", "left"),
        (x_max + x_pad, y_min - y_pad, "Thinning Launchpads", "right"),
    ]:
        fig.add_annotation(x=qx, y=qy, text=f"<b>{ql}</b>", showarrow=False,
                           font=dict(size=11, color="#8B4513"), xanchor=anchor, yanchor="middle")
    fig.update_layout(
        showlegend=False, plot_bgcolor="white", dragmode=False,
        margin=dict(l=60, r=30, t=30, b=60), height=520,
        xaxis=dict(title="Median Wages", tickprefix="$", tickformat=",",
                   showgrid=False, zeroline=False, linecolor="#333", linewidth=2),
        yaxis=dict(title="Projected Growth (%)", ticksuffix="%",
                   showgrid=False, zeroline=False, linecolor="#333", linewidth=2),
    )
    return fig


def make_talent_chart(region, edu_filter="all", view_mode="career"):
    region_all = D.df_jtm[D.df_jtm["wda_region"] == region].copy()
    if edu_filter == "ba":
        region_all = region_all[region_all["edu_flag"] == "BA+"]
    region_all["opp_percentile"] = region_all["jtm_opportunity_score"].rank(pct=True) * 100
    subset = region_all.copy()
    if "postings_obs_local" in subset.columns:
        subset = subset[subset["postings_obs_local"] >= 30]
    subset = subset.dropna(subset=["jtm_opportunity_score", "pa_projected_emp_pct_change"])

    if view_mode == "career" and "Career_SubCategory_Name" in subset.columns:
        subset = subset.dropna(subset=["Career_SubCategory_Name"])
        if len(subset) > 0:
            grouped = subset.groupby("Career_SubCategory_Name")
            rows = []
            for name, grp in grouped:
                w = grp["oews_total_employment_local"].fillna(0)
                tw = w.sum()
                wavg = (lambda c, _g=grp, _w=w, _tw=tw: (_g[c].fillna(0) * _w).sum() / _tw if _tw > 0 else _g[c].fillna(0).mean())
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
        fig.add_annotation(text="No data.", xref="paper", yref="paper", x=0.5, y=0.5,
                           showarrow=False, font=dict(size=14, color="#888"))
        fig.update_layout(plot_bgcolor="white", height=480,
                          xaxis=dict(visible=False), yaxis=dict(visible=False))
        return fig

    x_vals = subset["opp_percentile"]
    y_vals = subset["pa_projected_emp_pct_change"]
    emp_vals = subset["oews_total_employment_local"].fillna(0)
    auto_vals = subset["ai_automation"].fillna(0)
    aug_vals = subset["ai_augmentation"].fillna(0)
    name_col = "display_name" if "display_name" in subset.columns else "soc_5_name"

    if view_mode == "career" and "postings_total" in subset.columns:
        size_vals = subset["postings_total"].fillna(0)
    else:
        size_vals = emp_vals

    med_x, med_y = x_vals.median(), y_vals.median()
    if size_vals.max() > size_vals.min():
        sizes = 16 + (size_vals - size_vals.min()) / (size_vals.max() - size_vals.min()) * 84
    else:
        sizes = pd.Series([40] * len(emp_vals), index=emp_vals.index)

    fig = go.Figure()
    for q_num, q_label in D._Q_LABELS.items():
        mask = subset["ai_quadrant"] == q_num
        if not mask.any():
            continue
        hover_tpl = ("<b>%{text}</b><br>Opportunity Pctl: %{x:.0f}th<br>"
                     "Growth: %{y:.1f}%<br>Employment: %{customdata[0]:,.0f}<br>"
                     "Automation: %{customdata[1]:.2f}<br>Augmentation: %{customdata[2]:.2f}<extra></extra>")
        cd = np.column_stack([emp_vals[mask], auto_vals[mask], aug_vals[mask]])
        fig.add_trace(go.Scatter(
            x=x_vals[mask], y=y_vals[mask], mode="markers+text", name=q_label,
            marker=dict(size=sizes[mask], color=D._Q_COLORS[q_num],
                        line=dict(width=0.5, color="#999"), opacity=0.8),
            text=subset.loc[mask, name_col], textposition="top center",
            textfont=dict(size=8, color="#444"), hovertemplate=hover_tpl, customdata=cd,
        ))

    fig.add_hline(y=med_y, line_dash="dash", line_color="#555", line_width=1)
    fig.add_vline(x=med_x, line_dash="dash", line_color="#555", line_width=1)
    for qx, qy, ql, xa, ya in [
        (-0.02, 1.06, "Address Opportunity Gaps", "left", "bottom"),
        (1.02, 1.06, "Mobilize Now", "right", "bottom"),
        (-0.02, -0.06, "Redeploy", "left", "top"),
        (1.02, -0.06, "Build On Strengths", "right", "top"),
    ]:
        fig.add_annotation(x=qx, y=qy, text=f"<b>{ql}</b>", xref="paper", yref="paper",
                           showarrow=False, font=dict(size=13, color="#8B4513"),
                           xanchor=xa, yanchor=ya)
    fig.update_layout(
        showlegend=True,
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="center", x=0.5,
                    font=dict(size=12, family="Arial Black"), entrywidth=0.45, entrywidthmode="fraction"),
        plot_bgcolor="white", dragmode=False, margin=dict(l=60, r=40, t=80, b=90), height=520,
        xaxis=dict(title="Opportunity Percentile", showgrid=False, zeroline=False,
                   linecolor="#333", linewidth=2),
        yaxis=dict(title="Projected Employment Growth (%)", ticksuffix="%",
                   showgrid=False, zeroline=False, linecolor="#333", linewidth=2),
    )
    return fig


# ============== HTML TABLE BUILDERS ==============

def _cell_style(qclass):
    bg = D.QUINTILE_COLORS[qclass]
    fg = D.QUINTILE_TEXT[qclass]
    return f'background-color:{bg};color:{fg};padding:10px 8px;font-weight:600;text-align:center;font-size:13px;white-space:nowrap;border-right:3px solid #eee;border-bottom:3px solid #eee;'

def _fmt_ind(key, val):
    if pd.isna(val):
        return "\u2014"
    if key in ("emp_share", "postings_share", "growth"):
        return f"{val:.1f}%"
    if key == "wages":
        return f"${val:,.0f}"
    if key == "unemp":
        return f"{val:.1f}%"
    if key == "combined_index":
        return f"{val:.0f}"
    return f"{val}"

def build_industry_table_html(region):
    tbl = D.calc_industry_table(region)
    tbl = tbl.sort_values("combined_index", ascending=False, na_position="last")

    legend = '<div style="display:flex;flex-wrap:wrap;gap:12px;justify-content:center;margin:12px 0;">'
    for label, cls in [("Sig. Below State", "sig-below"), ("Below State", "below"),
                       ("On Par", "on-par"), ("Above State", "above"), ("Sig. Above State", "sig-above")]:
        c = D.QUINTILE_COLORS[cls]
        border = "border:1px solid #ccc;" if cls == "on-par" else ""
        legend += f'<span style="display:inline-flex;align-items:center;gap:6px;font-size:12px;color:#555;"><span style="width:14px;height:14px;border-radius:50%;background:{c};display:inline-block;{border}"></span>{label}</span>'
    legend += '</div>'

    cols = [("naics2_name", "Industry"), ("emp_share", "Emp Share"), ("postings_share", "Post Share"),
            ("wages", "Wages"), ("unemp", "Unemp Rate"), ("growth", "Growth"), ("combined_index", "Index")]
    q_map = {"emp_share": "q_emp_share", "postings_share": "q_postings_share",
             "wages": "q_wages", "unemp": "q_unemp", "growth": "q_growth", "combined_index": "q_index"}

    html_str = legend + '<div style="overflow-x:auto;border:1px solid #e0e0e0;border-radius:8px;">'
    html_str += '<table style="width:100%;border-collapse:collapse;table-layout:fixed;">'
    html_str += '<thead><tr>'
    for key, label in cols:
        align = "left" if key == "naics2_name" else "center"
        html_str += f'<th style="padding:12px 10px;font-size:12px;font-weight:600;color:#555;text-align:{align};border-bottom:2px solid #ddd;background:white;">{label}</th>'
    html_str += '</tr></thead><tbody>'
    for _, row in tbl.iterrows():
        html_str += '<tr>'
        for key, label in cols:
            if key == "naics2_name":
                html_str += f'<td style="padding:12px 10px;font-size:13px;font-weight:600;color:#1B3A5C;border-right:3px solid #eee;border-bottom:3px solid #eee;">{row[key]}</td>'
            else:
                qclass = row[q_map[key]]
                html_str += f'<td style="{_cell_style(qclass)}">{_fmt_ind(key, row[key])}</td>'
        html_str += '</tr>'
    html_str += '</tbody></table></div>'
    return html_str


def build_occ_table_html(region, edu_filter="all"):
    region_all = D.df_jtm[D.df_jtm["wda_region"] == region].copy()
    if edu_filter == "ba":
        region_all = region_all[region_all["edu_flag"] == "BA+"]
    else:
        region_all = region_all.drop_duplicates(subset=["soc_5"], keep="first")
    region_all["opp_percentile"] = region_all["jtm_opportunity_score"].rank(pct=True) * 100
    subset = region_all.copy()
    if "postings_obs_local" in subset.columns:
        subset = subset[subset["postings_obs_local"] >= 30]
    subset = subset.dropna(subset=["jtm_opportunity_score", "pa_projected_emp_pct_change"])
    subset = subset.dropna(subset=["Career_Category_Name", "Career_SubCategory_Name"])

    if len(subset) == 0:
        return '<p style="color:#888;">No data available.</p>'

    total_emp = max(subset["oews_total_employment_local"].fillna(0).sum(), 1)
    total_post = max(subset["postings_obs_local"].fillna(0).sum(), 1)

    # Reference series for quintile classification (non-share metrics)
    ref = {
        "growth": subset["pa_projected_emp_pct_change"].fillna(0),
        "median_wage": subset["oews_weighted_median_salary_local"].fillna(0),
        "automation": subset["ai_automation"].fillna(0),
        "augmentation": subset["ai_augmentation"].fillna(0),
        "opp_pctl": subset["opp_percentile"].fillna(0),
    }

    metrics = ["emp_share", "post_share", "growth", "median_wage", "automation", "augmentation", "opp_pctl"]
    col_labels = {"emp_share": "Share of Emp", "post_share": "Share of Post", "growth": "Growth",
                  "median_wage": "Median Wage", "automation": "Automation", "augmentation": "Augmentation",
                  "opp_pctl": "Opp Score"}

    def fmt_val(key, v):
        if pd.isna(v): return "\u2014"
        if key in ("emp_share", "post_share", "growth"): return f"{v:.1f}%"
        if key == "median_wage": return f"${v:,.0f}"
        if key in ("automation", "augmentation"): return f"{v:.2f}"
        if key == "opp_pctl": return f"{v:.0f}"
        return f"{v}"

    def wavg(grp, col):
        w = grp["oews_total_employment_local"].fillna(0)
        tw = w.sum()
        vals = grp[col].fillna(0)
        return (vals * w).sum() / tw if tw > 0 else vals.mean()

    def agg_metrics(grp):
        tw = grp["oews_total_employment_local"].fillna(0).sum()
        return {
            "emp_share": tw / total_emp * 100,
            "post_share": grp["postings_obs_local"].fillna(0).sum() / total_post * 100,
            "growth": wavg(grp, "pa_projected_emp_pct_change"),
            "median_wage": wavg(grp, "oews_weighted_median_salary_local"),
            "automation": wavg(grp, "ai_automation"),
            "augmentation": wavg(grp, "ai_augmentation"),
            "opp_pctl": wavg(grp, "opp_percentile"),
        }

    def get_qclass(m, val, name=None, level=None):
        if m in ("emp_share", "post_share"):
            return D._share_quintile(name, m, val, level)
        return D._pctl_quintile(val, ref[m])

    # Legend
    legend = '<div style="display:flex;flex-wrap:wrap;gap:12px;justify-content:center;margin:12px 0;">'
    for label, cls in [("Sig. Below", "sig-below"), ("Below", "below"), ("Average", "on-par"),
                       ("Above", "above"), ("Sig. Above", "sig-above")]:
        c = D.QUINTILE_COLORS[cls]
        border = "border:1px solid #ccc;" if cls == "on-par" else ""
        legend += f'<span style="display:inline-flex;align-items:center;gap:6px;font-size:11px;color:#555;"><span style="width:12px;height:12px;border-radius:2px;background:{c};display:inline-block;{border}"></span>{label}</span>'
    legend += '</div>'

    html_str = legend
    html_str += '<div style="overflow-x:auto;border:1px solid #e0e0e0;border-radius:8px;max-height:600px;overflow-y:auto;position:relative;">'
    html_str += '<table style="width:100%;border-collapse:separate;border-spacing:0;">'
    # Header
    html_str += '<thead><tr>'
    html_str += '<th style="padding:10px 6px;font-size:11px;font-weight:600;color:#888;text-align:left;border-bottom:2px solid #e0e0e0;background:white;position:sticky;top:0;z-index:10;min-width:200px;">Name</th>'
    for m in metrics:
        html_str += f'<th style="padding:10px 6px;font-size:11px;font-weight:600;color:#888;text-align:center;border-bottom:2px solid #e0e0e0;background:white;position:sticky;top:0;z-index:10;">{col_labels[m]}</th>'
    html_str += '</tr></thead><tbody>'

    # Categories sorted by emp_share desc
    cats = sorted(subset["Career_Category_Name"].dropna().unique())
    cat_data_list = [(c, subset[subset["Career_Category_Name"] == c]) for c in cats]
    cat_agg = [(c, d, agg_metrics(d)) for c, d in cat_data_list]
    cat_agg.sort(key=lambda x: x[2].get("emp_share", 0), reverse=True)

    for cat, cat_data, cat_m in cat_agg:
        # Category row
        html_str += '<tr>'
        html_str += f'<td style="padding:8px 6px;font-weight:600;font-size:12px;color:#1B3A5C;">\u25B6 {cat}</td>'
        for m in metrics:
            qc = get_qclass(m, cat_m[m], cat, "cat")
            html_str += f'<td style="{_cell_style(qc)}">{fmt_val(m, cat_m[m])}</td>'
        html_str += '</tr>'

        # Subcategory rows
        subcats = sorted(cat_data["Career_SubCategory_Name"].dropna().unique())
        for subcat in subcats:
            sub_data = cat_data[cat_data["Career_SubCategory_Name"] == subcat]
            sub_m = agg_metrics(sub_data)
            html_str += '<tr style="background:#fafafa;">'
            html_str += f'<td style="padding:8px 6px 8px 24px;font-weight:500;font-size:12px;color:#333;">\u25B6 {subcat}</td>'
            for m in metrics:
                qc = get_qclass(m, sub_m[m], subcat, "subcat")
                html_str += f'<td style="{_cell_style(qc)}">{fmt_val(m, sub_m[m])}</td>'
            html_str += '</tr>'

            # Occupation rows
            for _, occ in sub_data.sort_values("oews_total_employment_local", ascending=False).iterrows():
                soc_code = occ.get("soc_5", "")
                occ_m = {
                    "emp_share": (occ.get("oews_total_employment_local", 0) or 0) / total_emp * 100,
                    "post_share": (occ.get("postings_obs_local", 0) or 0) / total_post * 100,
                    "growth": occ.get("pa_projected_emp_pct_change"),
                    "median_wage": occ.get("oews_weighted_median_salary_local"),
                    "automation": occ.get("ai_automation"),
                    "augmentation": occ.get("ai_augmentation"),
                    "opp_pctl": occ.get("opp_percentile"),
                }
                html_str += '<tr style="background:#f5f5f5;">'
                html_str += f'<td style="padding:8px 6px 8px 48px;font-size:11px;color:#555;">{occ.get("soc_5_name", "")}</td>'
                for m in metrics:
                    qc = get_qclass(m, occ_m[m], soc_code, "soc")
                    html_str += f'<td style="{_cell_style(qc)}">{fmt_val(m, occ_m[m])}</td>'
                html_str += '</tr>'

    html_str += '</tbody></table></div>'
    return html_str


# ============== KPI CARDS HTML ==============

def build_kpi_html(region):
    m = D.calc_region_metrics(region)
    cards = [
        ("Employment", f"{m['total_emp']:,.0f}", D.GRAY, ""),
        ("Share of State Emp", f"{m['share_of_state']:.1f}%", D.GRAY, ""),
        ("Share of State Postings", f"{m['postings_share']:.1f}%", D.GRAY, "2020\u20132024"),
        ("Median Wages", f"${m['median_wage']:,.0f}" if not pd.isna(m["median_wage"]) else "N/A",
         D.compare_color(m["median_wage"], D.STATE_AVG_WAGE, True),
         f"State: ${D.STATE_AVG_WAGE:,.0f}"),
        ("Unemployment Rate", f"{m['unemp_rate']:.1f}%" if not pd.isna(m["unemp_rate"]) else "N/A",
         D.compare_color(m["unemp_rate"], D.STATE_AVG_UNEMP, False),
         f"State: {D.STATE_AVG_UNEMP:.1f}%"),
        ("Projected Growth", f"{m['proj_growth']:.1f}%" if not pd.isna(m["proj_growth"]) else "N/A",
         D.compare_color(m["proj_growth"], D.STATE_PROJ_GROWTH, True),
         f"State: {D.STATE_PROJ_GROWTH:.1f}%"),
    ]
    html_str = '<div style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px;">'
    for title, value, accent, bench in cards:
        html_str += f'''<div style="flex:1;min-width:150px;background:white;border:1px solid #e8e8e8;border-left:4px solid {accent};border-radius:4px;padding:12px;box-shadow:0 1px 3px rgba(0,0,0,0.08);">
            <div style="font-size:10px;font-weight:500;color:#6c757d;margin-bottom:4px;">{title}</div>
            <div style="font-size:20px;font-weight:700;color:#1a1a2e;">{value}</div>
            <div style="font-size:10px;color:#888;">{bench}</div>
        </div>'''
    html_str += '</div>'
    return html_str


# ============== GENERATE FULL HTML ==============

def generate_html(regions=None):
    if regions is None:
        regions = D.REGIONS

    sections = []
    plotly_included = False
    for i, region in enumerate(regions):
        print(f"  [{i+1}/{len(regions)}] Generating {region}...")

        kpi = build_kpi_html(region)
        ind_table = build_industry_table_html(region)
        bubble_fig = make_bubble_chart(region)
        # Embed full Plotly JS on first chart; skip for rest
        bubble_html = pio.to_html(bubble_fig, full_html=False,
                                  include_plotlyjs=not plotly_included)
        plotly_included = True
        talent_fig = make_talent_chart(region, edu_filter="all", view_mode="career")
        talent_html = pio.to_html(talent_fig, full_html=False, include_plotlyjs=False)
        occ_table = build_occ_table_html(region, edu_filter="all")

        section = f'''
        <div class="region-section" id="region-{i}">
            <h2 style="color:#1B3A5C;border-bottom:2px solid #5B8FA8;padding-bottom:8px;margin-top:40px;">
                {region}
            </h2>
            <h3 style="color:#333;margin-top:24px;">Regional Workforce Indicators</h3>
            {kpi}
            <h3 style="color:#333;margin-top:30px;">Industry Concentration & Performance</h3>
            {ind_table}
            <h3 style="color:#333;margin-top:30px;">Industry Landscape</h3>
            {bubble_html}
            <h3 style="color:#333;margin-top:30px;">Talent Mobilization (Career Fields, All Jobs)</h3>
            {talent_html}
            <h3 style="color:#333;margin-top:30px;">Occupation Details</h3>
            {occ_table}
            <hr style="margin-top:40px;border:1px solid #e0e0e0;">
        </div>
        '''
        sections.append(section)

    # Build nav links
    nav_links = ''.join([
        f'<a href="#region-{i}" style="color:#5B8FA8;text-decoration:none;padding:4px 12px;border-radius:4px;font-size:13px;white-space:nowrap;"'
        f' onmouseover="this.style.backgroundColor=\'#f0f4f8\'" onmouseout="this.style.backgroundColor=\'transparent\'">{r}</a>'
        for i, r in enumerate(regions)
    ])

    full_html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PASSHE Program Strategy Navigator</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f8f9fa;
            margin: 0;
            padding: 0;
        }}
        .top-bar {{
            background: white;
            border-bottom: 1px solid #e0e0e0;
            padding: 16px 30px;
            position: sticky;
            top: 0;
            z-index: 100;
            box-shadow: 0 1px 4px rgba(0,0,0,0.06);
        }}
        .top-bar h1 {{
            font-size: 18px;
            color: #1a1a2e;
            margin: 0 0 8px 0;
        }}
        .top-bar .subtitle {{
            font-size: 13px;
            color: #6c757d;
            margin: 0 0 10px 0;
        }}
        .region-nav {{
            display: flex;
            flex-wrap: wrap;
            gap: 4px;
        }}
        .content {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 0 30px 60px;
        }}
        table {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
        @media print {{
            .top-bar {{ position: relative; }}
            .region-section {{ page-break-before: always; }}
        }}
    </style>
</head>
<body>
    <div class="top-bar">
        <h1>PASSHE Program Strategy Navigator</h1>
        <p class="subtitle">Static export generated {datetime.now().strftime("%B %d, %Y at %I:%M %p")}</p>
        <div class="region-nav">
            {nav_links}
        </div>
    </div>
    <div class="content">
        {''.join(sections)}
    </div>
</body>
</html>'''
    return full_html


if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = sys.argv[1]
        if target in D.REGIONS:
            regions = [target]
        else:
            print(f"Region '{target}' not found. Available: {', '.join(D.REGIONS)}")
            sys.exit(1)
    else:
        regions = D.REGIONS

    print(f"Exporting {len(regions)} region(s) to static HTML...")
    html = generate_html(regions)

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PASSHE_Dashboard_Export.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nDone! Saved to:\n  {out_path}")
    print(f"  Size: {os.path.getsize(out_path) / 1024:.0f} KB")
    print(f"\nOpen in any browser to view offline.")
