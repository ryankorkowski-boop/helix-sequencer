import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image
from tools.frame_event_audit import score

def test_perfect():
    assert score([dict(expected=True,observed=True),dict(expected=False,observed=False)])["recall"] == 1

def test_blank_and_global_flash_fail():
    for observed in (True,False):
        m=score([dict(expected=True,observed=observed),dict(expected=False,observed=observed)])
        assert min(m["recall"],m["specificity"]) == 0

def test_missing_controls():
    with pytest.raises(ValueError):
        score([dict(expected=True,observed=True)])


@pytest.fixture
def decoder_control(tmp_path):
    # Two silent test frames exercise the decoder, with no musical claims.
    for index, color in enumerate(("white", "black")):
        Image.new("RGB", (16, 16), color).save(tmp_path / f"input-{index}.png")
    video = tmp_path / "frames.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-framerate", "1", "-i",
                    str(tmp_path / "input-%d.png"), "-pix_fmt", "yuv420p", str(video)], check=True)
    events = [
        dict(role="pixel", seconds=second, expected=expected, roi=[0, 0, 16, 16],
             luma_threshold=128, active_fraction=.5)
        for second, expected in [(0, True), (1, False)]
    ]
    manifest = dict(video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),
                    reference_source="decoder control", events=events)
    return video, manifest


def run_cli(video, manifest_text):
    manifest_path = video.parent / "references.json"
    manifest_path.write_text(manifest_text)
    output = video.parent / "audit"
    script = Path(__file__).resolve().parents[1] / "tools" / "frame_event_audit.py"
    process = subprocess.run([sys.executable, str(script), video.name, manifest_path.name,
                              output.name], cwd=video.parent, capture_output=True, text=True)
    return process.returncode, json.loads((output / "report.json").read_text())


@pytest.mark.parametrize("seconds", [2, 3.5])
def test_eof_after_pass_cannot_reuse_pixels(decoder_control, seconds):
    video, manifest = decoder_control
    status, passed = run_cli(video, json.dumps(manifest))
    assert status == 0 and passed["passed"]
    saved = video.parent / "audit" / passed["events"]["pixel"][0]["screenshot"]
    original = saved.read_bytes()

    # Include an old-style flat screenshot to cover an upgraded output directory.
    (video.parent / "audit" / "frame-00000.png").write_bytes(original)
    manifest["events"][0]["seconds"] = seconds
    status, failed = run_cli(video, json.dumps(manifest))
    assert status == 2 and failed["passed"] is False
    assert "no video frame decoded" in failed["error"]
    assert saved.read_bytes() == original


def test_bad_manifest_invalidates_pass_and_allows_retry(decoder_control):
    video, manifest = decoder_control
    status, first = run_cli(video, json.dumps(manifest))
    assert status == 0 and first["passed"]
    status, invalid = run_cli(video, "{")
    assert status == 2 and invalid["passed"] is False
    manifest["events"][0]["expected"] = False
    manifest["events"][1]["expected"] = True
    status, mismatch = run_cli(video, json.dumps(manifest))
    assert status == 1 and mismatch["metrics"]["pixel"]["fp"] == 1
    assert first["events"]["pixel"][0]["screenshot"] != mismatch["events"]["pixel"][0]["screenshot"]
