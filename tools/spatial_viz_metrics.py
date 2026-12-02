"""XSQ sanity metrics for the spatial visualizer (no xLights needed).

Reports, for the whole sequence and for the viz layers alone:

* effect counts (per viz lane),
* the XSQ flash proxy: share of 500 ms windows in which more than 25% of the
  sequenced models *start* an effect, plus the peak start fraction,
* timeline coverage: mean share of the song each model has at least one
  effect active (an XSQ-level proxy, not a rendered lit fraction).

    python tools/spatial_viz_metrics.py out/song,v27.3.xsq [--compare base.xsq]
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from helix_viz.composition import LAYER_NAMES, burst_share  # noqa: E402

VIZ_LAYERS = set(LAYER_NAMES.values())


def _merge(spans: list[tuple[int, int]]) -> int:
    total, cur_s, cur_e = 0, None, None
    for s, e in sorted(spans):
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s
    return total


def xsq_metrics(path: Path) -> dict[str, object]:
    root = ET.parse(path).getroot()
    starts_all: dict[str, list[int]] = defaultdict(list)
    starts_viz: dict[str, list[int]] = defaultdict(list)
    spans: dict[str, list[tuple[int, int]]] = defaultdict(list)
    lanes: Counter = Counter()
    total = viz = 0
    end_ms = 1
    models = 0
    for el in root.iter():
        if not str(el.tag).endswith("Element") or el.attrib.get("type", "").lower() != "model":
            continue
        name = el.attrib.get("name", "")
        has_layer = False
        for layer in el:
            if not str(layer.tag).endswith("EffectLayer"):
                continue
            has_layer = True
            is_viz = layer.attrib.get("name") in VIZ_LAYERS
            for eff in layer:
                if not str(eff.tag).endswith("Effect"):
                    continue
                st = int(float(eff.attrib.get("startTime", 0)))
                en = int(float(eff.attrib.get("endTime", 0)))
                end_ms = max(end_ms, en)
                total += 1
                starts_all[name].append(st)
                spans[name].append((st, en))
                if is_viz:
                    viz += 1
                    starts_viz[name].append(st)
                    lanes[eff.attrib.get("label", "").replace("spatial_viz:", "") or "?"] += 1
        if has_layer:
            models += 1
    coverage = [(_merge(spans[m]) / end_ms) for m in spans] if spans else [0.0]
    return {
        "file": str(path),
        "models_with_rows": models,
        "effects_total": total,
        "effects_viz": viz,
        "viz_lanes": dict(sorted(lanes.items())),
        "burst_all": burst_share(starts_all, models),
        "burst_viz_only": burst_share(starts_viz, models),
        "mean_model_coverage": round(sum(coverage) / max(1, len(coverage)), 4),
        "models_without_effects": models - len(spans),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xsq", type=Path)
    ap.add_argument("--compare", type=Path)
    args = ap.parse_args(argv)
    out = {"after": xsq_metrics(args.xsq)}
    if args.compare:
        out["before"] = xsq_metrics(args.compare)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
