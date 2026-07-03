"""
Canada Job Bank scraper — federal government job board.
Very scraper-friendly: no bot detection, stable HTML, no JS required.
Covers all English-speaking provinces: ON, BC, AB, SK, MB, NS, NB, NL, PE, YT, NT, NU.
"""
import time
from urllib.parse import urljoin
from models import Job
from config import MAX_PAGES_PER_QUERY, CANADA_CITIES
from .base import BaseScraper

BASE_URL = "https://www.jobbank.gc.ca"
SEARCH_URL = "https://www.jobbank.gc.ca/jobsearch/jobsearch"
RESULTS_PER_PAGE = 25


class JobBankScraper(BaseScraper):
    def __init__(self):
        super().__init__("JobBank")
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-CA,en;q=0.9",
        })

    def scrape(self, job_title: str) -> list[Job]:
        all_jobs: list[Job] = []
        seen_urls: set[str] = set()

        for city in CANADA_CITIES:
            city_jobs = self._scrape_city(job_title, city)
            new = [j for j in city_jobs if j.url not in seen_urls]
            for j in new:
                seen_urls.add(j.url)
            all_jobs.extend(new)

        return all_jobs

    def _scrape_city(self, job_title: str, city: str) -> list[Job]:
        jobs = []
        for page in range(MAX_PAGES_PER_QUERY):
            params = {
                "searchstring": job_title,
                "locationstring": city,
                "sort": "M",                # most recent first
                "action": "search",
                "start": page * RESULTS_PER_PAGE,
                "end": (page + 1) * RESULTS_PER_PAGE,
            }
            resp = self.get(SEARCH_URL, params=params)
            if not resp:
                break

            soup = self.soup(resp.text)
            cards = self._find_cards(soup)
            if not cards:
                break

            print(f"  [JobBank] {city} page {page+1}: {len(cards)} listings for '{job_title}'")
            for card in cards:
                job = self._parse_card(card)
                if job:
                    jobs.append(job)

            if len(cards) < RESULTS_PER_PAGE:
                break

        return jobs

    def _find_cards(self, soup) -> list:
        # Job Bank uses <article class="resultJobItem"> for each listing
        cards = soup.select("article.resultJobItem")
        if not cards:
            cards = soup.select("[class*='resultJobItem'], [class*='job-result']")
        if not cards:
            cards = soup.select("article[id^='ajaxupdateid']")
        return cards

    def _parse_card(self, card) -> Job | None:
        try:
            # Title + URL — Job Bank puts title in <span class="noctitle"> inside an <a>
            title_el = card.select_one(
                "span.noctitle, .title a, h3 a, h2 a, [class*='title'] a, a[href*='/jobposting/']"
            )
            if not title_el:
                return None

            if title_el.name == "a":
                title = title_el.get_text(strip=True)
                href = title_el.get("href", "")
            else:
                title = title_el.get_text(strip=True)
                parent_link = title_el.find_parent("a") or card.select_one("a[href*='/jobposting/']")
                href = parent_link.get("href", "") if parent_link else ""

            url = href if href.startswith("http") else urljoin(BASE_URL, href)

            # Company — <span class="business">
            company_el = card.select_one(
                "span.business, [class*='business'], [class*='company'], [class*='employer']"
            )
            company = company_el.get_text(strip=True) if company_el else "Unknown"

            # Location
            loc_el = card.select_one(
                "span.location, [class*='location'], address"
            )
            location = loc_el.get_text(strip=True) if loc_el else "Canada"

            # Date
            date_el = card.select_one(
                "span[class*='date'], time, [class*='posted'], [class*='date']"
            )
            date_posted = date_el.get_text(strip=True) if date_el else ""

            # Snippet from card
            desc_el = card.select_one(
                "[class*='description'], [class*='summary'], p"
            )
            description = desc_el.get_text(separator=" ", strip=True) if desc_el else ""

            return Job(
                title=title,
                company=company,
                location=location,
                url=url,
                date_posted=date_posted,
                source="jobbank",
                description=description,
            )
        except Exception as e:
            print(f"  [JobBank] Error parsing card: {e}")
            return None

    def _deduplicate(self, jobs: list[Job]) -> list[Job]:
        seen = set()
        result = []
        for j in jobs:
            if j.url not in seen:
                seen.add(j.url)
                result.append(j)
        return result
