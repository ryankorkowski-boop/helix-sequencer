"""Independent decoded-frame ROI audit; not a native-render provenance verifier."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess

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
        frame = out / f"frame-{i:05d}.png"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(video),
                        "-ss",str(t),"-frames:v","1",str(frame)],check=True)
        with Image.open(frame) as im:
            x,y,w,h=roi
            if min(x,y)<0 or min(w,h)<=0 or x+w>im.width or y+h>im.height:
                raise ValueError("ROI outside frame")
            hist=im.crop((x,y,x+w,y+h)).convert("L").histogram()
        observed=sum(hist[math.ceil(threshold):])/(w*h)>=fraction
        groups.setdefault(role,[]).append(dict(expected=event["expected"],observed=observed,
                                               seconds=t,roi=roi,screenshot=frame.name))
    if not groups:
        raise ValueError("no reference events")
    metrics={role:score(rows) for role,rows in groups.items()}
    passed=all(m["precision"]>=.95 and m["recall"]>=.95 and m["specificity"]>=.99
               for m in metrics.values())
    return dict(passed=passed, metrics=metrics, events=groups,
                video_sha256=manifest["video_sha256"], reference_source=manifest["reference_source"],
                scope="calibrated luminous ROI activity only; not phoneme identity or release approval")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("video",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    result=audit(a.video,json.loads(a.manifest.read_text()),a.output)
    (a.output/"report.json").write_text(json.dumps(result,indent=2))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
