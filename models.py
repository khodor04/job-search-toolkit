from dataclasses import dataclass, field
from typing import List


@dataclass
class Job:
    title: str
    company: str
    location: str
    url: str
    date_posted: str
    source: str                          # bayt | gulftalent | seek
    description: str = ""

    # Populated by tailor.py
    match_score: int = 0
    match_reasons: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)
    ats_keywords: List[str] = field(default_factory=list)
    tailored_summary: str = ""
    cover_letter_file: str = ""          # path to saved .txt file
    tailored: bool = False

    def to_row(self) -> list:
        """Flat list for writing to Excel."""
        return [
            self.title,
            self.company,
            self.location,
            self.source.upper(),
            self.date_posted,
            self.url,
            self.match_score if self.tailored else "",
            "; ".join(self.ats_keywords),
            "; ".join(self.match_reasons),
            "; ".join(self.gaps),
            self.tailored_summary,
            self.cover_letter_file,
        ]

    @staticmethod
    def excel_headers() -> list:
        return [
            "Job Title",
            "Company",
            "Location",
            "Source",
            "Date Posted",
            "URL",
            "Match Score",
            "ATS Keywords",
            "Why It Fits",
            "Gaps",
            "Tailored Summary",
            "Cover Letter File",
        ]
