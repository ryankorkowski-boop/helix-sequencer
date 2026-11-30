"""Offline voice-embedding gate evaluation. Does not route or admit singers."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def operating_points(positives, negatives):
    """Enumerate attainable (positive errors, negative errors) for cosine >= cutoff."""
    pos, neg = list(positives), list(negatives)
    if not pos or not neg or any(not -1 <= x <= 1 for x in pos + neg):
        raise ValueError("both classes require finite cosine values in [-1, 1]")
    return [
        {
            "cutoff": t,
            "independent_vetoed": sum(x >= t for x in pos),
            "duplicates_missed": sum(x < t for x in neg),
        }
        for t in [*sorted(set(pos + neg)), math.nextafter(max(pos + neg), math.inf)]
    ]


def summarize(frozen, observed):
    """Labels enter scorer only; do not tune a threshold on held-out audio."""
    rows = []
    seen = set()
    for case in frozen["cases"]:
        group, name = case["group"], case["name"]
        label = case["label"]
        if (group, name) in seen or label not in {"independent", "duplicate", "role_only"}:
            raise ValueError("duplicate fixtures or unsupported identity labels")
        seen.add((group, name))
        obs = observed[group][name]
        if case["output_sha256"] != obs["input_estimate_sha256"]:
            raise ValueError(f"estimate digest mismatch: {group}/{name}")
        cos = obs["centroid_cos"]
        if cos is not None and not (-1 <= cos <= 1):
            raise ValueError(f"invalid cosine: {group}/{name}")
        bins = obs["both_active_bins"]
        if not all(isinstance(i, int) and 0 <= i < 60 for i in bins) or bins != sorted(set(bins)):
            raise ValueError(f"invalid frame clock: {group}/{name}")
        rows.append({
            "case": f"{group}/{name}", "set": case["set"], "label": label,
            "cosine": cos, "raw_dual_bins": len(bins)
        })
    sets = {}
    for subset in sorted({r["set"] for r in rows}):
        r = [x for x in rows if x["set"] == subset]
        p = [x["cosine"] for x in r if x["label"] == "independent" and x["cosine"] is not None]
        n = [x["cosine"] for x in r if x["label"] == "duplicate" and x["cosine"] is not None]
        pairs = [float(a < b) if a != b else .5 for a in p for b in n]
        sets[subset] = {
            "independent_supported": len(p),
            "duplicate_supported": len(n),
            "inactive_or_insufficient_cases": sum(x["cosine"] is None for x in r),
            "pairwise_order_accuracy": sum(pairs) / len(pairs) if pairs else None,
            # Record separability, never output a suggested threshold on held-out material.
            "any_perfect_threshold": max(p) < min(n) if p and n else None,
            "minimum_errors_in_diagnostic_sweep": min(
                o["independent_vetoed"] + o["duplicates_missed"] for o in operating_points(p, n)
            ) if p and n and subset == "development" else None,
        }
    return {"cases": rows, "fixed_cutoff_for_production": None, "sets": sets}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frozen_labels", type=Path)
    p.add_argument("observations_dir", type=Path)
    a = p.parse_args()
    labels = json.loads(a.frozen_labels.read_text())
    observations = {p.stem: json.loads(p.read_text()) for p in a.observations_dir.glob("*.json")}
    print(json.dumps(summarize(labels, observations), indent=2))


if __name__ == "__main__":
    main()
