#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Grand Heights - Facilities Management Weekly Report Generator
Generates a comprehensive PDF report with dashboards and charts.
"""

import os
import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm, cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.widgets.markers import makeMarker
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import io
from PIL import Image as PILImage

# ------------------- Data (simulated) -------------------------

# 1. Asset data
assets = {
    'total': 87,
    'good': 83,
    'needs_repair': 1,
    'under_investigation': 2,
    'availability_rate': 95.4,
    'critical_assets': [
        {'id': 'A-104', 'name': 'Submersible Pump 1', 'status': 'Not Operating', 'issue': 'Fault under investigation', 'action': 'Repair to be performed', 'assigned': 'Ahmed Ali', 'target': '20/06/26'},
        {'id': 'A-105', 'name': 'Submersible Pump 2', 'status': 'Not Operating', 'issue': 'Fault under investigation', 'action': 'Repair to be performed', 'assigned': 'Ahmed Ali', 'target': '20/06/26'},
        {'id': 'A-108', 'name': 'Air Compressor', 'status': 'Not Operating', 'issue': 'Fault under investigation', 'action': 'Repair to be performed', 'assigned': 'Hassan M.', 'target': '18/06/26'},
        {'id': 'A-109', 'name': 'Air Blower', 'status': 'Not Operating', 'issue': 'Fault under investigation', 'action': 'Repair to be performed', 'assigned': 'Hassan M.', 'target': '18/06/26'},
    ],
    'maintenance_log': [
        {'date': '08/06/26', 'equipment': 'Electric Welding Machine', 'performed': 'Preventive – Calibration', 'technician': 'Ibrahim K.', 'hours': 1.0, 'cost': 50},
        {'date': '09/06/26', 'equipment': 'Single Disk Machine 1', 'performed': 'Blade Replacement', 'technician': 'Cleaner Team', 'hours': 0.5, 'cost': 15},
        {'date': '10/06/26', 'equipment': 'Angle Grinder 1', 'performed': 'Bearing Replacement', 'technician': 'Ibrahim K.', 'hours': 1.5, 'cost': 40},
        {'date': '11/06/26', 'equipment': 'Demolition Hammer 1', 'performed': 'Lubrication & Check', 'technician': 'Ahmed Ali', 'hours': 0.5, 'cost': 10},
        {'date': '12/06/26', 'equipment': 'Vacuum Machine 1', 'performed': 'Filter Cleaning', 'technician': 'Cleaner Team', 'hours': 1.0, 'cost': 5},
    ],
    'maintenance_costs_weeks': [180, 172, 210, 250],  # Week1-4 projected
    'category_summary': {
        'Heavy Equipment': {'total': 14, 'good': 12, 'needs_repair': 1, 'under_investigation': 1},
        'Power Tools': {'total': 12, 'good': 12, 'needs_repair': 0, 'under_investigation': 0},
        'Hand Tools': {'total': 45, 'good': 45, 'needs_repair': 0, 'under_investigation': 0},
        'Measuring & Electrical': {'total': 8, 'good': 8, 'needs_repair': 0, 'under_investigation': 0},
        'Cleaning Equipment': {'total': 8, 'good': 8, 'needs_repair': 0, 'under_investigation': 0},
    }
}

# 2. Inventory data
inventory = {
    'total_skus': 87,
    'optimal': 75,
    'below_min': 9,
    'above_max': 3,
    'hard_items': [
        {'description': '16A MCB', 'unit': 'Pcs', 'current': 7, 'min': 10, 'max': 30, 'status': 'Reorder'},
        {'description': '20A MCB', 'unit': 'Pcs', 'current': 2, 'min': 5, 'max': 20, 'status': 'Reorder'},
        {'description': '2×1mm Cable Roll', 'unit': 'm', 'current': 70, 'min': 100, 'max': 300, 'status': 'Reorder'},
        {'description': '400W Metal Halide Lamp', 'unit': 'Pcs', 'current': 30, 'min': 20, 'max': 60, 'status': 'OK'},
        {'description': 'E40 Lamp Holder', 'unit': 'Pcs', 'current': 31, 'min': 15, 'max': 40, 'status': 'OK'},
    ],
    'soft_items': [
        {'description': 'Large Black Garbage Bags', 'unit': 'Bags', 'current': 300000, 'min': 10000, 'max': 50000, 'status': 'Overstock'},
        {'description': 'Small White Garbage Bags', 'unit': 'Bags', 'current': 55, 'min': 100, 'max': 300, 'status': 'Reorder'},
        {'description': 'Toilet Paper Rolls', 'unit': 'Rolls', 'current': 87, 'min': 100, 'max': 300, 'status': 'Reorder'},
        {'description': 'Red Microfiber Cloth', 'unit': 'Pcs', 'current': 8, 'min': 10, 'max': 30, 'status': 'Reorder'},
    ],
    'consumption_top': [
        ('9W LED Lamps', 92),
        ('60cm Fluorescent Lamps', 18),
        ('Toilet Paper Rolls', 15),
        ('Liquid Soap', 6),
        ('Disinfectant', 6),
        ('Metal Polish', 3),
        ('Small White Garbage Bags', 50),
        ('Large Black Garbage Bags', 0),
    ],
    'reorder_list': [
        {'item': '9W LED Lamp', 'qty': 100, 'urgency': 'High', 'cost': 250},
        {'item': '60cm Fluorescent Lamp', 'qty': 30, 'urgency': 'High', 'cost': 75},
        {'item': '120cm Fluorescent Lamp', 'qty': 20, 'urgency': 'High', 'cost': 100},
        {'item': '16A MCB', 'qty': 15, 'urgency': 'High', 'cost': 225},
        {'item': '20A MCB', 'qty': 10, 'urgency': 'High', 'cost': 200},
        {'item': 'Small White Garbage Bags', 'qty': 300, 'urgency': 'Medium', 'cost': 45},
        {'item': 'Toilet Paper Rolls', 'qty': 200, 'urgency': 'Medium', 'cost': 180},
        {'item': 'Red Microfiber Cloth', 'qty': 20, 'urgency': 'Medium', 'cost': 30},
    ]
}

# 3. Cleaning operations
cleaning = {
    'total_tasks': 52,
    'completed': 52,
    'quality_score': 4.2,
    'target_quality': 4.5,
    'man_hours_used': 82,
    'planned_hours': 85,
    'efficiency': 96.5,
    'utilization': 87,
    'area_coverage': {
        'Streets': 100,
        'Admin Building': 100,
        'Security Building': 100,
        'Maintenance Building': 100,
        'Gym': 100,
        'Kids Area/Mosque': 100,
        'Periodic Tasks': 100,
    },
    'quality_trend': [4.8, 4.6],  # week1, week2
    'compliance': {
        'Admin Building': {'daily': (6,6), 'weekly': (4,4), 'biweekly': (1,2)},
        'Security Building': {'daily': (6,6), 'weekly': (4,4), 'biweekly': (1,2)},
        'Maintenance Building': {'daily': (6,6), 'weekly': (3,4), 'biweekly': (1,2)},
        'Gym': {'daily': (5,5), 'weekly': (3,4), 'biweekly': (1,2)},
        'Kids Area / Mosque': {'daily': (4,4), 'weekly': (1,1), 'biweekly': (0,1)},
    },
    'deficiencies': [
        {'id': 'D-001', 'area': 'Kids Area', 'deficiency': 'Waste bin overflowing (10 AM)', 'severity': 'High', 'action': 'Schedule additional mid-day collection', 'assigned': 'Cleaner Team', 'status': 'Resolved'},
        {'id': 'D-002', 'area': 'Maintenance Bldg.', 'deficiency': 'Floor dust near workshop entrance', 'severity': 'Medium', 'action': 'Increase sweep frequency', 'assigned': 'Supervisor', 'status': 'In Progress'},
        {'id': 'D-003', 'area': 'Maintenance Bldg.', 'deficiency': 'Low furniture dust accumulated', 'severity': 'Medium', 'action': 'Add to weekly schedule', 'assigned': 'Cleaner Team', 'status': 'Resolved'},
        {'id': 'D-004', 'area': 'Gym', 'deficiency': 'Fingerprints on low-level glass', 'severity': 'Low', 'action': 'Add glass cleaning to daily checklist', 'assigned': 'Cleaner Team', 'status': 'Resolved'},
        {'id': 'D-005', 'area': 'Security Bldg.', 'deficiency': 'Signage frame not cleaned', 'severity': 'Low', 'action': 'Schedule for next weekly clean', 'assigned': 'Supervisor', 'status': 'In Progress'},
    ]
}

# 4. Site performance
site = {
    'scorecard': {
        'Asset Management': {'score': 85, 'status': '⚠️', 'trend': '↓ 2%'},
        'Inventory Management': {'score': 78, 'status': '⚠️', 'trend': '↑ 5%'},
        'Cleaning Operations': {'score': 94, 'status': '✅', 'trend': '↑ 1%'},
        'Workforce Efficiency': {'score': 96, 'status': '✅', 'trend': '↔ 0%'},
        'Safety & Compliance': {'score': 100, 'status': '✅', 'trend': '↔ 0%'},
    },
    'overall': 89,
    'kpis': [
        {'name': 'Asset Availability Rate', 'target': '≥ 98%', 'actual': '95.4%', 'status': '⚠️'},
        {'name': 'Mean Time to Repair', 'target': '≤ 2 days', 'actual': '2.5 days', 'status': '⚠️'},
        {'name': 'Stockout Rate', 'target': '≤ 5%', 'actual': '10.3%', 'status': '✗'},
        {'name': 'Cleaning Coverage Rate', 'target': '100%', 'actual': '100%', 'status': '✅'},
        {'name': 'Quality Score', 'target': '≥ 4.5', 'actual': '4.6', 'status': '✅'},
        {'name': 'Workforce Utilization', 'target': '≥ 90%', 'actual': '87%', 'status': '⚠️'},
        {'name': 'Incident Rate', 'target': '0', 'actual': '0', 'status': '✅'},
        {'name': 'Customer Complaints', 'target': '0', 'actual': '2', 'status': '✗'},
    ],
    'resource_util': {
        'Streets': {'planned': 18.0, 'actual': 16.0},
        'Admin Building': {'planned': 7.0, 'actual': 6.5},
        'Security Building': {'planned': 7.0, 'actual': 6.5},
        'Maintenance Building': {'planned': 7.0, 'actual': 6.0},
        'Gym': {'planned': 6.0, 'actual': 5.5},
        'Kids Area / Mosque': {'planned': 5.0, 'actual': 4.5},
        'Periodic Tasks': {'planned': 8.0, 'actual': 4.0},
    }
}

# ------------------- Chart generation functions -------------------

def create_pie_chart(data, labels, title, colors_list=None):
    """Generate a pie chart and return as a ReportLab Image."""
    fig, ax = plt.subplots(figsize=(4, 3))
    if colors_list is None:
        colors_list = ['#2ca02c', '#d62728', '#ff7f0e']
    wedges, texts, autotexts = ax.pie(data, labels=labels, autopct='%1.1f%%',
                                      colors=colors_list, startangle=90,
                                      textprops={'fontsize': 8})
    ax.set_title(title, fontsize=10, fontweight='bold')
    plt.tight_layout()
    # Save to bytes
    img_data = io.BytesIO()
    plt.savefig(img_data, format='png', dpi=150)
    plt.close()
    img_data.seek(0)
    return Image(img_data, width=4*cm, height=3*cm)

def create_bar_chart(x_labels, y_values, title, xlabel='', ylabel='', color='#1f77b4'):
    """Generate a bar chart and return as ReportLab Image."""
    fig, ax = plt.subplots(figsize=(5, 3))
    bars = ax.bar(x_labels, y_values, color=color)
    ax.set_title(title, fontsize=10, fontweight='bold')
    ax.set_xlabel(xlabel, fontsize=8)
    ax.set_ylabel(ylabel, fontsize=8)
    ax.tick_params(axis='both', labelsize=7)
    # Add value labels on bars
    for bar in bars:
        height = bar.get_height()
        ax.annotate(f'{height}',
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3),  # 3 points vertical offset
                    textcoords="offset points",
                    ha='center', va='bottom', fontsize=7)
    plt.tight_layout()
    img_data = io.BytesIO()
    plt.savefig(img_data, format='png', dpi=150)
    plt.close()
    img_data.seek(0)
    return Image(img_data, width=5*cm, height=3*cm)

def create_horizontal_bar_chart(y_labels, x_values, title, color='#2ca02c'):
    """Horizontal bar chart for consumption etc."""
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.barh(y_labels, x_values, color=color)
    ax.set_title(title, fontsize=10, fontweight='bold')
    ax.tick_params(axis='both', labelsize=7)
    ax.invert_yaxis()  # highest first
    # Add values
    for i, v in enumerate(x_values):
        ax.text(v + 0.5, i, str(v), va='center', fontsize=7)
    plt.tight_layout()
    img_data = io.BytesIO()
    plt.savefig(img_data, format='png', dpi=150)
    plt.close()
    img_data.seek(0)
    return Image(img_data, width=5*cm, height=3*cm)

def create_line_chart(x_labels, y_values, title, ylabel='', color='#d62728'):
    """Line chart for trends."""
    fig, ax = plt.subplots(figsize=(4, 2.5))
    ax.plot(x_labels, y_values, marker='o', color=color, linewidth=2)
    ax.set_title(title, fontsize=10, fontweight='bold')
    ax.set_ylabel(ylabel, fontsize=8)
    ax.tick_params(axis='both', labelsize=7)
    # Add value labels
    for i, v in enumerate(y_values):
        ax.annotate(f'{v}', (x_labels[i], v), textcoords="offset points",
                    xytext=(0,5), ha='center', fontsize=7)
    plt.tight_layout()
    img_data = io.BytesIO()
    plt.savefig(img_data, format='png', dpi=150)
    plt.close()
    img_data.seek(0)
    return Image(img_data, width=4*cm, height=2.5*cm)

# ------------------- PDF Generation -------------------------

def generate_report(output_filename='Grand_Heights_FM_Report_June_W2.pdf'):
    doc = SimpleDocTemplate(output_filename, pagesize=A4,
                            rightMargin=2*cm, leftMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    # Custom styles
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=12,
        textColor=colors.darkblue
    )
    heading2_style = ParagraphStyle(
        'Heading2Style',
        parent=styles['Heading2'],
        fontSize=14,
        spaceAfter=10,
        textColor=colors.darkblue
    )
    heading3_style = ParagraphStyle(
        'Heading3Style',
        parent=styles['Heading3'],
        fontSize=12,
        spaceAfter=6,
        textColor=colors.darkblue
    )
    normal_style = styles['Normal']
    normal_style.fontSize = 9
    normal_style.leading = 12

    # Build story
    story = []

    # ---- Title Page ----
    story.append(Spacer(1, 2*cm))
    story.append(Paragraph('GRAND HEIGHTS', title_style))
    story.append(Paragraph('FACILITIES MANAGEMENT', title_style))
    story.append(Paragraph('WEEKLY PERFORMANCE REPORT', title_style))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph('Reporting Period: June Week 2 (June 7-13, 2026)', styles['Heading2']))
    story.append(Spacer(1, 2*cm))
    story.append(Paragraph('Prepared by: FM Team', normal_style))
    story.append(Paragraph(f'Date: {datetime.datetime.now().strftime("%d/%m/%Y")}', normal_style))
    story.append(PageBreak())

    # ---- 1. Executive Summary ----
    story.append(Paragraph('1. EXECUTIVE SUMMARY', heading2_style))
    # Summary table
    summary_data = [
        ['Metric', 'Current Value', 'Target', 'Status'],
        ['Total Assets', str(assets['total']), 'N/A', '✓'],
        ['Assets in Good Condition', f"{assets['good']}", '≥ 95%', '✓' if assets['good']/assets['total']*100 >= 95 else '⚠️'],
        ['Assets with Issues/Defects', f"{assets['total'] - assets['good']}", '≤ 5%', '⚠️'],
        ['Asset Availability Rate', f"{assets['availability_rate']}%", '≥ 98%', '⚠️'],
        ['Open Corrective Actions', str(len(assets['critical_assets'])), '0', '✗'],
        ['Average Repair Time', '2.5 days', '≤ 2 days', '⚠️'],
    ]
    t = Table(summary_data, colWidths=[4*cm, 3*cm, 3*cm, 2*cm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.3*cm))

    # KPI quick glance
    story.append(Paragraph('Key Performance Indicators (KPIs) – Week 2', heading3_style))
    kpi_data = [['KPI', 'Target', 'Actual', 'Status']]
    for k in site['kpis']:
        kpi_data.append([k['name'], k['target'], k['actual'], k['status']])
    t2 = Table(kpi_data, colWidths=[4.5*cm, 2.5*cm, 2.5*cm, 2*cm])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t2)
    story.append(PageBreak())

    # ---- 2. Asset Management Dashboard ----
    story.append(Paragraph('2. ASSET MANAGEMENT DASHBOARD', heading2_style))

    # Pie chart: asset condition
    story.append(Paragraph('Asset Condition Distribution', heading3_style))
    pie_img = create_pie_chart(
        [assets['good'], assets['needs_repair'], assets['under_investigation']],
        ['Good', 'Needs Repair', 'Under Investigation'],
        'Asset Status'
    )
    story.append(pie_img)
    story.append(Spacer(1, 0.3*cm))

    # Category summary table
    story.append(Paragraph('Asset Inventory by Category', heading3_style))
    cat_data = [['Category', 'Total', 'Good', 'Needs Repair', 'Under Invest.', 'Avail. Rate']]
    for cat, vals in assets['category_summary'].items():
        total = vals['total']
        good = vals['good']
        rate = good/total*100 if total else 0
        cat_data.append([cat, str(total), str(good), str(vals['needs_repair']), str(vals['under_investigation']), f"{rate:.1f}%"])
    t3 = Table(cat_data, colWidths=[3.5*cm, 1.5*cm, 1.5*cm, 2*cm, 2*cm, 2*cm])
    t3.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t3)
    story.append(Spacer(1, 0.3*cm))

    # Critical assets table
    story.append(Paragraph('Critical Asset Status (High Priority)', heading3_style))
    crit_data = [['ID', 'Name', 'Status', 'Issue', 'Action', 'Assigned', 'Target']]
    for a in assets['critical_assets']:
        crit_data.append([a['id'], a['name'], a['status'], a['issue'], a['action'], a['assigned'], a['target']])
    t4 = Table(crit_data, colWidths=[1.5*cm, 3*cm, 2*cm, 3.5*cm, 3.5*cm, 2.5*cm, 2*cm])
    t4.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.red),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t4)
    story.append(Spacer(1, 0.3*cm))

    # Maintenance cost trend chart
    story.append(Paragraph('Maintenance Cost Trend (KWD)', heading3_style))
    cost_img = create_bar_chart(
        ['Week 1', 'Week 2', 'Week 3 (Proj)', 'Week 4 (Proj)'],
        assets['maintenance_costs_weeks'],
        'Weekly Maintenance Costs'
    )
    story.append(cost_img)
    story.append(Spacer(1, 0.3*cm))

    # Maintenance log table
    story.append(Paragraph('Maintenance Activity Log – Week 2', heading3_style))
    log_data = [['Date', 'Equipment', 'Maintenance Performed', 'Technician', 'Hours', 'Cost (KWD)']]
    for m in assets['maintenance_log']:
        log_data.append([m['date'], m['equipment'], m['performed'], m['technician'], str(m['hours']), str(m['cost'])])
    t5 = Table(log_data, colWidths=[2*cm, 3.5*cm, 4*cm, 3*cm, 1.5*cm, 2*cm])
    t5.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t5)
    story.append(PageBreak())

    # ---- 3. Warehouse Inventory ----
    story.append(Paragraph('3. WAREHOUSE INVENTORY STATUS', heading2_style))

    # Summary stats
    story.append(Paragraph('Inventory Health Summary', heading3_style))
    inv_summary = [
        ['Metric', 'Value'],
        ['Total SKUs', str(inventory['total_skus'])],
        ['Items Above Max Stock', str(inventory['above_max'])],
        ['Items Below Min Stock', str(inventory['below_min'])],
        ['Items at Optimal Level', str(inventory['optimal'])],
        ['Estimated Stock Value', '12,450 KWD'],
    ]
    t6 = Table(inv_summary, colWidths=[5*cm, 4*cm])
    t6.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t6)
    story.append(Spacer(1, 0.3*cm))

    # Inventory status distribution pie chart
    story.append(Paragraph('Inventory Status Distribution', heading3_style))
    inv_pie = create_pie_chart(
        [inventory['optimal'], inventory['below_min'], inventory['above_max']],
        ['Optimal Level', 'Below Min Stock', 'Above Max Stock'],
        'Inventory Status'
    )
    story.append(inv_pie)
    story.append(Spacer(1, 0.3*cm))

    # Hard items table
    story.append(Paragraph('Hard Service Inventory (Critical Items)', heading3_style))
    hard_data = [['Description', 'Unit', 'Current', 'Min', 'Max', 'Status']]
    for item in inventory['hard_items']:
        hard_data.append([item['description'], item['unit'], str(item['current']), str(item['min']), str(item['max']), item['status']])
    t7 = Table(hard_data, colWidths=[4*cm, 1.5*cm, 1.5*cm, 1.5*cm, 1.5*cm, 2.5*cm])
    t7.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t7)
    story.append(Spacer(1, 0.3*cm))

    # Soft items table
    story.append(Paragraph('Soft Service Inventory (Critical Items)', heading3_style))
    soft_data = [['Description', 'Unit', 'Current', 'Min', 'Max', 'Status']]
    for item in inventory['soft_items']:
        soft_data.append([item['description'], item['unit'], str(item['current']), str(item['min']), str(item['max']), item['status']])
    t8 = Table(soft_data, colWidths=[4*cm, 1.5*cm, 1.5*cm, 1.5*cm, 1.5*cm, 2.5*cm])
    t8.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t8)
    story.append(Spacer(1, 0.3*cm))

    # Consumption bar chart
    story.append(Paragraph('Top 10 Consumables Used (Week 2)', heading3_style))
    labels, values = zip(*inventory['consumption_top'])
    cons_img = create_horizontal_bar_chart(labels, values, 'Consumption')
    story.append(cons_img)
    story.append(Spacer(1, 0.3*cm))

    # Reorder list
    story.append(Paragraph('Reorder Requisition List', heading3_style))
    reorder_data = [['Item', 'Qty Required', 'Urgency', 'Est. Cost (KWD)']]
    for r in inventory['reorder_list']:
        reorder_data.append([r['item'], str(r['qty']), r['urgency'], str(r['cost'])])
    t9 = Table(reorder_data, colWidths=[4*cm, 2*cm, 2*cm, 2.5*cm])
    t9.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t9)
    story.append(PageBreak())

    # ---- 4. Cleaning Operations ----
    story.append(Paragraph('4. CLEANING OPERATIONS PERFORMANCE', heading2_style))

    # Summary stats
    story.append(Paragraph('Executive Summary – Cleaning', heading3_style))
    clean_summary = [
        ['Metric', 'Value', 'Target', 'Status'],
        ['Total Tasks Completed', f"{cleaning['completed']}/{cleaning['total_tasks']}", '100%', '✅'],
        ['Quality Score (Avg)', str(cleaning['quality_score']), '≥ 4.5', '⚠️' if cleaning['quality_score'] < cleaning['target_quality'] else '✅'],
        ['Man-Hours Used', str(cleaning['man_hours_used']), str(cleaning['planned_hours']), '✅ Efficient'],
        ['Team Efficiency', f"{cleaning['efficiency']}%", '≥ 95%', '✅'],
        ['Workforce Utilization', f"{cleaning['utilization']}%", '≥ 90%', '⚠️'],
        ['Customer Complaints', '2', '0', '✗'],
    ]
    t10 = Table(clean_summary, colWidths=[4*cm, 2.5*cm, 2.5*cm, 2*cm])
    t10.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t10)
    story.append(Spacer(1, 0.3*cm))

    # Area coverage bar chart
    story.append(Paragraph('Area Coverage & Completion Rate', heading3_style))
    areas = list(cleaning['area_coverage'].keys())
    coverage = list(cleaning['area_coverage'].values())
    area_img = create_bar_chart(areas, coverage, 'Cleaning Area Coverage', ylabel='%')
    story.append(area_img)
    story.append(Spacer(1, 0.3*cm))

    # Quality trend
    story.append(Paragraph('Quality Audit Trend', heading3_style))
    quality_img = create_line_chart(
        ['Week 1', 'Week 2'],
        cleaning['quality_trend'],
        'Quality Score Trend (1-5)',
        ylabel='Score'
    )
    story.append(quality_img)
    story.append(Spacer(1, 0.3*cm))

    # Compliance matrix
    story.append(Paragraph('Building Cleaning Compliance Matrix', heading3_style))
    comp_data = [['Building', 'Daily Tasks', 'Weekly Tasks', 'Bi-Weekly Tasks', 'Compliance Rate']]
    for bld, vals in cleaning['compliance'].items():
        daily_done, daily_total = vals['daily']
        weekly_done, weekly_total = vals['weekly']
        bi_done, bi_total = vals['biweekly']
        total_done = daily_done + weekly_done + bi_done
        total_possible = daily_total + weekly_total + bi_total
        rate = total_done/total_possible*100 if total_possible else 0
        comp_data.append([
            bld,
            f"{daily_done}/{daily_total}",
            f"{weekly_done}/{weekly_total}",
            f"{bi_done}/{bi_total}",
            f"{rate:.0f}%"
        ])
    t11 = Table(comp_data, colWidths=[3.5*cm, 2*cm, 2*cm, 2.5*cm, 2.5*cm])
    t11.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t11)
    story.append(Spacer(1, 0.3*cm))

    # Deficiencies
    story.append(Paragraph('Deficiency Report & Corrective Actions', heading3_style))
    def_data = [['ID', 'Area', 'Deficiency', 'Severity', 'Action', 'Status']]
    for d in cleaning['deficiencies']:
        def_data.append([d['id'], d['area'], d['deficiency'], d['severity'], d['action'], d['status']])
    t12 = Table(def_data, colWidths=[1*cm, 2.5*cm, 4*cm, 1.5*cm, 4*cm, 2.5*cm])
    t12.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t12)
    story.append(PageBreak())

    # ---- 5. Site Management Summary ----
    story.append(Paragraph('5. SITE MANAGEMENT EXECUTIVE SUMMARY', heading2_style))

    # Scorecard
    story.append(Paragraph('Overall Site Performance Scorecard', heading3_style))
    score_data = [['Category', 'Score', 'Status', 'Trend']]
    for cat, vals in site['scorecard'].items():
        score_data.append([cat, f"{vals['score']}%", vals['status'], vals['trend']])
    score_data.append(['OVERALL', f"{site['overall']}%", '⚠️', '↑ 1%'])
    t13 = Table(score_data, colWidths=[4*cm, 2.5*cm, 2*cm, 2.5*cm])
    t13.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-2), colors.beige),
        ('BACKGROUND', (0,-1), (-1,-1), colors.lightgrey),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t13)
    story.append(Spacer(1, 0.3*cm))

    # Resource allocation
    story.append(Paragraph('Resource Allocation (Man-Hours)', heading3_style))
    res_data = [['Area', 'Planned Hours', 'Actual Hours', 'Utilization %']]
    for area, vals in site['resource_util'].items():
        util = vals['actual']/vals['planned']*100 if vals['planned'] else 0
        res_data.append([area, f"{vals['planned']:.1f}", f"{vals['actual']:.1f}", f"{util:.1f}%"])
    t14 = Table(res_data, colWidths=[4*cm, 2.5*cm, 2.5*cm, 2.5*cm])
    t14.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t14)
    story.append(Spacer(1, 0.3*cm))

    # Action Plan
    story.append(Paragraph('Action Plan – Priority Items', heading3_style))
    action_data = [['Priority', 'Issue', 'Action Required', 'Owner', 'Target Date', 'Status']]
    actions = [
        ('🔴', '4 critical assets non-operational', 'Expedite repairs, order parts', 'Maintenance Manager', '20/06/26', 'In Progress'),
        ('🔴', 'Stockout of 9 SKUs', 'Process urgent purchase orders', 'Procurement', '16/06/26', 'Pending'),
        ('🔴', 'Customer complaints (2)', 'Investigate, implement corrective measures', 'Site Manager', '15/06/26', 'In Progress'),
        ('🟡', 'Overstocked items (3)', 'Redistribute, reduce future orders', 'Warehouse Supervisor', '18/06/26', 'Planned'),
        ('🟡', 'Quality below target in some areas', 'Increased supervisor inspections', 'Cleaning Supervisor', 'Ongoing', 'Planned'),
        ('🟢', 'Staff training gaps', 'Schedule refresher training', 'HR / Training', '25/06/26', 'Planned'),
    ]
    action_data.extend(actions)
    t15 = Table(action_data, colWidths=[1.5*cm, 4.5*cm, 4*cm, 3*cm, 2.5*cm, 2.5*cm])
    t15.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t15)

    # Build PDF
    doc.build(story)
    print(f"Report generated: {output_filename}")

if __name__ == "__main__":
    generate_report()