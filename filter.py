"""
Post-scrape relevance filter.

Job boards do full-text search, so "security systems project manager" returns
furniture sales, hospitality, retail, etc. This filter keeps only jobs where
the title contains at least one domain keyword.

If the title is generic (e.g. "Project Manager"), the description is checked
as a fallback — keeps the job only if the description also looks domain-relevant.
"""
import re
from models import Job

# Keywords that indicate a job is in our target domain.
# A job passes if its TITLE contains at least one of these.
DOMAIN_TITLE_KEYWORDS = [
    "elv", "cctv", "surveillance", "security", "access control",
    "fire alarm", "fire detection", "fire suppression", "fire safety",
    "low voltage", "ict", "bms", "building management",
    "audio visual", "av system", "audio-visual",
    "structured cabling", "physical protection", "intrusion",
    "pa system", "intercom", "ip camera", "video management",
    "telecommunications", "telecom", "data center", "data centre",
    "it infrastructure", "network infrastructure", "systems integration",
    "presales", "pre-sales", "solutions architect",
]

# If the title is generic, the description must contain at least one of these.
DOMAIN_DESCRIPTION_KEYWORDS = DOMAIN_TITLE_KEYWORDS + [
    "cctv", "access control", "ip camera", "intrusion detection",
    "hikvision", "axis", "genetec", "lenel", "honeywell", "bosch security",
    "gallagher", "pacom", "milestone", "dahua", "flir", "avigilon",
    "low voltage contractor", "security integrator", "security systems integrator",
    "elv contractor", "elv systems", "elv engineer",
]

# Titles that are clearly irrelevant regardless of description keywords.
# If any of these appear in the job title, the job is always dropped.
BLOCKLIST_TITLE_KEYWORDS = [
    "furniture", "retail", "hospitality", "food", "restaurant", "chef",
    "barista", "housekeeper", "cleaner", "driver", "delivery driver",
    "outdoor sales", "door to door", "real estate agent", "insurance agent",
    "nurse", "doctor", "pharmacist", "dentist", "physiotherap",
    "teacher", "tutor", "childcare", "nanny",
    "accountant", "bookkeeper", "receptionist", "cashier",
    "warehouse", "forklift", "logistics coordinator",
    "hair stylist", "beauty therapist", "massage",
]

# Generic title words that appear in our searches but alone don't indicate domain fit.
# If a title contains ONLY these words (no domain keyword), we check the description.
_GENERIC_JOB_WORDS = re.compile(
    r"\b(senior|junior|lead|principal|manager|engineer|consultant|director|"
    r"specialist|analyst|coordinator|officer|executive|advisor|associate|"
    r"project|technical|technology|solutions|service|delivery|account|"
    r"integration|head of|vp|vice president)\b",
    re.IGNORECASE,
)


def _contains_any(text: str, keywords: list[str]) -> bool:
    t = text.lower()
    return any(kw in t for kw in keywords)


def is_relevant(job: Job) -> bool:
    title = job.title.lower()
    desc = (job.description or "").lower()

    # Hard blocklist — drop immediately
    if _contains_any(title, BLOCKLIST_TITLE_KEYWORDS):
        return False

    # Title contains a domain keyword — keep
    if _contains_any(title, DOMAIN_TITLE_KEYWORDS):
        return True

    # Title is generic (only common job words) — check description
    title_no_generics = _GENERIC_JOB_WORDS.sub("", title).strip()
    if not title_no_generics:
        # Pure generic title: "Senior Project Manager", "Technical Consultant", etc.
        # Keep only if description is domain-relevant
        return _contains_any(desc, DOMAIN_DESCRIPTION_KEYWORDS)

    # Title has non-generic words that aren't domain keywords — drop
    return False


def filter_jobs(jobs: list[Job]) -> tuple[list[Job], int]:
    """Return (relevant_jobs, dropped_count)."""
    relevant = [j for j in jobs if is_relevant(j)]
    return relevant, len(jobs) - len(relevant)
