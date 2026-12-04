"""Contracts for the platform CI fixture and review-only trigger."""
from array import array
from pathlib import Path
import sys
import wave

import pytest
import yaml

from tools.generate_platform_smoke_audio import SAMPLE_RATE, write_fixture


def test_generated_fixture_is_repeatable_and_varied(tmp_path):
    first = tmp_path / "short.wav"
    second = tmp_path / "repeat.wav"
    write_fixture(first, 8)
    write_fixture(second, 8)
    assert first.read_bytes() == second.read_bytes()
    with wave.open(str(first)) as audio:
        assert (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) == (SAMPLE_RATE, 1, 2)
        assert audio.getnframes() == 8 * SAMPLE_RATE
        pcm = array("h", audio.readframes(audio.getnframes()))
    if sys.byteorder != "little":
        pcm.byteswap()
    assert max(map(abs, pcm)) > 5000
    assert max(map(abs, pcm)) < 32767
    assert pcm[:SAMPLE_RATE * 2] != pcm[SAMPLE_RATE * 2:SAMPLE_RATE * 4]


def test_fixture_keeps_existing_android_long_playback_stress(tmp_path):
    path = tmp_path / "long.wav"
    write_fixture(path, 238)
    with wave.open(str(path)) as audio:
        assert audio.getnframes() == 238 * SAMPLE_RATE
        assert len(audio.readframes(audio.getnframes())) == 238 * SAMPLE_RATE * 2


@pytest.mark.parametrize("seconds", [0, 601])
def test_invalid_fixture_lengths_fail_closed(tmp_path, seconds):
    with pytest.raises(ValueError, match="duration"):
        write_fixture(tmp_path / "invalid.wav", seconds)


def test_review_workflows_use_generated_input_and_no_release_ref():
    root = Path(__file__).resolve().parents[1] / ".github" / "workflows"
    ref = "dot/beta14-platform-review-20261204"
    for name in ("windows-portable.yml", "android-offline.yml"):
        source = (root / name).read_text()
        assert "tools.generate_platform_smoke_audio" in source
        assert "Helix Audiolights.mp3" not in source
        assert ref in yaml.safe_load(source)[True]["push"]["branches"]
    windows = yaml.safe_load((root / "windows-portable.yml").read_text())
    release = next(s for s in windows["jobs"]["build"]["steps"] if "GitHub Releases" in s.get("name", ""))
    assert release["if"] == (
        "startsWith(github.ref, 'refs/tags/v') || "
        "github.ref == 'refs/heads/codex/gui-complete-integration-20261012'"
    )
