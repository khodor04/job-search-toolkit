"""
LinkedIn public job search scraper (no login required).
LinkedIn caps public results at ~60 per query — pagination returns the same cards.
One request per (title, region) is all that's useful.
Extra delay (3s) between requests to avoid triggering bot detection.
"""
import time
from bs4 import BeautifulSoup
from .base import BaseScraper
from models import Job

BASE_URL = "https://www.linkedin.com/jobs/search/"

# LinkedIn location strings that return correct regional results
REGION_LOCATIONS = {
    "UAE":    "United Arab Emirates",
    "NZ":     "New Zealand",
    "Canada": "Canada",
}

INTER_REQUEST_DELAY = 3.5   # LinkedIn is more sensitive than Bayt


class LinkedInScraper(BaseScraper):
    def __init__(self):
        super().__init__("linkedin")

    def scrape(self, title: str) -> list[Job]:
        jobs: list[Job] = []
        for region, location in REGION_LOCATIONS.items():
            found = self._scrape_one(title, region, location)
            jobs.extend(found)
            if found:
                time.sleep(INTER_REQUEST_DELAY)
        return jobs

    def _scrape_one(self, title: str, region: str, location: str) -> list[Job]:
        params = {"keywords": title, "location": location, "start": 0}
        resp = self.get(BASE_URL, params=params)
        if not resp:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select(".base-card")
        jobs = [self._parse_card(card, region) for card in cards]
        return [j for j in jobs if j is not None]

    def _parse_card(self, card, region: str):
        title_el   = card.select_one(".base-search-card__title")
        company_el = card.select_one(".base-search-card__subtitle")
        loc_el     = card.select_one(".job-search-card__location")
        date_el    = card.select_one("time")
        url_el     = card.select_one("a.base-card__full-link")

        if not title_el or not url_el:
            return None

        raw_url = url_el.get("href", "")
        # Strip tracking query params — keep the clean job URL
        clean_url = raw_url.split("?")[0]

        return Job(
            title=title_el.text.strip(),
            company=company_el.text.strip() if company_el else "",
            location=loc_el.text.strip() if loc_el else "",
            date_posted=date_el.get("datetime", "") if date_el else "",
            url=clean_url,
            description="",
            source="linkedin",
        )
