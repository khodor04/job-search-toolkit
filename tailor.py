import json
import os
import re
import pdfplumber
import anthropic
from models import Job
from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, RESUME_PDF, COVER_LETTERS_DIR


def extract_resume_text(pdf_path: str = RESUME_PDF) -> str:
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
    return "\n\n".join(text_parts)


def load_ats_context(filepath: str = "potential_titles.txt") -> str:
    """Load the pre-built ATS keyword analysis if available."""
    if not os.path.exists(filepath):
        return ""
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


SYSTEM_PROMPT = """You are a senior technical recruiter with 15 years of experience in the physical security,
ELV, ICT, and project management sectors across the UAE and New Zealand markets.

You assess candidates honestly and precisely — not politely. Your job is to give the candidate
the clearest possible picture of their fit so they can prioritize their applications effectively.

Always respond with valid JSON only. No markdown fences, no explanation outside the JSON."""


def _build_user_prompt(resume_text: str, job: Job, ats_context: str = "") -> str:
    ats_section = (
        f"\n=== PRE-BUILT ATS KEYWORD REFERENCE (use to inform your analysis) ===\n{ats_context[:3000]}\n"
        if ats_context else ""
    )
    return f"""Assess this candidate's fit for the job below.

=== CANDIDATE RESUME ===
{resume_text}
{ats_section}
=== JOB DETAILS ===
Title: {job.title}
Company: {job.company}
Location: {job.location}
Source: {job.source.upper()}
URL: {job.url}

Description:
{job.description or "(No description available — assess based on title and company only)"}

=== TASK ===
Return a JSON object with exactly these keys:

{{
  "match_score": <integer 0-100>,
  "match_reasons": ["<2-4 specific reasons this candidate fits this role>"],
  "gaps": ["<2-3 honest gaps or risks a hiring manager would notice>"],
  "ats_keywords": ["<5 keywords from this job description to add/emphasize in the resume>"],
  "tailored_summary": "<A 2-3 sentence professional summary rewritten specifically for THIS role and company. Use the Google XYZ formula where possible. Do not use generic language.>",
  "cover_letter": "<A 3-paragraph cover letter. Para 1: hook referencing the specific company and role. Para 2: 2-3 achievements from the resume that directly match this job. Para 3: forward-looking close. Keep it under 250 words total. No 'Dear Sir/Madam'. Address it to the Hiring Manager.>"
}}

Score guide: 90-100 = exceptional match, apply immediately. 70-89 = strong, worth applying.
50-69 = partial match, needs tailoring. Below 50 = significant gap, low priority."""


def tailor_job(job: Job, resume_text: str, client: anthropic.Anthropic, ats_context: str = "") -> Job:
    prompt = _build_user_prompt(resume_text, job, ats_context)

    try:
        message = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=1500,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()

        # Strip markdown code fences if the model included them despite instructions
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        result = json.loads(raw)

        job.match_score = int(result.get("match_score", 0))
        job.match_reasons = result.get("match_reasons", [])
        job.gaps = result.get("gaps", [])
        job.ats_keywords = result.get("ats_keywords", [])
        job.tailored_summary = result.get("tailored_summary", "")

        cover_letter_text = result.get("cover_letter", "")
        if cover_letter_text:
            job.cover_letter_file = _save_cover_letter(job, cover_letter_text)

        job.tailored = True

    except json.JSONDecodeError as e:
        print(f"  [Tailor] JSON parse error for '{job.title}' at {job.company}: {e}")
    except Exception as e:
        print(f"  [Tailor] Error tailoring '{job.title}' at {job.company}: {e}")

    return job


def _save_cover_letter(job: Job, text: str) -> str:
    os.makedirs(COVER_LETTERS_DIR, exist_ok=True)
    safe_company = re.sub(r"[^\w\s-]", "", job.company).strip().replace(" ", "_")
    safe_title = re.sub(r"[^\w\s-]", "", job.title).strip().replace(" ", "_")[:40]
    filename = f"{COVER_LETTERS_DIR}/{safe_company}_{safe_title}.txt"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"Position: {job.title}\n")
        f.write(f"Company:  {job.company}\n")
        f.write(f"Location: {job.location}\n")
        f.write(f"URL:      {job.url}\n")
        f.write(f"Match:    {job.match_score}/100\n")
        f.write("\n" + "=" * 60 + "\n\n")
        f.write(text)
        f.write("\n")

    return filename


def build_client() -> anthropic.Anthropic:
    if not ANTHROPIC_API_KEY:
        raise ValueError(
            "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
