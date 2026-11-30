"""Independent decoded-frame ROI audit; not a native-render provenance verifier."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def score(rows):
    if not rows or {r["expected"] for r in rows} != {True, False}:
        raise ValueError("each role requires positive and negative references")
    tp = sum(r["expected"] and r["observed"] for r in rows)
    fp = sum(not r["expected"] and r["observed"] for r in rows)
    fn = sum(r["expected"] and not r["observed"] for r in rows)
    tn = len(rows)-tp-fp-fn
    return dict(tp=tp, fp=fp, fn=fn, tn=tn,
                precision=tp/(tp+fp) if tp+fp else 0,
                recall=tp/(tp+fn), specificity=tn/(tn+fp))

def audit(video, manifest, out):
    from PIL import Image
    if digest(video) != manifest["video_sha256"]:
        raise ValueError("video hash mismatch")
    if not manifest["reference_source"].strip():
        raise ValueError("missing independent reference provenance")
    out.mkdir(parents=True, exist_ok=True)
    frames = Path(tempfile.mkdtemp(prefix="frames-", dir=out))
    groups = {}
    seen = set()
    for i, event in enumerate(manifest["events"]):
        role, t = event["role"], event["seconds"]
        if not role or not math.isfinite(t) or t < 0 or type(event["expected"]) is not bool:
            raise ValueError("invalid event")
        if (role,t) in seen:
            raise ValueError("duplicate event")
        seen.add((role,t))
        roi = event["roi"]
        if len(roi)!=4 or any(type(v) is not int for v in roi):
            raise ValueError("invalid ROI")
        threshold = event["luma_threshold"]
        fraction = event["active_fraction"]
        if not 0 < threshold <= 255 or not 0 < fraction <= 1:
            raise ValueError("invalid calibration")
        frame = frames / f"frame-{i:05d}.png"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(video),
                        "-ss",str(t),"-frames:v","1",str(frame)],check=True)
        if not frame.is_file() or frame.stat().st_size == 0:
            raise ValueError(f"no video frame decoded for {role!r} at {t} s")
        with Image.open(frame) as im:
            x,y,w,h=roi
            if min(x,y)<0 or min(w,h)<=0 or x+w>im.width or y+h>im.height:
                raise ValueError("ROI outside frame")
            hist=im.crop((x,y,x+w,y+h)).convert("L").histogram()
        observed=sum(hist[math.ceil(threshold):])/(w*h)>=fraction
        groups.setdefault(role,[]).append(dict(expected=event["expected"],observed=observed,
                                               seconds=t,roi=roi,screenshot=f"{frames.name}/{frame.name}"))
    if not groups:
        raise ValueError("no reference events")
    metrics={role:score(rows) for role,rows in groups.items()}
    passed=all(m["precision"]>=.95 and m["recall"]>=.95 and m["specificity"]>=.99
               for m in metrics.values())
    return dict(passed=passed, metrics=metrics, events=groups,
                video_sha256=manifest["video_sha256"], reference_source=manifest["reference_source"],
                scope="calibrated luminous ROI activity only; not phoneme identity or release approval")

def publish_report(output, report):
    # Replace on the same filesystem so readers see one complete report.
    with tempfile.TemporaryDirectory(dir=output) as staging:
        path = Path(staging) / "report.json"
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        path.replace(output / "report.json")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("video",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    publish_report(a.output, {"passed": False, "status": "in_progress"})
    manifest_sha256 = None
    try:
        manifest_bytes = a.manifest.read_bytes()
        manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
        result = audit(a.video, json.loads(manifest_bytes), a.output)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        publish_report(a.output, {"passed": False, "status": "error", "error": str(error),
                                  "manifest_sha256": manifest_sha256})
        print(f"frame audit failed: {error}", file=sys.stderr)
        return 2
    result["manifest_sha256"] = manifest_sha256
    publish_report(a.output, result)
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
