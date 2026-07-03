"""Creates output/outreach_tracker.xlsx — the template you fill in per person."""
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

OUTPUT_FILE = "output/outreach_tracker.xlsx"

COLOR_HDR_BG   = "1F4E79"   # dark blue
COLOR_HDR_FG   = "FFFFFF"
COLOR_INPUT_BG = "FFF9E6"   # soft yellow — user fills these
COLOR_AI_BG    = "EBF3FB"   # light blue — AI fills these
COLOR_STATUS   = {
    "Ready to Generate": "FFEB9C",
    "Messages Ready":    "C6EFCE",
    "Warm-Up":           "BDD7EE",
    "Connection Sent":   "FCE4D6",
    "Connected":         "E2EFDA",
    "Replied":           "C6EFCE",
    "Meeting Booked":    "375623",
    "Not Interested":    "F2F2F2",
}

def header(ws, row, col, text, bg=COLOR_HDR_BG, fg=COLOR_HDR_FG, width=None):
    cell = ws.cell(row, col, text)
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = Font(bold=True, color=fg, size=10)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if width:
        ws.column_dimensions[get_column_letter(col)].width = width
    return cell


def create_profiles_sheet(wb):
    ws = wb.active
    ws.title = "Profiles"

    # ── Section A: Profile Info (user fills) ────────────────────────────────
    INPUT_COLS = [
        ("LinkedIn URL",      18),
        ("Name",              20),
        ("Current Role",      25),
        ("Company",           22),
        ("Region",            12),   # UAE / NZ / Canada
        ("Headline",          35),
        ("About Section",     45),
        ("Career History",    40),
        ("Recent Activity",   45),   # post / comment / article / project
        ("Already Connected", 14),
        ("Already Following", 14),
        ("Goal",              25),   # vacancy / referral / advice / call
        ("Relevance Notes",   35),   # which job/company you're targeting
        ("Extra Notes",       30),
        ("Status",            18),   # workflow status
    ]

    # ── Section B: AI-Generated (Claude fills) ───────────────────────────────
    AI_COLS = [
        ("Profile Type",            20),
        ("Profile Type Reason",     35),
        ("Best Approach",           40),
        ("Warm-Up Action",          35),
        ("Connection Request Note", 50),
        ("Post-Connection Message", 55),
        ("Follow-Up (No Response)", 55),
        ("Reply Follow-Up",         55),
        ("Ask for Call / Referral", 55),
        ("Best Time to Connect",    20),
    ]

    # ── Section C: Tracking (user updates) ──────────────────────────────────
    TRACK_COLS = [
        ("Date Added",           14),
        ("Connection Sent Date", 16),
        ("Connection Accepted",  16),
        ("Date Accepted",        14),
        ("First Message Sent",   16),
        ("Response Received",    16),
        ("Date Responded",       14),
        ("Next Action",          30),
        ("Next Action Date",     16),
        ("Outcome",              20),
    ]

    all_cols = INPUT_COLS + AI_COLS + TRACK_COLS
    n_input = len(INPUT_COLS)
    n_ai    = len(AI_COLS)

    # Section labels row 1
    ws.row_dimensions[1].height = 20
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_input)
    ws.cell(1, 1, "PROFILE INFO  (you fill these in)").fill = PatternFill("solid", fgColor="2E4057")
    ws.cell(1, 1).font = Font(bold=True, color="FFFFFF", size=11)
    ws.cell(1, 1).alignment = Alignment(horizontal="center", vertical="center")

    ai_start = n_input + 1
    ws.merge_cells(start_row=1, start_column=ai_start, end_row=1, end_column=ai_start + n_ai - 1)
    ws.cell(1, ai_start, "AI-GENERATED MESSAGES  (Claude fills these)").fill = PatternFill("solid", fgColor="1F4E79")
    ws.cell(1, ai_start).font = Font(bold=True, color="FFFFFF", size=11)
    ws.cell(1, ai_start).alignment = Alignment(horizontal="center", vertical="center")

    track_start = ai_start + n_ai
    ws.merge_cells(start_row=1, start_column=track_start, end_row=1, end_column=track_start + len(TRACK_COLS) - 1)
    ws.cell(1, track_start, "OUTREACH TRACKER  (you update as you go)").fill = PatternFill("solid", fgColor="375623")
    ws.cell(1, track_start).font = Font(bold=True, color="FFFFFF", size=11)
    ws.cell(1, track_start).alignment = Alignment(horizontal="center", vertical="center")

    # Header row 2
    ws.row_dimensions[2].height = 36
    for c, (name, width) in enumerate(all_cols, 1):
        section_bg = (
            COLOR_HDR_BG if c <= n_input else
            "2B6CB0" if c <= n_input + n_ai else
            "375623"
        )
        cell = ws.cell(2, c, name)
        cell.fill = PatternFill("solid", fgColor=section_bg)
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = width

    # Data validation dropdowns
    def dv(formula, col_letter):
        v = DataValidation(type="list", formula1=formula, allow_blank=True)
        ws.add_data_validation(v)
        v.sqref = f"{col_letter}3:{col_letter}500"

    status_col  = [n for n, (name, _) in enumerate(INPUT_COLS, 1) if name == "Status"][0]
    region_col  = [n for n, (name, _) in enumerate(INPUT_COLS, 1) if name == "Region"][0]
    conn_col    = [n for n, (name, _) in enumerate(INPUT_COLS, 1) if name == "Already Connected"][0]
    follow_col  = [n for n, (name, _) in enumerate(INPUT_COLS, 1) if name == "Already Following"][0]
    goal_col    = [n for n, (name, _) in enumerate(INPUT_COLS, 1) if name == "Goal"][0]
    accepted_c  = track_start + [n for n, (name, _) in enumerate(TRACK_COLS) if name == "Connection Accepted"][0]
    response_c  = track_start + [n for n, (name, _) in enumerate(TRACK_COLS) if name == "Response Received"][0]

    dv('"Ready to Generate,Messages Ready,Warm-Up,Connection Sent,Connected,Replied,Meeting Booked,Not Interested"',
       get_column_letter(status_col))
    dv('"UAE,NZ,Canada,Other"', get_column_letter(region_col))
    dv('"Yes,No"', get_column_letter(conn_col))
    dv('"Yes,No"', get_column_letter(follow_col))
    dv('"Vacancy Discussion,Referral,Advice,Call,Content Engagement,General Connection"', get_column_letter(goal_col))
    dv('"Yes,No,Pending"', get_column_letter(accepted_c))
    dv('"Yes,No"', get_column_letter(response_c))

    # Sample row (row 3) showing what to fill
    sample = {
        "LinkedIn URL":       "https://linkedin.com/in/username",
        "Name":               "John Smith",
        "Current Role":       "Head of ICT, Spark NZ",
        "Company":            "Spark New Zealand",
        "Region":             "NZ",
        "Headline":           "ICT Leader | Digital Transformation | Security Systems",
        "About Section":      "20 years leading ICT infrastructure rollouts across NZ...",
        "Career History":     "CTO at Vodafone NZ (2018-2022), ICT Director at Chorus (2015-2018)",
        "Recent Activity":    "Posted about NZ fibre expansion — 3 days ago, got 45 likes",
        "Already Connected":  "No",
        "Already Following":  "No",
        "Goal":               "Vacancy Discussion",
        "Relevance Notes":    "ICT Project Manager role at Spark, aligns with ELV/ICT background",
        "Extra Notes":        "Mutual connection: Ahmed Al-Mansoori",
        "Status":             "Ready to Generate",
        "Date Added":         "2026-06-28",
    }

    col_names = [name for name, _ in all_cols]
    for c, name in enumerate(col_names, 1):
        val = sample.get(name, "")
        cell = ws.cell(3, c, val)
        # Colour by section
        if c <= n_input:
            cell.fill = PatternFill("solid", fgColor=COLOR_INPUT_BG)
        elif c <= n_input + n_ai:
            cell.fill = PatternFill("solid", fgColor=COLOR_AI_BG)
        cell.alignment = Alignment(vertical="top", wrap_text=True)
        cell.font = Font(italic=True, color="888888", size=9)

    ws.row_dimensions[3].height = 40

    # Freeze and filter
    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A2:{get_column_letter(len(all_cols))}2"


def create_daily_plan_sheet(wb):
    """A simple daily planning sheet — who to connect today."""
    ws = wb.create_sheet("Daily Plan")

    ws.cell(1, 1, "Daily Outreach Plan").font = Font(bold=True, size=14, color="1F4E79")

    headers = ["Date", "Name", "Company", "Goal", "Warm-Up Done?",
               "Connection Sent?", "Note Used", "Follow-Up Needed?", "Notes"]
    widths  = [14, 22, 22, 20, 14, 16, 50, 16, 30]

    for c, (h, w) in enumerate(zip(headers, widths), 1):
        cell = ws.cell(2, c, h)
        cell.fill = PatternFill("solid", fgColor=COLOR_HDR_BG)
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = w

    ws.row_dimensions[2].height = 28
    ws.freeze_panes = "A3"

    ws.cell(3, 1, "← Fill in each day. Aim: 30-40 connections per day, batched in 2-3 sessions.").font = Font(italic=True, color="888888")


def create_stats_sheet(wb):
    ws = wb.create_sheet("Stats")
    ws.cell(1, 1, "Outreach Statistics").font = Font(bold=True, size=14, color="1F4E79")
    ws.cell(3, 1, "Track these weekly:").font = Font(bold=True)

    stats = [
        ("Total Connections Sent",   ""),
        ("Total Accepted",           ""),
        ("Acceptance Rate %",        "=B4/B3*100  (update manually)"),
        ("Total Replied",            ""),
        ("Reply Rate %",             "=B6/B4*100"),
        ("Calls Booked",             ""),
        ("Referrals Received",       ""),
        ("Applications Submitted",   ""),
        ("Interviews",               ""),
    ]
    for r, (label, val) in enumerate(stats, 3):
        ws.cell(r, 1, label).font = Font(bold=True)
        ws.cell(r, 2, val)

    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 18

    ws.cell(14, 1, "Weekly targets:").font = Font(bold=True, color="1F4E79")
    targets = [
        ("Connections sent/week",  "200-250  (30-40/day × 5 days)"),
        ("Target acceptance rate", "30-40%   (60-100 new connections)"),
        ("Target reply rate",      "20-30%   of accepted"),
        ("Calls/week goal",        "3-5"),
    ]
    for r, (label, val) in enumerate(targets, 15):
        ws.cell(r, 1, label)
        ws.cell(r, 2, val).font = Font(color="375623", bold=True)


if __name__ == "__main__":
    os.makedirs("output", exist_ok=True)
    wb = Workbook()
    create_profiles_sheet(wb)
    create_daily_plan_sheet(wb)
    create_stats_sheet(wb)
    wb.save(OUTPUT_FILE)
    print(f"Created {OUTPUT_FILE}")
    print()
    print("How to use:")
    print("  1. Open output/outreach_tracker.xlsx")
    print("  2. Fill in profile info for each person in the 'Profiles' sheet")
    print("     (30 seconds per person — copy from LinkedIn)")
    print("  3. Set Status = 'Ready to Generate'")
    print("  4. Run: python outreach_generator.py")
    print("  5. All messages appear in the same row — copy-paste into LinkedIn")
