"""User-facing listing labels. These are NOT the risk score.

Three separate ideas are kept apart on purpose:
  1. listing age        how many days the listing has been visible
  2. risk score/level   what scoring.py computes from several signals
  3. label              what a visitor reads; derived here from age and the extra signals only

  new                 under 30 days
  recent              30 to 89 days
  old                 90 days or more
  may_not_be_hiring   90 days or more AND at least one additional warning signal

"Additional warning signal" means a signal other than age: an evergreen title, a reposted role,
the same role listed several times, or a listing that vanished and came back. A young listing is
never "may not be hiring", however many other signals it shows. An old listing does not prove the
company has stopped hiring, so the wording stays a hint.
"""

NEW_BELOW_DAYS = 30
OLD_FROM_DAYS = 90

LABELS = ("new", "recent", "old", "may_not_be_hiring")
LABEL_TEXT = {"new": "New", "recent": "Recent", "old": "Old", "may_not_be_hiring": "May not be hiring"}


def age_band(age_days: int) -> str:
    """The label from age alone: new, recent or old."""
    if age_days < NEW_BELOW_DAYS:
        return "new"
    if age_days < OLD_FROM_DAYS:
        return "recent"
    return "old"


def label_for(age_days: int, signal_keys) -> str:
    """The label a visitor sees. `signal_keys` lists the additional (non-age) signals found."""
    band = age_band(age_days)
    return "may_not_be_hiring" if band == "old" and signal_keys else band
