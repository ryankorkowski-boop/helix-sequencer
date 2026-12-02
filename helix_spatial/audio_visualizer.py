"""Opt-in spatial cue proposals, not a placement engine or a renderer."""
from collections import Counter
from dataclasses import dataclass
from math import dist, isfinite
import re

import numpy as np

PALETTE = ("#369AFF", "#4877FF", "#8862F4", "#D672FA", "#FFAA58")
GROUPS = {"hx viz spectrum": "spectrum", "hx viz bloom": "bloom"}
PROTECTED = re.compile(r"\b(piano|keyboard|mouth|phoneme|singer|singing|drummer|snare|cymbal|guitarist|guitar|bassist|character)\b", re.I)


@dataclass(frozen=True)
class Cue:
    model: str
    kind: str
    start: int
    end: int
    peak: int
    color: str
    tail: int


def _channel_span(model):
    a = model.raw_attrs
    address = a.get("StartChannel", "")
    if not address.isdecimal() or int(address) < 1 or any(a.get(k, "").lower() in {"1", "true"} for k in ("Advanced", "IndividualStartChannels")):
        return None
    if any(k in model.string_type.casefold() for k in ("rgbw", "wrgb", "smart t")):
        return None
    custom = a.get("CustomModelCompressed") or a.get("CustomModel")
    if model.display_as.casefold() == "custom":
        if not custom or a.get("CustomStrings", "1") != "1":
            return None
        try:
            ids = {int(k.split(",", 1)[0]) for k in custom.split(";") if k} if a.get("CustomModelCompressed") else {int(k) for k in re.findall(r"\d+", custom)}
        except ValueError:
            return None
        n = max(ids, default=0)
        if n != len(ids - {0}):
            return None
    else:
        n = model.total_pixels
    return (int(address), int(address) + 3 * n) if model.is_rgb_capable() and n > 0 else None


def authored_targets(layout, available):
    """Claim only independent, explicit RGB roots, never performers or AC circuits."""
    if layout is None:
        return {}
    roots = [m for m in layout.models.values() if not m.is_submodel]
    spans = {m.name: _channel_span(m) for m in roots}
    eligible = {}
    for name, group in sorted(layout.groups.items()):
        kind = GROUPS.get(name.strip().casefold())
        if kind is None or kind in eligible:
            continue
        targets = []
        for n in dict.fromkeys(group.models):
            m = layout.models.get(n)
            if m is None or n not in available or m.is_submodel or PROTECTED.search(n.replace("_"," ").replace("-"," ")):
                continue
            if not m.geometry_points and m.coordinates is None:
                continue
            start_end = spans.get(n)
            if start_end is None or not all(isfinite(x) for x in m.center()):
                continue
            # Check literal channel aliases with all known roots, not only this group.
            lo, hi = start_end
            if any(v and lo < v[1] and v[0] < hi for k, v in spans.items() if k != n):
                continue
            targets.append((n, m.center()))
        if 3 <= len(targets) <= 64:
            eligible[kind] = targets
    counts = Counter(n for targets in eligible.values() for n, _ in targets)
    eligible = {k: [(n, p) for n,p in ts if counts[n] == 1] for k,ts in eligible.items()}
    return {k: v for k,v in eligible.items() if len(v) >= 3}


def propose(features, targets, *, duration_ms, section_at, palette=PALETTE, frame_ms=50):
    """Build sparse spectra and outward waves on the same native time grid."""
    if not targets or not len(features.times_ms) or frame_ms < 1:
        return []
    color = lambda f: palette[min(len(palette)-1, int(f * len(palette)))]
    gain = {"INTRO": .69, "VERSE": .82, "CHORUS": 1.0, "PRECHORUS": .86, "OUTRO": .69}
    result = []
    spectrum = targets.get("spectrum", [])
    heights = [p[1] for _,p in spectrum]
    if heights and max(heights)-min(heights) > 1e-6:
        ordered = sorted(spectrum,key=lambda a: (a[1][1], a[0]))
        low, high = min(heights), max(heights)
        h = np.array([(p[1]-low)/(high-low) for _,p in ordered])
        # Each spatial height samples the corresponding mel frequency.
        bands = features.levels.shape[1]-1
        ix = np.minimum(bands, np.round(h*bands).astype(int))
        step = max(1, round(250 / frame_ms))*frame_ms
        for st in range(0, duration_ms-step+1, step):
            i = min(len(features.times_ms)-1,int(np.searchsorted(features.times_ms,st)))
            peaks = features.levels[i][ix]
            winner = int(np.argmax(peaks))
            val = float(peaks[winner])
            if val >= .21:
                level = round((36+56*val)*gain.get(section_at(st), .79))
                result.append(Cue(ordered[winner][0],"spectrum",st,st+step,level,color(h[winner]),max(8,round(level*.42))))
    bloom = targets.get("bloom", [])
    if bloom:
        centroid = tuple(float(np.mean(v)) for v in zip(*(p for _,p in bloom)))
        radial = sorted((dist(p,centroid),n) for n,p in bloom)
        lo,hi=radial[0][0],radial[-1][0]
        last = -10000
        # Choose one representative per radial third. Delays follow geometry.
        rings = [(next(((d,n) for d,n in radial if d>=lo+(hi-lo)*q),radial[-1])) for q in (0,.50,.97)]
        for i in range(1,len(features.times_ms)-1):
            if features.novelty[i] < .65 or not (features.novelty[i] >= features.novelty[i-1] and features.novelty[i] > features.novelty[i+1]):
                continue
            st=round(float(features.times_ms[i])/frame_ms)*frame_ms
            if st-last<800 or float(features.levels[i].max()) < .17:
                continue
            last=st
            for d,n in dict.fromkeys(rings):
                u=(d-lo)/(hi-lo) if hi-lo>1e-6 else 0
                start=st+round(450*u/frame_ms)*frame_ms
                span=max(1,round(250/frame_ms))*frame_ms
                if start+span>duration_ms:
                    continue
                peak=round((83-20*u)*gain.get(section_at(st), .79))
                result.append(Cue(n,"bloom",start,start+span,peak,color(.48+.47*u),8))
    return sorted(result,key=lambda p:(p.start,p.kind,p.model))
