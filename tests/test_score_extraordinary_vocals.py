from pathlib import Path

import numpy as np
import pytest

from tools.score_extraordinary_vocals import HOP, child, envelope, frame_scores, occupancy


def test_20hz_clock_omits_tail_and_preserves_threshold():
    song = np.r_[np.zeros(HOP), np.full(HOP, .02), np.ones(HOP - 1)]
    assert (envelope(song) >= -40).tolist() == [False, True]


def test_four_state_and_complete_silence_score():
    lead = np.array([1, 0, 1, 0], dtype=bool)
    back = np.array([0, 1, 1, 0], dtype=bool)
    assert occupancy(lead, back) == dict(lead_only=1, backing_only=1, both=1, neither=1)
    report = frame_scores(lead, lead | back)
    assert (report["tp"], report["fp"], report["fn"], report["tn"], report["f1"]) == (2, 0, 1, 1, .8)
    assert frame_scores(lead & back & False, lead & back & False)["precision"] is None


def test_manifest_child_rejects_root_escape(tmp_path):
    with pytest.raises(ValueError, match="escapes"):
        child(tmp_path, Path("..") / "external.wav")
