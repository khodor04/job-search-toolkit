"""
Contact Finder — extracts unique companies from scraped jobs and generates
LinkedIn search URLs to find hiring managers, HR, and senior leadership.

No paid API required. All URLs are clickable links that open LinkedIn searches
with pre-filled filters. Each search takes ~30 seconds to work through manually.

LinkedIn geo URNs:
  UAE:     104305776
  NZ:      105490917
  Canada:  101174742
"""
import re
from dataclasses import dataclass, field
from typing import List
from urllib.parse import quote_plus
from models import Job


# LinkedIn location URNs for pre-filtered people searches
GEO_URNS = {
    "UAE":    "104305776",
    "NZ":     "105490917",
    "Canada": "101174742",
}

# Source -> region mapping
SOURCE_REGION = {
    "bayt":    "UAE",
    "indeed":  "UAE",
    "seek":    "NZ",
    "jobbank": "Canada",
    # LinkedIn jobs carry a location string — region is derived from that in extract_companies()
    "linkedin": None,
}

# Suffixes to strip when guessing email domains
_CORP_SUFFIXES = re.compile(
    r"\b(LLC|Ltd|Limited|FZE|FZC|FZCO|PJSC|LLC-FZ|Inc|Corp|Co\.|Co$|PLC|"
    r"GmbH|Pty|Sdn|Bhd|Group|Holdings|International|Global|Middle East|"
    r"UAE|Abu Dhabi|Dubai|Sharjah)\b",
    re.IGNORECASE,
)


@dataclass
class Company:
    name: str
    clean_name: str
    region: str
    job_count: int
    job_titles: List[str] = field(default_factory=list)
    sample_url: str = ""
    domain_guess: str = ""

    # LinkedIn search URLs — all pre-filled, just click
    linkedin_company_search: str = ""
    linkedin_hr_search: str = ""
    linkedin_technical_search: str = ""
    linkedin_management_search: str = ""

    # Manual tracking
    contact_status: str = "Not Contacted"
    contact_name: str = ""
    contact_title: str = ""
    contact_linkedin: str = ""
    notes: str = ""

    def to_row(self) -> list:
        return [
            self.name,
            self.region,
            self.job_count,
            "; ".join(self.job_titles[:5]),
            self.sample_url,
            self.domain_guess,
            self.linkedin_company_search,
            self.linkedin_hr_search,
            self.linkedin_technical_search,
            self.linkedin_management_search,
            self.contact_status,
            self.contact_name,
            self.contact_title,
            self.contact_linkedin,
            self.notes,
        ]

    @staticmethod
    def excel_headers() -> list:
        return [
            "Company",
            "Region",
            "Jobs Found",
            "Roles Hiring For",
            "Sample Job Link",
            "Email Domain Guess",
            "LinkedIn: Find Company",
            "LinkedIn: Find HR / Recruiter",
            "LinkedIn: Find Tech Director",
            "LinkedIn: Find CEO / MD",
            "Contact Status",
            "Contact Name",
            "Contact Title",
            "Contact LinkedIn",
            "Notes",
        ]


def _region_from_location(location: str) -> str:
    """Infer region from a LinkedIn location string."""
    loc = location.lower()
    if any(kw in loc for kw in ("united arab emirates", "uae", "dubai", "abu dhabi", "sharjah")):
        return "UAE"
    if any(kw in loc for kw in ("new zealand", "auckland", "wellington", "christchurch")):
        return "NZ"
    if any(kw in loc for kw in ("canada", "ontario", "british columbia", "alberta", "saskatchewan",
                                  "manitoba", "nova scotia", "quebec", "toronto", "vancouver",
                                  "calgary", "edmonton", "montreal", "ottawa", "winnipeg",
                                  "hamilton", "halifax", "saskatoon", "regina")):
        return "Canada"
    return "Unknown"


def extract_companies(jobs: List[Job]) -> List[Company]:
    """Group jobs by company, deduplicate, and build Company objects with LinkedIn search URLs."""
    # Key: (normalized company name, region) -> Company
    company_map: dict[tuple, Company] = {}

    for job in jobs:
        if not job.company or job.company.lower() in ("unknown", ""):
            continue

        mapped = SOURCE_REGION.get(job.source)
        if mapped is None:
            # LinkedIn — infer region from the location string
            region = _region_from_location(job.location)
        else:
            region = mapped
        key = (_normalize(job.company), region)

        if key not in company_map:
            clean = _clean_name(job.company)
            domain = _guess_domain(job.company)
            co = Company(
                name=job.company,
                clean_name=clean,
                region=region,
                job_count=0,
                sample_url=job.url,
                domain_guess=domain,
            )
            co.linkedin_company_search = _li_company_url(job.company)
            co.linkedin_hr_search = _li_people_url(
                job.company, "HR Manager Talent Acquisition Recruiter", region
            )
            co.linkedin_technical_search = _li_people_url(
                job.company, "Technical Director Head of Security ELV Director", region
            )
            co.linkedin_management_search = _li_people_url(
                job.company, "CEO Managing Director General Manager", region
            )
            company_map[key] = co

        co = company_map[key]
        co.job_count += 1
        # Keep up to 8 unique titles
        if job.title not in co.job_titles and len(co.job_titles) < 8:
            co.job_titles.append(job.title)

    companies = list(company_map.values())
    # Sort: most jobs first, then alphabetically
    companies.sort(key=lambda c: (-c.job_count, c.name.lower()))
    return companies


def print_summary(companies: List[Company]):
    by_region: dict[str, list] = {}
    for co in companies:
        by_region.setdefault(co.region, []).append(co)

    print(f"\n{'='*55}")
    print(f"  COMPANIES HIRING FOR YOUR ROLES")
    print(f"{'='*55}")
    for region, cos in sorted(by_region.items()):
        print(f"\n  {region}: {len(cos)} companies")
        for co in cos[:10]:
            print(f"    {co.job_count:2d}x  {co.name}")
        if len(cos) > 10:
            print(f"         ... and {len(cos) - 10} more")
    print(f"\n  TOTAL: {len(companies)} unique companies across all regions")
    print(f"{'='*55}\n")


# ── Helpers ──────────────────────────────────────────────────────────────────

def _normalize(name: str) -> str:
    """Lowercase, strip punctuation — used as dedup key."""
    return re.sub(r"[^\w\s]", "", name).lower().strip()


def _clean_name(name: str) -> str:
    """Remove corporate suffixes for URL/search use."""
    clean = _CORP_SUFFIXES.sub("", name)
    clean = re.sub(r"\s+", " ", clean).strip(" ,.-")
    return clean


def _guess_domain(company_name: str) -> str:
    """Guess the most likely email domain for a company."""
    clean = _clean_name(company_name)
    # Lowercase, remove spaces and special chars
    slug = re.sub(r"[^\w]", "", clean).lower()
    if not slug:
        return ""
    return f"{slug}.com"


def _li_company_url(company: str) -> str:
    q = quote_plus(company)
    return f"https://www.linkedin.com/search/results/companies/?keywords={q}"


def _li_people_url(company: str, roles: str, region: str) -> str:
    geo = GEO_URNS.get(region, "")
    query = quote_plus(f"{roles} {company}")
    geo_param = f"&geoUrn=urn%3Ali%3Ageo%3A{geo}" if geo else ""
    return (
        f"https://www.linkedin.com/search/results/people/"
        f"?keywords={query}{geo_param}"
    )
