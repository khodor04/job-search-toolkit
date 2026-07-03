"""
Bayt.com scraper — HTML search results.
Key design decisions:
- Visits homepage first to acquire cookies/session (prevents 403 on search)
- Extracts description from the card's .jb-descr element (no individual page fetch)
- Individual job page visits trigger aggressive rate limiting on Bayt
"""
import time
from urllib.parse import urljoin
from models import Job
from config import MAX_PAGES_PER_QUERY
from .base import BaseScraper

HOME_URL = "https://www.bayt.com"
SEARCH_URL = "https://www.bayt.com/en/uae/jobs/"
BASE_URL = "https://www.bayt.com"
INTER_QUERY_DELAY = 3.0   # extra pause between successive job-title searches


class BaytScraper(BaseScraper):
    def __init__(self):
        super().__init__("Bayt")
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })
        self._warmup()

    def _warmup(self):
        """Visit homepage to get session cookies before hitting the search endpoint."""
        self.get(HOME_URL)

    def scrape(self, job_title: str) -> list[Job]:
        jobs = []
        for page in range(1, MAX_PAGES_PER_QUERY + 1):
            params = {"q": job_title, "page": page}
            resp = self.get(SEARCH_URL, params=params)
            if not resp:
                break

            soup = self.soup(resp.text)
            cards = self._find_cards(soup)
            if not cards:
                print(f"  [Bayt] No cards on page {page} for '{job_title}'")
                break

            print(f"  [Bayt] Page {page}: {len(cards)} listings for '{job_title}'")
            for card in cards:
                job = self._parse_card(card)
                if job:
                    jobs.append(job)

        # Extra pause so Bayt doesn't rate-limit the next query
        time.sleep(INTER_QUERY_DELAY)
        return self._deduplicate(jobs)

    def _find_cards(self, soup) -> list:
        # Bayt marks each job <li> with data-js-job attribute
        cards = soup.select("li[data-js-job]")
        if cards:
            return cards
        for sel in ["li.has-pointer-d", "[class*='has-pointer']"]:
            cards = soup.select(sel)
            if cards:
                return cards
        return []

    def _parse_card(self, card) -> Job | None:
        try:
            # Title + URL
            title_el = card.select_one("h2 a, h3 a, .is-block a, [class*='title'] a")
            if not title_el:
                return None
            title = title_el.get_text(strip=True)
            href = title_el.get("href", "")
            url = href if href.startswith("http") else urljoin(BASE_URL, href)

            # Company — Bayt uses .jb-company
            company_el = card.select_one(
                ".jb-company, [class*='company'], b.t-default, span.t-muted"
            )
            company = company_el.get_text(strip=True) if company_el else "Unknown"

            # Location — Bayt uses .jb-loc
            loc_el = card.select_one(
                ".jb-loc, [class*='jb-loc'], [class*='location']"
            )
            location = loc_el.get_text(strip=True) if loc_el else "UAE"

            # Date
            date_el = card.select_one(
                ".jb-date, time, [class*='date'], [class*='time']"
            )
            date_posted = date_el.get_text(strip=True) if date_el else ""

            # Description from card snippet — avoids fetching individual pages
            desc_el = card.select_one(".jb-descr, [class*='descr'], [class*='snippet']")
            description = desc_el.get_text(separator=" ", strip=True) if desc_el else ""

            return Job(
                title=title,
                company=company,
                location=location,
                url=url,
                date_posted=date_posted,
                source="bayt",
                description=description,
            )
        except Exception as e:
            print(f"  [Bayt] Error parsing card: {e}")
            return None

    def _deduplicate(self, jobs: list[Job]) -> list[Job]:
        seen = set()
        result = []
        for j in jobs:
            if j.url not in seen:
                seen.add(j.url)
                result.append(j)
        return result

    def save_debug_html(self, job_title: str, filepath: str):
        self._warmup()
        resp = self.get(SEARCH_URL, params={"q": job_title})
        if resp:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(resp.text)
            soup = self.soup(resp.text)
            cards = soup.select("li[data-js-job]")
            print(f"  [Bayt] {resp.status_code} | {len(resp.text)} chars | {len(cards)} cards")
            print(f"  Saved to {filepath}")
