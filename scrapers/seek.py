"""
Seek NZ scraper — uses data-automation attributes from the HTML page.
The API endpoint (chalice-search-api) requires CORS cookies we can't easily replicate,
so we scrape the HTML instead. Seek server-side renders the first page of results
with stable data-automation attributes on every element.
"""
from urllib.parse import urljoin
from models import Job
from config import MAX_PAGES_PER_QUERY
from .base import BaseScraper

SEARCH_URL = "https://www.seek.co.nz/jobs"
JOB_BASE = "https://www.seek.co.nz"


class SeekScraper(BaseScraper):
    def __init__(self):
        super().__init__("Seek")
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-NZ,en-GB;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
        })

    def scrape(self, job_title: str) -> list[Job]:
        jobs = []
        for page in range(1, MAX_PAGES_PER_QUERY + 1):
            params = {
                "keywords": job_title,
                "where": "All New Zealand",
                "page": page,
            }
            resp = self.get(SEARCH_URL, params=params)
            if not resp:
                break

            soup = self.soup(resp.text)
            # Seek marks each job card with data-automation="normalJob" or "premiumJob"
            cards = soup.select(
                '[data-automation="normalJob"], [data-automation="premiumJob"]'
            )
            if not cards:
                print(f"  [Seek] No job cards on page {page} for '{job_title}'")
                break

            print(f"  [Seek] Page {page}: {len(cards)} listings for '{job_title}'")
            for card in cards:
                job = self._parse_card(card)
                if job:
                    jobs.append(job)

        return self._deduplicate(jobs)

    def _parse_card(self, card) -> Job | None:
        try:
            # Every piece of job data is tagged with data-automation
            title_el = card.select_one('[data-automation="jobTitle"]')
            company_el = card.select_one('[data-automation="jobCompany"]')
            location_el = card.select_one('[data-automation="jobLocation"]')
            date_el = card.select_one('[data-automation="jobListingDate"]')
            teaser_el = card.select_one('[data-automation="jobShortDescription"]')
            link_el = card.select_one(
                '[data-automation="job-list-view-job-link"], '
                '[data-automation="job-list-item-link-overlay"]'
            )

            if not title_el:
                return None

            title = title_el.get_text(strip=True)
            company = company_el.get_text(strip=True) if company_el else "Unknown"
            location = location_el.get_text(strip=True) if location_el else "New Zealand"
            date_posted = date_el.get_text(strip=True) if date_el else ""
            description = teaser_el.get_text(strip=True) if teaser_el else ""

            href = link_el.get("href", "") if link_el else ""
            url = href if href.startswith("http") else urljoin(JOB_BASE, href)

            return Job(
                title=title,
                company=company,
                location=location,
                url=url,
                date_posted=date_posted,
                source="seek",
                description=description,
            )
        except Exception as e:
            print(f"  [Seek] Error parsing card: {e}")
            return None

    def _deduplicate(self, jobs: list[Job]) -> list[Job]:
        seen = set()
        result = []
        for j in jobs:
            if j.url not in seen:
                seen.add(j.url)
                result.append(j)
        return result
