"""
NZ Immigration Green List scraper.
Fetches all 215 occupations from the immigration.govt.nz API and saves to Excel
with relevance scoring against Khodor's ELV/ICT/security background.

Usage:
    python green_list.py

Output: output/green_list.xlsx
"""
import json
import os
import re
import requests
import warnings
from bs4 import BeautifulSoup
from dataclasses import dataclass, field
from typing import Optional
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

warnings.filterwarnings("ignore")

SEARCH_URL = (
    "https://www.immigration.govt.nz"
    "/_list-collection-search/api/as/v1/engines/inz3-prod-list/search"
)
GREEN_LIST_IDENTIFIER = "list-4ded06ebc2"
OUTPUT_FILE = "output/green_list.xlsx"

# Roles most relevant to Khodor's background (ELV, ICT, physical security, telecom)
RELEVANT_KEYWORDS = [
    "ict project manager", "ict manager", "ict security",
    "electronics engineer", "electronic engineering",
    "telecommunications engineer", "telecommunications network",
    "electrical engineer", "electrical engineering",
    "systems administrator", "software engineer",
    "database administrator", "analyst programmer",
    "developer programmer", "software tester",
    "multimedia specialist", "chief information officer",
    "mechatronics", "mechanical engineer",
]


@dataclass
class GreenListOccupation:
    title: str
    anzsco_code: str
    industry: str
    tier: str                   # "Tier 1" or "Tier 2"
    tier_number: int            # 1 or 2
    pathway_html: str
    requirements_html: str
    pathway_text: str
    requirements_text: str
    notes: str = ""
    relevance: str = "Low"      # High / Medium / Low


def _strip_html(html: str) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")
    return soup.get_text(separator=" ", strip=True)


def fetch_all_occupations() -> list[GreenListOccupation]:
    s = requests.Session()
    s.verify = False
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        ),
        "Content-Type": "application/json",
        "Referer": (
            "https://www.immigration.govt.nz/work/requirements-for-work-visas/"
            "green-list-occupations-qualifications-and-skills/"
            "green-list-roles-jobs-we-need-people-for-in-new-zealand/"
        ),
    })

    payload = {
        "query": "",
        "page": {"size": 250, "current": 1},
        "filters": {"identifier": [GREEN_LIST_IDENTIFIER]},
        "sort": {"title": "asc"},
    }
    resp = s.post(SEARCH_URL, json=payload, timeout=20)
    resp.raise_for_status()
    results = resp.json()["results"]

    occupations = []
    for res in results:
        occ = _parse_result(res)
        if occ:
            occupations.append(occ)

    return occupations


def _parse_result(res: dict) -> Optional[GreenListOccupation]:
    try:
        title = res.get("title", {}).get("raw", "").strip()
        fs_raw = res.get("field_schema", {}).get("raw", "[]")
        fields = json.loads(fs_raw) if isinstance(fs_raw, str) else fs_raw

        # Index fields by Title
        by_title = {f.get("Title", ""): f.get("Value") for f in fields}

        anzsco_full = by_title.get("ANZSCO number", "") or ""
        # Extract just the number: "ANZSCO 135112" -> "135112"
        anzsco_match = re.search(r"\d{6}", anzsco_full)
        anzsco_code = anzsco_match.group(0) if anzsco_match else anzsco_full

        industry = by_title.get("Industry", "") or ""

        # Tier from the first field (Title like "ANZSCO 135112", Value = "Tier 1 role...")
        tier_text = ""
        for f in fields:
            val = f.get("Value", "") or ""
            if "tier 1" in val.lower():
                tier_text = "Tier 1"
                break
            elif "tier 2" in val.lower():
                tier_text = "Tier 2"
                break

        tier_number = 1 if "1" in tier_text else 2

        pathway_html = by_title.get("Pathway to residence", "") or ""
        requirements_html = by_title.get("Green List requirements", "") or ""
        notes_val = by_title.get("Washington and Sydney Accord engineering degrees") or ""

        relevance = _score_relevance(title, industry)

        return GreenListOccupation(
            title=title,
            anzsco_code=anzsco_code,
            industry=industry.strip(),
            tier=tier_text,
            tier_number=tier_number,
            pathway_html=pathway_html,
            requirements_html=requirements_html,
            pathway_text=_strip_html(pathway_html),
            requirements_text=_strip_html(requirements_html),
            notes=_strip_html(str(notes_val)) if notes_val else "",
            relevance=relevance,
        )
    except Exception as e:
        print(f"  Parse error: {e}")
        return None


def _score_relevance(title: str, industry: str) -> str:
    combined = (title + " " + industry).lower()
    for kw in RELEVANT_KEYWORDS:
        if kw in combined:
            return "High"
    # Broader secondary match
    if any(kw in combined for kw in [
        "engineer", "technical", "electrical", "network", "security", "ict",
        "information", "communication", "electronic", "telecom",
    ]):
        return "Medium"
    return "Low"


def save_excel(occupations: list[GreenListOccupation], filepath: str = OUTPUT_FILE):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    wb = Workbook()

    COLOR_HDR_BG = "1F4E79"
    COLOR_HDR_FG = "FFFFFF"
    COLOR_HIGH   = "C6EFCE"   # green
    COLOR_MED    = "FFEB9C"   # yellow
    COLOR_LOW    = "FFFFFF"   # white
    COLOR_TIER1  = "D9EAD3"   # light green
    COLOR_TIER2  = "FFF2CC"   # light yellow

    def header_row(ws, headers):
        for c, h in enumerate(headers, 1):
            cell = ws.cell(1, c, h)
            cell.fill = PatternFill("solid", fgColor=COLOR_HDR_BG)
            cell.font = Font(bold=True, color=COLOR_HDR_FG, size=11)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[1].height = 28

    HEADERS = [
        "Occupation Title", "ANZSCO Code", "Industry", "Tier",
        "Relevance to Your Profile",
        "Pathway to Residence (Summary)",
        "Green List Requirements (Summary)",
        "Notes",
    ]

    # ── Sheet 1: All occupations sorted by relevance then tier ──────────────
    ws = wb.active
    ws.title = "All Occupations"
    header_row(ws, HEADERS)

    sorted_occs = sorted(
        occupations,
        key=lambda o: ({"High": 0, "Medium": 1, "Low": 2}[o.relevance], o.tier_number, o.title)
    )

    for r, occ in enumerate(sorted_occs, 2):
        rel_color = {"High": COLOR_HIGH, "Medium": COLOR_MED, "Low": COLOR_LOW}[occ.relevance]
        tier_color = COLOR_TIER1 if occ.tier_number == 1 else COLOR_TIER2

        data = [
            occ.title, occ.anzsco_code, occ.industry, occ.tier,
            occ.relevance, occ.pathway_text, occ.requirements_text, occ.notes,
        ]
        for c, val in enumerate(data, 1):
            cell = ws.cell(r, c, val)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if c == 5:   # Relevance column
                cell.fill = PatternFill("solid", fgColor=rel_color)
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal="center", vertical="top")
            if c == 4:   # Tier column
                cell.fill = PatternFill("solid", fgColor=tier_color)
                cell.alignment = Alignment(horizontal="center", vertical="top")

    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 28
    ws.column_dimensions["D"].width = 10
    ws.column_dimensions["E"].width = 16
    ws.column_dimensions["F"].width = 50
    ws.column_dimensions["G"].width = 60
    ws.column_dimensions["H"].width = 35
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(HEADERS))}1"

    # ── Sheet 2: Relevant to You (High + Medium) ────────────────────────────
    ws2 = wb.create_sheet("Relevant to You")
    header_row(ws2, HEADERS)
    relevant = [o for o in sorted_occs if o.relevance in ("High", "Medium")]
    for r, occ in enumerate(relevant, 2):
        rel_color = COLOR_HIGH if occ.relevance == "High" else COLOR_MED
        tier_color = COLOR_TIER1 if occ.tier_number == 1 else COLOR_TIER2
        data = [occ.title, occ.anzsco_code, occ.industry, occ.tier, occ.relevance,
                occ.pathway_text, occ.requirements_text, occ.notes]
        for c, val in enumerate(data, 1):
            cell = ws2.cell(r, c, val)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if c == 5:
                cell.fill = PatternFill("solid", fgColor=rel_color)
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal="center", vertical="top")
            if c == 4:
                cell.fill = PatternFill("solid", fgColor=tier_color)
                cell.alignment = Alignment(horizontal="center", vertical="top")
    for col, w in zip("ABCDEFGH", [38, 14, 28, 10, 16, 50, 60, 35]):
        ws2.column_dimensions[col].width = w
    ws2.freeze_panes = "A2"

    # ── Sheets 3+: One sheet per industry ───────────────────────────────────
    # Collect industries in the order they appear (sorted by relevance priority)
    industry_order = []
    seen_industries = set()
    for occ in sorted_occs:
        ind = occ.industry or "Other"
        if ind not in seen_industries:
            industry_order.append(ind)
            seen_industries.add(ind)

    # Shorten long industry names to fit the 31-char Excel sheet name limit
    def _sheet_name(industry: str) -> str:
        short_map = {
            "ICT, electronics and telecommunications": "ICT & Electronics",
            "Health and social services": "Health & Social",
            "Primary industries and science": "Primary Industries",
            "Primary industries and science roles": "Primary Sci Roles",
            "Civil machinery operators": "Civil Machinery",
            "Factory process worker": "Factory",
            "Business professionals": "Business",
            "Protective service workers": "Protective Services",
        }
        return short_map.get(industry, industry)[:31]

    for industry in industry_order:
        sheet_title = _sheet_name(industry)
        ws_ind = wb.create_sheet(sheet_title)
        header_row(ws_ind, HEADERS)

        ind_occs = [o for o in sorted_occs if (o.industry or "Other") == industry]
        for r, occ in enumerate(ind_occs, 2):
            rel_color = {"High": COLOR_HIGH, "Medium": COLOR_MED, "Low": COLOR_LOW}[occ.relevance]
            tier_color = COLOR_TIER1 if occ.tier_number == 1 else COLOR_TIER2
            data = [occ.title, occ.anzsco_code, occ.industry, occ.tier, occ.relevance,
                    occ.pathway_text, occ.requirements_text, occ.notes]
            for c, val in enumerate(data, 1):
                cell = ws_ind.cell(r, c, val)
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if c == 5:
                    cell.fill = PatternFill("solid", fgColor=rel_color)
                    cell.font = Font(bold=True)
                    cell.alignment = Alignment(horizontal="center", vertical="top")
                if c == 4:
                    cell.fill = PatternFill("solid", fgColor=tier_color)
                    cell.alignment = Alignment(horizontal="center", vertical="top")

        for col, w in zip("ABCDEFGH", [38, 14, 28, 10, 16, 50, 60, 35]):
            ws_ind.column_dimensions[col].width = w
        ws_ind.freeze_panes = "A2"
        ws_ind.auto_filter.ref = f"A1:{get_column_letter(len(HEADERS))}1"

    wb.save(filepath)


if __name__ == "__main__":
    print("Fetching NZ Green List occupations from immigration.govt.nz...")
    occupations = fetch_all_occupations()
    print(f"Fetched {len(occupations)} occupations")

    by_relevance = {"High": [], "Medium": [], "Low": []}
    for o in occupations:
        by_relevance[o.relevance].append(o)

    print(f"\nRelevance breakdown:")
    print(f"  High    : {len(by_relevance['High'])} occupations")
    print(f"  Medium  : {len(by_relevance['Medium'])} occupations")
    print(f"  Low     : {len(by_relevance['Low'])} occupations")

    if by_relevance["High"]:
        print(f"\nHigh relevance roles:")
        for o in by_relevance["High"]:
            print(f"  [{o.tier}] {o.title} (ANZSCO {o.anzsco_code})")

    save_excel(occupations)
    print(f"\nSaved to {OUTPUT_FILE}")
    print("Open the 'Relevant to You' sheet for filtered results.")
