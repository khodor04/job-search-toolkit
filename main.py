"""
Job Search Pipeline - Khodor Ghalayini
=======================================
Usage:
  python main.py scrape          # Scrape all job boards -> output/jobs.xlsx
  python main.py tailor          # AI-tailor scraped jobs (requires API key)
  python main.py companies       # Extract companies + LinkedIn contacts -> output/companies.xlsx
  python main.py run             # Scrape + tailor
  python main.py all             # Scrape + tailor + companies (full pipeline)
  python main.py status          # Show stats from last run
  python main.py diagnose        # Debug each scraper with one test query

Boards:  Bayt.com (UAE), Seek.co.nz (NZ), JobBank.gc.ca (Canada), LinkedIn (UAE+NZ+Canada)
AI:      Claude API - match score, ATS keywords, tailored summary, cover letter
Output:  output/jobs.xlsx + output/companies.xlsx + cover_letters/*.txt
"""

import sys
import os
import json
import time
from pathlib import Path
from models import Job
from config import SCRAPERS, JOB_TITLES, JOBS_EXCEL_FILE, RESUME_PDF
import tracker


CACHE_FILE = "output/jobs_cache.json"


# ── Serialization helpers ────────────────────────────────────────────────────

def jobs_to_dict(jobs: list[Job]) -> list[dict]:
    return [j.__dict__ for j in jobs]


def jobs_from_dict(data: list[dict]) -> list[Job]:
    jobs = []
    for d in data:
        j = Job.__new__(Job)
        j.__dict__.update(d)
        jobs.append(j)
    return jobs


def load_cache() -> list[Job]:
    if not os.path.exists(CACHE_FILE):
        return []
    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        return jobs_from_dict(json.load(f))


def save_cache(jobs: list[Job]):
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(jobs_to_dict(jobs), f, ensure_ascii=False, indent=2)


# ── Scrape command ───────────────────────────────────────────────────────────

def cmd_scrape():
    from scrapers import BaytScraper, GulfTalentScraper, IndeedScraper, SeekScraper, JobBankScraper, LinkedInScraper

    active_scrapers = []
    if SCRAPERS.get("bayt"):
        active_scrapers.append(BaytScraper())
    if SCRAPERS.get("gulftalent"):
        active_scrapers.append(GulfTalentScraper())
    if SCRAPERS.get("indeed"):
        active_scrapers.append(IndeedScraper())
    if SCRAPERS.get("seek"):
        active_scrapers.append(SeekScraper())
    if SCRAPERS.get("jobbank"):
        active_scrapers.append(JobBankScraper())
    if SCRAPERS.get("linkedin"):
        active_scrapers.append(LinkedInScraper())

    if not active_scrapers:
        print("No scrapers enabled. Check config.py SCRAPERS dict.")
        return []

    print(f"\nScraping {len(active_scrapers)} board(s) × {len(JOB_TITLES)} job titles...")
    print("This will take a few minutes due to polite rate limiting.\n")

    all_jobs: list[Job] = []
    seen_urls: set[str] = set()

    for scraper in active_scrapers:
        print(f"\n{'='*50}")
        print(f"  Source: {scraper.name}")
        print(f"{'='*50}")
        for title in JOB_TITLES:
            print(f"\n  Searching: '{title}'")
            jobs = scraper.scrape(title)
            new_jobs = [j for j in jobs if j.url not in seen_urls]
            for j in new_jobs:
                seen_urls.add(j.url)
            all_jobs.extend(new_jobs)
            print(f"  -> {len(new_jobs)} new unique jobs added")

    print(f"\n{'='*50}")
    print(f"  TOTAL: {len(all_jobs)} unique jobs scraped")
    print(f"{'='*50}")

    from filter import filter_jobs
    all_jobs, dropped = filter_jobs(all_jobs)
    print(f"  Relevance filter: kept {len(all_jobs)}, dropped {dropped} off-topic jobs")
    print(f"{'='*50}")

    save_cache(all_jobs)
    tracker.save(all_jobs)
    return all_jobs


# ── Tailor command ───────────────────────────────────────────────────────────

def cmd_tailor(jobs: list[Job] = None):
    from tailor import extract_resume_text, tailor_job, build_client, load_ats_context

    if not os.path.exists(RESUME_PDF):
        print(f"Resume PDF not found: {RESUME_PDF}")
        sys.exit(1)

    if jobs is None:
        jobs = load_cache()
        if not jobs:
            print("No cached jobs found. Run 'python main.py scrape' first.")
            sys.exit(1)

    untailored = [j for j in jobs if not j.tailored]
    if not untailored:
        print(f"All {len(jobs)} jobs already tailored. Nothing to do.")
        tracker.save(jobs)
        return jobs

    print(f"\nExtracting resume text from {RESUME_PDF}...")
    resume_text = extract_resume_text()
    print(f"  Resume extracted ({len(resume_text)} characters)")

    ats_context = load_ats_context()
    if ats_context:
        print(f"  ATS keyword reference loaded ({len(ats_context)} characters)")

    client = build_client()

    print(f"\nTailoring {len(untailored)} jobs with Claude AI...")
    print("(Already-tailored jobs are skipped — safe to re-run)\n")

    for i, job in enumerate(untailored, start=1):
        print(f"  [{i}/{len(untailored)}] {job.title} @ {job.company} ({job.source.upper()})")
        tailor_job(job, resume_text, client, ats_context)
        if job.tailored:
            print(f"    Score: {job.match_score}/100  |  Keywords: {', '.join(job.ats_keywords[:3])}")
        else:
            print(f"    Tailoring failed — will retry on next run")
        # Small delay to avoid hitting API rate limits
        time.sleep(0.5)

    save_cache(jobs)
    tracker.save(jobs)

    tailored_count = sum(1 for j in jobs if j.tailored)
    high_priority = [j for j in jobs if j.match_score >= 80]
    print(f"\n{'='*50}")
    print(f"  Tailored: {tailored_count}/{len(jobs)} jobs")
    print(f"  High priority (80+): {len(high_priority)} jobs")
    if high_priority:
        print(f"\n  TOP MATCHES:")
        for j in sorted(high_priority, key=lambda x: x.match_score, reverse=True)[:5]:
            print(f"    {j.match_score}/100  {j.title} @ {j.company} ({j.location})")
    print(f"{'='*50}")

    return jobs


# ── Status command ───────────────────────────────────────────────────────────

def cmd_status():
    jobs = load_cache()
    if not jobs:
        print("No jobs cached. Run 'python main.py scrape' first.")
        return

    tailored = [j for j in jobs if j.tailored]
    by_source = {}
    for j in jobs:
        by_source[j.source] = by_source.get(j.source, 0) + 1

    print(f"\n{'='*50}")
    print(f"  Job Pipeline Status")
    print(f"{'='*50}")
    print(f"  Total jobs scraped : {len(jobs)}")
    print(f"  Tailored by AI     : {len(tailored)}")
    print(f"  Pending tailoring  : {len(jobs) - len(tailored)}")
    print()
    for source, count in sorted(by_source.items()):
        print(f"  {source.upper():12} {count} jobs")

    if tailored:
        scores = [j.match_score for j in tailored if j.match_score]
        if scores:
            print(f"\n  Score distribution:")
            print(f"    80-100 (apply now) : {sum(1 for s in scores if s >= 80)}")
            print(f"    60-79  (strong)    : {sum(1 for s in scores if 60 <= s < 80)}")
            print(f"    40-59  (partial)   : {sum(1 for s in scores if 40 <= s < 60)}")
            print(f"    0-39   (weak)      : {sum(1 for s in scores if s < 40)}")
            print(f"    Avg match score    : {sum(scores)/len(scores):.0f}/100")

    print(f"\n  Output: {JOBS_EXCEL_FILE}")
    print(f"  Cover letters: cover_letters/")
    print(f"{'='*50}\n")


# ── Companies command ────────────────────────────────────────────────────────

def cmd_companies():
    """Extract unique companies from cached jobs and build Company Contacts Excel."""
    from contact_finder import extract_companies, print_summary

    jobs = load_cache()
    if not jobs:
        print("No cached jobs. Run 'python main.py scrape' first.")
        return []

    print(f"\nExtracting companies from {len(jobs)} cached jobs...")
    companies = extract_companies(jobs)
    print_summary(companies)

    tracker.save_companies(companies)
    print(f"  Open output/companies.xlsx to see all companies with LinkedIn search links.\n")
    return companies


# ── Diagnose command ─────────────────────────────────────────────────────────

def cmd_diagnose():
    """Fetch one page from each scraper and save raw HTML to output/ for debugging."""
    import requests as req
    from scrapers import BaytScraper, GulfTalentScraper, SeekScraper
    from config import HEADERS

    os.makedirs("output", exist_ok=True)
    test_title = "project manager security"
    print(f"\nDiagnosing scrapers with query: '{test_title}'\n")

    # Bayt HTML
    print("--- Bayt (HTML) ---")
    bayt = BaytScraper()
    bayt.save_debug_html(test_title, "output/debug_bayt.html")
    bayt_resp = bayt.get("https://www.bayt.com/en/uae/jobs/", params={"q": test_title})
    if bayt_resp:
        soup = bayt.soup(bayt_resp.text)
        cards_js = soup.select("li[data-js-job]")
        cards_ptr = soup.select("li.has-pointer-d")
        all_classes = set()
        for tag in soup.find_all(class_=True):
            all_classes.update(tag.get("class", []))
        job_classes = sorted(c for c in all_classes if any(
            kw in c.lower() for kw in ["job", "listing", "card", "jb-", "pointer"]
        ))
        print(f"  Status: {bayt_resp.status_code} | Size: {len(bayt_resp.text)} chars")
        print(f"  li[data-js-job]: {len(cards_js)} | li.has-pointer-d: {len(cards_ptr)}")
        print(f"  Job-related classes: {job_classes[:15]}\n")
    else:
        print("  FAILED - no response\n")

    # GulfTalent HTML
    print("--- GulfTalent (HTML) ---")
    gt = GulfTalentScraper()
    gt.save_debug_html(test_title, "output/debug_gulftalent.html")
    gt_resp = gt.get("https://www.gulftalent.com/uae/jobs", params={"q": test_title})
    if gt_resp:
        soup = gt.soup(gt_resp.text)
        all_classes = set()
        for tag in soup.find_all(class_=True):
            all_classes.update(tag.get("class", []))
        job_classes = sorted(c for c in all_classes if any(
            kw in c.lower() for kw in ["job", "vacanc", "position", "listing", "card", "result"]
        ))
        print(f"  Status: {gt_resp.status_code} | Size: {len(gt_resp.text)} chars")
        print(f"  Job-related CSS classes: {job_classes[:20]}\n")
    else:
        print("  FAILED - no response\n")

    # Seek — try API then HTML
    print("--- Seek (API + HTML fallback) ---")
    seek = SeekScraper()
    seek_api_resp = seek.get_json(
        "https://chalice-search-api.cloud.seek.com.au/search",
        params={"siteKey": "NZ-Main", "sourcesystem": "houston", "keywords": test_title,
                "where": "All New Zealand", "page": 1, "pageSize": 5, "locale": "en-NZ"}
    )
    if seek_api_resp:
        print(f"  API: OK - {len(seek_api_resp.get('data', []))} results")
    else:
        print("  API: BLOCKED (403) - trying HTML fallback...")
        seek.session.headers["Accept"] = "text/html,application/xhtml+xml,*/*;q=0.8"
        html_resp = seek.get("https://www.seek.co.nz/jobs",
                             params={"keywords": test_title, "where": "All New Zealand"})
        if html_resp:
            path = "output/debug_seek.html"
            with open(path, "w", encoding="utf-8") as f:
                f.write(html_resp.text)
            soup = seek.soup(html_resp.text)
            has_next_data = bool(soup.find("script", {"id": "__NEXT_DATA__"}))
            print(f"  HTML: {html_resp.status_code} | Size: {len(html_resp.text)} chars")
            print(f"  __NEXT_DATA__ found: {has_next_data}")
            print(f"  Saved to: {path}")
        else:
            print("  HTML: ALSO FAILED")

    print("\nDiagnose complete. Check output/debug_*.html / .xml for raw page content.")
    print("Share these files if scrapers still return 0 results after fixes.\n")


# ── Entry point ──────────────────────────────────────────────────────────────

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"

    if cmd == "scrape":
        cmd_scrape()

    elif cmd == "tailor":
        cmd_tailor()

    elif cmd == "run":
        print("Running full pipeline: scrape -> tailor\n")
        jobs = cmd_scrape()
        cmd_tailor(jobs)

    elif cmd == "status":
        cmd_status()

    elif cmd == "companies":
        cmd_companies()

    elif cmd == "all":
        print("Running full pipeline: scrape -> tailor -> companies\n")
        jobs = cmd_scrape()
        cmd_tailor(jobs)
        cmd_companies()

    elif cmd == "diagnose":
        cmd_diagnose()

    else:
        print(__doc__)


if __name__ == "__main__":
    main()
