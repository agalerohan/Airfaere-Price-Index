import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.path import Path
import numpy as np

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'figures')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Global high-legibility academic matplotlib settings
plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman', 'DejaVu Serif', 'Georgia']
plt.rcParams['font.size'] = 11
plt.rcParams['axes.titlesize'] = 13
plt.rcParams['axes.labelsize'] = 11
plt.rcParams['figure.dpi'] = 300


def draw_diamond(ax, cx, cy, w, h, facecolor, edgecolor, linewidth=1.6):
    verts = [
        (cx, cy + h / 2.0),
        (cx + w / 2.0, cy),
        (cx, cy - h / 2.0),
        (cx - w / 2.0, cy),
        (cx, cy + h / 2.0),
    ]
    codes = [Path.MOVETO, Path.LINETO, Path.LINETO, Path.LINETO, Path.CLOSEPOLY]
    patch = patches.PathPatch(Path(verts, codes), facecolor=facecolor, edgecolor=edgecolor, linewidth=linewidth)
    ax.add_patch(patch)


# ---------------------------------------------------------------------------
# 1. Figure 3.1: Overall System Architecture Diagram
# ---------------------------------------------------------------------------
def generate_system_architecture():
    fig, ax = plt.subplots(figsize=(11.0, 8.2))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 104)
    ax.axis('off')

    ax.text(50, 100.5, "SYSTEM ARCHITECTURE – AIRFARE PRICE INDEX PLATFORM",
            ha='center', va='center', fontsize=14.5, fontweight='bold', color='#1A365D')

    layers = [
        {
            "name": "Tier 1: Data Collection & Ingestion Layer (collectors/serpapi_collector.py)",
            "y": 81, "h": 14.5, "color": "#EBF8FF", "border": "#2B6CB0",
            "boxes": [
                ("SerpApi Google Flights Engine\n(5 Trunk Routes × 5 Windows = 25 Cells)", 4.5, 29),
                ("Quota & Retry Guard\n(Pre-Run Credit Check + Backoff)", 35.5, 29),
                ("Official DGCA Traffic Ingestor\n(CY 2025 City-Pair Volumes)", 66.5, 29),
            ]
        },
        {
            "name": "Tier 2: Persistence & Atomic Storage Layer (storage.py & SQLite-Compatible Store)",
            "y": 62.5, "h": 14.5, "color": "#FEFCBF", "border": "#B7791F",
            "boxes": [
                ("Raw Observations Log\n(Append-Only: airfare_observations.csv)", 4.5, 29),
                ("Deterministic SHA-256 ID Engine\n(16-Hex Primary Key + Schema v2)", 35.5, 29),
                ("Atomic File Commit Subsystem\n(Temp Write + os.fsync + os.replace)", 66.5, 29),
            ]
        },
        {
            "name": "Tier 3: 10-Step Data Preprocessing & Provenance Layer (analysis/clean_data.py)",
            "y": 44, "h": 14.5, "color": "#FEEBC8", "border": "#C05621",
            "boxes": [
                ("10-Step Validation Engine\n(ISO Dates, INR Whitelist, Positive Fares)", 4.5, 29),
                ("Same-Day Snapshot Deduplicator\n(Isolates 4,119 Repeated API Hits)", 35.5, 29),
                ("Forensic Rejection Archive\n(data/rejected_observations.csv)", 66.5, 29),
            ]
        },
        {
            "name": "Tier 4: Analytical & Price Index Formulation Layer (calculate_index.py & backtest.py)",
            "y": 25.5, "h": 14.5, "color": "#E6FFFA", "border": "#2C7A7B",
            "boxes": [
                ("Cell Median Aggregator\n(Outlier-Resistant P_{c,t}, n_{c,t} >= 3)", 4.5, 29),
                ("Jevons Geometric Mean Engine\n(Daily / Weekly / Monthly, Base 100)", 35.5, 29),
                ("DGCA Traffic-Weighted Prototype\n(10.17M Pax Shares, r = 0.938)", 66.5, 29),
            ]
        },
        {
            "name": "Tier 5: Application, Interactive Dashboard & REST API Layer (app.py)",
            "y": 7, "h": 14.5, "color": "#EDF2F7", "border": "#2D3748",
            "boxes": [
                ("Flask 3.1 REST Backend\n(/api/index, /api/routes, /api/airlines)", 4.5, 29),
                ("Interactive Web Dashboard\n(Bootstrap 5 + Chart.js + Filters)", 35.5, 29),
                ("UTF-8 BOM CSV Export Engine\n(7 Direct Excel-Ready Streams)", 66.5, 29),
            ]
        }
    ]

    for layer in layers:
        rect = patches.FancyBboxPatch(
            (2.5, layer["y"]), 95, layer["h"],
            boxstyle="round,pad=0.6,rounding_size=1.5",
            facecolor=layer["color"], edgecolor=layer["border"], linewidth=1.8
        )
        ax.add_patch(rect)
        ax.text(4.2, layer["y"] + layer["h"] - 1.5, layer["name"],
                fontsize=10.5, fontweight='bold', color=layer["border"], va='center')

        for text, bx, bw in layer["boxes"]:
            box_rect = patches.FancyBboxPatch(
                (bx, layer["y"] + 1.0), bw, layer["h"] - 5.2,
                boxstyle="round,pad=0.4,rounding_size=1.0",
                facecolor="#FFFFFF", edgecolor=layer["border"], linewidth=1.3
            )
            ax.add_patch(box_rect)
            ax.text(bx + bw / 2.0, layer["y"] + 1.0 + (layer["h"] - 5.2) / 2.0, text,
                    ha='center', va='center', fontsize=9.3, color="#1A202C", fontweight='bold')

    for y_top, y_bot in [(81, 77), (62.5, 58.5), (44, 40), (25.5, 21.5)]:
        ax.annotate('', xy=(50, y_bot + 0.3), xytext=(50, y_top - 0.3),
                    arrowprops=dict(facecolor='#1A365D', edgecolor='#1A365D', width=2.2, headwidth=8, headlength=6))

    # Institutional Footer Banner (matching SPAS Fig 3.1 style)
    inst_rect = patches.FancyBboxPatch(
        (2.5, 0.8), 95, 4.2,
        boxstyle="round,pad=0.3,rounding_size=1.0",
        facecolor="#F7FAFC", edgecolor="#718096", linewidth=1.2, linestyle="--"
    )
    ax.add_patch(inst_rect)
    ax.text(50, 2.9,
            "Institutional Environment: CSMSS Chh. Shahu College of Engineering | Dept. of AI & Data Science | DBATU Guidelines Compliant",
            ha='center', va='center', fontsize=9.2, fontweight='bold', color="#4A5568")

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig3_1_system_architecture.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 2. Figure 3.2: Automated Data Collection & Quota-Protected Ingestion Flowchart
# ---------------------------------------------------------------------------
def generate_data_collection_flowchart():
    fig, ax = plt.subplots(figsize=(10.5, 9.8))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 104)
    ax.axis('off')

    ax.text(50, 101, "DATA COLLECTION & QUOTA-PROTECTED INGESTION PIPELINE",
            ha='center', va='center', fontsize=14, fontweight='bold', color='#1A365D')

    # Main spine centered at x = 38 (width = 56, spanning x=10 to x=66)
    cx = 38
    bw = 56
    bx = cx - bw / 2.0

    rect_steps = [
        ("Start: Scheduled Daily Trigger (12:00 IST) / Manual CLI or UI Run", 91.5, 5.5, "oval", "#E2E8F0", "#2D3748"),
        ("Load Configuration (config.py) & Acquire Pipeline Lock (.pipeline.lock)\nTarget Basket: 5 Domestic Trunk Routes × 5 Advance Windows = 25 Cells", 82.0, 6.5, "rect", "#EBF8FF", "#2B6CB0"),
        ("Query SerpApi Account Endpoint: Check Remaining Monthly Search Credits", 72.5, 5.8, "rect", "#EBF8FF", "#2B6CB0"),
        ("Iterate Over 25 Route × Advance Window Cells (T+1, T+7, T+15, T+30, T+45)\nCompute travel_date = collection_date (IST) + advance_days", 45.5, 6.5, "rect", "#EBF8FF", "#2B6CB0"),
        ("Execute SerpApi Google Flights Query (INR, Non-Stop/Connecting, 1 Adult)\nEnforce Exponential Backoff Retries & Inter-Request Pacing Delay", 35.5, 6.5, "rect", "#EBF8FF", "#2B6CB0"),
        ("Parse JSON Payload: Extract best_flights & other_flights Itineraries\n(Airline, Flight Number, Departure/Arrival, Duration, Stops, Total Fare)", 25.5, 6.5, "rect", "#C6F6D5", "#2F855A"),
        ("Compute Deterministic 16-Char SHA-256 observation_id\nTag Provenance: data_type = 'REAL_SERPAPI', is_synthetic = False", 15.5, 6.5, "rect", "#C6F6D5", "#2F855A"),
        ("Atomic Append to Raw Store (data/airfare_observations.csv)\nUpdate collection_log.csv & collection_status.json (16,584 Total Raw Rows)", 5.0, 6.8, "oval", "#9AE6B4", "#22543D"),
    ]

    for text, y, h, shape, fc, ec in rect_steps:
        rsize = 2.8 if shape == "oval" else 1.0
        patch = patches.FancyBboxPatch(
            (bx, y), bw, h,
            boxstyle=f"round,pad=0.4,rounding_size={rsize}",
            facecolor=fc, edgecolor=ec, linewidth=1.5
        )
        ax.add_patch(patch)
        ax.text(cx, y + h / 2.0, text, ha='center', va='center',
                fontsize=9.3, fontweight='bold' if shape == "oval" else 'normal', color="#1A202C")

    # Diamond decision at cy = 61.5
    d_cy = 61.5
    d_w = 52
    d_h = 11.0
    draw_diamond(ax, cx, d_cy, d_w, d_h, facecolor="#FEFCBF", edgecolor="#B7791F", linewidth=1.8)
    ax.text(cx, d_cy, "Remaining Credits\n>= 25 Searches?", ha='center', va='center',
            fontsize=9.8, fontweight='bold', color="#744210")

    # Right branch box: Halt Pipeline (x=70 to x=98, y=57.5 to y=65.5)
    halt_patch = patches.FancyBboxPatch(
        (70, 57.5), 27.5, 8.0,
        boxstyle="round,pad=0.4,rounding_size=1.0",
        facecolor="#FED7D7", edgecolor="#C53030", linewidth=1.6
    )
    ax.add_patch(halt_patch)
    ax.text(83.75, 61.5, "Abort Run Safely\nLog Quota Warning &\nPreserve Existing Data",
            ha='center', va='center', fontsize=9.2, fontweight='bold', color="#9B2C2C")

    # Vertical arrows along spine
    spine_arrows = [
        (91.5, 88.9),
        (82.0, 78.7),
        (72.5, 67.2),
        (56.0, 52.4),
        (45.5, 42.4),
        (35.5, 32.4),
        (25.5, 22.4),
        (15.5, 12.2),
    ]
    for y1, y2 in spine_arrows:
        ax.annotate('', xy=(cx, y2), xytext=(cx, y1),
                    arrowprops=dict(facecolor='#1A365D', edgecolor='#1A365D', width=1.6, headwidth=6.5, headlength=5))

    # Yes / No labels and horizontal branch arrow
    ax.text(cx + 2.2, 54.0, "Yes", fontsize=9.8, fontweight='bold', color="#2F855A", va='center')
    ax.annotate('', xy=(69.6, d_cy), xytext=(cx + d_w / 2.0, d_cy),
                arrowprops=dict(facecolor='#C53030', edgecolor='#C53030', width=1.6, headwidth=6.5, headlength=5))
    ax.text(66.8, d_cy + 1.8, "No", fontsize=9.8, fontweight='bold', color="#C53030", ha='center')

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig3_2_data_collection_flowchart.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 3. Figure 3.3: 10-Step Data Preprocessing, Cleaning & Audit Archive Flowchart
# ---------------------------------------------------------------------------
def generate_preprocessing_flowchart():
    fig, ax = plt.subplots(figsize=(11.0, 10.2))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 104)
    ax.axis('off')

    ax.text(50, 101, "10-STEP DATA PREPROCESSING, CLEANING & AUDIT PIPELINE",
            ha='center', va='center', fontsize=14, fontweight='bold', color='#1A365D')

    box_x = 4.0
    box_w = 64.0
    cx = box_x + box_w / 2.0
    audit_x = 73.5
    audit_w = 24.0

    # Audit archive container on the right
    audit_box = patches.FancyBboxPatch(
        (audit_x, 15.0), audit_w, 81.5,
        boxstyle="round,pad=0.4,rounding_size=1.2",
        facecolor="#FFF5F5", edgecolor="#C53030", linewidth=1.6, linestyle="--"
    )
    ax.add_patch(audit_box)

    audit_hdr = patches.FancyBboxPatch(
        (audit_x + 1.2, 87.5), audit_w - 2.4, 7.8,
        boxstyle="round,pad=0.3,rounding_size=1.0",
        facecolor="#FED7D7", edgecolor="#C53030", linewidth=1.4
    )
    ax.add_patch(audit_hdr)
    ax.text(audit_x + audit_w / 2.0, 91.4,
            "Forensic Audit Archive\ndata/rejected_observations.csv\n(4,184 Total Rejected Rows)",
            ha='center', va='center', fontsize=8.8, fontweight='bold', color="#9B2C2C")

    audit_notes = [
        ("Step 2 Rejections:\n65 Incomplete Legacy Rows\n(missing_critical_fields)", 68.0),
        ("Steps 1, 3–9 Rejections:\n0 Violations\n(100% Schema Compliant)", 46.0),
        ("Step 10 Rejections:\n4,119 Same-Day Duplicates\n(same_day_snapshot_duplicate)", 24.0),
    ]
    for ntxt, ny in audit_notes:
        npatch = patches.FancyBboxPatch(
            (audit_x + 1.5, ny), audit_w - 3.0, 11.0,
            boxstyle="round,pad=0.3,rounding_size=0.8",
            facecolor="#FFFFFF", edgecolor="#E53E3E", linewidth=1.1
        )
        ax.add_patch(npatch)
        ax.text(audit_x + audit_w / 2.0, ny + 5.5, ntxt,
                ha='center', va='center', fontsize=8.6, color="#742A2A", fontweight='bold')

    steps = [
        ("Step 1: Provenance Verification (invalid_provenance — Real vs Synthetic Tag Check)", 91.0),
        ("Step 2: Critical Field Completeness (missing_critical_fields — 65 Legacy Rows Removed)", 82.6),
        ("Step 3: ISO Date & Time Validation (invalid_dates — YYYY-MM-DD & HH:MM:SS)", 74.2),
        ("Step 4: Chronological Lead-Time Check (advance_days == travel_date - collection_date)", 65.8),
        ("Step 5: Numeric Fare Parsing (non_numeric_fare — Strip Symbols & Cast to Float)", 57.4),
        ("Step 6: Strictly Positive Fare Check (nonpositive_fare — Enforce total_fare > 0)", 49.0),
        ("Step 7: Currency Whitelist Enforcement (unsupported_currency — Enforce INR Only)", 40.6),
        ("Step 8: 3-Letter IATA Airport Code Validation (DEL, BOM, BLR, CCU, HYD)", 32.2),
        ("Step 9: Configured Route & Booking Window Whitelist (5 Routes × 5 Windows)", 23.8),
        ("Step 10: Same-Day Snapshot Deduplication (4,119 Cached Repeats Isolated)", 15.4),
    ]

    for text, y in steps:
        p = patches.FancyBboxPatch(
            (box_x, y), box_w, 5.6,
            boxstyle="round,pad=0.3,rounding_size=0.9",
            facecolor="#EBF8FF", edgecolor="#2B6CB0", linewidth=1.3
        )
        ax.add_patch(p)
        ax.text(cx, y + 2.8, text, ha='center', va='center', fontsize=9.2, fontweight='bold', color="#1A202C")

        # Arrow to Audit Archive
        ax.annotate('', xy=(audit_x, y + 2.8), xytext=(box_x + box_w + 0.3, y + 2.8),
                    arrowprops=dict(facecolor='#E53E3E', edgecolor='#E53E3E', width=1.0, headwidth=4.5, headlength=4))

    for i in range(len(steps) - 1):
        y_curr = steps[i][1]
        y_next = steps[i + 1][1]
        ax.annotate('', xy=(cx, y_next + 5.9), xytext=(cx, y_curr - 0.1),
                    arrowprops=dict(facecolor='#1A365D', edgecolor='#1A365D', width=1.4, headwidth=5.5, headlength=4))

    # Final Verified Output Box
    p_final = patches.FancyBboxPatch(
        (box_x, 3.5), 93.5, 8.0,
        boxstyle="round,pad=0.4,rounding_size=1.2",
        facecolor="#C6F6D5", edgecolor="#22543D", linewidth=1.8
    )
    ax.add_patch(p_final)
    ax.text(50.75, 7.5,
            "VERIFIED ANALYSIS DATASET (data/cleaned_airfare_observations.csv)\n"
            "12,400 Cleaned Rows = 11,725 Real SerpApi Observations (16 Dates) + 675 Synthetic Reference Estimates (27 Gap Dates)",
            ha='center', va='center', fontsize=9.6, fontweight='bold', color="#22543D")

    ax.annotate('', xy=(cx, 11.8), xytext=(cx, 15.2),
                arrowprops=dict(facecolor='#22543D', edgecolor='#22543D', width=1.8, headwidth=7, headlength=5))

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig3_3_preprocessing_flowchart.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 4. Figure 3.4: Database Entity-Relationship (ER) & Storage Schema Diagram
# ---------------------------------------------------------------------------
def generate_er_diagram():
    fig, ax = plt.subplots(figsize=(11.0, 8.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    ax.axis('off')

    ax.text(50, 98.5, "ENTITY-RELATIONSHIP (ER) & RELATIONAL STORAGE SCHEMA",
            ha='center', va='center', fontsize=14, fontweight='bold', color='#1A365D')

    tables = [
        {
            "name": "airfare_observations (Raw Store)",
            "x": 1.5, "y": 53, "w": 27.5, "h": 41, "color": "#EBF8FF", "border": "#2B6CB0",
            "fields": [
                "PK  observation_id : VARCHAR(16)",
                "    run_id : VARCHAR(15)",
                "    collection_date : DATE (ISO)",
                "    collection_time : TIME (IST)",
                "    route : VARCHAR(7)",
                "    origin / destination : CHAR(3)",
                "    travel_date : DATE (ISO)",
                "    advance_days : INT {1..45}",
                "    airline : VARCHAR(64)",
                "    flight_number : VARCHAR(32)",
                "    total_fare : FLOAT (> 0, INR)",
                "    data_type : VARCHAR(32)",
            ]
        },
        {
            "name": "cleaned_airfare_observations",
            "x": 36.25, "y": 53, "w": 27.5, "h": 41, "color": "#C6F6D5", "border": "#2F855A",
            "fields": [
                "PK  observation_id : VARCHAR(16)",
                "FK  run_id : VARCHAR(15)",
                "    collection_date : DATE (ISO)",
                "    route : VARCHAR(7)",
                "    booking_window : VARCHAR(4)",
                "    advance_days : INT {1..45}",
                "    airline : VARCHAR(64)",
                "    flight_number : VARCHAR(32)",
                "    stops / duration_min : INT",
                "    total_fare : FLOAT (INR)",
                "    is_synthetic : BOOLEAN",
                "    source : VARCHAR(64)",
            ]
        },
        {
            "name": "rejected_observations (Audit)",
            "x": 71.0, "y": 53, "w": 27.5, "h": 41, "color": "#FED7D7", "border": "#C53030",
            "fields": [
                "PK  reject_seq_id : INT",
                "FK  observation_id : VARCHAR(16)",
                "    collection_date : DATE (ISO)",
                "    route : VARCHAR(7)",
                "    airline : VARCHAR(64)",
                "    flight_number : VARCHAR(32)",
                "    total_fare : VARCHAR(32)",
                "    rejection_reason : VARCHAR(64)",
                "    cleaned_at : TIMESTAMP",
                "    [65 missing_critical_fields]",
                "    [4,119 snapshot_duplicates]",
            ]
        },
        {
            "name": "cell_representative_fares",
            "x": 1.5, "y": 5, "w": 27.5, "h": 39, "color": "#FEFCBF", "border": "#B7791F",
            "fields": [
                "PK  period : VARCHAR(10)",
                "PK  route : VARCHAR(7)",
                "PK  advance_days : INT",
                "    booking_window : VARCHAR(4)",
                "    representative_fare : FLOAT",
                "    mean_fare : FLOAT",
                "    min_fare / max_fare : FLOAT",
                "    observation_count : INT (>=3)",
                "    cell_index : FLOAT",
                "    status : VARCHAR(20)",
            ]
        },
        {
            "name": "airfare_price_index (Series)",
            "x": 36.25, "y": 5, "w": 27.5, "h": 39, "color": "#E9D8FD", "border": "#6B46C1",
            "fields": [
                "PK  period : VARCHAR(10)",
                "PK  frequency : VARCHAR(10)",
                "    base_period : VARCHAR(10)",
                "    price_index : FLOAT (Jevons)",
                "    weighted_index : FLOAT (DGCA)",
                "    representative_fare : FLOAT",
                "    base_rep_fare : FLOAT",
                "    pct_change_vs_base : FLOAT",
                "    cells_covered : INT (25/25)",
                "    status : VARCHAR(20)",
            ]
        },
        {
            "name": "dgca_route_traffic (CY 2025)",
            "x": 71.0, "y": 5, "w": 27.5, "h": 39, "color": "#FEEBC8", "border": "#C05621",
            "fields": [
                "PK  route : VARCHAR(7)",
                "PK  year_month : CHAR(7)",
                "    origin / destination : CHAR(3)",
                "    passengers_carried : INT",
                "    annual_route_pax : INT",
                "    total_basket_pax : 10,168,752",
                "    basket_weight_w_r : FLOAT",
                "    DEL-BOM: 32.21% | DEL-BLR: 22.71%",
                "    BOM-BLR: 19.54% | DEL-CCU: 13.74%",
                "    BLR-HYD: 11.80% (Sum = 1.0000)",
            ]
        }
    ]

    for t in tables:
        body = patches.FancyBboxPatch(
            (t["x"], t["y"]), t["w"], t["h"] - 6.0,
            boxstyle="round,pad=0.2,rounding_size=1.0",
            facecolor=t["color"], edgecolor=t["border"], linewidth=1.5
        )
        ax.add_patch(body)

        hdr = patches.FancyBboxPatch(
            (t["x"], t["y"] + t["h"] - 6.0), t["w"], 6.0,
            boxstyle="round,pad=0.2,rounding_size=1.0",
            facecolor="#1A365D", edgecolor="#1A202C", linewidth=1.5
        )
        ax.add_patch(hdr)
        ax.text(t["x"] + t["w"] / 2.0, t["y"] + t["h"] - 3.0, t["name"],
                ha='center', va='center', fontsize=9.0, fontweight='bold', color="#FFFFFF")

        for idx, f in enumerate(t["fields"]):
            is_key = f.startswith("PK") or f.startswith("FK")
            ax.text(t["x"] + 1.0, t["y"] + t["h"] - 8.8 - idx * 2.75, f,
                    fontsize=7.9, fontweight='bold' if is_key else 'normal',
                    color="#742A2A" if is_key else "#1A202C")

    # Relationship arrows
    # 1. Raw -> Cleaned
    ax.annotate('', xy=(35.9, 74), xytext=(29.4, 74),
                arrowprops=dict(facecolor='#2F855A', edgecolor='#2F855A', width=1.8, headwidth=6.5, headlength=5))
    ax.text(32.65, 75.8, "Valid\n(74.8%)", ha='center', va='bottom', fontsize=8.0, fontweight='bold', color="#22543D")

    # 2. Cleaned -> Rejected
    ax.annotate('', xy=(70.6, 74), xytext=(64.1, 74),
                arrowprops=dict(facecolor='#C53030', edgecolor='#C53030', width=1.8, headwidth=6.5, headlength=5))
    ax.text(67.35, 75.8, "Audit\n(25.2%)", ha='center', va='bottom', fontsize=8.0, fontweight='bold', color="#9B2C2C")

    # 3. Cleaned -> Cell Representative Fares
    ax.annotate('', xy=(15.25, 44.4), xytext=(45.0, 52.6),
                arrowprops=dict(facecolor='#B7791F', edgecolor='#B7791F', width=1.8, headwidth=6.5, headlength=5))
    ax.text(28.5, 48.6, "Group by Route × Window (n >= 3)", ha='center', va='center',
            fontsize=8.3, fontweight='bold', color="#744210",
            bbox=dict(boxstyle="round,pad=0.25", fc="#FEFCBF", ec="#B7791F", lw=0.9))

    # 4. Cell Representative Fares -> Airfare Price Index
    ax.annotate('', xy=(35.9, 24), xytext=(29.4, 24),
                arrowprops=dict(facecolor='#6B46C1', edgecolor='#6B46C1', width=1.8, headwidth=6.5, headlength=5))
    ax.text(32.65, 25.8, "Jevons\n1:N", ha='center', va='bottom', fontsize=8.0, fontweight='bold', color="#553C9A")

    # 5. DGCA Traffic -> Airfare Price Index
    ax.annotate('', xy=(64.1, 24), xytext=(70.6, 24),
                arrowprops=dict(facecolor='#C05621', edgecolor='#C05621', width=1.8, headwidth=6.5, headlength=5))
    ax.text(67.35, 25.8, "Weights\nw_r", ha='center', va='bottom', fontsize=8.0, fontweight='bold', color="#9C4221")

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig3_4_database_er_diagram.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 5. Figure 3.5: Airfare Price Index Calculation & DGCA Weighting Workflow
# ---------------------------------------------------------------------------
def generate_index_calculation_flowchart():
    fig, ax = plt.subplots(figsize=(10.5, 9.5))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 102)
    ax.axis('off')

    ax.text(50, 99, "ELEMENTARY JEVONS INDEX & DGCA TRAFFIC WEIGHTING WORKFLOW",
            ha='center', va='center', fontsize=13.8, fontweight='bold', color='#1A365D')

    boxes = [
        ("1. Input Verified Real SerpApi Dataset (data/cleaned_airfare_observations.csv)\n11,725 Cleaned Real Flight Fare Observations Across 16 Active Collection Dates", 89.5, 7.2, "#E2E8F0", "#2D3748"),
        ("2. Stratify into 25 Fixed Basket Cells: C = R × W\n5 Domestic Trunk Routes × 5 Advance-Booking Windows (T+1, T+7, T+15, T+30, T+45)", 78.5, 7.2, "#EBF8FF", "#2B6CB0"),
        ("3. Compute Outlier-Resistant Cell Representative Fare (Equation 3.2)\nP_{c,t} = median(F_{c,t}) for each cell satisfying minimum sample threshold n_{c,t} >= 3", 67.5, 7.2, "#EBF8FF", "#2B6CB0"),
        ("4. Match Against Verified 100% Coverage Base Period (Base Date T_0 = 2026-10-18 = 100.0)\nBase Representative Fare P_0 = ₹8,489.20 across all 25/25 matched basket cells", 56.5, 7.2, "#FEFCBF", "#B7791F"),
        ("5. Evaluate Basket Cell Coverage Ratio: C_t = K / 25 (Equation 4.1)\nPublish 'ok' if C_t = 1.00 (25/25), 'partial_coverage' if 0.75 <= C_t < 1.00 (20/25), else suppress", 45.5, 7.2, "#FEFCBF", "#B7791F"),
        ("6. Compile Unweighted Elementary Jevons Price Index (Equation 3.5)\nI_t^{Jevons} = 100 × exp( (1/K) × sum_{c=1}^{K} ln( P_{c,t} / P_{c,0} ) )  [Daily, Weekly, Monthly]", 34.0, 7.8, "#E9D8FD", "#6B46C1"),
        ("7. Ingest Official CY 2025 DGCA Scheduled Domestic Traffic (10,168,752 Passengers)\nCompute Fixed Route Weights w_r: DEL-BOM 32.21%, DEL-BLR 22.71%, BOM-BLR 19.54%, DEL-CCU 13.74%, BLR-HYD 11.80%", 22.5, 7.8, "#FEEBC8", "#C05621"),
        ("8. Compile DGCA Traffic-Weighted Prototype Index & Sensitivity Metrics (Equation 3.7)\nI_t^{weighted} = sum_{r=1}^{5} w_r × RouteIndex_{r,t}   [Pearson r = 0.938, Mean Absolute Divergence = 2.60 pts]", 11.0, 7.8, "#C6F6D5", "#22543D"),
    ]

    for text, y, h, fc, ec in boxes:
        p = patches.FancyBboxPatch(
            (6, y), 88, h,
            boxstyle="round,pad=0.4,rounding_size=1.2",
            facecolor=fc, edgecolor=ec, linewidth=1.6
        )
        ax.add_patch(p)
        ax.text(50, y + h / 2.0, text, ha='center', va='center',
                fontsize=9.3, fontweight='bold' if ("Jevons" in text or "Weighted" in text) else 'normal', color="#1A202C")

    for i in range(len(boxes) - 1):
        y_curr = boxes[i][1]
        y_next = boxes[i + 1][1]
        h_next = boxes[i + 1][2]
        ax.annotate('', xy=(50, y_next + h_next + 0.3), xytext=(50, y_curr - 0.3),
                    arrowprops=dict(facecolor='#1A365D', edgecolor='#1A365D', width=1.8, headwidth=7, headlength=5))

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig3_5_index_calculation_workflow.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 6. Figure 3.6: Flask Dashboard Application Workflow & End-to-End Pipeline
# ---------------------------------------------------------------------------
def generate_dashboard_workflow():
    fig, ax = plt.subplots(figsize=(11.0, 7.8))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis('off')

    ax.text(50, 96.5, "FLASK WEB DASHBOARD, REST API & INTERACTION WORKFLOW",
            ha='center', va='center', fontsize=14, fontweight='bold', color='#1A365D')

    col_w = 28.0
    c1, c2, c3 = 3.5, 36.0, 68.5

    headers = [
        (c1, "Client Presentation Tier\n(HTML5 / Bootstrap 5 / Chart.js)", "#2B6CB0", "#EBF8FF"),
        (c2, "Flask 3.1 Application Tier\n(app.py REST & Export Routes)", "#2F855A", "#C6F6D5"),
        (c3, "Analytical & Data Store Tier\n(Verified CSV & JSON Artifacts)", "#C05621", "#FEEBC8"),
    ]
    for cx_col, htxt, hcol, hbg in headers:
        hp = patches.FancyBboxPatch(
            (cx_col, 84.5), col_w, 7.5,
            boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor=hcol, edgecolor="#1A202C", linewidth=1.4
        )
        ax.add_patch(hp)
        ax.text(cx_col + col_w / 2.0, 88.25, htxt, ha='center', va='center',
                fontsize=9.6, fontweight='bold', color="#FFFFFF")

    b1 = [
        ("Global Multi-Parameter Filter Bar\n(Frequency, Route, Window,\nAirline, Series, From/To Dates)", 66),
        ("Executive KPI Cards & Index Trend\n(Real-Only, Reference Series &\nDGCA Traffic-Weighted Toggles)", 47),
        ("Route, Airline, Lead-Time & Same-\nFlight Price Change Charts\n(Interactive Chart.js Canvases)", 28),
        ("Cleaned Observations Explorer\n& 1-Click CSV Download Buttons\n(Search Box + 7 Export Streams)", 9),
    ]
    b2 = [
        ("Collection & Filter Dispatcher\n(POST /api/collect, Lock Guard,\nDynamic Query Parameter Parser)", 66),
        ("Index & DGCA Context APIs\n(GET /api/index, /api/dgca-summary,\nReal vs Weighted Series Builder)", 47),
        ("Route, Airline & Price-Change APIs\n(GET /api/routes, /api/airlines,\n/api/price-changes, /api/data-quality)", 28),
        ("Paginated Observations & CSV Stream\n(GET /api/observations, /api/export/*\nwith UTF-8 BOM Encoding)", 9),
    ]
    b3 = [
        ("Pipeline Orchestrator & Lock\n(update_project.py, .pipeline.lock,\ncollection_status.json)", 66),
        ("Compiled Index & DGCA Stores\n(daily/weekly/monthly_index.csv,\nweighted_prototype_index.csv)", 47),
        ("Analytical Summary & Audit Logs\n(analysis_summary.json, cleaning_\nreport.json, price_changes.csv)", 28),
        ("Validated Observation Dataset\n(cleaned_airfare_observations.csv:\n11,725 Real + 675 Synthetic Rows)", 9),
    ]

    for col_x, items, fc, ec in [
        (c1, b1, "#EBF8FF", "#2B6CB0"),
        (c2, b2, "#F0FFF4", "#2F855A"),
        (c3, b3, "#FFFAF0", "#C05621"),
    ]:
        for txt, y in items:
            p = patches.FancyBboxPatch(
                (col_x, y), col_w, 14.5,
                boxstyle="round,pad=0.4,rounding_size=1.0",
                facecolor=fc, edgecolor=ec, linewidth=1.4
            )
            ax.add_patch(p)
            ax.text(col_x + col_w / 2.0, y + 7.25, txt, ha='center', va='center',
                    fontsize=8.9, fontweight='bold', color="#1A202C")

    for y_mid in [73.25, 54.25, 35.25, 16.25]:
        ax.annotate('', xy=(c2 - 0.3, y_mid), xytext=(c1 + col_w + 0.3, y_mid),
                    arrowprops=dict(facecolor='#1A365D', edgecolor='#1A365D', width=1.6, headwidth=6, headlength=5))
        ax.annotate('', xy=(c3 - 0.3, y_mid), xytext=(c2 + col_w + 0.3, y_mid),
                    arrowprops=dict(facecolor='#1A365D', edgecolor='#1A365D', width=1.6, headwidth=6, headlength=5))

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig3_6_dashboard_workflow.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 7. Figure 4.3: Airfare Price Index Trends (Daily Real vs DGCA-Weighted)
# ---------------------------------------------------------------------------
def generate_index_trend_chart():
    dates = ['09-27', '10-04', '10-05', '10-06', '10-10', '10-16', '10-17', '10-18',
             '10-19', '10-20', '10-21', '10-23', '10-24', '10-25', '10-26', '11-01']
    unweighted = [103.82, 106.17, 97.44, 103.09, 108.46, 111.85, 107.13, 100.00,
                  96.86, 96.68, 97.53, 103.99, 104.04, 102.88, 96.84, 100.85]
    weighted =   [101.46, 101.33, 92.76, 96.96, 104.91, 110.98, 106.14, 100.00,
                  95.68, 94.84, 95.06, 100.17, 100.78, 100.62, 94.52, 99.79]

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    ax.plot(dates, unweighted, marker='o', markersize=6, linewidth=2.4, color='#2B6CB0',
            label='Unweighted Baseline Index (Jevons Geometric Mean)')
    ax.plot(dates, weighted, marker='s', markersize=6, linewidth=2.2, linestyle='--', color='#C53030',
            label='DGCA-Weighted Prototype Index (CY 2025 Passenger Share, r = 0.938)')

    ax.axhline(100, color='#4A5568', linestyle=':', linewidth=1.4, label='Base Period Benchmark (2026-10-18 = 100.0)')
    ax.set_title("Prototype Airfare Price Index Trend Comparison Across 16 Real Collection Dates",
                 fontsize=12.5, fontweight='bold', pad=12)
    ax.set_xlabel("Collection Date (September – November 2026)", fontsize=11, fontweight='bold')
    ax.set_ylabel("Index Value (Base 2026-10-18 = 100.0)", fontsize=11, fontweight='bold')
    ax.set_ylim(90, 115.5)
    plt.xticks(rotation=30, fontsize=9.5)
    plt.yticks(fontsize=9.5)
    ax.grid(True, linestyle='--', alpha=0.5)
    ax.legend(loc='upper right', frameon=True, fontsize=9.2)

    ax.annotate('Peak Pre-Diwali Surge\n(10-16: 111.85 / 110.98)', xy=('10-16', 111.85), xytext=('10-10', 113.0),
                arrowprops=dict(facecolor='#C53030', shrink=0.08, width=1.2, headwidth=5),
                fontsize=8.5, fontweight='bold', color='#9B2C2C', ha='center',
                bbox=dict(boxstyle="round,pad=0.3", fc="#FFF5F5", ec="#C53030", lw=1))

    ax.annotate('Base Date (100.00)\nFull 25/25 Cell Coverage', xy=('10-18', 100.00), xytext=('10-19', 107.8),
                arrowprops=dict(facecolor='#2F855A', shrink=0.08, width=1.2, headwidth=5),
                fontsize=8.5, fontweight='bold', color='#22543D', ha='center',
                bbox=dict(boxstyle="round,pad=0.3", fc="#C6F6D5", ec="#2F855A", lw=1))

    ax.annotate('Latest Period (11-01)\nUnweighted: 100.85 | Weighted: 99.79', xy=('11-01', 100.85), xytext=('10-24', 108.5),
                arrowprops=dict(facecolor='#2B6CB0', shrink=0.08, width=1.2, headwidth=5),
                fontsize=8.5, fontweight='bold', color='#1A365D', ha='center',
                bbox=dict(boxstyle="round,pad=0.3", fc="#EBF8FF", ec="#2B6CB0", lw=1))

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig4_1_index_trends.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 8. Figure 4.10: Empirical Booking Lead-Time Curve
# ---------------------------------------------------------------------------
def generate_lead_time_curve():
    windows = ['T+1\n(1 Day Prior)', 'T+7\n(1 Week Prior)', 'T+15\n(2 Weeks Prior)', 'T+30\n(1 Month Prior)', 'T+45\n(45 Days Prior)']
    medians = [9181, 8372, 7627, 8962, 7907]
    means = [10691, 9189, 9097, 9910, 8586]

    x = np.arange(len(windows))
    width = 0.36

    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    rects1 = ax.bar(x - width / 2, medians, width, label='Median Fare (INR)', color='#3182CE', edgecolor='#1A365D', linewidth=1.1)
    rects2 = ax.bar(x + width / 2, means, width, label='Mean Fare (INR)', color='#ED8936', edgecolor='#9C4221', linewidth=1.1)

    ax.set_title("Empirical Airfare by Advance-Booking Window Across Domestic Trunk Corridors",
                 fontsize=12, fontweight='bold', pad=12)
    ax.set_ylabel("Airfare in Indian Rupees (INR)", fontsize=11, fontweight='bold')
    ax.set_xlabel("Advance-Booking Window (Lead Time Before Departure)", fontsize=11, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(windows, fontsize=9.5, fontweight='bold')
    ax.set_ylim(0, 12800)
    ax.grid(axis='y', linestyle='--', alpha=0.5)
    ax.legend(loc='upper right', frameon=True, fontsize=9.5)

    for rect in rects1:
        h = rect.get_height()
        ax.annotate(f'₹{int(h):,}', xy=(rect.get_x() + rect.get_width() / 2, h), xytext=(0, 4),
                    textcoords="offset points", ha='center', va='bottom', fontsize=8.8, fontweight='bold', color='#1A365D')
    for rect in rects2:
        h = rect.get_height()
        ax.annotate(f'₹{int(h):,}', xy=(rect.get_x() + rect.get_width() / 2, h), xytext=(0, 4),
                    textcoords="offset points", ha='center', va='bottom', fontsize=8.8, fontweight='bold', color='#9C4221')

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig4_2_lead_time_curve.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 9. Figure 4.6: Route-wise Median Airfare Comparison
# ---------------------------------------------------------------------------
def generate_route_fare_chart():
    routes = ['DEL–BOM\n(32.21% Pax)', 'DEL–BLR\n(22.71% Pax)', 'BOM–BLR\n(19.54% Pax)', 'DEL–CCU\n(13.74% Pax)', 'BLR–HYD\n(11.80% Pax)']
    medians = [7147, 11194, 7365, 10131, 6473]
    colors = ['#2B6CB0', '#805AD5', '#319795', '#D69E2E', '#DD6B20']

    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    bars = ax.bar(routes, medians, color=colors, width=0.54, edgecolor='#1A202C', linewidth=1.2)

    ax.set_title("Overall Median Airfare Across Five Target Domestic Trunk Corridors",
                 fontsize=12, fontweight='bold', pad=12)
    ax.set_ylabel("Median Airfare in Indian Rupees (INR)", fontsize=11, fontweight='bold')
    ax.set_xlabel("Domestic Trunk Corridor (Official CY 2025 DGCA Passenger Traffic Share)", fontsize=11, fontweight='bold')
    ax.set_ylim(0, 13200)
    plt.xticks(fontsize=9.5, fontweight='bold')
    ax.grid(axis='y', linestyle='--', alpha=0.5)

    for bar in bars:
        h = bar.get_height()
        ax.annotate(f'₹{int(h):,}', xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 4),
                    textcoords="offset points", ha='center', va='bottom', fontsize=9.5, fontweight='bold')

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig4_3_route_dispersion.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


# ---------------------------------------------------------------------------
# 10. Figure 4.8: Airline Market Share Distribution
# ---------------------------------------------------------------------------
def generate_airline_share_chart():
    airlines = ['Air India\n(4,275 Obs.)', 'IndiGo\n(4,096 Obs.)', 'Akasa Air\n(1,408 Obs.)',
                'Air India Express\n(1,149 Obs.)', 'SpiceJet\n(713 Obs.)', 'Regional / Others\n(84 Obs.)']
    shares = [36.46, 34.93, 12.01, 9.80, 6.08, 0.72]
    colors = ['#E53E3E', '#3182CE', '#DD6B20', '#D69E2E', '#805AD5', '#718096']

    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    y_pos = np.arange(len(airlines))
    bars = ax.barh(y_pos, shares, color=colors, height=0.58, edgecolor='#1A202C', linewidth=1.2)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(airlines, fontsize=9.5, fontweight='bold')
    ax.invert_yaxis()
    ax.set_xlabel("Share of Cleaned Real Flight Observations (%)", fontsize=11, fontweight='bold')
    ax.set_title("Airline Carrier Observation Share Across Monitored Domestic Corridors (11,725 Real Flights)",
                 fontsize=11.8, fontweight='bold', pad=12)
    ax.set_xlim(0, 43)
    ax.grid(axis='x', linestyle='--', alpha=0.5)

    for bar in bars:
        w = bar.get_width()
        ax.annotate(f'{w:.2f}%', xy=(w, bar.get_y() + bar.get_height() / 2), xytext=(5, 0),
                    textcoords="offset points", ha='left', va='center', fontsize=9.2, fontweight='bold')

    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, 'fig4_4_airline_share.png')
    plt.savefig(path, bbox_inches='tight', dpi=300)
    plt.close()
    print("Generated:", path)


if __name__ == '__main__':
    print("Generating high-resolution academic diagrams and charts...")
    generate_system_architecture()
    generate_data_collection_flowchart()
    generate_preprocessing_flowchart()
    generate_er_diagram()
    generate_index_calculation_flowchart()
    generate_dashboard_workflow()
    generate_index_trend_chart()
    generate_lead_time_curve()
    generate_route_fare_chart()
    generate_airline_share_chart()
    print("All 10 figures successfully generated!")
