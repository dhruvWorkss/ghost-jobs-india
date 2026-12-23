from ghostjobs.labels import LABELS, LABEL_TEXT, age_band, label_for
from ghostjobs.scoring import score_all

from tests.test_scoring import rec


def test_age_bands_at_the_boundaries():
    assert [age_band(a) for a in (0, 29, 30, 89, 90, 1000)] == ["new", "new", "recent", "recent", "old", "old"]


def test_old_listing_without_extra_signals_is_just_old():
    assert label_for(200, []) == "old"


def test_may_not_be_hiring_needs_age_90_AND_an_extra_signal():
    assert label_for(90, ["duplicate_listing"]) == "may_not_be_hiring"
    assert label_for(89, ["duplicate_listing"]) == "recent"        # one day short of 90
    assert label_for(400, ["reposted", "evergreen_title"]) == "may_not_be_hiring"


def test_young_listing_is_never_may_not_be_hiring_even_with_a_score_of_50():
    """The old bug: evergreen (+30) plus reposted (+20) reaches score 50 at any age."""
    young = rec("1", title="Talent community", published="2026-12-18T00:00:00Z")
    earlier = rec("0", title="Talent community", published="2026-11-01T00:00:00Z", gone="2026-12-10")
    out = {r["job_id"]: r for r in score_all({r["key"]: r for r in (young, earlier)}, "2026-12-20")}
    r = out["1"]
    assert r["score"] == 50 and r["risk"] == "high"                      # the risk score is unchanged
    assert set(r["signal_keys"]) == {"evergreen_title", "reposted"}
    assert label_for(r["age_days"], r["signal_keys"]) == "new"            # but the label is honest about age


def test_label_is_separate_from_risk_level():
    """A very old job with no other signal can be medium risk and still carry the plain label 'old'."""
    r = score_all({x["key"]: x for x in [rec("1", published="2026-01-01T00:00:00Z")]}, "2026-12-20")[0]
    assert r["risk"] == "medium" and r["signal_keys"] == []
    assert label_for(r["age_days"], r["signal_keys"]) == "old"


def test_scoring_output_keeps_its_existing_fields():
    r = score_all({x["key"]: x for x in [rec("1")]}, "2026-12-20")[0]
    assert {"score", "risk", "reasons", "age_days", "key", "title"} <= set(r)


def test_every_label_has_display_text():
    assert set(LABELS) == set(LABEL_TEXT) and LABEL_TEXT["may_not_be_hiring"] == "May not be hiring"
