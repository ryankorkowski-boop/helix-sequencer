"""Compare existing Helix word candidates to user-authored vocal review labels.

A label range represents an audible vocal interval on the input file's clock.
Labels are scoring-only and never enter transcription.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def read_vocal_intervals(path: Path) -> list[tuple[int, int]]:
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.reader(stream, delimiter="\t"):
            if not row:
                continue
            if len(row) != 3:
                raise ValueError("Expected three columns per label: start, end, text")
            start, end = map(float, row[:2])
            if not all(math.isfinite(t) for t in (start, end)):
                raise ValueError("Vocal labels must be finite")
            a, b = round(start * 1000), round(end * 1000)
            if a < 0 or b <= a:
                raise ValueError("Use nonempty vocal ranges, not point labels")
            rows.append((a, b))
    rows.sort()
    if not rows or any(x[1] > y[0] for x, y in zip(rows, rows[1:])):
        raise ValueError("Expected at least one vocal range and no overlapping labels")
    return rows


def score(words, intervals):
    def covered(a, b):
        return sum(max(0, min(b, y) - max(a, x)) for x, y in intervals)

    return {
        "candidate_count": len(words),
        "fully_outside_count": sum(not covered(w.start_ms, w.end_ms) for w in words),
        "first_candidate_minus_first_reference_ms": (
            min(w.start_ms for w in words) - intervals[0][0] if words else None
        ),
        "ranges_without_candidate": sum(
            not any(w.start_ms < b and a < w.end_ms for w in words) for a, b in intervals
        ),
    }


def first_sustained_voicing(pcm) -> int | None:
    """Model-free pitch cross-check for review; not a singer or silence gate."""
    import librosa

    if len(pcm) < 1024 or not pcm.any():
        return None
    _, voiced, _ = librosa.pyin(
        pcm, sr=16000, frame_length=1024, hop_length=160,
        fmin=65.0, fmax=1050.0,
    )
    for start in range(max(0, len(voiced) - 2)):
        if voiced[start:start + 3].all():
            return start * 10
    return None


def main():
    from core.audio_intelligence import extract_lyrics_events, _resolve_ffmpeg_exe
    from core.local_word_timing import decode_vocal_pcm

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vocal_audio", type=Path)
    parser.add_argument("review_labels", type=Path)
    parser.add_argument("--backend", choices=["default", "local-review"], required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--pitch-check", action="store_true",
                        help="Add a separate pitch review of the first 30 seconds")
    args = parser.parse_args()
    if (args.model is not None) != (args.backend == "local-review"):
        parser.error("--model is required only with --backend local-review")
    intervals = read_vocal_intervals(args.review_labels)
    words = extract_lyrics_events(args.vocal_audio, False, None, required=True,
                                 local_review_model=args.model)
    report = {"backend": args.backend, "label": "CANDIDATE", **score(words, intervals)}
    if args.pitch_check:
        ffmpeg = _resolve_ffmpeg_exe()
        if ffmpeg is None:
            parser.error("--pitch-check requires ffmpeg")
        pcm = decode_vocal_pcm(args.vocal_audio, ffmpeg, max_seconds=30)
        report["pitch_review_first_30s_ms"] = first_sustained_voicing(pcm)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
