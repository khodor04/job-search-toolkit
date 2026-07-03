import os
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from models import Job
from config import JOBS_EXCEL_FILE, COMPANIES_EXCEL_FILE


# Color palette
COLOR_HEADER_BG = "1F4E79"   # dark blue
COLOR_HEADER_FG = "FFFFFF"   # white
COLOR_HIGH = "C6EFCE"        # green  — score >= 80
COLOR_MED  = "FFEB9C"        # yellow — score 60-79
COLOR_LOW  = "FFC7CE"        # red    — score < 60
COLOR_ALT  = "EBF3FB"        # light blue — alternating rows


def _header_style(ws, row: int, headers: list):
    fill = PatternFill("solid", fgColor=COLOR_HEADER_BG)
    font = Font(bold=True, color=COLOR_HEADER_FG, size=11)
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=h)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _score_fill(score: int) -> PatternFill | None:
    if not score:
        return None
    color = COLOR_HIGH if score >= 80 else COLOR_MED if score >= 60 else COLOR_LOW
    return PatternFill("solid", fgColor=color)


def _set_column_widths(ws, widths: dict):
    for col_letter, width in widths.items():
        ws.column_dimensions[col_letter].width = width


def save(jobs: list[Job], filepath: str = JOBS_EXCEL_FILE):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    wb = Workbook()

    # ── Sheet 1: All Jobs (sorted by match score desc) ──────────────────────
    ws_all = wb.active
    ws_all.title = "All Jobs"
    headers = Job.excel_headers()
    _header_style(ws_all, 1, headers)
    ws_all.row_dimensions[1].height = 30

    sorted_jobs = sorted(jobs, key=lambda j: j.match_score, reverse=True)
    for r, job in enumerate(sorted_jobs, start=2):
        row_data = job.to_row()
        for c, value in enumerate(row_data, start=1):
            cell = ws_all.cell(row=r, column=c, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if r % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=COLOR_ALT)

        # Color-code the match score cell
        score_cell = ws_all.cell(row=r, column=7)
        fill = _score_fill(job.match_score)
        if fill:
            score_cell.fill = fill
            score_cell.font = Font(bold=True)
            score_cell.alignment = Alignment(horizontal="center", vertical="top")

        # Make URL a hyperlink
        url_cell = ws_all.cell(row=r, column=6)
        if job.url:
            url_cell.hyperlink = job.url
            url_cell.font = Font(color="0563C1", underline="single")
            url_cell.value = "Open Job"

    _set_column_widths(ws_all, {
        "A": 30, "B": 25, "C": 18, "D": 12,
        "E": 14, "F": 12, "G": 12, "H": 35,
        "I": 40, "J": 35, "K": 50, "L": 30,
    })
    ws_all.freeze_panes = "A2"
    ws_all.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    # ── Sheet 2: High Priority (score >= 80) ────────────────────────────────
    ws_hot = wb.create_sheet("High Priority (80+)")
    _header_style(ws_hot, 1, headers)
    ws_hot.row_dimensions[1].height = 30

    hot_jobs = [j for j in sorted_jobs if j.match_score >= 80]
    for r, job in enumerate(hot_jobs, start=2):
        for c, value in enumerate(job.to_row(), start=1):
            cell = ws_hot.cell(row=r, column=c, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        url_cell = ws_hot.cell(row=r, column=6)
        if job.url:
            url_cell.hyperlink = job.url
            url_cell.font = Font(color="0563C1", underline="single")
            url_cell.value = "Open Job"

    _set_column_widths(ws_hot, {
        "A": 30, "B": 25, "C": 18, "D": 12,
        "E": 14, "F": 12, "G": 12, "H": 35,
        "I": 40, "J": 35, "K": 50, "L": 30,
    })
    ws_hot.freeze_panes = "A2"

    # ── Sheet 3: Application Tracker (manual status tracking) ───────────────
    ws_track = wb.create_sheet("Application Tracker")
    track_headers = [
        "Job Title", "Company", "Location", "URL",
        "Match Score", "Date Applied", "Application Status",
        "Recruiter / Contact", "Follow-up Date", "Notes",
    ]
    _header_style(ws_track, 1, track_headers)
    ws_track.row_dimensions[1].height = 30

    for r, job in enumerate(sorted_jobs, start=2):
        ws_track.cell(row=r, column=1, value=job.title)
        ws_track.cell(row=r, column=2, value=job.company)
        ws_track.cell(row=r, column=3, value=job.location)
        url_cell = ws_track.cell(row=r, column=4)
        if job.url:
            url_cell.hyperlink = job.url
            url_cell.font = Font(color="0563C1", underline="single")
            url_cell.value = "Open Job"
        ws_track.cell(row=r, column=5, value=job.match_score or "")
        ws_track.cell(row=r, column=7, value="Not Applied")

        fill = _score_fill(job.match_score)
        if fill:
            ws_track.cell(row=r, column=5).fill = fill

    _set_column_widths(ws_track, {
        "A": 30, "B": 25, "C": 18, "D": 12,
        "E": 13, "F": 15, "G": 18, "H": 25, "I": 15, "J": 40,
    })
    ws_track.freeze_panes = "A2"
    ws_track.auto_filter.ref = f"A1:{get_column_letter(len(track_headers))}1"

    wb.save(filepath)
    print(f"\n  Saved {len(jobs)} jobs to {filepath}")
    print(f"  High priority (80+): {len(hot_jobs)} jobs")


def save_companies(companies: list, filepath: str = COMPANIES_EXCEL_FILE):
    """Save company contacts to a dedicated Excel file with outreach tracking."""
    from contact_finder import Company

    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    wb = Workbook()

    COLOR_REGION = {
        "UAE":    "FFF2CC",   # yellow
        "NZ":     "D9EAD3",   # green
        "Canada": "CFE2F3",   # blue
    }
    STATUS_COLOR = {
        "Not Contacted": "F4CCCC",
        "Contacted":     "FCE5CD",
        "Responded":     "D9EAD3",
        "Interview":     "B6D7A8",
        "Rejected":      "EFEFEF",
    }

    # ── Sheet 1: All Companies by Region ────────────────────────────────────
    ws = wb.active
    ws.title = "Company Contacts"
    headers = Company.excel_headers()
    _header_style(ws, 1, headers)
    ws.row_dimensions[1].height = 35
    ws.freeze_panes = "A2"

    for r, co in enumerate(companies, start=2):
        row_data = co.to_row()
        for c, value in enumerate(row_data, start=1):
            cell = ws.cell(row=r, column=c, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)

        # Region color on column B
        region_fill = PatternFill("solid", fgColor=COLOR_REGION.get(co.region, "FFFFFF"))
        ws.cell(row=r, column=2).fill = region_fill

        # Job count — bold if hiring for 3+ roles
        count_cell = ws.cell(row=r, column=3)
        if co.job_count >= 3:
            count_cell.font = Font(bold=True)

        # Make all LinkedIn URLs into hyperlinks
        url_cols = {7: co.linkedin_company_search, 8: co.linkedin_hr_search,
                    9: co.linkedin_technical_search, 10: co.linkedin_management_search,
                    5: co.sample_url}
        for col, url in url_cols.items():
            if url:
                cell = ws.cell(row=r, column=col)
                cell.hyperlink = url
                cell.font = Font(color="0563C1", underline="single")
                cell.value = "Open" if col in (5,) else "Search LinkedIn"

        # Status color on column K
        status_fill = PatternFill("solid", fgColor=STATUS_COLOR.get(co.contact_status, "FFFFFF"))
        ws.cell(row=r, column=11).fill = status_fill

    _set_column_widths(ws, {
        "A": 30, "B": 10, "C": 10, "D": 40, "E": 12,
        "F": 22, "G": 18, "H": 18, "I": 18, "J": 18,
        "K": 16, "L": 20, "M": 22, "N": 25, "O": 30,
    })
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    # ── Sheet 2: UAE only ────────────────────────────────────────────────────
    _add_region_sheet(wb, companies, "UAE", "UAE Companies")

    # ── Sheet 3: New Zealand only ────────────────────────────────────────────
    _add_region_sheet(wb, companies, "NZ", "NZ Companies")

    # ── Sheet 4: Canada only ────────────────────────────────────────────────
    _add_region_sheet(wb, companies, "Canada", "Canada Companies")

    wb.save(filepath)
    by_region = {}
    for co in companies:
        by_region[co.region] = by_region.get(co.region, 0) + 1
    print(f"\n  Saved {len(companies)} companies to {filepath}")
    for region, count in sorted(by_region.items()):
        print(f"    {region}: {count} companies")


def _add_region_sheet(wb, companies: list, region: str, title: str):
    from contact_finder import Company
    filtered = [c for c in companies if c.region == region]
    if not filtered:
        return

    ws = wb.create_sheet(title)
    headers = Company.excel_headers()
    _header_style(ws, 1, headers)
    ws.row_dimensions[1].height = 35
    ws.freeze_panes = "A2"

    for r, co in enumerate(filtered, start=2):
        for c, value in enumerate(co.to_row(), start=1):
            cell = ws.cell(row=r, column=c, value=value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        url_cols = {7: co.linkedin_company_search, 8: co.linkedin_hr_search,
                    9: co.linkedin_technical_search, 10: co.linkedin_management_search,
                    5: co.sample_url}
        for col, url in url_cols.items():
            if url:
                cell = ws.cell(row=r, column=col)
                cell.hyperlink = url
                cell.font = Font(color="0563C1", underline="single")
                cell.value = "Open" if col == 5 else "Search LinkedIn"

    _set_column_widths(ws, {
        "A": 30, "B": 10, "C": 10, "D": 40, "E": 12,
        "F": 22, "G": 18, "H": 18, "I": 18, "J": 18,
        "K": 16, "L": 20, "M": 22, "N": 25, "O": 30,
    })
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"
