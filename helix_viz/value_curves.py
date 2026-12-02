"""xLights custom value-curve strings.

Format (xLights ``ValueCurve::Serialise``)::

    E_VALUECURVE_Fill_Position=Active=TRUE|Id=ID_VALUECURVE_Fill_Position|Type=Custom|
        Min=0.00|Max=100.00|RV=TRUE|Values=0.000:0.20;0.500:0.90;1.000:0.10|

x is the position inside the effect (0..1, xLights keeps a 1/200 grid) and y
is normalized 0..1 between Min and Max.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np

X_GRID = 200  # xLights VC_X_POINTS


def _fmt(v: float) -> str:
    text = f"{v:.3f}"
    if text.endswith("0"):
        text = text[:-1]
    return text


def simplify_curve(xs: Sequence[float], ys: Sequence[float], *, max_points: int = 120, tolerance: float = 0.02) -> list[tuple[float, float]]:
    """Snap to the xLights x grid, keep peaks, drop near-collinear points."""
    x = np.clip(np.asarray(xs, dtype=float), 0.0, 1.0)
    y = np.clip(np.asarray(ys, dtype=float), 0.0, 1.0)
    if x.size == 0:
        return [(0.0, 0.0), (1.0, 0.0)]
    grid = np.round(x * X_GRID).astype(int)
    pts: dict[int, float] = {}
    for g, v in zip(grid.tolist(), y.tolist()):
        pts[g] = max(pts.get(g, 0.0), v)  # peak-preserving
    keys = sorted(pts)
    if keys[0] != 0:
        pts[0] = pts[keys[0]]
    if keys[-1] != X_GRID:
        pts[X_GRID] = pts[keys[-1]]
    keys = sorted(pts)
    # drop points that a straight line between neighbours reproduces
    kept = [keys[0]]
    for i in range(1, len(keys) - 1):
        a, b, c = kept[-1], keys[i], keys[i + 1]
        ya, yb, yc = pts[a], pts[b], pts[c]
        interp = ya + (yc - ya) * (b - a) / max(1, c - a)
        if abs(yb - interp) > tolerance:
            kept.append(b)
    kept.append(keys[-1])
    # still too many: keep the peak of each of ``max_points`` equal x bins
    if len(kept) > max(2, max_points):
        bins = max(2, max_points) - 2
        inner = kept[1:-1]
        chosen: dict[int, int] = {}
        for k in inner:
            slot = min(bins - 1, int((k / X_GRID) * bins))
            if slot not in chosen or pts[k] > pts[chosen[slot]]:
                chosen[slot] = k
        kept = [kept[0], *sorted(chosen.values()), kept[-1]]
    return [(k / X_GRID, round(pts[k], 3)) for k in kept]


def custom_value_curve(param: str, points: Sequence[tuple[float, float]], vmin: float, vmax: float, *, prefix: str = "E") -> str:
    values = ";".join(f"{_fmt(x)}:{_fmt(y)}" for x, y in points)
    return (
        f"{prefix}_VALUECURVE_{param}=Active=TRUE|Id=ID_VALUECURVE_{param}|Type=Custom|"
        f"Min={vmin:.2f}|Max={vmax:.2f}|RV=TRUE|Values={values}|"
    )


def parse_value_curve(text: str) -> dict[str, object]:
    """Inverse of :func:`custom_value_curve` (for tests and metrics)."""
    key, _, body = text.partition("=")
    out: dict[str, object] = {"key": key}
    for part in body.split("|"):
        if not part:
            continue
        k, _, v = part.partition("=")
        if k == "Values":
            out["Values"] = [tuple(float(n) for n in pair.split(":")) for pair in v.split(";") if pair]
        else:
            out[k] = v
    return out


def curve_value_at(points: Sequence[tuple[float, float]], x: float) -> float:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return float(np.interp(x, xs, ys))
