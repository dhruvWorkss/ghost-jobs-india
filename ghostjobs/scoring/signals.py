"""Individual warning signals. Each one explains itself: points, strength, family and evidence.

strength  "context"  listing age. It adds to the score but is not a warning signal on its own.
          "strong"   direct evidence the listing is not a normal open role (an evergreen/talent-pool title,
                     or a role reposted repeatedly). One strong signal is enough for the "may not be hiring" label.
          "weak"     suggestive only (the same role listed twice, a listing that vanished and came back).
                     It takes two INDEPENDENT weak signals to support the label.
family    signals about the same behaviour share a family and count once when judging independence.
          wording            the title itself says it is a talent pool or general application
          repost_behavior    the role keeps closing and reopening (reposted, vanished-and-came-back)
          parallel_listings  the same title and place is listed several times at once
"""
import re
from dataclasses import asdict, dataclass

EVERGREEN = re.compile(
    r"talent (community|network|pool|pipeline)|future (opportunit|opening|role)|general application|"
    r"open application|expression of interest|join our (talent|network|team of)|evergreen|"
    r"don'?t see (a|the) (role|position)", re.I)


@dataclass(frozen=True)
class Signal:
    key: str
    family: str
    strength: str      # context | strong | weak
    points: int
    evidence: str

    def as_dict(self) -> dict:
        return asdict(self)


def age_signal(age: int, published: str, cfg) -> Signal | None:
    for limit, pts in cfg.age_points:
        if age >= limit:
            return Signal("listing_age", "age", "context", pts, f"Published {published[:10]}, listed {age} days ago.")
    return None


def evergreen_signal(title: str, cfg) -> Signal | None:
    m = EVERGREEN.search(title or "")
    if not m:
        return None
    return Signal("evergreen_title", "wording", "strong", cfg.evergreen_points,
                  f'The title contains "{m.group(0)}", wording used for talent pools rather than a specific opening.')


def repost_signal(closed_earlier: list, cfg) -> Signal | None:
    """closed_earlier: records of identical postings that were published earlier and have since closed."""
    if not closed_earlier:
        return None
    n = len(closed_earlier)
    last = max(r["gone_on"] for r in closed_earlier)
    strength = "strong" if n >= cfg.repost_strong_min_prior else "weak"
    return Signal("reposted", "repost_behavior", strength, cfg.reposted_points,
                  f"{n} earlier identical posting{'s' if n != 1 else ''} closed (most recently {last}) and this one is newer.")


def duplicate_signal(open_siblings: int, cfg) -> Signal | None:
    if not open_siblings:
        return None
    return Signal("duplicate_listing", "parallel_listings", "weak", cfg.duplicate_points,
                  f"The same title and location is listed {open_siblings + 1} times at once.")


def reappeared_signal(times: int, cfg) -> Signal | None:
    if times <= 0:
        return None
    return Signal("reappeared", "repost_behavior", "weak", cfg.reappeared_points,
                  f"The listing vanished from the company page and came back {times} time{'s' if times != 1 else ''}.")
