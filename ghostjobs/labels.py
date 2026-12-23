"""User-facing listing labels. These are NOT the risk score.

Three separate ideas are kept apart on purpose:
  1. listing age     how long the listing has been visible
  2. risk score      how many warning signals it has accumulated (scoring package)
  3. label           the conclusion a visitor reads, from age and the QUALIFYING evidence only

  new                 under 30 days
  recent              30 to 89 days
  old                 90 days or more
  may_not_be_hiring   90 days or more AND qualifying evidence:
                        - one STRONG warning signal, or
                        - at least two INDEPENDENT weak signals (different families; two variations of the
                          same reposting behaviour count once)

A listing under 90 days old is never "may not be hiring", however high its score. One weak signal on
its own (for example the same role listed twice) does not change the age-based label. An old listing does
not prove the company has stopped hiring, so the wording stays a hint.
"""

NEW_BELOW_DAYS = 30
OLD_FROM_DAYS = 90

LABELS = ("new", "recent", "old", "may_not_be_hiring")
LABEL_TEXT = {"new": "New", "recent": "Recent", "old": "Old", "may_not_be_hiring": "May not be hiring"}
BASES = ("age_only", "strong_signal", "independent_weak_signals")


def age_band(age_days: int) -> str:
    """The label from age alone: new, recent or old."""
    if age_days < NEW_BELOW_DAYS:
        return "new"
    if age_days < OLD_FROM_DAYS:
        return "recent"
    return "old"


def decide(age_days: int, signals) -> tuple[str, str]:
    """(label, basis). `signals` are dicts with at least `strength` and `family`; context signals are ignored."""
    band = age_band(age_days)
    if band != "old":
        return band, "age_only"
    warning = [s for s in signals if s["strength"] in ("strong", "weak")]
    if any(s["strength"] == "strong" for s in warning):
        return "may_not_be_hiring", "strong_signal"
    if len({s["family"] for s in warning if s["strength"] == "weak"}) >= 2:
        return "may_not_be_hiring", "independent_weak_signals"
    return "old", "age_only"


def label_for(age_days: int, signals) -> str:
    return decide(age_days, signals)[0]
