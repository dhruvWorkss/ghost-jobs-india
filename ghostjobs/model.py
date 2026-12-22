"""One normalized job record, plus the small helpers every provider shares."""
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class Job:
    source: str            # greenhouse | lever | ashby
    company: str           # the board token, e.g. "razorpaysoftwareprivatelimited"
    job_id: str
    title: str
    locations: tuple = field(default_factory=tuple)
    department: str = ""
    published_at: str | None = None   # ISO UTC, e.g. 2026-12-15T16:14:49Z
    url: str = ""

    @property
    def key(self) -> str:
        return f"{self.source}:{self.company}:{self.job_id}"


def to_utc_iso(value) -> str | None:
    """Turn an ISO string or a millisecond timestamp into 'YYYY-MM-DDTHH:MM:SSZ' (UTC)."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        moment = datetime.fromtimestamp(value / 1000, timezone.utc)
    else:
        moment = datetime.fromisoformat(str(value))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_INDIA = re.compile(
    r"\bindia\b|\b(bengaluru|bangalore|hyderabad|pune|mumbai|bombay|new delhi|delhi|gurgaon|gurugram|"
    r"noida|chennai|madras|kolkata|calcutta|ahmedabad|kochi|cochin|jaipur|chandigarh|indore|coimbatore|"
    r"thiruvananthapuram|trivandrum|nagpur|lucknow|bhubaneswar|vadodara|surat|mysuru|mysore|mohali)\b",
    re.IGNORECASE,
)


def is_india(locations) -> bool:
    """True if any location text mentions India or a major Indian city ("Indiana" does not count)."""
    return any(_INDIA.search(loc or "") for loc in locations)


_SENIOR = re.compile(r"\b(senior|sr\.?|staff|principal|lead|manager|director|head|vp|architect|chief)\b", re.I)
_EARLY = re.compile(
    r"\b(intern|internship|graduate|fresher|entry[- ]level|junior|jr\.?|trainee|apprentice|new grad|"
    r"early career|campus|associate|sde[- ]?1|sde[- ]?i|(engineer|developer|analyst|scientist)\s+(i|1)|"
    r"software engineer\s*(i|1))\b", re.I)


def is_early_career(title: str) -> bool:
    """Roles a 0-1 year candidate could plausibly apply to, judged from the title only."""
    return bool(_EARLY.search(title or "")) and not _SENIOR.search(title or "")
