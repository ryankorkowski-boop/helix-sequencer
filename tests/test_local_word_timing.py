from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

from core import audio_intelligence as ai
from core import local_word_timing as timing


def test_rejects_changed_model(tmp_path, monkeypatch):
    (tmp_path / "test.bin").write_bytes(b"changed")
    monkeypatch.setattr(timing, "MODEL_FILES", {"test.bin": "0" * 64})
    with pytest.raises(ValueError, match="hash mismatch"):
        timing.validate_model(tmp_path)


def test_local_words_no_segment_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(timing, "validate_model", lambda path: path)
    monkeypatch.setattr(timing, "decode_vocal_pcm", lambda *_: SimpleNamespace(size=8, any=lambda: True))
    def word(start, end, probability, text=" first "):
        return SimpleNamespace(start=start, end=end, probability=probability, word=text)

    def model(directory, **kwargs):
        assert directory == str(tmp_path)
        assert kwargs["local_files_only"] and kwargs["device"] == "cpu"
        def transcribe(audio, **settings):
            assert settings["word_timestamps"] and not settings["vad_filter"]
            return iter([
                SimpleNamespace(text="hallucinated segment", words=None),
                SimpleNamespace(words=[word(1.0, 1.25, 0.73), word(-1, 1, 0.7),
                                       word(1.0, 1.0001, 0.7), word(3, 4, 0),
                                       word(5, 6, float("nan")), word(7, 8, 0.9, " ")]),
            ]), None
        return SimpleNamespace(transcribe=transcribe)
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=model))
    events = ai._whisper_result_to_events(timing.word_candidates(Path("lead.flac"), tmp_path, Path("ffmpeg")))
    assert [(e.text, e.start_ms, e.end_ms, e.confidence) for e in events] == [
        ("first", 1000, 1250, 0.73)]


def test_existing_entry_is_opt_in_and_skips_legacy_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("HELIX_LOCAL_WORD_TIMING_MODEL", str(tmp_path))
    monkeypatch.setattr(ai, "_resolve_ffmpeg_exe", lambda: Path("ffmpeg"))
    def predict(audio, directory, ffmpeg):
        assert audio == Path("lead.flac") and directory == tmp_path
        return {"segments": [{"words": [{"word": "Oh", "start": 0.25,
                                         "end": 0.64, "probability": 0.8}]}]}
    monkeypatch.setattr(timing, "word_candidates", predict)
    monkeypatch.setattr(ai, "_whisper_cache_path", lambda *_: pytest.fail("legacy cache touched"))
    events = ai.extract_lyrics_events(Path("lead.flac"), False, None, required=True,
                                     cache_dir=tmp_path, source_sha256="any", local_review_model=tmp_path)
    assert [(e.text, e.start_ms, e.end_ms) for e in events] == [("Oh", 250, 640)]
    assert list(tmp_path.iterdir()) == []


def test_unrequired_legacy_path_unchanged_and_opt_in_failure_explicit(monkeypatch, tmp_path):
    monkeypatch.setenv("HELIX_LOCAL_WORD_TIMING_MODEL", str(tmp_path))
    monkeypatch.setitem(sys.modules, "whisper", None)
    monkeypatch.setattr(ai, "_resolve_ffmpeg_exe", lambda: Path("ffmpeg"))
    def fail(*_):
        raise RuntimeError("probe model")
    monkeypatch.setattr(timing, "word_candidates", fail)
    assert ai.extract_lyrics_events(Path("mix.wav"), False, None) == []
    with pytest.raises(ValueError, match="requires isolated"):
        ai.extract_lyrics_events(Path("mix.wav"), False, None, local_review_model=tmp_path)
    with pytest.raises(ai.NeuralStemRequired, match="probe model"):
        ai.extract_lyrics_events(Path("stem.wav"), False, None, required=True, local_review_model=tmp_path)


def test_review_labels_are_scoring_only_and_require_ranges(tmp_path):
    from tools.audit_local_word_timing import read_vocal_intervals, score

    labels = tmp_path / "vocal.txt"
    labels.write_text("1.000\t2.000\tvocal\n3.000\t4.000\tvocal\n")
    events = [SimpleNamespace(start_ms=500, end_ms=750),
              SimpleNamespace(start_ms=1900, end_ms=2100)]
    assert score(events, read_vocal_intervals(labels)) == dict(
        candidate_count=2, fully_outside_count=1,
        first_candidate_minus_first_reference_ms=-500, ranges_without_candidate=1,
    )
    labels.write_text("1\t1\tpoint\n")
    with pytest.raises(ValueError, match="point labels"):
        read_vocal_intervals(labels)


def test_pitch_check_ignores_single_frame_and_keeps_sample_clock(monkeypatch):
    import numpy as np
    from tools.audit_local_word_timing import first_sustained_voicing

    def pyin(pcm, *, sr, frame_length, hop_length, fmin, fmax):
        assert sr == 16000 and hop_length == 160
        return None, np.array([False, True, False, True, True, True]), None
    monkeypatch.setitem(sys.modules, "librosa", SimpleNamespace(pyin=pyin))
    assert first_sustained_voicing(np.zeros(1600)) is None
    assert first_sustained_voicing(np.ones(1600)) == 30
