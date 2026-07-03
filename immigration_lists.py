"""
NZ Immigration - All occupation & visa lists scraper.
Fetches every relevant list from the immigration.govt.nz search engine
and saves each as a separate sheet in one Excel file.

Usage:
    python immigration_lists.py

Output: output/immigration_all_lists.xlsx
"""
import json
import os
import re
import requests
import warnings
from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

warnings.filterwarnings("ignore")

SEARCH_URL = (
    "https://www.immigration.govt.nz"
    "/_list-collection-search/api/as/v1/engines/inz3-prod-list/search"
)
OUTPUT_FILE = "output/immigration_all_lists.xlsx"

# All meaningful lists with their sheet names and descriptions
LISTS = [
    {
        "id":          "list-4ded06ebc2",
        "sheet":       "Green List",
        "description": "Green List occupations — Tier 1 (Straight to Residence) and Tier 2 (Work to Residence)",
        "max":         300,
    },
    {
        "id":          "list-11f5db82c7",
        "sheet":       "Skilled Migrant Points",
        "description": "Occupations that earn points toward the Skilled Migrant Category — includes registration body and points claimable",
        "max":         200,
    },
    {
        "id":          "list-551bb401a2",
        "sheet":       "GWSV & PSV Occupations",
        "description": "Global Workforce Seasonal Visa and Peak Seasonal Visa occupations — ANZSCO codes and AEWV skill exemptions",
        "max":         100,
    },
    {
        "id":          "list-452b3e3bf0",
        "sheet":       "Occupational Registration",
        "description": "Occupations that require registration or licensing in New Zealand — registration authority and contact details",
        "max":         100,
    },
    {
        "id":          "list-a0f64fae00",
        "sheet":       "English Requirements by Visa",
        "description": "IELTS / TOEFL / PTE Academic minimum scores required for each NZ visa type",
        "max":         100,
    },
    {
        "id":          "list-cc987ea763",
        "sheet":       "Approved Seasonal Employers",
        "description": "NZ employers approved to hire seasonal workers under the Recognised Seasonal Employer scheme",
        "max":         250,
    },
    {
        "id":          "list-aaa5a885f4",
        "sheet":       "Employer Stand-Down List",
        "description": "Employers penalised for immigration violations — avoid applying through these companies",
        "max":         100,
    },
]

COLOR_HDR_BG = "1F4E79"
COLOR_HDR_FG = "FFFFFF"
COLOR_ALT    = "EBF3FB"


def _strip_html(html: str) -> str:
    if not html:
        return ""
    return BeautifulSoup(html, "lxml").get_text(separator=" ", strip=True)


def _session():
    s = requests.Session()
    s.verify = False
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        ),
        "Content-Type": "application/json",
        "Referer": "https://www.immigration.govt.nz/",
    })
    return s


def fetch_list(s, list_id: str, max_records: int) -> list[dict]:
    """Fetch all records from a list collection, returning parsed flat dicts."""
    payload = {
        "query": "",
        "page": {"size": min(max_records, 250), "current": 1},
        "filters": {"identifier": [list_id]},
        "sort": {"title": "asc"},
    }
    resp = s.post(SEARCH_URL, json=payload, timeout=20)
    resp.raise_for_status()
    return resp.json().get("results", [])


def parse_record(res: dict) -> dict:
    """Flatten a raw API result into a simple dict."""
    title = res.get("title", {}).get("raw", "") or ""
    f0    = res.get("filter_0", {}).get("raw", "") or ""
    f1    = res.get("filter_1", {}).get("raw", "") or ""
    f2    = res.get("filter_2", {}).get("raw", "") or ""

    # Parse field_schema for structured fields
    fs_raw = res.get("field_schema", {}).get("raw", "[]")
    try:
        fields = json.loads(fs_raw) if isinstance(fs_raw, str) else fs_raw
    except Exception:
        fields = []

    # Build a dict of field Title -> Value (strip HTML)
    structured = {}
    for f in fields:
        key = f.get("Title", "")
        val = f.get("Value")
        if key and val is not None:
            structured[key] = _strip_html(str(val)) if "<" in str(val) else str(val)

    return {
        "title":  title,
        "f0":     f0,
        "f1":     f1,
        "f2":     f2,
        "fields": structured,
        "_raw_fields": fields,
    }


def _header_style(ws, headers: list):
    fill = PatternFill("solid", fgColor=COLOR_HDR_BG)
    font = Font(bold=True, color=COLOR_HDR_FG, size=11)
    for c, h in enumerate(headers, 1):
        cell = ws.cell(1, c, h)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28


def _write_sheet(wb, list_cfg: dict, records: list[dict]):
    """Add one sheet to the workbook for a list."""
    ws = wb.create_sheet(list_cfg["sheet"])

    if not records:
        ws.cell(1, 1, "No data found")
        return

    # Determine columns: title + filter cols + all unique structured field names
    all_field_keys = []
    seen = set()
    for rec in records:
        for k in rec["fields"]:
            if k not in seen and k not in ("Role",):  # Role = title, skip duplicate
                seen.add(k)
                all_field_keys.append(k)

    has_f0 = any(r["f0"] for r in records)
    has_f1 = any(r["f1"] for r in records)
    has_f2 = any(r["f2"] for r in records)

    headers = ["Title"]
    if has_f0: headers.append("Category")
    if has_f1: headers.append("Sub-Category")
    if has_f2: headers.append("Sub-Category 2")
    headers.extend(all_field_keys)

    _header_style(ws, headers)

    for r_idx, rec in enumerate(records, 2):
        row_data = [rec["title"]]
        if has_f0: row_data.append(rec["f0"])
        if has_f1: row_data.append(rec["f1"])
        if has_f2: row_data.append(rec["f2"])
        for k in all_field_keys:
            row_data.append(rec["fields"].get(k, ""))

        for c_idx, val in enumerate(row_data, 1):
            cell = ws.cell(r_idx, c_idx, val)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if r_idx % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=COLOR_ALT)

    # Auto-width: first col wide, rest moderate
    ws.column_dimensions["A"].width = 40
    for c_idx in range(2, len(headers) + 1):
        letter = get_column_letter(c_idx)
        ws.column_dimensions[letter].width = 30

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"


def main():
    s = _session()
    wb = Workbook()
    wb.remove(wb.active)   # remove default empty sheet

    # ── Summary sheet first ──────────────────────────────────────────────────
    ws_sum = wb.create_sheet("INDEX", 0)
    _header_style(ws_sum, ["Sheet", "Records", "Description"])
    ws_sum.column_dimensions["A"].width = 28
    ws_sum.column_dimensions["B"].width = 10
    ws_sum.column_dimensions["C"].width = 70

    for i, lst in enumerate(LISTS, 2):
        print(f"\nFetching: {lst['sheet']} ({lst['id']})...")
        try:
            raw_results = fetch_list(s, lst["id"], lst["max"])
            records = [parse_record(r) for r in raw_results]
            print(f"  Got {len(records)} records")
            _write_sheet(wb, lst, records)
            ws_sum.cell(i, 1, lst["sheet"])
            ws_sum.cell(i, 2, len(records))
            ws_sum.cell(i, 3, lst["description"])
        except Exception as e:
            print(f"  ERROR: {e}")
            ws_sum.cell(i, 1, lst["sheet"])
            ws_sum.cell(i, 2, "ERROR")
            ws_sum.cell(i, 3, str(e))

    ws_sum.freeze_panes = "A2"

    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    wb.save(OUTPUT_FILE)
    print(f"\nSaved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
