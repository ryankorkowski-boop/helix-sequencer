"""Run authored native xLights checks without using or publishing song media."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from validation.beta_native_proof import giant_probe, physical_probe, render
from validation.ctb16pc_native_proof import probe as ctb16pc_probe
from validation.final_band_native_proof import probe as band_probe


def verify(out: Path, xlights: Path) -> dict:
    """Reuse existing validator probes, never the original-song probes."""
    out = out.resolve()
    xlights = xlights.resolve()
    out.mkdir(parents=True, exist_ok=True)
    receipt = {
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "xlights_version": "2026.18",
        "scope": "authored synthetic native channel diagnostics",
        "layout": giant_probe(out, xlights),
        "physical_drums": physical_probe(out, xlights),
        "ctb16pc": ctb16pc_probe(out, xlights, render),
        "authored_bands": band_probe(out, xlights, render),
        "full_song_showcase_complete": False,
        "visual_approval": False,
        "vocal_qualification": False,
        "release_ready": False,
    }
    (out / "SYNTHETIC_NATIVE_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xlights", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    verify(args.output, args.xlights)


if __name__ == "__main__":
    main()
