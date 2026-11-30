"""Post-run AlbumDB Extraordinary diagnostic; never imports or runs a separator."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 44100
HOP = RATE // 20
REFERENCE_DB = -40
MASTER_SHA = "9af83cd2b43bfca99d0a0d0b8e2e36f0e6f1f10c4e82a6b01c090a0fd0019114"
TRACKS = ("vox_lead", "vox_backing_chorus_l", "vox_backing_chorus_r", "vox_backing_verse")
FRAMES = 5_037_984
SWEEP = (-55, -50, -45, -40, -35, -30)


def _hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def envelope(samples):
    """Common-clock 50 ms RMS of the mono downmix; omit incomplete tail."""
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim != 1 or len(data) < HOP or not np.isfinite(data).all():
        raise ValueError("Expected finite mono samples on the 44.1 kHz source clock")
    windows = data[: len(data) // HOP * HOP].reshape(-1, HOP)
    return 20 * np.log10(np.maximum(np.sqrt(np.mean(windows**2, axis=1)), 1e-12))


def frame_scores(predicted, truth):
    p, t = np.asarray(predicted), np.asarray(truth)
    if p.dtype != bool or t.dtype != bool or p.shape != t.shape or p.ndim != 1:
        raise ValueError("Expected aligned boolean frame masks")
    tp, fp, fn, tn = [int(np.count_nonzero(a)) for a in (p & t, p & ~t, ~p & t, ~p & ~t)]
    ratio = lambda n, d: n / d if d else None
    return dict(tp=tp, fp=fp, fn=fn, tn=tn,
                precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn),
                f1=ratio(2 * tp, 2 * tp + fp + fn), false_positive_rate=ratio(fp, fp + tn))


def occupancy(lead, backing):
    return dict(lead_only=int((lead & ~backing).sum()), backing_only=int((backing & ~lead).sum()),
                both=int((lead & backing).sum()), neither=int((~lead & ~backing).sum()))


def child(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Manifest path escapes its archive directory")
    return path


def verified_audio(path, digest, channels):
    if _hash(path) != digest:
        raise ValueError(f"Audio SHA-256 mismatch: {path.name}")
    meta = sf.info(path)
    if (meta.samplerate, meta.frames, meta.channels) != (RATE, FRAMES, channels):
        raise ValueError(f"Audio clock mismatch: {path.name}")
    audio, _ = sf.read(path, always_2d=True, dtype="float64")
    return audio.mean(axis=1)


def score(master, reference_manifest, demucs_manifest):
    if _hash(master) != MASTER_SHA:
        raise ValueError("Not the pinned Extraordinary original stereo master")
    reference = json.loads(reference_manifest.read_text())
    refs = reference["files"]
    refs_by_path = {r["path"]: r for r in refs}
    if len(refs) != len(refs_by_path):
        raise ValueError("Duplicate reference manifest path")
    demucs = json.loads(demucs_manifest.read_text())
    if (demucs["format"], demucs["model"], demucs["source_sha256"], demucs["label"]) != (
            "helix-demucs-htdemucs-v2", "htdemucs", MASTER_SHA, "separated"):
        raise ValueError("Expected production Demucs output bound to the original stereo master")
    masks = {}
    references = {}
    for name in TRACKS:
        key = f"reference/{name}.wav"
        entry = refs_by_path[key]
        if (entry["frames"], entry["sample_rate"]) != (FRAMES, RATE):
            raise ValueError("Reference manifest clock mismatch")
        masks[name] = envelope(verified_audio(child(reference_manifest.parent, key), entry["sha256"],
                                               entry["channels"])) >= REFERENCE_DB
        references[name] = entry["sha256"]
    lead = masks[TRACKS[0]]
    backing = np.logical_or.reduce([masks[n] for n in TRACKS[1:]])
    bus_digest = demucs["sha256"]["vocals"]
    bus = child(demucs_manifest.parent, demucs["stems"]["vocals"])
    estimate = envelope(verified_audio(bus, bus_digest, 2))
    return dict(
        source_sha256=MASTER_SHA, combined_vocals_sha256=bus_digest, reference_sha256=references,
        frame_ms=50, reference_dbfs=REFERENCE_DB, reference_states=occupancy(lead, backing),
        reference_50_53_s=occupancy(lead[1000:1060], backing[1000:1060]),
        combined_vocal_presence={str(t): frame_scores(estimate >= t, lead | backing) for t in SWEEP},
        limitation="Raw stem RMS proxy, not isolated singer identity, role separation, or phoneme timing. "
                   "Threshold sweep is reported for diagnosis; do not fit thresholds to this song.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("master", "reference_manifest", "demucs_manifest"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    print(json.dumps(score(a.master, a.reference_manifest, a.demucs_manifest), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
