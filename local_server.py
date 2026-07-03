"""
Local HTTP server that receives profile data from the Chrome extension
and appends it to output/outreach_tracker.xlsx.

Run before using the extension:
    python local_server.py

The server listens on http://localhost:5055
"""

import json
import os
import re
import sys
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

from openpyxl import load_workbook
from openpyxl.styles import Alignment, PatternFill

TRACKER_FILE = "output/outreach_tracker.xlsx"
PORT = 5055

# Column order must match create_outreach_tracker.py exactly
INPUT_COLS = [
    "LinkedIn URL", "Name", "Current Role", "Company", "Region",
    "Headline", "About Section", "Career History", "Recent Activity",
    "Already Connected", "Already Following", "Goal",
    "Relevance Notes", "Extra Notes", "Status",
]
AI_COLS = [
    "Profile Type", "Profile Type Reason", "Best Approach", "Warm-Up Action",
    "Connection Request Note", "Post-Connection Message",
    "Follow-Up (No Response)", "Reply Follow-Up",
    "Ask for Call / Referral", "Best Time to Connect",
]
TRACK_COLS = [
    "Date Added", "Connection Sent Date", "Connection Accepted", "Date Accepted",
    "First Message Sent", "Response Received", "Date Responded",
    "Next Action", "Next Action Date", "Outcome",
]
ALL_COLS = INPUT_COLS + AI_COLS + TRACK_COLS


def _get_col_map(ws):
    """Return {header_name: column_index} for row 2 (the actual header row)."""
    return {cell.value: cell.column for cell in ws[2] if cell.value}


def append_profile(payload: dict, generate_now: bool) -> dict:
    if not os.path.exists(TRACKER_FILE):
        return {"status": "error", "message": f"{TRACKER_FILE} not found. Run: python create_outreach_tracker.py"}

    wb = load_workbook(TRACKER_FILE)
    ws = wb["Profiles"]
    col_map = _get_col_map(ws)

    # Find first empty data row (skip rows 1=section header, 2=col headers, 3=sample)
    next_row = 4
    for r in ws.iter_rows(min_row=4, max_row=ws.max_row, values_only=True):
        if any(v for v in r):
            next_row = ws.max_row + 1
        else:
            break
    # If all rows are filled, just go one past the end
    # (safer: scan for first truly empty row)
    for row_idx in range(4, ws.max_row + 2):
        if not any(ws.cell(row_idx, c).value for c in range(1, len(ALL_COLS) + 1)):
            next_row = row_idx
            break

    def set_cell(col_name, value):
        c = col_map.get(col_name)
        if c:
            cell = ws.cell(next_row, c, value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    # Mapping from payload keys to column names
    set_cell("LinkedIn URL",      payload.get("linkedin_url", ""))
    set_cell("Name",              payload.get("name", ""))
    set_cell("Current Role",      payload.get("current_role", ""))
    set_cell("Company",           payload.get("company", ""))
    set_cell("Region",            payload.get("region", ""))
    set_cell("Headline",          payload.get("headline", ""))
    set_cell("About Section",     payload.get("about_section", ""))
    set_cell("Career History",    payload.get("career_history", ""))
    set_cell("Recent Activity",   payload.get("recent_activity", ""))
    set_cell("Already Connected", payload.get("already_connected", "No"))
    set_cell("Already Following", payload.get("already_following", "No"))
    set_cell("Goal",              payload.get("goal", ""))
    set_cell("Relevance Notes",   payload.get("relevance_notes", ""))

    # Build extra notes from auto-detected fields + user notes
    auto_extras = []
    if payload.get("followers"):       auto_extras.append(f"Followers: {payload['followers']}")
    if payload.get("connection_degree"): auto_extras.append(f"Degree: {payload['connection_degree']}")
    if payload.get("mutual_connections"): auto_extras.append(f"Mutual: {payload['mutual_connections']}")
    if payload.get("education"):       auto_extras.append(f"Education: {payload['education']}")
    if payload.get("extra_notes"):     auto_extras.append(payload["extra_notes"])
    set_cell("Extra Notes", " | ".join(auto_extras))
    set_cell("Date Added",        str(date.today()))

    status = "Ready to Generate" if generate_now else "Ready to Generate"
    set_cell("Status", status)

    wb.save(TRACKER_FILE)

    if generate_now:
        result = {"status": "ok", "row": next_row, "generated": False}
        try:
            ai_result = _generate_messages(payload)
            wb2 = load_workbook(TRACKER_FILE)
            ws2 = wb2["Profiles"]
            col_map2 = _get_col_map(ws2)

            def set2(col_name, value):
                c = col_map2.get(col_name)
                if c:
                    ws2.cell(next_row, c, value).alignment = Alignment(vertical="top", wrap_text=True)

            set2("Profile Type",            ai_result.get("profile_type", ""))
            set2("Profile Type Reason",     ai_result.get("profile_type_reason", ""))
            set2("Best Approach",           ai_result.get("best_approach", ""))
            set2("Warm-Up Action",          ai_result.get("warm_up_action", ""))
            set2("Connection Request Note", ai_result.get("connection_request_note", ""))
            set2("Post-Connection Message", ai_result.get("post_connection_message", ""))
            set2("Follow-Up (No Response)", ai_result.get("follow_up_if_no_response", ""))
            set2("Reply Follow-Up",         ai_result.get("reply_follow_up", ""))
            set2("Ask for Call / Referral", ai_result.get("ask_for_call_or_referral", ""))
            set2("Best Time to Connect",    ai_result.get("best_time_to_connect", ""))
            set2("Status", "Messages Ready")
            wb2.save(TRACKER_FILE)
            result["generated"] = True
        except Exception as e:
            result["generate_error"] = str(e)
        return result

    return {"status": "ok", "row": next_row}


def _generate_messages(profile: dict) -> dict:
    """Call Claude API to generate outreach messages."""
    from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
    import anthropic

    from user_profile import YOUR_NAME, YOUR_BACKGROUND, TARGET_ROLES
    _roles = ", ".join(TARGET_ROLES[:6])
    SYSTEM_PROMPT = f"""You are an expert LinkedIn outreach strategist helping a senior professional
find a new job. The person's name is {YOUR_NAME}.

Background:
{YOUR_BACKGROUND.strip()}

Target roles include: {_roles}, and similar.

RULES:
- Connection request note: MAXIMUM 300 characters. No fluff. Personalised.
- All messages must sound human, warm, and specific
- Never open with "I saw your profile" — reference something specific about them
- Khodor is a peer, not a job beggar
- Build rapport before asking for anything
Respond with valid JSON only."""

    USER_PROMPT = f"""LinkedIn profile info:
Name: {profile.get('name', '')}
Connection degree: {profile.get('connection_degree', '')}
Followers: {profile.get('followers', '')}
Mutual connections: {profile.get('mutual_connections', '')}
Current Role: {profile.get('current_role', '')}
Company: {profile.get('company', '')}
Education: {profile.get('education', '')}
Headline: {profile.get('headline', '')}
About: {profile.get('about_section', '')}
Career History: {profile.get('career_history', '')}
Skills: {profile.get('skills', '')}
Recent Activity: {profile.get('recent_activity', '')}
Already connected: {profile.get('already_connected', 'No')}
Goal: {profile.get('goal', '')}
Relevance: {profile.get('relevance_notes', '')}
Extra notes: {profile.get('extra_notes', '')}

Return JSON:
{{
  "profile_type": "content_creator|regular_commenter|inactive|career_transition|published_work|existing_conversation|visible_company_goal|strong_relationship",
  "profile_type_reason": "one sentence",
  "best_approach": "one sentence",
  "warm_up_action": "what to do before sending connection, or 'none'",
  "connection_request_note": "MAX 300 chars, specific, no Hi/Hello opener",
  "post_connection_message": "first message after acceptance — build rapport, no ask",
  "follow_up_if_no_response": "7-10 day follow-up if no reply",
  "reply_follow_up": "if they respond positively — deepen conversation",
  "ask_for_call_or_referral": "the right message when timing is right",
  "best_time_to_connect": "morning/afternoon/evening + day preference"
}}"""

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": USER_PROMPT}],
    )
    raw = resp.content[0].text.strip()
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    return json.loads(raw)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"  {self.address_string()} {format % args}")

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def do_POST(self):
        if self.path != "/save":
            self.send_response(404)
            self.end_headers()
            return

        length  = int(self.headers.get("Content-Length", 0))
        body    = self.rfile.read(length)

        try:
            payload      = json.loads(body)
            generate_now = payload.pop("generate_now", False)
            result       = append_profile(payload, generate_now)
        except Exception as e:
            result = {"status": "error", "message": str(e)}

        resp_body = json.dumps(result).encode()
        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(resp_body))
        self.end_headers()
        self.wfile.write(resp_body)

        name = payload.get("name", "unknown") if isinstance(payload, dict) else "?"
        gen  = result.get("generated", False)
        print(f"  Saved: {name} -> row {result.get('row', '?')}  |  messages_generated={gen}")


if __name__ == "__main__":
    if not os.path.exists(TRACKER_FILE):
        print(f"WARNING: {TRACKER_FILE} not found.")
        print("Run first:  python create_outreach_tracker.py")

    print(f"Outreach server running on http://localhost:{PORT}")
    print("Keep this terminal open while using the Chrome extension.")
    print("Press Ctrl+C to stop.\n")
    httpd = HTTPServer(("localhost", PORT), Handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
