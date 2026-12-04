from tools.drummer_reference_review import _pairs, main, score

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stderr
from io import StringIO


def raw(ms, family, source=None, reason=None, decision="pending"):
    return {"timestamp": ms / 1000, "drum_family": family, "source_onset_index": source,
            "rejection_reason": reason, "scheduler_decision": decision}


def event(ms, family, source=None, scheduled=True):
    return {"timestamp": ms / 1000, "type": family, "source_onset_index": source,
            "physical_component": family if scheduled else None, "scheduled": scheduled}


def export(raws, events):
    analysis = {} if raws is None else {"onset_audit": raws, "onset_candidate_count": len(raws)}
    return {"analysis": analysis, "event_audit": events}


def by_ms(report):
    return {hit["reference_ms"]: hit for hit in report["hits"]}


def review(refs):
    return {"hits": [{"timestamp_ms": ms, "family": family} for ms, family in refs]}


class DrummerReferenceReviewTests(unittest.TestCase):
    def test_raw_reject_mapper_reject_missing_and_scheduled_are_distinct(self):
        out = by_ms(score(export(
            [raw(110, "snare", 1, "harmonic_dominated", "not_submitted"),
             raw(300, "snare", 2, decision="merge_or_clutter_suppressed"),
             raw(505, "hihat", 3),
             raw(700, "drum_bus", 4, "ambiguous_bus"),
             raw(901, "snare", 5),
             raw(1098, "snare", 6)],
            [event(300, "snare", 2, False), event(505, "hihat", 3), event(1110, "snare", 6)],
        ), review([(n, "snare") for n in [100, 300, 500, 700, 900, 1100, 1300]]), tolerance_ms=30))
        assert out[100]["status"] == "rejected_before_render"
        assert out[100]["candidate"]["rejection_reason"] == "harmonic_dominated"
        assert out[100]["candidate"]["evidence"] == "raw_only"
        assert out[300]["status"] == "rejected_before_render"
        assert out[300]["candidate"]["rejection_reason"] == "merge_or_clutter_suppressed"
        assert out[500]["status"] == "detected_wrong_family"
        assert out[500]["candidate"]["family"] == "hihat"
        assert out[700]["status"] == "rejected_before_render"
        assert out[700]["candidate"]["rejection_reason"] == "ambiguous_bus"
        assert out[900]["status"] == "detected_disposition_unknown"
        assert out[1100]["status"] == "scheduled_not_native_verified"
        assert out[1100]["candidate"]["raw_timestamp_ms"] == 1098
        assert out[1100]["candidate"]["timestamp_ms"] == 1110
        assert out[1300]["status"] == "no_onset_detected"

    def test_wrong_family_does_not_steal_another_reference_hit(self):
        out = score(export([raw(105, "hihat", 1)], [event(105, "hihat", 1)]),
                    review([(100, "snare"), (110, "hihat")]), tolerance_ms=10)
        missing, hihat = out["hits"]
        assert missing["status"] == "nearby_onset_already_matched"
        assert missing["nearby_claimed_candidates"][0]["matched_reference"] == {
            "family": "hihat", "timestamp_ms": 110}
        assert hihat["status"] == "scheduled_not_native_verified"

    def test_provisional_classification_is_not_a_typed_match(self):
        candidate = {**raw(99, "drum_bus", 1), "provisional_family": "snare"}
        blocked = {**raw(500, "drum_bus", 2, "low_confidence"), "provisional_family": "snare"}
        out = by_ms(score(export([candidate, blocked], []),
                          review([(100, "snare"), (500, "snare")])))
        assert out[100]["status"] == "detected_unclassified"
        assert out[100]["candidate"]["provisional_family"] == "snare"
        assert out[500]["status"] == "rejected_before_render"
        assert out[500]["candidate"]["rejection_reason"] == "low_confidence"

    def test_conflicting_same_source_is_not_counted_as_two_cues(self):
        refs = review([(100, "snare"), (101, "snare")])
        out = by_ms(score(export([raw(100, "snare", 7, "gate")],
                                 [event(100, "snare", 7)]), refs))
        assert out[100]["status"] == "conflicting_audit"
        assert out[100]["candidate"]["rejection_reason"] == "gate"
        assert out[101]["status"] == "nearby_onset_already_matched"

    def test_delayed_mapper_does_not_hide_an_on_time_detection(self):
        staged = export([raw(100, "snare", 1)], [event(250, "snare", 1)])
        evidence = {"proof_level": "decoded_native_video", "coverage_ms": [0, 500],
                    "families": {"snare": [260]}}
        hit = score(staged, review([(100, "snare")]), native=evidence,
                    tolerance_ms=20)["hits"][0]
        assert hit["status"] == "native_lit"
        assert hit["candidate"]["offset_ms"] == 0
        assert hit["scheduled_within_reference_tolerance"] is False
        assert hit["native_within_reference_tolerance"] is False

    def test_one_to_one_match_maximizes_count_before_local_distance(self):
        # Choosing the nearest first cue would discard the first reference.
        assert _pairs([100, 107], [93, 103], 7) == [(0, 0), (1, 1)]
        assert _pairs([100, 107], [103], 7) == [(0, 0)]

    def test_native_evidence_proof_level_and_coverage_with_an_unrelated_native_cue(self):
        out = by_ms(score(export(
            [], [event(100, "snare"), event(113, "snare"), event(300, "kick"),
                 event(500, "hihat"), event(595, "snare"), event(200, "snare")]),
            review([(100, "snare"), (200, "snare"), (300, "kick"),
                    (500, "hihat"), (595, "snare")]), tolerance_ms=15,
            native={"proof_level": "decoded_native_fseq", "coverage_ms": [0, 600],
                    "families": {"snare": [112, 204], "kick": []}}))
        assert out[100]["status"] == "native_onset_missing"
        assert out[200]["status"] == "native_lit"
        assert out[200]["native_onset_ms"] == 204
        assert out[300]["status"] == "native_onset_missing"
        assert out[500]["status"] == "scheduled_not_native_verified"
        assert out[595]["status"] == "scheduled_not_native_verified"

    def test_no_onset_is_not_claimed_on_partial_audit(self):
        refs = review([(100, "snare")])
        assert score(export(None, []), refs)["hits"][0]["status"] == "onset_audit_incomplete"
        partial = export([], [])
        partial["analysis"]["onset_candidate_count"] = 1
        assert score(partial, refs)["hits"][0]["status"] == "onset_audit_incomplete"

    def test_mapper_only_not_misattributed_as_raw_onset(self):
        out = by_ms(score(export([raw(100, "snare", 1)], [event(100, "snare", 2)]),
                          review([(103, "snare")]), tolerance_ms=5))
        assert out[103]["candidate"]["source_onset_index"] in (1, 2)
        assert out[103]["candidate"]["evidence"] != "raw_and_mapper"
        out = by_ms(score(export(None, [event(100, "snare")]), review([(100, "snare")])))
        assert out[100]["candidate"]["evidence"] == "mapper_only"
        assert out[100]["status"] == "scheduled_not_native_verified"

    def test_prior_score_uses_reference_only_and_unverified_native_is_invalid(self):
        report = {"families": {"snare": {"reference_ms": [100], "audio_cues_ms": [100]}}}
        out = score(export([], []), report)
        assert out["hits"][0]["status"] == "no_onset_detected"
        with self.assertRaisesRegex(ValueError, "decoded native"):
            score(export([], []), report, native={"proof_level": "xsq"})

    def test_cli_reads_independent_documents_and_leaves_inputs_unchanged(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp_path = Path(tmp.name)
        paths = [tmp_path / name for name in ("export.json", "heldout.json", "receipt.json")]
        docs = [export([raw(100, "snare")], [event(100, "snare")]),
                review([(100, "snare")])]
        for path, doc in zip(paths, docs):
            path.write_text(json.dumps(doc))
        main([str(paths[0]), str(paths[1]), "--output", str(paths[2])])
        for path, doc in zip(paths, docs):
            assert json.loads(path.read_text()) == doc
        assert json.loads(paths[2].read_text())["hits"][0]["status"] == "scheduled_not_native_verified"
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            main([str(paths[0]), str(paths[0])])
