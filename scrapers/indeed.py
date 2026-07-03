"""
Indeed UAE scraper — HTML search results.
Indeed renders job cards server-side with stable data-testid attributes.
"""
from urllib.parse import urljoin
from models import Job
from config import MAX_PAGES_PER_QUERY
from .base import BaseScraper

SEARCH_URL = "https://ae.indeed.com/jobs"
BASE_URL = "https://ae.indeed.com"
RESULTS_PER_PAGE = 15


class IndeedScraper(BaseScraper):
    def __init__(self):
        super().__init__("Indeed")
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })

    def scrape(self, job_title: str) -> list[Job]:
        jobs = []
        for page in range(MAX_PAGES_PER_QUERY):
            params = {
                "q": job_title,
                "l": "United Arab Emirates",
                "start": page * RESULTS_PER_PAGE,
                "sort": "date",
            }
            resp = self.get(SEARCH_URL, params=params)
            if not resp:
                break

            soup = self.soup(resp.text)
            cards = self._find_cards(soup)
            if not cards:
                print(f"  [Indeed] No cards on page {page + 1} for '{job_title}'")
                break

            print(f"  [Indeed] Page {page + 1}: {len(cards)} listings for '{job_title}'")
            for card in cards:
                job = self._parse_card(card)
                if job:
                    jobs.append(job)

        return self._deduplicate(jobs)

    def _find_cards(self, soup) -> list:
        # Indeed uses data-testid="slider_item" or class "job_seen_beacon"
        cards = soup.find_all(attrs={"data-testid": "slider_item"})
        if not cards:
            cards = soup.select(".job_seen_beacon, .jobsearch-ResultsList > li")
        if not cards:
            cards = soup.find_all("li", class_=lambda c: c and "result" in c.lower())
        return cards

    def _parse_card(self, card) -> Job | None:
        try:
            # Title — data-testid="jobTitle" span inside an <a>
            title_el = card.find(attrs={"data-testid": "jobTitle"})
            if not title_el:
                title_el = card.select_one("h2.jobTitle a, .jcs-JobTitle a")
            if not title_el:
                return None

            title = title_el.get_text(strip=True)

            # URL
            link = card.select_one("h2 a, .jcs-JobTitle a, [data-testid='jobTitle'] a")
            href = link.get("href", "") if link else ""
            url = href if href.startswith("http") else urljoin(BASE_URL, href)

            # Company
            company_el = card.find(attrs={"data-testid": "company-name"})
            if not company_el:
                company_el = card.select_one(".companyName, [class*='company']")
            company = company_el.get_text(strip=True) if company_el else "Unknown"

            # Location
            loc_el = card.find(attrs={"data-testid": "text-location"})
            if not loc_el:
                loc_el = card.select_one(".companyLocation, [class*='location']")
            location = loc_el.get_text(strip=True) if loc_el else "UAE"

            # Date
            date_el = card.find(attrs={"data-testid": "myJobsStateDate"})
            if not date_el:
                date_el = card.select_one(".date, [class*='date']")
            date_posted = date_el.get_text(strip=True) if date_el else ""

            # Snippet as description
            snippet_el = card.find(attrs={"data-testid": "jobDescriptionText"})
            if not snippet_el:
                snippet_el = card.select_one(".job-snippet, [class*='snippet']")
            description = snippet_el.get_text(separator=" ", strip=True) if snippet_el else ""

            return Job(
                title=title,
                company=company,
                location=location,
                url=url,
                date_posted=date_posted,
                source="indeed",
                description=description,
            )
        except Exception as e:
            print(f"  [Indeed] Error parsing card: {e}")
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
        resp = self.get(SEARCH_URL, params={"q": job_title, "l": "United Arab Emirates"})
        if resp:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(resp.text)
            soup = self.soup(resp.text)
            all_classes = set()
            for tag in soup.find_all(class_=True):
                all_classes.update(tag.get("class", []))
            job_classes = sorted(c for c in all_classes if any(
                kw in c.lower() for kw in ["job", "result", "card", "listing"]
            ))
            print(f"  [Indeed] {resp.status_code} | {len(resp.text)} chars | Classes: {job_classes[:10]}")
            print(f"  Saved to {filepath}")
