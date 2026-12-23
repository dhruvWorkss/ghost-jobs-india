from ghostjobs.labels import BASES, LABELS, LABEL_TEXT, age_band, decide, label_for
from ghostjobs.scoring import score_all

from tests.test_scoring import rec

STRONG = {"key": "evergreen_title", "family": "wording", "strength": "strong"}
DUP = {"key": "duplicate_listing", "family": "parallel_listings", "strength": "weak"}
REAPPEARED = {"key": "reappeared", "family": "repost_behavior", "strength": "weak"}
WEAK_REPOST = {"key": "reposted", "family": "repost_behavior", "strength": "weak"}
AGE = {"key": "listing_age", "family": "age", "strength": "context"}


def test_age_bands_at_the_boundaries():
    assert [age_band(a) for a in (0, 29, 30, 89, 90, 1000)] == ["new", "new", "recent", "recent", "old", "old"]


def test_old_listing_with_no_signals_keeps_its_age_label():
    assert decide(200, [AGE]) == ("old", "age_only")


def test_one_strong_signal_is_enough_when_90_days_old():
    assert decide(120, [AGE, STRONG]) == ("may_not_be_hiring", "strong_signal")


def test_one_weak_signal_alone_is_not_enough():
    assert decide(120, [AGE, DUP]) == ("old", "age_only")          # the policy: a lone duplicate stays "Old"
    assert decide(120, [AGE, REAPPEARED]) == ("old", "age_only")


def test_two_independent_weak_signals_are_enough():
    assert decide(120, [AGE, DUP, REAPPEARED]) == ("may_not_be_hiring", "independent_weak_signals")


def test_two_weak_signals_from_the_same_family_count_once():
    """A weak repost and 'vanished and came back' are the same reposting behaviour."""
    assert decide(120, [AGE, WEAK_REPOST, REAPPEARED]) == ("old", "age_only")


def test_context_signals_never_count_as_warnings():
    assert decide(300, [AGE, AGE]) == ("old", "age_only")


def test_a_listing_under_90_days_is_never_may_not_be_hiring():
    assert decide(20, [STRONG, DUP, REAPPEARED]) == ("new", "age_only")
    assert decide(89, [STRONG]) == ("recent", "age_only")
    assert decide(90, [STRONG])[0] == "may_not_be_hiring"


def test_young_listing_with_a_risk_score_of_50_is_still_new():
    """evergreen (+30) plus reposted (+20) reaches score 50 at any age, but the label follows age."""
    young = rec("1", title="Talent community", published="2026-12-18T00:00:00Z")
    earlier = rec("0", title="Talent community", published="2026-11-01T00:00:00Z", gone="2026-12-10")
    r = {x["job_id"]: x for x in score_all({x["key"]: x for x in (young, earlier)}, "2026-12-20")}["1"]
    assert r["score"] == 50 and r["risk"] == "high"
    assert label_for(r["age_days"], r["signals"]) == "new"


def test_label_is_separate_from_risk_level():
    r = score_all({x["key"]: x for x in [rec("1", published="2026-01-01T00:00:00Z")]}, "2026-12-20")[0]
    assert r["risk"] == "medium" and r["signal_keys"] == []
    assert label_for(r["age_days"], r["signals"]) == "old"


def test_every_label_has_display_text_and_every_basis_is_listed():
    assert set(LABELS) == set(LABEL_TEXT) and LABEL_TEXT["may_not_be_hiring"] == "May not be hiring"
    assert set(BASES) == {"age_only", "strong_signal", "independent_weak_signals"}
