"""
GulfTalent scraper — HTML scraping with UAE-specific URL path.
GulfTalent blocks generic /jobs?country=ae requests; the /uae/jobs/ path works.
"""
import time
from urllib.parse import urljoin
from models import Job
from config import MAX_PAGES_PER_QUERY, DESCRIPTION_FETCH_DELAY
from .base import BaseScraper

# UAE-specific path is less likely to be blocked than the generic search endpoint
BASE_URL = "https://www.gulftalent.com"
SEARCH_URL = "https://www.gulftalent.com/uae/jobs"


class GulfTalentScraper(BaseScraper):
    def __init__(self):
        super().__init__("GulfTalent")
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })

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
                print(f"  [GulfTalent] No cards on page {page} for '{job_title}'")
                break

            print(f"  [GulfTalent] Page {page}: {len(cards)} listings for '{job_title}'")
            for card in cards:
                job = self._parse_card(card)
                if job:
                    jobs.append(job)

        return self._deduplicate(jobs)

    def _find_cards(self, soup) -> list:
        selectors = [
            "li.position",
            "div.position",
            "article.position",
            ".vacancies-list li",
            ".jobs-list article",
            "[class*='vacancy-item']",
            "[class*='job-item']",
            "[class*='job-card']",
            "[class*='listing-item']",
            "article",
        ]
        for sel in selectors:
            cards = soup.select(sel)
            if len(cards) > 2:  # require at least 3 to avoid false positives
                return cards
        return []

    def _parse_card(self, card, page_url: str = "") -> Job | None:
        try:
            title_el = card.select_one(
                "h2 a, h3 a, h4 a, "
                ".title a, .job-title a, "
                "[class*='title'] a, "
                "a[href*='/jobs/'], a[href*='/vacancy/'], a[href*='/position/']"
            )
            if not title_el:
                return None

            title = title_el.get_text(strip=True)
            href = title_el.get("href", "")
            url = href if href.startswith("http") else urljoin(BASE_URL, href)

            company_el = card.select_one(
                ".company, .employer, .recruiter, "
                "[class*='company'], [class*='employer'], "
                "span.name, div.name, p.company"
            )
            company = company_el.get_text(strip=True) if company_el else "Unknown"

            loc_el = card.select_one(
                ".location, .city, [class*='location'], "
                "[class*='city'], span[class*='loc']"
            )
            location = loc_el.get_text(strip=True) if loc_el else "UAE"

            date_el = card.select_one(
                "time, [datetime], [class*='date'], [class*='posted']"
            )
            date_posted = (
                date_el.get("datetime") or date_el.get_text(strip=True)
            ) if date_el else ""

            description = self._fetch_description(url)

            return Job(
                title=title,
                company=company,
                location=location,
                url=url,
                date_posted=date_posted,
                source="gulftalent",
                description=description,
            )
        except Exception as e:
            print(f"  [GulfTalent] Error parsing card: {e}")
            return None

    def _fetch_description(self, url: str) -> str:
        if not url or not url.startswith("http"):
            return ""
        time.sleep(DESCRIPTION_FETCH_DELAY)
        resp = self.get(url)
        if not resp:
            return ""
        soup = self.soup(resp.text)
        for sel in [
            ".job-description", ".description", ".vacancy-description",
            "[class*='description']", "[class*='details']", "article section",
        ]:
            el = soup.select_one(sel)
            if el:
                return el.get_text(separator=" ", strip=True)[:3000]
        return ""

    def _deduplicate(self, jobs: list[Job]) -> list[Job]:
        seen = set()
        result = []
        for j in jobs:
            if j.url not in seen:
                seen.add(j.url)
                result.append(j)
        return result

    def save_debug_html(self, job_title: str, filepath: str):
        resp = self.get(SEARCH_URL, params={"q": job_title})
        if resp:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(resp.text)
            # Show job-related class names found
            soup = self.soup(resp.text)
            all_classes = set()
            for tag in soup.find_all(class_=True):
                all_classes.update(tag.get("class", []))
            job_classes = sorted(c for c in all_classes if any(
                kw in c.lower() for kw in ["job", "vacanc", "position", "listing", "card"]
            ))
            print(f"  [GulfTalent] Status: {resp.status_code} | Classes: {job_classes[:15]}")
            print(f"  [GulfTalent] Debug saved to {filepath}")
