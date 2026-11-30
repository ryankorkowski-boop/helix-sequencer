import pytest
from tools.score_singer_consistency import operating_points, summarize


def test_threshold_cannot_split_a_tie():
    points = operating_points([.8], [.8])
    assert min(x["independent_vetoed"] + x["duplicates_missed"] for x in points) == 1


def test_perfect_diagnostic_order_is_possible():
    points = operating_points([.4, .6], [.8, .9])
    assert any(x["independent_vetoed"] == x["duplicates_missed"] == 0 for x in points)


def test_invalid_cosine_rejected():
    with pytest.raises(ValueError):
        operating_points([float("nan")], [.9])


def observation(digest="h", cosine=None, bins=None):
    return {"input_estimate_sha256": digest, "centroid_cos": cosine, "both_active_bins": bins or []}


def test_missing_evidence_not_counted_as_correct_absence():
    cases = {"cases": [{"group": "x", "name": "a", "set": "held_out",
                         "label": "duplicate", "output_sha256": "h"}]}
    r = summarize(cases, {"x": {"a": observation(bins=[1])}})
    assert r["cases"][0]["raw_dual_bins"] == 1
    assert r["sets"]["held_out"]["duplicate_supported"] == 0
    assert r["sets"]["held_out"]["inactive_or_insufficient_cases"] == 1
    assert r["sets"]["held_out"]["any_perfect_threshold"] is None


@pytest.mark.parametrize("item", [observation(digest="not-h"), observation(bins=[60]), observation(bins=[2, 2])])
def test_wrong_hash_or_clock_rejected(item):
    cases = {"cases": [{"group": "x", "name": "a", "set": "development",
                         "label": "role_only", "output_sha256": "h"}]}
    with pytest.raises(ValueError):
        summarize(cases, {"x": {"a": item}})
