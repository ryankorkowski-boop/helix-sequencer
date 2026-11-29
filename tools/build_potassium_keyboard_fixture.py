"""Reconstruct the two exact E10 CC0 Potassium keyboard diagnostic clips."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np

SOURCE = "Software-Entwicklungskit — Potassium"
LICENSE_URL = "https://github.com/ichbinsoftware/everythingisfree/blob/main/src/4.Potassium/README.md"
BASE_URL = "https://potassium.ichbinsoftware.com/4.Potassium_Stem_"
SOURCES = {
    "KEYS": "a47534c855ec0c01977dba6c4510bef2ef57b57f66f89ea2ec54085cd5282145",
    "MALLET": "1f3bdebbdeadfedb5e6344b1cc5b6df254c158f896fd2df4f64602530c9b514b",
    "KICK": "d85112cbd9f770fbac1984b772c6cdcb3d72aaac6048ecb23cffe83912f2d72d",
    "SNARE": "74311914845ec6abee58351ba99b807f5ca5e706b59a86536b5dbbccb921791c",
    "VOX%20LEAD": "7ce287ee45c1e2e700de0428c9dbd38786894fca70ae670cc5ccb6235be11a75",
    "BGVOX%20ALT": "d2ff97ca901cab331d594942c8a99f55eb1ebef2a6c9e253c2cf05c5f85166da",
}
EXPECTED = {
    "full.wav": "6eb502d37f5b1a18a169b3d55ee489864548f72270fb1d4b145d11a9e3a61c98",
    "no-keys.wav": "995b303a773dc5fc5ce0926b01d3f8de40066af79c99c89e491313ddab4af888",
}
RATE = 48000
START = 114 * RATE
COUNT = 3 * RATE


def require_sha(path: Path, expected: str) -> None:
    with path.open("rb") as data:
        actual = hashlib.file_digest(data, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"{path.name}: expected SHA-256 {expected}, got {actual}")


def write_pcm24(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as pcm:
        pcm.setparams((2, 3, RATE, 0, "NONE", "not compressed"))
        pcm.writeframes(samples.view("u1").reshape(-1, 4)[:, :3].tobytes())


def unpack(packed: Path, output: Path) -> None:
    receipt = json.loads((packed / "fixture.json").read_text(encoding="utf-8"))
    if receipt["output_sha256"] != EXPECTED or receipt["offset_samples"] != START:
        raise ValueError("Bundled fixture receipt disagrees with the pinned pair")
    output.mkdir(parents=True, exist_ok=True)
    for filename, expected in EXPECTED.items():
        clip = packed / Path(filename).with_suffix(".flac")
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(clip),
        ]))["streams"]
        if len(probe) != 1 or (probe[0]["codec_name"], int(probe[0]["sample_rate"]),
                               probe[0]["channels"], int(probe[0]["bits_per_raw_sample"])) != ("flac", RATE, 2, 24):
            raise ValueError(f"{clip.name}: expected 48 kHz stereo lossless PCM24")
        raw = subprocess.check_output([
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(clip),
            "-f", "s32le", "-acodec", "pcm_s32le", "-",
        ])
        samples = (np.frombuffer(raw, dtype="<i4") >> 8).astype("<i4")
        if samples.size != COUNT * 2:
            raise ValueError(f"{clip.name}: expected exactly three seconds")
        path = output / filename
        write_pcm24(path, samples)
        require_sha(path, expected)
    (output / "fixture.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def build(source_dir: Path, output: Path) -> None:
    stems = {}
    provenance = {}
    for name, expected in SOURCES.items():
        url = BASE_URL + name + ".wav"
        path = source_dir / (name + ".wav")
        if not path.exists():
            subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                            "--retry", "3", "--max-time", "180", url, "-o", str(path)], check=True)
        require_sha(path, expected)
        raw = subprocess.check_output([
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
            "-af", f"atrim=start_sample={START}:end_sample={START + COUNT}",
            "-f", "s32le", "-acodec", "pcm_s32le", "-",
        ])
        clip = np.frombuffer(raw, dtype="<i4").reshape(-1, 2)
        if len(clip) != COUNT:
            raise ValueError(f"{name}: expected {COUNT} stereo frames, got {len(clip)}")
        stems[name] = clip.astype(np.float64) / (1 << 31)
        provenance[name] = {"url": url, "sha256": expected}
    output.mkdir(parents=True, exist_ok=True)
    encoded = {}
    for filename, exclude in (("full.wav", ""), ("no-keys.wav", "KEYS")):
        mix = sum(stem for name, stem in stems.items() if name != exclude) / 8
        if np.abs(mix).max() >= 1:
            raise ValueError("Unexpected clipping in diagnostic mix")
        path = output / filename
        samples = np.rint(mix * (1 << 23)).astype("<i4")
        write_pcm24(path, samples)
        require_sha(path, EXPECTED[filename])
        encoded[filename] = samples
    residual = encoded["full.wav"] - encoded["no-keys.wav"] - stems["KEYS"] * (1 << 20)
    if np.abs(residual).max() > 1.00001 or not np.any(encoded["full.wav"] != encoded["no-keys.wav"]):
        raise ValueError("Keyboard stem subtraction did not match within one PCM24 step")
    (output / "fixture.json").write_text(json.dumps({
        "source": SOURCE, "license": "CC0-1.0", "license_url": LICENSE_URL,
        "rate_hz": RATE, "offset_samples": START, "frames": COUNT, "gain_per_stem": .125,
        "source_stems": provenance, "output_sha256": EXPECTED,
        "max_subtraction_error_pcm24": float(np.abs(residual).max()),
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--source-dir", type=Path, help="Reuse locally stored source WAVs")
    source.add_argument("--packed-fixture", type=Path, help="Decode bundled lossless fixtures")
    args = parser.parse_args()
    if args.packed_fixture is not None:
        unpack(args.packed_fixture, args.output)
    elif args.source_dir is None:
        with TemporaryDirectory(prefix="potassium-stems-") as folder:
            build(Path(folder), args.output)
    else:
        build(args.source_dir, args.output)
