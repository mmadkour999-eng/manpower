import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from io import BytesIO
import re
from datetime import datetime as dt, date, timedelta
import base64
import os
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch, cm
import plotly.io as pio
from PIL import Image as PILImage

# ---------- PAGE CONFIG ----------
st.set_page_config(page_title="Manpower Dashboard", layout="wide")

# ---------- CUSTOM CSS ----------
st.markdown("""
<style>
    .main {
        background: linear-gradient(135deg, #E0EAFC 0%, #CFDEF3 100%);
        padding: 0px;
    }
    .stApp {
        background: transparent;
    }
    .st-emotion-cache-1r6slb0 {
        background: rgba(255,255,255,0.7);
        backdrop-filter: blur(10px);
        border-radius: 15px;
        padding: 2rem;
        box-shadow: 0 8px 32px rgba(0,0,0,0.05);
    }
    .st-emotion-cache-1r6slb0:hover {
        box-shadow: 0 8px 32px rgba(0,0,0,0.1);
    }
    .stSidebar {
        background: rgba(255,255,255,0.85) !important;
        backdrop-filter: blur(5px);
        border-right: 1px solid rgba(0,0,0,0.05);
    }
    div[data-testid="stMetricValue"] {
        font-size: 2rem !important;
        font-weight: 700 !important;
    }
    .st-emotion-cache-1y4p8pa {
        max-width: 100%;
    }
    .reportview-container .main .block-container {
        padding-top: 1rem;
        padding-bottom: 1rem;
    }
    h1, h2, h3 {
        color: #1a5276 !important;
    }
    .stButton button {
        background: #1a5276 !important;
        color: white !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        transition: all 0.2s ease;
    }
    .stButton button:hover {
        background: #2e86c1 !important;
        transform: scale(1.02);
        box-shadow: 0 4px 12px rgba(46, 134, 193, 0.3);
    }
</style>
""", unsafe_allow_html=True)

# ---------- HELPER FUNCTIONS ----------
def eval_contract(val):
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str) and val.startswith('='):
        try:
            expr = val[1:].strip()
            return eval(expr, {"__builtins__": {}}, {})
        except:
            return 0
    try:
        return float(val) if not pd.isna(val) else 0
    except:
        return 0

def parse_attendance_sheet(df, debug=False):
    debug_info = {}
    header_idx = None
    for i, row in df.iterrows():
        if i < 100 and isinstance(row.iloc[0], str) and 'Position' in row.iloc[0].strip():
            header_idx = i
            break
    if header_idx is None:
        debug_info['error'] = "No header row with 'Position' found"
        return None, None, None, debug_info
    debug_info['header_idx'] = header_idx

    header = df.iloc[header_idx]
    debug_info['header_row'] = [str(x)[:50] for x in header.tolist()[:10]]

    contract_col = None
    for col in range(len(header)):
        val = str(header.iloc[col]) if not pd.isna(header.iloc[col]) else ''
        if 'As per contract' in val:
            contract_col = col
            break
    if contract_col is None:
        for col in [1, 2]:
            if col < len(header) and not pd.isna(header.iloc[col]):
                if 'As per contract' in str(header.iloc[col]):
                    contract_col = col
                    break
        if contract_col is None:
            contract_col = 1
    debug_info['contract_col'] = contract_col

    date_cols = []
    for col in range(len(header)):
        if col == contract_col:
            continue
        val = header.iloc[col]
        if isinstance(val, (pd.Timestamp, dt)):
            date_cols.append((col, val.date()))
        elif isinstance(val, str) and '2026' in val:
            try:
                date_cols.append((col, pd.to_datetime(val).date()))
            except:
                pass
    debug_info['date_cols_count'] = len(date_cols)
    debug_info['first_dates'] = [str(d) for _, d in date_cols[:5]]

    if not date_cols:
        debug_info['error'] = "No date columns detected"
        return None, None, None, debug_info

    positions = []
    skip_list = ['', 'Total', 'Percentage', 'Package 1', 'Package 2', 'Package 3', 'Package 4',
                 'Grand Total', 'AVG Supervisors & Technicians', 'Position', 'As per contract',
                 'GRAND HEIGHTS PROJECT', 'Attendance - June 2026', 'Attendance - May 2026']
    for i in range(header_idx + 1, len(df)):
        row = df.iloc[i]
        first_val = row.iloc[0] if not pd.isna(row.iloc[0]) else ''
        if isinstance(first_val, str):
            first_val_str = first_val.strip()
        else:
            first_val_str = str(first_val).strip()

        if first_val_str in skip_list:
            continue
        if re.match(r'^\d+$', first_val_str):
            continue

        has_data = False
        daily = []
        for col, date in date_cols:
            val = row.iloc[col]
            if not pd.isna(val) and str(val).strip() != '':
                try:
                    daily.append(float(val))
                    has_data = True
                except:
                    daily.append(0)
            else:
                daily.append(0)
        if not has_data:
            if first_val_str == '':
                break
            else:
                continue

        contract_val = row.iloc[contract_col] if contract_col < len(row) else 0
        contract = eval_contract(contract_val)
        positions.append((first_val_str, contract, daily))

    debug_info['positions_found'] = len(positions)
    if positions:
        debug_info['sample_positions'] = [p[0] for p in positions[:5]]

    if not positions:
        debug_info['error'] = "No position rows with data found"
        return None, None, None, debug_info

    dates = [d for _, d in date_cols]
    data = {pos: daily for pos, _, daily in positions}
    contract_counts = {pos: contract for pos, contract, _ in positions}
    df_data = pd.DataFrame(data, index=dates)
    df_data['Total'] = df_data.sum(axis=1)
    return df_data, contract_counts, dates, debug_info

def filter_and_reindex(df_data, dates, month_start, today):
    mask = [d <= today for d in dates]
    filtered_dates = [d for d, keep in zip(dates, mask) if keep]
    if not filtered_dates:
        return None, []
    filtered_df = df_data.loc[filtered_dates]
    full_range = pd.date_range(month_start, today, freq='D')
    full_df = filtered_df.reindex(full_range, fill_value=0)
    full_df.index = full_df.index.date
    return full_df, list(full_df.index)

# ---------- REQUIRED MAN-DAYS WITH RULES ----------
def get_required_man_days(position, pk, contract_count, month_start, today, rules):
    required = 0
    current = month_start
    fridays_taken = 0
    max_fridays_off = rules.get('pk02_fridays_off', 2)
    manager_positions = rules.get('manager_positions', [])
    pk02_engineer_positions = rules.get('pk02_engineer_positions', [])
    friday_off_pks = rules.get('friday_off_pks', [])
    public_holidays = rules.get('public_holidays', [])
    pk_public_holiday_staffing = rules.get('pk_public_holiday_staffing', {})
    
    while current <= today:
        is_friday = current.weekday() == 4
        staffing_pct = 1.0
        
        if pk in friday_off_pks and position in manager_positions:
            if is_friday:
                staffing_pct = 0.0
        elif pk == "PK-02" and position in pk02_engineer_positions:
            if is_friday:
                if fridays_taken < max_fridays_off:
                    staffing_pct = 0.0
                    fridays_taken += 1
        
        if current in public_holidays:
            hol_pct = pk_public_holiday_staffing.get(pk, 0.5)
            if staffing_pct > 0:
                staffing_pct = hol_pct
        
        required += contract_count * staffing_pct
        current += timedelta(days=1)
    
    return required

# ---------- CALCULATE MANPOWER ----------
def calculate_manpower(df_data, contract_counts, boq_costs, pk, month_start, today, rules):
    results = []
    if df_data is None or df_data.empty:
        return pd.DataFrame()

    actual_man_days = {pos: df_data[pos].sum() for pos in df_data.columns if pos != 'Total'}

    for pos, contract_count in contract_counts.items():
        if pos not in actual_man_days:
            continue
        
        req = get_required_man_days(pos, pk, contract_count, month_start, today, rules)
        actual = actual_man_days.get(pos, 0)
        missing = max(0, req - actual)
        boq_monthly = boq_costs.get(pos, 0)
        boq_daily = boq_monthly / 30
        deduction = missing * boq_daily
        attendance_pct = (actual / req * 100) if req > 0 else 0
        
        results.append({
            'Position': pos,
            'Contract Count': contract_count,
            'Req. Man-Days': round(req, 2),
            'Actual Man-Days': round(actual, 2),
            'Missing Shifts': round(missing, 2),
            'BOQ Monthly (EGP)': boq_monthly,
            'BOQ Daily (EGP)': boq_daily,
            'Deduction (EGP)': round(deduction, 2),
            'Attendance %': round(attendance_pct, 2)
        })

    if results:
        total_row = {
            'Position': 'TOTAL',
            'Contract Count': sum(r['Contract Count'] for r in results),
            'Req. Man-Days': round(sum(r['Req. Man-Days'] for r in results), 2),
            'Actual Man-Days': round(sum(r['Actual Man-Days'] for r in results), 2),
            'Missing Shifts': round(sum(r['Missing Shifts'] for r in results), 2),
            'BOQ Monthly (EGP)': sum(r['BOQ Monthly (EGP)'] for r in results),
            'BOQ Daily (EGP)': sum(r['BOQ Daily (EGP)'] for r in results) / len(results) if results else 0,
            'Deduction (EGP)': round(sum(r['Deduction (EGP)'] for r in results), 2),
            'Attendance %': round((sum(r['Actual Man-Days'] for r in results) / sum(r['Req. Man-Days'] for r in results) * 100) if sum(r['Req. Man-Days'] for r in results) > 0 else 0, 2)
        }
        results.append(total_row)
    return pd.DataFrame(results)

# ---------- PK CLASSIFICATION ----------
HARD_SERVICES = [
    'MEP Engineer', 'Electromechanical Supervisor', 'Plumbing Supervisor',
    'Electrical Technicians', 'Plumbing Technicians', 'Mechanical Technicians',
    'Electrical Technicians (Night)', 'Plumbing Technicians (Night)',
    'Mechanical Technicians (Night)', 'Life Guard', 'HSE Officer',
    'CAFM Operator', 'Help Desk'
]
SOFT_SERVICES = [
    'Cleaning Manager', 'Hk Supervisor', 'Janitors (Morning)', 'Janitors(night)'
]

# ---------- BOQ COSTS (OFFICIAL RATES) ----------
PK01_BOQ = {
    'Project Manager': 58669,
    'MEP Engineer': 46613,
    'Electromechanical Supervisor': 28307,
    'Electromechanics Supervisor': 28307,
    'Plumbing Supervisor': 28307,
    'Electrical Technicians': 27052,
    'Plumbing Technicians': 25798,
    'Mechanical Technicians': 25798,
    'Electrical Technicians (Night)': 27052,
    'Plumbing Technicians (Night)': 25798,
    'Mechanical Technicians (Night)': 25798,
    'Life Guard': 15915,
    'Lifeguard (Seasonal)': 15915,
    'HSE Officer': 30688,
    'CAFM Operator': 25282,
    'Help Desk': 22791,
    'Helpdesk Agent': 22791,
    'Cleaning Manager': 39662,
    'HK Manager': 39662,
    'Hk Supervisor': 19177,
    'HK Supervisor': 19177,
    'Janitors (Morning)': 13840,
    'Janitors(night)': 13840,
    'Janitors': 13840,
}
PK02_BOQ = {
    'Landscape Manager': 40000,
    'Landscape Engineer': 25000,
    'Landscape Supervisor': 18000,
    'Gardners': 9000,
    'Gardener': 9000,
    'Irrigation Manager': 40000,
    'Irrigation Engineer': 25000,
    'Irrigation Supervisor': 18000,
    'Irrigation Technician': 16500,
}
PK03_BOQ = {
    'Pest Control Engineer': 15000,
    'Pest control Engineer': 15000,
    'Technicians': 7000,
    'Pest control technician': 7000,
    'Pest Control Technician': 7000,
}
PK04_BOQ = {
    'Security Manager': 33000,
    'Asst Security Manager': 28000,
    'Deputy Security Manager': 28000,
    'Security Supervisor': 14500,
    'Security officer': 13000,
    'Security Guard': 13000,
    'ERT Officer': 14500,
    'CCTV Room Supervisor': 14000,
    'SUV Car with driver': 70000,
    'Motorbike': 10000,
    'Mini scooters/bicycle': 800,
    'Bicycle (Brand new)': 800,
    'Communication Devices': 1200,
    'Dogs': 18000,
    'K9 Unit (Trained Security Dog with Assigned Officer)': 18000,
    'Computer and scanner': 0,
    'Computer & Scanner': 0,
    'Repeater': 30000,
    'others': 0,
}

# ---------- EXPLANATION TEXTS ----------
EXPLANATION_TEXTS = {
    "overall_summary": """
**How Overall Summary is calculated:**

1. **Contract Count** – sum of 'As per contract' values for all positions in each PK.
2. **Required Man-Days** = sum over days of (Contract Count × staffing %).  
   - Staffing % adjusts for Fridays off (PK-01 managers, PK-02 managers/engineers with 2 Fridays off) and public holidays (configurable % per PK).
3. **Actual Man-Days** = sum of daily attendance for that PK (only up to today).
4. **Missing Shifts** = max(0, Required – Actual).
5. **Avg Daily** = mean of daily Total attendance.
6. **MTD %** = (Actual / Required) × 100.

The **Grand Total** row sums these across all PKs.
""",
    "pk_detailed": """
**Per-PK statistics explained:**

- **Today** – attendance on the latest available day.
- **MTD Avg** – average daily attendance over the days available.
- **MTD %** – (total actual / total required) × 100.
- **Total Missing** – sum of missing shifts for all positions in this PK.
- **Days** – number of days with data (up to today).
- **Min/Max Daily** – the lowest and highest daily totals, with the dates they occurred.

**Position-wise table** shows the same metrics per position, including BOQ costs and resulting deductions.
""",
    "pk01_breakdown": """
**PK‑01 Hard vs Soft, Morning vs Night:**

- **Hard Services** – technical and engineering roles (MEP, Electrical, Mechanical, HSE, CAFM, Help Desk).
- **Soft Services** – cleaning and housekeeping roles (Cleaning Manager, HK Supervisor, Janitors).

- **Morning** – **any position that does NOT contain 'Night' in its name** (e.g., all Engineers, Supervisors, Janitors, etc.).
- **Night** – positions explicitly containing 'Night' in their name (e.g., Electrical Technicians (Night), Janitors(night)).

Averages shown are based on the daily total for each group.
""",
    "graphs": """
**Graphs display daily attendance trends.**

- **Attendance %** – total attendance divided by total required (adjusted for rules), shown as percentage.
- **Line chart** – shows daily totals for selected positions or PKs.
- **Stacked bar** – shows contributions of each PK to the grand total.
- **Area chart** – similar to stacked bar, with filled areas.

You can click legend items to hide/show specific series.
"""
}

# ---------- PDF GENERATION ----------
def generate_pdf_report(pk_data, summary_df, month_choice, year_choice, today, logos=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=1*cm, bottomMargin=1*cm)
    styles = getSampleStyleSheet()
    title_style = styles['Title']
    heading_style = styles['Heading2']
    normal_style = styles['Normal']
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=1, textColor=colors.grey)

    elements = []

    if logos:
        try:
            img_hill = Image(logos['hill'], width=2.5*inch, height=1.2*inch)
            img_kuwa = Image(logos['kuwadico'], width=2.5*inch, height=1.2*inch)
            logo_table = Table([[img_hill, img_kuwa]], colWidths=[3.5*inch, 3.5*inch])
            logo_table.setStyle(TableStyle([('ALIGN', (0,0), (-1,-1), 'CENTER'), ('VALIGN', (0,0), (-1,-1), 'MIDDLE')]))
            elements.append(logo_table)
            elements.append(Spacer(1, 0.5*cm))
        except:
            pass

    elements.append(Paragraph(f"Manpower Attendance Report – {month_choice} {year_choice}", title_style))
    elements.append(Paragraph(f"Data as of {today}", normal_style))
    elements.append(Spacer(1, 0.5*cm))

    elements.append(Paragraph("Overall Summary (MTD)", heading_style))
    if not summary_df.empty:
        table_data = [summary_df.columns.tolist()] + summary_df.values.tolist()
        for row in table_data[1:]:
            for i, val in enumerate(row):
                if isinstance(val, float):
                    row[i] = f"{val:.1f}" if i != len(row)-1 else f"{val:.0f}"
        t = Table(table_data, repeatRows=1)
        t.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2e86c1')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 0.5*cm))

    for pk, data in pk_data.items():
        elements.append(PageBreak())
        elements.append(Paragraph(f"{pk} – Detailed Summary", heading_style))
        df_m = data['df_manpower']
        if not df_m.empty:
            display_cols = ['Position', 'Contract Count', 'Req. Man-Days', 'Actual Man-Days',
                            'Missing Shifts', 'Attendance %', 'Deduction (EGP)']
            tbl_data = [display_cols] + df_m[display_cols].values.tolist()
            for row in tbl_data[1:]:
                for i, val in enumerate(row):
                    if isinstance(val, float):
                        row[i] = f"{val:.1f}"
            t = Table(tbl_data, repeatRows=1, colWidths=[1.5*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch, 0.8*inch])
            t.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
                ('FONTSIZE', (0,0), (-1,-1), 7),
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2e86c1')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ]))
            elements.append(t)

        if 'df_attendance' in data:
            df_pk = data['df_attendance']
            contract_total = sum(data['contract_counts'].values())
            if contract_total > 0:
                pk_att_pct = (df_pk['Total'] / contract_total) * 100
                pk_att_pct = pk_att_pct.fillna(0)
                fig = px.line(x=pk_att_pct.index, y=pk_att_pct,
                              title=f"{pk} – Daily Attendance %", markers=True,
                              labels={'y': '%', 'x': 'Date'})
                fig.update_traces(line=dict(color='#e67e22'))
                img_bytes = pio.to_image(fig, format='png', width=600, height=400)
                img = Image(BytesIO(img_bytes), width=6*inch, height=3*inch)
                elements.append(img)
        elements.append(Spacer(1, 0.5*cm))

    elements.append(Spacer(1, 1*cm))
    elements.append(Paragraph("DEVELOPED BY M.MADKOUR HILL FM GRANDHEIGHTS KUWADICO-2026", footer_style))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes

# ---------- DISPUTE PDF (WITH LOGOS) ----------
def generate_dispute_pdf(pk, date_str, position, current_figure, proposed_figure, logos=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    title_style = styles['Title']
    normal_style = styles['Normal']
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, alignment=1, textColor=colors.grey)

    elements = []

    if logos:
        try:
            img_hill = Image(logos['hill'], width=2*inch, height=0.8*inch)
            img_kuwa = Image(logos['kuwadico'], width=2*inch, height=0.8*inch)
            logo_table = Table([[img_hill, img_kuwa]], colWidths=[3*inch, 3*inch])
            logo_table.setStyle(TableStyle([('ALIGN', (0,0), (-1,-1), 'CENTER'), ('VALIGN', (0,0), (-1,-1), 'MIDDLE')]))
            elements.append(logo_table)
            elements.append(Spacer(1, 0.5*cm))
        except:
            pass

    elements.append(Paragraph("Dispute Form", title_style))
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph(f"PK: {pk}", normal_style))
    elements.append(Paragraph(f"Date: {date_str}", normal_style))
    elements.append(Paragraph(f"Position: {position}", normal_style))
    elements.append(Paragraph(f"Current Figure: {current_figure}", normal_style))
    elements.append(Paragraph(f"Proposed Figure: {proposed_figure}", normal_style))
    elements.append(Spacer(1, 1*cm))
    elements.append(Paragraph("DEVELOPED BY M.MADKOUR HILL FM GRANDHEIGHTS KUWADICO-2026", footer_style))
    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes

# ---------- RADAR CHART ----------
def create_radar_chart(pk, data):
    df_m = data['df_manpower']
    if df_m.empty:
        return None
    total_row = df_m[df_m['Position'] == 'TOTAL']
    if total_row.empty:
        return None
    row = total_row.iloc[0]
    
    attendance_pct = row['Attendance %']
    missing_shifts = row['Missing Shifts']
    req = row['Req. Man-Days']
    missing_pct = (missing_shifts / req * 100) if req > 0 else 0
    avg_daily = data['df_attendance']['Total'].mean()
    contract_total = row['Contract Count']
    daily_efficiency = (avg_daily / contract_total * 100) if contract_total > 0 else 0
    
    categories = ['Attendance %', 'Efficiency %', 'Contract Count', 'Days Active']
    values = [
        attendance_pct,
        daily_efficiency,
        (contract_total / max([d['df_manpower']['Contract Count'].max() for d in [data]])) * 100,
        (data['days'] / 31 * 100)
    ]
    values = [min(100, v) for v in values]
    
    fig = go.Figure(data=go.Scatterpolar(
        r=values,
        theta=categories,
        fill='toself',
        name=pk,
        line=dict(color='#2e86c1', width=3),
        marker=dict(color='#2e86c1', size=6)
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 100], tickfont=dict(size=12)),
            angularaxis=dict(tickfont=dict(size=14))
        ),
        showlegend=True,
        title=f"{pk} – Performance Radar",
        height=500,
        margin=dict(l=80, r=80, t=60, b=80)
    )
    return fig

# ---------- MAIN ----------
def main():
    today = date.today()
    week_number = today.isocalendar()[1]
    
    # TOP: Logos + Date
    col_logo1, col_logo2, col_date = st.columns([1.5, 1.5, 2])
    with col_logo1:
        try:
            st.image("HILL FM LOGO.png", width=250)
        except:
            st.markdown("**Hill International**  \nFacilities Management Limited")
    with col_logo2:
        try:
            st.image("Kuwadico logo.png", width=250)
        except:
            st.markdown("**KUWADICO**  \nالشركة العامة للصناعات الكهربائية")
    with col_date:
        st.markdown(
            f"""
            <div style='text-align: right; padding-top: 20px;'>
                <span style='font-size: 28px; font-weight: bold; color: #1a5276;'>
                    {today.strftime('%d %B %Y')}
                </span><br>
                <span style='font-size: 20px; color: #2e86c1;'>
                    Week {week_number}
                </span>
            </div>
            """,
            unsafe_allow_html=True
        )
    
    st.title("📊 Manpower Dashboard – Attendance & Deductions")
    st.markdown("---")

    uploaded_file = st.file_uploader("Upload ATTENDANCE 2026.xlsx", type=['xlsx'])
    if uploaded_file is None:
        st.info("Please upload the attendance file to begin.")
        return

    xls = pd.ExcelFile(uploaded_file)
    sheet_names = xls.sheet_names

    months = []
    for name in sheet_names:
        if "June" in name:
            months.append("June")
        elif "May" in name:
            months.append("May")
    if not months:
        st.error("No recognized month in sheet names. Ensure sheets contain 'June' or 'May'.")
        return
    month_choice = st.sidebar.selectbox("Month", sorted(set(months)))
    year_choice = 2026

    month_start = date(year_choice, 6, 1) if month_choice == "June" else date(year_choice, 5, 1)
    
    # ---------- SIDEBAR RULES ----------
    st.sidebar.subheader("📋 Attendance Rules")
    
    manager_positions_pk01 = ['MEP Engineer', 'Electromechanical Supervisor', 'Plumbing Supervisor', 
                              'HK Manager', 'Cleaning Manager', 'Project Manager']
    engineer_positions_pk02 = ['Landscape Manager', 'Landscape Engineer', 'Irrigation Manager', 'Irrigation Engineer']
    
    apply_friday_off_pk01 = st.sidebar.checkbox("Friday off for PK-01 Managers", value=True)
    apply_friday_off_pk02 = st.sidebar.checkbox("2 Fridays off for PK-02 Managers/Engineers", value=True)
    pk02_fridays_off = st.sidebar.number_input("PK-02 Fridays off (0-4)", min_value=0, max_value=4, value=2, step=1)
    apply_public_holidays = st.sidebar.checkbox("Apply public holiday staffing rules", value=True)
    
    pk_public_holiday_staffing = {}
    for pk in ['PK-01', 'PK-02', 'PK-03', 'PK-04']:
        pk_public_holiday_staffing[pk] = st.sidebar.slider(f"Public holiday staffing % for {pk}", 0, 100, 50) / 100
    
    public_holidays = [
        date(2026, 4, 25),
        date(2026, 5, 1),
        date(2026, 6, 30),
        date(2026, 7, 23),
    ]
    
    rules = {
        'friday_off_pks': ['PK-01'] if apply_friday_off_pk01 else [],
        'manager_positions': manager_positions_pk01 if apply_friday_off_pk01 else [],
        'pk02_engineer_positions': engineer_positions_pk02 if apply_friday_off_pk02 else [],
        'pk02_fridays_off': pk02_fridays_off if apply_friday_off_pk02 else 0,
        'public_holidays': public_holidays if apply_public_holidays else [],
        'pk_public_holiday_staffing': pk_public_holiday_staffing if apply_public_holidays else {}
    }
    
    st.sidebar.subheader("⚙️ Calculation Settings")
    st.sidebar.info("Required man-days are computed automatically based on the rules above.")

    # ---------- PARSE DATA ----------
    all_pk_data = {}
    debug_container = st.expander("🔍 Debug Info – Parser Details", expanded=False)

    for sheet in sheet_names:
        if month_choice not in sheet:
            continue
        df = xls.parse(sheet, header=None)
        df_data, contract_counts, dates, debug_info = parse_attendance_sheet(df, debug=True)
        with debug_container:
            st.subheader(f"Sheet: {sheet}")
            st.json(debug_info)

        if df_data is None or df_data.empty:
            st.warning(f"Could not parse sheet: {sheet}")
            continue

        filtered_df, filtered_dates = filter_and_reindex(df_data, dates, month_start, today)
        if filtered_df is None or filtered_df.empty:
            st.warning(f"No data up to today for sheet: {sheet}")
            continue

        if "PK-01" in sheet:
            pk = "PK-01"
            boq = PK01_BOQ
        elif "PK-02" in sheet:
            pk = "PK-02"
            boq = PK02_BOQ
        elif "PK-03" in sheet:
            pk = "PK-03"
            boq = PK03_BOQ
        elif "Security" in sheet or "PK-04" in sheet:
            pk = "PK-04"
            boq = PK04_BOQ
        else:
            continue

        df_manpower = calculate_manpower(filtered_df, contract_counts, boq, pk, month_start, today, rules)

        all_pk_data[pk] = {
            'df_attendance': filtered_df,
            'contract_counts': contract_counts,
            'dates': filtered_dates,
            'df_manpower': df_manpower,
            'boq': boq,
            'days': len(filtered_dates),
        }

    if not all_pk_data:
        st.error("No data parsed. Please check the debug info above.")
        return

    # ---------- DASHBOARD ----------
    st.subheader(f"📈 Attendance Dashboard – {month_choice} {year_choice} (up to {today})")

    # ---- Overall Summary Table ----
    summary_rows = []
    grand_total_contract = 0
    grand_total_req = 0
    grand_total_actual = 0
    grand_total_missing = 0
    grand_avg_daily = 0

    for pk, data in all_pk_data.items():
        df = data['df_attendance']
        df_m = data['df_manpower']
        total_row = df_m[df_m['Position'] == 'TOTAL'] if not df_m.empty else None
        if total_row is not None and not total_row.empty:
            row = total_row.iloc[0]
            contract_total = row['Contract Count']
            req = row['Req. Man-Days']
            actual = row['Actual Man-Days']
            missing = row['Missing Shifts']
            avg_daily = df['Total'].mean()
            mtd_pct = (actual / req * 100) if req else 0
            summary_rows.append({
                'PK': pk,
                'Contract Count': contract_total,
                'Req. Man-Days': req,
                'Actual Man-Days': actual,
                'Missing Shifts': missing,
                'Avg Daily': avg_daily,
                'MTD %': mtd_pct,
                'Days': data['days']
            })
            grand_total_contract += contract_total
            grand_total_req += req
            grand_total_actual += actual
            grand_total_missing += missing
            grand_avg_daily += avg_daily

    if summary_rows:
        summary_df = pd.DataFrame(summary_rows)
        grand_row = {
            'PK': 'GRAND TOTAL',
            'Contract Count': grand_total_contract,
            'Req. Man-Days': grand_total_req,
            'Actual Man-Days': grand_total_actual,
            'Missing Shifts': grand_total_missing,
            'Avg Daily': grand_avg_daily / len(all_pk_data) if all_pk_data else 0,
            'MTD %': (grand_total_actual / grand_total_req * 100) if grand_total_req else 0,
            'Days': max([data['days'] for data in all_pk_data.values()]) if all_pk_data else 0
        }
        summary_df = pd.concat([summary_df, pd.DataFrame([grand_row])], ignore_index=True)

        st.subheader("📊 Overall Summary (MTD)")
        with st.popover("❓ Explain"):
            st.markdown(EXPLANATION_TEXTS["overall_summary"])
        st.dataframe(summary_df.style.format({
            'Contract Count': '{:.0f}',
            'Req. Man-Days': '{:.2f}',
            'Actual Man-Days': '{:.2f}',
            'Missing Shifts': '{:.2f}',
            'Avg Daily': '{:.1f}',
            'MTD %': '{:.1f}%',
            'Days': '{:.0f}'
        }), use_container_width=True)

    # ---- Combined Graphs ----
    all_totals = []
    for pk, data in all_pk_data.items():
        if 'Total' in data['df_attendance'].columns:
            all_totals.append(pd.Series(data['df_attendance']['Total'], name=pk))
    if all_totals:
        combined = pd.concat(all_totals, axis=1)
        combined['Grand Total'] = combined.sum(axis=1)

        total_contract_count = sum([sum(data['contract_counts'].values()) for data in all_pk_data.values()])
        daily_att_pct = (combined['Grand Total'] / total_contract_count) * 100
        daily_att_pct = daily_att_pct.fillna(0)
        fig_grand = px.line(x=daily_att_pct.index, y=daily_att_pct,
                            title="Daily Attendance % – Grand Total", markers=True,
                            labels={'y': 'Attendance %', 'x': 'Date'})
        fig_grand.update_traces(line=dict(color='#2e86c1'))
        st.plotly_chart(fig_grand, use_container_width=True)
        with st.popover("❓ Explain"):
            st.markdown(EXPLANATION_TEXTS["graphs"])

        fig_combined = px.line(combined, x=combined.index, y=combined.columns,
                               title="Daily Attendance – All PKs (line)", markers=True)
        st.plotly_chart(fig_combined, use_container_width=True)
        with st.popover("❓ Explain"):
            st.markdown(EXPLANATION_TEXTS["graphs"])

        fig_stacked = px.bar(combined, x=combined.index, y=[col for col in combined.columns if col != 'Grand Total'],
                             title="Daily Attendance – All PKs (stacked bar)", barmode='stack')
        st.plotly_chart(fig_stacked, use_container_width=True)
        with st.popover("❓ Explain"):
            st.markdown(EXPLANATION_TEXTS["graphs"])

        fig_area = px.area(combined, x=combined.index, y=[col for col in combined.columns if col != 'Grand Total'],
                           title="Daily Attendance – All PKs (area)")
        st.plotly_chart(fig_area, use_container_width=True)
        with st.popover("❓ Explain"):
            st.markdown(EXPLANATION_TEXTS["graphs"])

    # ---- Radar Charts (One Per Row) ----
    st.subheader("📡 Performance Radar per PK")
    for pk, data in all_pk_data.items():
        fig_radar = create_radar_chart(pk, data)
        if fig_radar:
            st.plotly_chart(fig_radar, use_container_width=True)

    # ---- Per PK Detailed ----
    for pk, data in all_pk_data.items():
        st.divider()
        st.subheader(f"🔍 {pk} – Detailed View")
        with st.popover("❓ Explain"):
            st.markdown(EXPLANATION_TEXTS["pk_detailed"])

        df_pk = data['df_attendance']
        df_m = data['df_manpower']
        boq = data['boq']

        # --- Position selector (default = all positions) ---
        all_positions = [col for col in df_pk.columns if col != 'Total']
        selected_positions = st.multiselect(
            f"Select positions for {pk} (costs update dynamically)",
            all_positions,
            default=all_positions
        )

        if not selected_positions:
            selected_positions = all_positions

        df_display = df_pk[selected_positions + (['Total'] if 'Total' in df_pk.columns else [])]
        df_m_filtered = df_m[df_m['Position'].isin(selected_positions + ['TOTAL'])]

        # --- Recalculate costs based on selected positions ---
        budgeted_cost = 0
        actual_cost = 0
        best_pos = None
        best_pct = -1
        worst_pos = None
        worst_pct = 101

        for _, pos_row in df_m_filtered[df_m_filtered['Position'] != 'TOTAL'].iterrows():
            pos = pos_row['Position']
            if pos in boq:
                budgeted_cost += pos_row['Contract Count'] * boq[pos]
                actual_cost += pos_row['Actual Man-Days'] * (boq[pos] / 30)
            pct = pos_row['Attendance %']
            if pct > best_pct:
                best_pct = pct
                best_pos = pos
            if pct < worst_pct:
                worst_pct = pct
                worst_pos = pos

        variance = budgeted_cost - actual_cost

        # --- Get total row for the selected positions ---
        if not df_m_filtered.empty:
            total_row = df_m_filtered[df_m_filtered['Position'] == 'TOTAL']
            if total_row.empty:
                total_contract = df_m_filtered['Contract Count'].sum()
                total_req = df_m_filtered['Req. Man-Days'].sum()
                total_actual = df_m_filtered['Actual Man-Days'].sum()
                total_missing = df_m_filtered['Missing Shifts'].sum()
                total_att_pct = (total_actual / total_req * 100) if total_req else 0
            else:
                row = total_row.iloc[0]
                total_contract = row['Contract Count']
                total_req = row['Req. Man-Days']
                total_actual = row['Actual Man-Days']
                total_missing = row['Missing Shifts']
                total_att_pct = row['Attendance %']
        else:
            total_contract = 0
            total_req = 0
            total_actual = 0
            total_missing = 0
            total_att_pct = 0

        avg_daily = df_display['Total'].mean() if 'Total' in df_display else 0
        today_val = df_display['Total'].iloc[-1] if not df_display.empty and 'Total' in df_display else 0
        min_val = df_display['Total'].min() if 'Total' in df_display else 0
        max_val = df_display['Total'].max() if 'Total' in df_display else 0
        max_day = df_display['Total'].idxmax() if not df_display.empty and 'Total' in df_display else None
        min_day = df_display['Total'].idxmin() if not df_display.empty and 'Total' in df_display else None

        # --- Display metrics with tooltips ---
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Today", f"{today_val:.0f}", help="Attendance on the latest available day (for selected positions).")
        col2.metric("MTD Avg", f"{avg_daily:.1f}", help="Average daily attendance over the month-to-date period (selected positions).")
        col3.metric("MTD %", f"{total_att_pct:.1f}%", help="Total actual man-days divided by total required man-days (selected positions).")
        col4.metric("Total Missing", f"{total_missing:.2f}", help="Sum of missing shifts across selected positions.")
        col5.metric("Days", f"{data['days']}", help="Number of days with attendance data up to today.")

        col6, col7, col8 = st.columns(3)
        col6.metric("Min Daily", f"{min_val:.0f} ({min_day})", help="Lowest daily total attendance and the date it occurred.")
        col7.metric("Max Daily", f"{max_val:.0f} ({max_day})", help="Highest daily total attendance and the date it occurred.")
        col8.metric("Contract Total", f"{total_contract:.0f}", help="Total number of contracted staff across selected positions.")

        # Row 2: Financial metrics
        st.markdown("---")
        col_fin1, col_fin2, col_fin3, col_fin4, col_fin5 = st.columns(5)
        col_fin1.metric("💰 Budgeted Cost", f"EGP {budgeted_cost:,.0f}", 
                        help="Budgeted cost = sum of (Contract Count × BOQ Monthly) for selected positions. This is the cost if 100% attendance was achieved.")
        col_fin2.metric("💰 Actual Cost", f"EGP {actual_cost:,.0f}",
                        help="Actual cost = sum of (Actual Man-Days × BOQ Daily) for selected positions. This is the cost based on actual attendance.")
        col_fin3.metric("💰 Variance (Savings)", f"EGP {variance:,.0f}",
                        delta=f"{variance:,.0f}", delta_color="normal" if variance >= 0 else "inverse",
                        help="Variance = Budgeted – Actual. A positive number means savings (less cost due to absences). A negative number means overspend (if actual > budgeted).")
        col_fin4.metric("⭐ Best Position", f"{best_pos} ({best_pct:.1f}%)" if best_pos else "N/A",
                        help="Position with the highest attendance % among selected positions.")
        col_fin5.metric("⚠️ Worst Position", f"{worst_pos} ({worst_pct:.1f}%)" if worst_pos else "N/A",
                        help="Position with the lowest attendance % among selected positions.")

        # --- Line chart for selected positions ---
        if selected_positions:
            df_plot = df_display[selected_positions]
            fig_pk = px.line(df_plot, x=df_plot.index, y=df_plot.columns,
                             title=f"{pk} – Daily Attendance by Position", markers=True)
            st.plotly_chart(fig_pk, use_container_width=True)
            with st.popover("❓ Explain"):
                st.markdown(EXPLANATION_TEXTS["graphs"])

        # --- Attendance % graph ---
        if total_contract > 0:
            pk_att_pct = (df_display['Total'] / total_contract) * 100 if 'Total' in df_display else pd.Series(0, index=df_display.index)
            pk_att_pct = pk_att_pct.fillna(0)
            fig_pk_pct = px.line(x=pk_att_pct.index, y=pk_att_pct,
                                 title=f"{pk} – Daily Attendance % (selected positions)", markers=True,
                                 labels={'y': 'Attendance %', 'x': 'Date'})
            fig_pk_pct.update_traces(line=dict(color='#e67e22'))
            st.plotly_chart(fig_pk_pct, use_container_width=True)
            with st.popover("❓ Explain"):
                st.markdown(EXPLANATION_TEXTS["graphs"])

        # --- Position-wise table ---
        st.write("**Position-wise Summary (MTD) – Selected Positions**")
        if not df_m_filtered.empty:
            display_cols = ['Position', 'Contract Count', 'Req. Man-Days', 'Actual Man-Days',
                            'Missing Shifts', 'Attendance %', 'BOQ Monthly (EGP)',
                            'BOQ Daily (EGP)', 'Deduction (EGP)']
            styled_df = df_m_filtered[display_cols].copy()
            if pk in ['PK-01', 'PK-02']:
                def highlight_low(row):
                    if row['Attendance %'] < 95 and row['Position'] != 'TOTAL':
                        return ['background-color: #ffcccc; color: #a00; font-weight: bold;'] * len(row)
                    return [''] * len(row)
                styled = styled_df.style.apply(highlight_low, axis=1)
                st.dataframe(styled.format({
                    'Contract Count': '{:.0f}',
                    'Req. Man-Days': '{:.2f}',
                    'Actual Man-Days': '{:.2f}',
                    'Missing Shifts': '{:.2f}',
                    'Attendance %': '{:.2f}%',
                    'BOQ Monthly (EGP)': '{:.2f}',
                    'BOQ Daily (EGP)': '{:.2f}',
                    'Deduction (EGP)': '{:.2f}'
                }), use_container_width=True)
            else:
                st.dataframe(styled_df.round(2), use_container_width=True)
        else:
            st.info("No manpower data available for selected positions.")

        # ---------- PK-01 SPECIFIC CHARTS (NEW) ----------
        if pk == "PK-01":
            st.write("**PK‑01 Specific Position Groups**")
            
            # 1. MEP & Management Positions
            mep_mgmt_list = [
                'MEP Engineer', 'Electromechanical Supervisor', 'Plumbing Supervisor',
                'Electrical Technicians', 'Plumbing Technicians', 'Mechanical Technicians',
                'Electrical Technicians (Night)', 'Plumbing Technicians (Night)',
                'Mechanical Technicians (Night)', 'Life Guard', 'HSE Officer',
                'CAFM Operator', 'Help Desk'
            ]
            mep_pos = [p for p in mep_mgmt_list if p in df_pk.columns]
            if mep_pos:
                df_mep = df_pk[mep_pos]
                df_mep['Total'] = df_mep.sum(axis=1)
                st.metric("MEP & Management – Avg Daily", f"{df_mep['Total'].mean():.1f}")
                fig_mep = px.line(df_mep, x=df_mep.index, y=df_mep.columns,
                                  title="MEP & Management – Daily Attendance", markers=True)
                st.plotly_chart(fig_mep, use_container_width=True)
            
            # 2. All Soft Services Positions
            soft_all_list = ['Cleaning Manager', 'Hk Supervisor', 'Janitors (Morning)', 'Janitors(night)']
            soft_all_pos = [p for p in soft_all_list if p in df_pk.columns]
            if soft_all_pos:
                df_soft_all = df_pk[soft_all_pos]
                df_soft_all['Total'] = df_soft_all.sum(axis=1)
                st.metric("All Soft Services – Avg Daily", f"{df_soft_all['Total'].mean():.1f}")
                fig_soft_all = px.line(df_soft_all, x=df_soft_all.index, y=df_soft_all.columns,
                                       title="All Soft Services – Daily Attendance", markers=True)
                st.plotly_chart(fig_soft_all, use_container_width=True)
            
            # 3. Janitors Morning only
            if 'Janitors (Morning)' in df_pk.columns:
                df_jan_morning = df_pk[['Janitors (Morning)']]
                st.metric("Janitors Morning – Avg Daily", f"{df_jan_morning['Janitors (Morning)'].mean():.1f}")
                fig_jan = px.line(df_jan_morning, x=df_jan_morning.index, y=df_jan_morning.columns,
                                  title="Janitors (Morning) – Daily Attendance", markers=True)
                st.plotly_chart(fig_jan, use_container_width=True)

            # --- Existing PK-01 Breakdown (Hard/Soft, Morning/Night) ---
            st.write("**PK‑01 Hard vs Soft / Morning vs Night (Full Breakdown)**")
            with st.popover("❓ Explain"):
                st.markdown(EXPLANATION_TEXTS["pk01_breakdown"])
            
            hard_pos = [p for p in HARD_SERVICES if p in df_pk.columns]
            soft_pos = [p for p in SOFT_SERVICES if p in df_pk.columns]
            if hard_pos:
                df_hard = df_pk[hard_pos]
                df_hard['Total'] = df_hard.sum(axis=1)
                hard_avg = df_hard['Total'].mean()
                st.metric("Hard Services – Avg Daily", f"{hard_avg:.1f}")
                fig_hard = px.line(df_hard, x=df_hard.index, y=df_hard.columns,
                                   title="Hard Services – Daily Attendance", markers=True)
                st.plotly_chart(fig_hard, use_container_width=True)
            if soft_pos:
                df_soft = df_pk[soft_pos]
                df_soft['Total'] = df_soft.sum(axis=1)
                soft_avg = df_soft['Total'].mean()
                st.metric("Soft Services – Avg Daily", f"{soft_avg:.1f}")
                fig_soft = px.line(df_soft, x=df_soft.index, y=df_soft.columns,
                                   title="Soft Services – Daily Attendance", markers=True)
                st.plotly_chart(fig_soft, use_container_width=True)

            all_pos = [p for p in df_pk.columns if p != 'Total']
            night_pos = [p for p in all_pos if 'Night' in p or 'night' in p]
            morning_pos = [p for p in all_pos if p not in night_pos]
            
            if morning_pos:
                df_morning = df_pk[morning_pos]
                df_morning['Total'] = df_morning.sum(axis=1)
                morning_avg = df_morning['Total'].mean()
                st.metric("Morning Shift – Avg Daily", f"{morning_avg:.1f}")
                fig_morning = px.line(df_morning, x=df_morning.index, y=df_morning.columns,
                                      title="Morning Shift – Daily Attendance", markers=True)
                st.plotly_chart(fig_morning, use_container_width=True)
            if night_pos:
                df_night = df_pk[night_pos]
                df_night['Total'] = df_night.sum(axis=1)
                night_avg = df_night['Total'].mean()
                st.metric("Night Shift – Avg Daily", f"{night_avg:.1f}")
                fig_night = px.line(df_night, x=df_night.index, y=df_night.columns,
                                    title="Night Shift – Daily Attendance", markers=True)
                st.plotly_chart(fig_night, use_container_width=True)

    # ---------- EXPORT PDF ----------
    st.divider()
    col_pdf1, col_pdf2 = st.columns(2)
    with col_pdf1:
        if st.button("📄 Export All to PDF", use_container_width=True):
            logos = {}
            for name, path in [('hill', 'HILL FM LOGO.png'), ('kuwadico', 'Kuwadico logo.png')]:
                try:
                    with open(path, 'rb') as f:
                        logos[name] = PILImage.open(BytesIO(f.read()))
                except:
                    pass
            pdf_bytes = generate_pdf_report(all_pk_data, summary_df, month_choice, year_choice, today, logos)
            st.download_button(
                label="Download Report.pdf",
                data=pdf_bytes,
                file_name=f"Manpower_Report_{month_choice}_{year_choice}.pdf",
                mime="application/pdf"
            )

    # ---------- DISPUTE ----------
    with col_pdf2:
        if st.button("⚖️ Dispute", use_container_width=True):
            st.session_state['show_dispute'] = True

    if st.session_state.get('show_dispute', False):
        with st.form("dispute_form"):
            st.subheader("File a Dispute")
            dispute_pk = st.selectbox("PK", list(all_pk_data.keys()))
            dispute_date = st.date_input("Date", value=today)
            positions_list = list(all_pk_data[dispute_pk]['df_attendance'].columns)
            positions_list = [p for p in positions_list if p != 'Total']
            dispute_position = st.selectbox("Position", positions_list)
            dispute_current = st.number_input("Current Figure", value=0.0)
            dispute_proposed = st.number_input("Proposed Figure", value=0.0)
            submitted = st.form_submit_button("Send Dispute to HILL FM")

            if submitted:
                logos = {}
                for name, path in [('hill', 'HILL FM LOGO.png'), ('kuwadico', 'Kuwadico logo.png')]:
                    try:
                        with open(path, 'rb') as f:
                            logos[name] = PILImage.open(BytesIO(f.read()))
                    except:
                        pass
                
                pdf_bytes = generate_dispute_pdf(dispute_pk, dispute_date.strftime("%Y-%m-%d"),
                                                 dispute_position, dispute_current, dispute_proposed, logos)
                st.download_button(
                    label="Download Dispute PDF (attach to email)",
                    data=pdf_bytes,
                    file_name=f"Dispute_{dispute_pk}_{dispute_date}.pdf",
                    mime="application/pdf"
                )
                
                txt_content = f"""To: mohamedmadkour@hillintlfm.com
Subject: Dispute – {dispute_pk} – {dispute_position}

Dear Hill FM Team,

I would like to dispute the following attendance figure:

PK: {dispute_pk}
Date: {dispute_date.strftime('%Y-%m-%d')}
Position: {dispute_position}
Current Figure: {dispute_current}
Proposed Figure: {dispute_proposed}

Please find the attached PDF with the dispute details.

Best regards,
[Your Name]
"""
                st.download_button(
                    label="📄 Download Dispute Text (Copy to Email)",
                    data=txt_content,
                    file_name=f"Dispute_{dispute_pk}_{dispute_date}.txt",
                    mime="text/plain"
                )
                
                subject = f"Dispute – {dispute_pk} – {dispute_position}"
                body = txt_content.replace("\n", "%0A").replace(" ", "%20")
                mailto_link = f"mailto:mohamedmadkour@hillintlfm.com?subject={subject}&body={body}"
                st.markdown(f"[📧 Open Email Client]({mailto_link})", unsafe_allow_html=True)
                st.success("Dispute files generated. Download the TXT/PDF and use the email link above.")
                st.session_state['show_dispute'] = False

    # ---------- CALCULATION REVIEW ----------
    with st.expander("🔍 Review Calculations – No Mistakes Guaranteed"):
        st.markdown("""
        **All calculations are derived from the following formulas:**

        1. **Required Man-Days** = sum over days of (Contract Count × staffing %).  
           - Staffing % adjusts for Fridays off, public holidays, and per-PK rules.
        2. **Actual Man-Days** = sum of daily attendance (up to today).
        3. **Missing Shifts** = max(0, Required – Actual).
        4. **Attendance %** = (Actual / Required) × 100.
        5. **BOQ Daily** = BOQ Monthly / 30.
        6. **Deduction** = Missing Shifts × BOQ Daily.
        7. **Budgeted Cost** = Contract Count × BOQ Monthly.
        8. **Actual Cost** = Actual Man-Days × BOQ Daily.
        9. **Variance** = Budgeted – Actual (positive = savings).
        """)

    # ---------- FOOTER ----------
    st.divider()
    st.markdown(
        "<p style='text-align: center; color: grey; font-size: 12px;'>DEVELOPED BY M.MADKOUR HILL FM GRANDHEIGHTS KUWADICO-2026</p>",
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()