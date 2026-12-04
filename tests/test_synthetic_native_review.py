"""The isolated native lane tests wiring without invoking original-song probes."""
import json
from pathlib import Path

import pytest
import yaml

from validation import synthetic_native_proof as proof


def test_synthetic_receipt_cannot_claim_release_or_vocals(tmp_path, monkeypatch):
    calls = []

    def probe(name):
        def run(*args):
            calls.append(name)
            return {"tested": name}
        return run

    for name in ("giant_probe", "physical_probe", "ctb16pc_probe", "band_probe"):
        monkeypatch.setattr(proof, name, probe(name))
    monkeypatch.setattr(proof.subprocess, "check_output", lambda *a, **b: "candidate\n")
    result = proof.verify(tmp_path, tmp_path / "xlights")
    assert calls == ["giant_probe", "physical_probe", "ctb16pc_probe", "band_probe"]
    assert json.loads((tmp_path / "SYNTHETIC_NATIVE_RECEIPT.json").read_text()) == result
    assert result["source_commit"] == "candidate"
    for field in ("full_song_showcase_complete", "visual_approval", "vocal_qualification", "release_ready"):
        assert result[field] is False


def test_native_failure_does_not_write_success_receipt(tmp_path, monkeypatch):
    def fail(*_):
        raise RuntimeError("native probe failed")
    monkeypatch.setattr(proof, "giant_probe", fail)
    with pytest.raises(RuntimeError, match="native probe failed"):
        proof.verify(tmp_path, tmp_path / "xlights")
    assert not (tmp_path / "SYNTHETIC_NATIVE_RECEIPT.json").exists()


def test_workflow_uploads_only_receipt_from_exact_branch():
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/beta14-native-synthetic-review.yml"
    data = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)
    assert data["on"]["push"]["branches"] == ["dot/beta14-native-diagnostic-20261204"]
    assert data["permissions"] == {"contents": "read"}
    steps = data["jobs"]["native-proof"]["steps"]
    assert [s["with"]["path"] for s in steps if "upload-artifact" in s.get("uses", "")] == [
        "native-proof/SYNTHETIC_NATIVE_RECEIPT.json"
    ]
