"""
LinkedIn Outreach Message Generator
====================================
Reads profile info from output/outreach_tracker.xlsx (rows where Status = "Ready to Generate"),
calls Claude AI to classify the profile and generate all message variants,
then writes them back to the sheet.

Workflow:
  1. Open output/outreach_tracker.xlsx
  2. Fill in profile info for each person in the "Profiles" sheet
  3. Set Status = "Ready to Generate"
  4. Run: python outreach_generator.py
  5. All messages appear in the same row — ready to copy-paste into LinkedIn

Usage:
    python outreach_generator.py
"""

import json
import os
import re
import time
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

OUTPUT_FILE = "output/outreach_tracker.xlsx"

from user_profile import YOUR_NAME, YOUR_BACKGROUND, TARGET_ROLES

_TARGET_ROLES_STR = ", ".join(TARGET_ROLES[:6])

SYSTEM_PROMPT = f"""You are an expert LinkedIn outreach strategist helping a senior professional
find a new job. The person's name is {YOUR_NAME}.

Background:
{YOUR_BACKGROUND.strip()}

Target roles include: {_TARGET_ROLES_STR}, and similar.

For each LinkedIn profile provided, you must:
1. Classify the profile type (content_creator / regular_commenter / inactive / career_transition / published_work / existing_conversation / visible_company_goal / strong_relationship)
2. Recommend the best outreach approach
3. Write all message variants

RULES FOR MESSAGES:
- Connection request note: MAXIMUM 300 characters. No fluff. Personalised to THEIR content/role.
- All messages must sound human, warm, and specific — not template-like
- Never mention "I saw your profile" as the opener — reference something specific about them
- Khodor should come across as a peer, not a job beggar
- After connection: build rapport first, ask for the job/referral ONLY in message 3+
- Always give value or genuine curiosity before asking for anything

Respond with valid JSON only. No markdown, no explanation outside JSON."""

USER_PROMPT_TEMPLATE = """Here is the LinkedIn profile info for a person Khodor wants to connect with:

Name: {name}
Current Role: {current_role}
Company: {company}
LinkedIn Headline: {headline}
About Section: {about}
Career History: {career_history}
Recent Activity (post/comment/article): {recent_activity}
Already connected: {already_connected}
Already following: {already_following}
Target goal: {goal}
Target job/company relevance: {relevance_notes}
Extra notes: {extra_notes}

Generate the outreach strategy. Return JSON with this exact structure:
{{
  "profile_type": "content_creator|regular_commenter|inactive|career_transition|published_work|existing_conversation|visible_company_goal|strong_relationship",
  "profile_type_reason": "one sentence explaining why",
  "best_approach": "one sentence describing the recommended approach",
  "connection_request_note": "the note to send with the connection request (MAX 300 chars, no greeting like Hi/Hello at start, start with something specific)",
  "post_connection_message": "first message after they accept (warm, no ask yet, reference something specific)",
  "follow_up_if_no_response": "message to send 7-10 days after connection if they haven't replied",
  "reply_follow_up": "message to send if they reply positively to post_connection_message — deepen the conversation",
  "ask_for_call_or_referral": "the right message when timing is right to ask for a call, referral, or vacancy discussion",
  "best_time_to_connect": "morning/afternoon/evening — and any day preference",
  "warm_up_action": "what to do BEFORE sending the connection (like/comment on a post, etc.) — or 'none' if inactive profile"
}}"""


def build_client():
    import anthropic
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def generate_outreach(client, profile: dict) -> dict:
    prompt = USER_PROMPT_TEMPLATE.format(
        name=profile.get("Name", ""),
        current_role=profile.get("Current Role", ""),
        company=profile.get("Company", ""),
        headline=profile.get("Headline", ""),
        about=profile.get("About Section", ""),
        career_history=profile.get("Career History", ""),
        recent_activity=profile.get("Recent Activity", ""),
        already_connected=profile.get("Already Connected", "No"),
        already_following=profile.get("Already Following", "No"),
        goal=profile.get("Goal", ""),
        relevance_notes=profile.get("Relevance Notes", ""),
        extra_notes=profile.get("Extra Notes", ""),
    )

    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2000,
        messages=[
            {"role": "user", "content": prompt}
        ],
        system=SYSTEM_PROMPT,
    )

    raw = response.content[0].text.strip()
    # Strip markdown code blocks if present
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    return json.loads(raw)


def run():
    if not os.path.exists(OUTPUT_FILE):
        print(f"File not found: {OUTPUT_FILE}")
        print("Run: python outreach_generator.py --setup   to create the template first")
        return

    client = build_client()
    wb = load_workbook(OUTPUT_FILE)
    ws = wb["Profiles"]

    headers = [cell.value for cell in ws[2]]

    def col(name):
        return headers.index(name) + 1

    STATUS_COL = col("Status")
    pending_rows = [
        r for r in ws.iter_rows(min_row=3, values_only=False)
        if r[STATUS_COL - 1].value == "Ready to Generate"
    ]

    if not pending_rows:
        print("No rows with Status = 'Ready to Generate' found.")
        print("Fill in profile info in outreach_tracker.xlsx and set Status = 'Ready to Generate'")
        return

    print(f"Found {len(pending_rows)} profiles to generate messages for...\n")

    for i, row in enumerate(pending_rows, 1):
        profile = {h: row[j].value or "" for j, h in enumerate(headers)}
        name = profile.get("Name", f"Row {row[0].row}")
        print(f"  [{i}/{len(pending_rows)}] Generating for: {name} @ {profile.get('Company', '')}")

        try:
            result = generate_outreach(client, profile)

            def set_cell(col_name, value):
                if col_name in headers:
                    c = col(col_name)
                    cell = ws.cell(row[0].row, c, value)
                    cell.alignment = Alignment(vertical="top", wrap_text=True)

            set_cell("Profile Type",           result.get("profile_type", ""))
            set_cell("Profile Type Reason",    result.get("profile_type_reason", ""))
            set_cell("Best Approach",          result.get("best_approach", ""))
            set_cell("Warm-Up Action",         result.get("warm_up_action", ""))
            set_cell("Connection Request Note",result.get("connection_request_note", ""))
            set_cell("Post-Connection Message",result.get("post_connection_message", ""))
            set_cell("Follow-Up (No Response)",result.get("follow_up_if_no_response", ""))
            set_cell("Reply Follow-Up",        result.get("reply_follow_up", ""))
            set_cell("Ask for Call / Referral",result.get("ask_for_call_or_referral", ""))
            set_cell("Best Time to Connect",   result.get("best_time_to_connect", ""))
            set_cell("Status",                 "Messages Ready")

            print(f"    Profile type: {result.get('profile_type')}")
            print(f"    Approach: {result.get('best_approach', '')[:80]}")

        except Exception as e:
            print(f"    ERROR: {e}")
            ws.cell(row[0].row, STATUS_COL, "Error - retry")

        time.sleep(0.5)

    wb.save(OUTPUT_FILE)
    print(f"\nDone. Open {OUTPUT_FILE} to see all generated messages.")


if __name__ == "__main__":
    run()
