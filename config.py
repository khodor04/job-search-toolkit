from dotenv import load_dotenv
import os
from user_profile import TARGET_ROLES, RESUME_PDF

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = "claude-sonnet-4-6"

JOB_TITLES = TARGET_ROLES

# Enable/disable individual scrapers
SCRAPERS = {
    "bayt":     False,  # UAE — rate-limits after 2-3 queries, only 1 relevant job kept
    "seek":     True,   # New Zealand — working
    "jobbank":  True,   # Canada — government job board, no bot protection
    "linkedin": True,   # UAE + NZ + Canada — public search, no login, ~60 results/query
    # Disabled (hard 403 blocks on all tested URLs):
    "gulftalent": False,
    "indeed":     False,
}

# Canadian cities to search (English-speaking provinces)
CANADA_CITIES = [
    "Toronto, Ontario",
    "Vancouver, British Columbia",
    "Calgary, Alberta",
    "Edmonton, Alberta",
    "Saskatoon, Saskatchewan",
    "Regina, Saskatchewan",
    "Ottawa, Ontario",
    "Winnipeg, Manitoba",
    "Halifax, Nova Scotia",
]

COMPANIES_EXCEL_FILE = "output/companies.xlsx"

MAX_PAGES_PER_QUERY = 3          # pages to scrape per job title per site
REQUEST_DELAY_SECONDS = 1.5      # polite delay between HTTP requests
DESCRIPTION_FETCH_DELAY = 1.0    # delay when fetching individual job pages

OUTPUT_DIR = "output"
COVER_LETTERS_DIR = "cover_letters"
JOBS_EXCEL_FILE = "output/jobs.xlsx"
RESUME_PDF = RESUME_PDF

# HTTP headers to mimic Chrome on Windows — full set required for Cloudflare-protected sites
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Cache-Control": "max-age=0",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Ch-Ua": '"Chromium";v="125", "Not.A/Brand";v="24"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}
