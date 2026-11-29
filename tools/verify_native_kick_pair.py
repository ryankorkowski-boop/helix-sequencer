"""Read the canonical red rim and blue center from native Infinity FSEQ bytes."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from core.output_provenance import sha256
from tools.layout_bench.xlights_fseq import load_fseq
from tools.render_drummer_v3_preview import _expand_ranges

MODEL = "HX_INFINITY_SNOW_DRUMMER"
PREFIX = "HX_SNOWMAN_DRUMMER_V3_"
EXPECTED_WAV = {
    "full": "de150d8629184436efe9135598f29e3053c8fab202d25d99ed08b36f60e4c310",
    "no-kick": "3b0c8b302cf0a911251e9117051acb0c763bf2074e6baa056a87002c8d65749d",
}


def inspect(root, name):
    directory = root / name
    native = directory / "native"
    sequence = native / f"{name}.xsq"
    layout = directory / "arranged/xlights_rgbeffects.xml"
    fseq = native / f"{name}.fseq"
    audio = root / f"media/{name}.wav"
    receipt = json.loads((native / "native_receipt.json").read_text())
    if (sha256(audio) != EXPECTED_WAV[name] or receipt["renderer"] != "2026.18" or
            any(sha256(path) != receipt[f"{key}_sha256"]
                for key,path in (("audio",audio),("fseq",fseq),("xsq",sequence),("layout",layout)))):
        raise ValueError("Unexpected renderer or inconsistent native hashes")
    model = ET.parse(layout).find(f"./models/model[@name='{MODEL}']")
    start = int(model.get("StartChannel"))
    def nodes(suffix):
        element = model.find(f"./subModel[@name='{PREFIX}{suffix}']")
        return _expand_ranges(element.get("line0"))
    rim, center = nodes("KICK_RIM"), nodes("KICK_CENTER")
    if not (rim.isdisjoint(center) and rim | center == nodes("KICK_SURFACE")
            and len(rim) == 80 and len(center) == 100):
        raise ValueError("Native layout lost the original kick surface partition")
    data = load_fseq(fseq)
    if data.frames * data.step_ms != 3000 or data.sparse_start:
        raise ValueError("Unexpected native clock or channel offset")
    xsq = ET.parse(sequence).getroot()
    results = {}
    for suffix, selected in (("KICK_RIM", rim), ("KICK_CENTER", center)):
        basis = start - 1 + 3 * (np.array(sorted(selected))-1)
        indices = basis[:,None]+np.arange(3)
        frames = np.array([row[indices] for row in data.rows()])
        events = xsq.findall(f"./ElementEffects/Element[@name='{MODEL}/{PREFIX}{suffix}']/EffectLayer/Effect")
        strikes = [(int(e.get("startTime")),int(e.get("endTime"))) for e in events
                   if e.get("sourceMethod") == "retained_production_drum_plan"]
        results[suffix] = {
            "nodes": len(selected), "strikes_ms": strikes,
            "nodes_with_any_channel_change": int(np.any(frames[1:] != frames[:-1], axis=(0,2)).sum()),
            "median_rgb": np.median(frames,axis=1).astype(int).tolist(),
        }
    movie = directory / "video/Infinity_Arena.mp4"
    preview = json.loads(movie.with_suffix(".json").read_text())
    if preview["frames"] != 90 or preview["fseq_sha256"] != receipt["fseq_sha256"]:
        raise ValueError("Preview is not tied to the native diagnostic")
    return {"native":receipt,"mp4_sha256":sha256(movie),"step_ms":data.step_ms,"kick":results}


def verify(root):
    full, negative = (inspect(root,name) for name in ("full","no-kick"))
    result = {"status":"VERIFY", "owner_approved":False, "source":"Potassium CC0 61–64 s",
              "analysis":"diagnostic HPSS","full":full,"no-kick":negative}
    failures = []
    for lane, main in (("KICK_RIM",0),("KICK_CENTER",2)):
        pos, neg = full["kick"][lane], negative["kick"][lane]
        upper, lower = np.array(pos["median_rgb"]), np.array(neg["median_rgb"])
        if len(pos["strikes_ms"]) != 1 or neg["strikes_ms"]:
            failures.append(f"{lane}: expected one retained kick in full only")
            continue
        start,end = pos["strikes_ms"][0]
        step = full["step_ms"]
        strike = upper[start//step : (end+step-1)//step,main]
        if (np.ptp(lower[:,main]) > 2 or not len(strike)
            or int(strike.max()) <= int(lower[:,main].max()) + 5
            or int(strike.max()) <= int(strike[-1]) + 5
            or np.max(np.abs(upper[0]-lower[0])) > 2 or np.max(np.abs(upper[-1]-lower[-1])) > 2
            or np.any(upper[:,main] < np.max(np.delete(upper,main,axis=1),axis=1))):
            failures.append(f"{lane}: did not show isolated source-colored rise, decay and idle")
    result["failures"] = failures
    (root/"paired_kick_receipt.json").write_text(json.dumps(result,indent=2)+"\n")
    if failures:
        raise ValueError("; ".join(failures))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    verify(p.parse_args().root)
