import time
import warnings
import requests
from bs4 import BeautifulSoup
from config import HEADERS, REQUEST_DELAY_SECONDS

# Suppress the InsecureRequestWarning that fires when verify=False is used.
# This scraper runs locally on your own machine — no sensitive data is sent.
warnings.filterwarnings("ignore", message="Unverified HTTPS request")


class BaseScraper:
    def __init__(self, name: str):
        self.name = name
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.session.verify = False  # bypasses SSL cert errors on Windows / proxy setups

    def get(self, url: str, params: dict = None) -> requests.Response | None:
        try:
            resp = self.session.get(url, params=params, timeout=15)
            resp.raise_for_status()
            time.sleep(REQUEST_DELAY_SECONDS)
            return resp
        except requests.RequestException as e:
            print(f"  [{self.name}] Request failed for {url}: {e}")
            return None

    def get_json(self, url: str, params: dict = None) -> dict | None:
        try:
            resp = self.session.get(url, params=params, timeout=15)
            resp.raise_for_status()
            time.sleep(REQUEST_DELAY_SECONDS)
            return resp.json()
        except Exception as e:
            print(f"  [{self.name}] JSON request failed for {url}: {e}")
            return None

    def soup(self, html: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def scrape(self, job_title: str) -> list:
        raise NotImplementedError
