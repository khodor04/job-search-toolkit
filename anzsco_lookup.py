"""
ANZSCO duties lookup.
For every occupation on the NZ Green List, fetches the full ABS ANZSCO page:
  - Unit group description and tasks
  - Individual occupation description
  - Alternative titles
  - Specialisations (alternate job titles you can use on applications)

Adds a new sheet "ANZSCO Details" to output/green_list.xlsx.
Run AFTER green_list.py has already been run.

Usage:
    python anzsco_lookup.py
"""
import json
import re
import time
import warnings
import requests
from bs4 import BeautifulSoup
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

warnings.filterwarnings("ignore")

ABS_BASE = (
    "https://www.abs.gov.au/statistics/classifications/"
    "anzsco-australian-and-new-zealand-standard-classification-occupations/"
    "2022/browse-classification"
)
GREEN_LIST_XLSX = "output/green_list.xlsx"
REQUEST_DELAY   = 1.5   # seconds between ABS requests

COLOR_HDR_BG = "1F4E79"
COLOR_HDR_FG = "FFFFFF"
COLOR_HIGH   = "C6EFCE"
COLOR_MED    = "FFEB9C"
COLOR_ALT    = "EBF3FB"


def _session():
    s = requests.Session()
    s.verify = False
    s.headers["User-Agent"] = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    )
    return s


def unit_group_url(code6: str) -> str:
    return f"{ABS_BASE}/{code6[0]}/{code6[:2]}/{code6[:3]}/{code6[:4]}"


def fetch_unit_group(s, code6: str) -> dict:
    url = unit_group_url(code6)
    try:
        r = s.get(url, timeout=15)
        if r.status_code != 200:
            return {"error": f"HTTP {r.status_code}", "url": url}
    except Exception as e:
        return {"error": str(e), "url": url}

    soup = BeautifulSoup(r.text, "lxml")
    result = {"url": url, "code6": code6, "code4": code6[:4]}

    # Walk elements to build sections dict
    content = soup.find("main") or soup.body
    sections: dict[str, list[str]] = {}
    current = None
    for el in content.find_all(["h2", "h3", "h4", "p", "li"]):
        if el.name in ("h2", "h3", "h4"):
            current = el.get_text(strip=True)
            if current not in sections:
                sections[current] = []
        elif current and el.name in ("p", "li"):
            text = el.get_text(strip=True)
            if text:
                sections[current].append(text)

    # Unit group title and description
    ug_key = next((k for k in sections if re.match(r"^\d{4}\s", k)), None)
    result["unit_group_title"] = ug_key or ""
    result["unit_group_desc"]  = " ".join(sections.get(ug_key, []))

    # Tasks Include
    tasks_key = next((k for k in sections if "tasks include" in k.lower()), None)
    result["tasks"] = sections.get(tasks_key, [])

    # Skill level
    skill_key = next((k for k in sections if "indicative skill" in k.lower()), None)
    result["skill_level_context"] = " ".join(sections.get(skill_key, [])[:2])

    # Parse each individual occupation within the unit group
    occupations = {}
    occ_keys = [k for k in sections if re.match(r"^\d{6}\s", k)]
    for occ_key in occ_keys:
        code = occ_key[:6]
        items = sections[occ_key]
        occ = {"title": occ_key[7:].strip(), "description": "", "skill_level": "",
               "alternative_titles": [], "specialisations": [], "includes": []}
        i = 0
        while i < len(items):
            item = items[i]
            if item.startswith("Skill Level:"):
                occ["skill_level"] = item.replace("Skill Level:", "").strip()
            elif item in ("Alternative Title:", "Alternative Titles:"):
                i += 1
                while i < len(items) and not items[i].startswith("Skill Level") \
                        and not items[i].startswith("Specialisation") \
                        and not items[i].startswith("Occupation"):
                    occ["alternative_titles"].append(items[i])
                    i += 1
                continue
            elif item.startswith("Specialisation"):
                i += 1
                while i < len(items) and not items[i].startswith("Skill Level") \
                        and not items[i].startswith("Occupation"):
                    occ["specialisations"].append(items[i])
                    i += 1
                continue
            elif item.startswith("Occupations in this group include:"):
                i += 1
                while i < len(items) and not items[i].startswith("Skill Level"):
                    occ["includes"].append(items[i])
                    i += 1
                continue
            elif not occ["description"] and len(item) > 30:
                occ["description"] = item
            i += 1
        occupations[code] = occ

    result["occupations"] = occupations
    return result


def read_green_list_from_xlsx(filepath: str) -> list[dict]:
    """Read occupation title + ANZSCO code from the existing green_list.xlsx."""
    wb = load_workbook(filepath, read_only=True)
    ws = wb["All Occupations"]
    rows = list(ws.iter_rows(values_only=True))
    headers = [str(h).strip() for h in rows[0]]
    idx_title = headers.index("Occupation Title")
    idx_code  = headers.index("ANZSCO Code")
    idx_ind   = headers.index("Industry")
    idx_tier  = headers.index("Tier")
    idx_rel   = headers.index("Relevance to Your Profile")

    occs = []
    for row in rows[1:]:
        if not row[idx_code]:
            continue
        occs.append({
            "title":     str(row[idx_title]).strip(),
            "code":      str(row[idx_code]).strip(),
            "industry":  str(row[idx_ind]).strip(),
            "tier":      str(row[idx_tier]).strip(),
            "relevance": str(row[idx_rel]).strip(),
        })
    wb.close()
    return occs


def add_anzsco_sheet(filepath: str, occupations: list[dict], anzsco_data: dict):
    wb = load_workbook(filepath)

    # Remove existing sheet if re-running
    if "ANZSCO Details" in wb.sheetnames:
        del wb["ANZSCO Details"]

    ws = wb.create_sheet("ANZSCO Details")

    HEADERS = [
        "Occupation Title", "ANZSCO Code", "Industry", "Tier", "Relevance",
        "Unit Group", "Unit Group Description",
        "Occupation Description",
        "Alternative Titles",
        "Specialisations (Job Titles You Can Apply Under)",
        "Other Occupations in Same Group",
        "Tasks / Duties",
        "Skill Level",
        "ABS Reference URL",
    ]

    # Header row
    fill_hdr = PatternFill("solid", fgColor=COLOR_HDR_BG)
    font_hdr = Font(bold=True, color=COLOR_HDR_FG, size=11)
    for c, h in enumerate(HEADERS, 1):
        cell = ws.cell(1, c, h)
        cell.fill = fill_hdr
        cell.font = font_hdr
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 30

    for r, occ in enumerate(occupations, 2):
        code = occ["code"]
        data = anzsco_data.get(code, {})
        occ_detail = data.get("occupations", {}).get(code, {})

        rel_color = {"High": COLOR_HIGH, "Medium": COLOR_MED}.get(occ["relevance"], "FFFFFF")

        row_data = [
            occ["title"],
            code,
            occ["industry"],
            occ["tier"],
            occ["relevance"],
            data.get("unit_group_title", ""),
            data.get("unit_group_desc", ""),
            occ_detail.get("description", ""),
            "; ".join(occ_detail.get("alternative_titles", [])),
            "; ".join(occ_detail.get("specialisations", [])),
            "; ".join(occ_detail.get("includes", [])),
            "\n".join(f"• {t}" for t in data.get("tasks", [])),
            occ_detail.get("skill_level", ""),
            data.get("url", ""),
        ]

        for c, val in enumerate(row_data, 1):
            cell = ws.cell(r, c, val or "")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if r % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=COLOR_ALT)

        # Relevance colour on col E
        ws.cell(r, 5).fill = PatternFill("solid", fgColor=rel_color)
        ws.cell(r, 5).font = Font(bold=True)
        ws.cell(r, 5).alignment = Alignment(horizontal="center", vertical="top")

        # URL as hyperlink
        url_cell = ws.cell(r, 14)
        if url_cell.value:
            url_cell.hyperlink = url_cell.value
            url_cell.value = "View on ABS"
            url_cell.font = Font(color="0563C1", underline="single")

    # Column widths
    widths = [35, 13, 25, 10, 12, 25, 45, 50, 30, 40, 35, 55, 12, 14]
    for col, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = w

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(HEADERS))}1"
    wb.save(filepath)


if __name__ == "__main__":
    print("Reading Green List from Excel...")
    occupations = read_green_list_from_xlsx(GREEN_LIST_XLSX)
    print(f"  {len(occupations)} occupations to look up")

    # Deduplicate by unit group (first 4 digits) — many share a group page
    unique_unit_groups: dict[str, list[str]] = {}
    for occ in occupations:
        ug = occ["code"][:4]
        unique_unit_groups.setdefault(ug, []).append(occ["code"])

    print(f"  {len(unique_unit_groups)} unique unit groups to fetch from ABS\n")

    s = _session()
    anzsco_cache: dict[str, dict] = {}   # code6 -> parsed data

    for i, (ug, codes) in enumerate(unique_unit_groups.items(), 1):
        sample_code = codes[0]
        print(f"  [{i}/{len(unique_unit_groups)}] Unit group {ug} ({', '.join(codes[:3])}{'...' if len(codes)>3 else ''})")
        data = fetch_unit_group(s, sample_code)
        if "error" in data:
            print(f"    ERROR: {data['error']}")
        else:
            print(f"    OK — {len(data['tasks'])} tasks, {len(data['occupations'])} occupations in group")
        # Share parsed data across all codes in this unit group
        for code in codes:
            anzsco_cache[code] = data
        time.sleep(REQUEST_DELAY)

    print(f"\nAdding 'ANZSCO Details' sheet to {GREEN_LIST_XLSX}...")
    add_anzsco_sheet(GREEN_LIST_XLSX, occupations, anzsco_cache)
    print("Done.")
