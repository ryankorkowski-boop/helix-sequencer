"""Spatial primitives that map mel-band audio features onto 3-D points.

Every function is pure numpy and deterministic. Points are described by
``SpatialCoords``: normalized height, radius from a vertical axis, angle
around that axis, position along a strand/path, and distance from an origin.
The same primitives drive the per-pixel preview (``tools/spatial_viz_preview.py``)
and the model-level XSQ visualizers in ``helix_viz``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np


@dataclass(frozen=True)
class SpatialCoords:
    xyz: np.ndarray        # (N, 3) raw layout coordinates
    height01: np.ndarray   # (N,) 0 = base, 1 = top
    radius01: np.ndarray   # (N,) distance from the vertical axis, 0..1
    angle: np.ndarray      # (N,) radians around the vertical axis, 0..2pi
    path01: np.ndarray     # (N,) position along the strand / path, 0..1
    distance01: np.ndarray  # (N,) distance from the origin, 0..1

    @property
    def count(self) -> int:
        return int(self.xyz.shape[0])


def _norm01(values: np.ndarray) -> np.ndarray:
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return v
    lo, hi = float(v.min()), float(v.max())
    if hi - lo <= 1e-9:
        return np.zeros_like(v)
    return (v - lo) / (hi - lo)


def coords_from_points(
    points: Sequence[Sequence[float]] | np.ndarray,
    *,
    path_order: Sequence[float] | None = None,
    origin: str | Sequence[float] = "base_center",
    axis_xz: tuple[float, float] | None = None,
    height_range: tuple[float, float] | None = None,
) -> SpatialCoords:
    """Normalize raw xLights coordinates (x right, y up, z depth).

    * ``height01`` uses y (or ``height_range`` so several models share a scale),
    * radius/angle are measured around a vertical axis through ``axis_xz``
      (defaults to the x/z centre). Flat (z-constant) layouts degrade to
      left/right distance, which is still a usable radial ordering,
    * ``path01`` is the strand order (point index by default),
    * ``distance01`` is the euclidean distance from ``origin``: ``"base_center"``
      (bottom centre, good for trees), ``"center"`` or an explicit xyz.
    """
    xyz = np.asarray(points, dtype=float).reshape(-1, 3)
    n = xyz.shape[0]
    if n == 0:
        empty = np.zeros(0)
        return SpatialCoords(xyz, empty, empty, empty, empty, empty)
    x, y, z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    if height_range is not None and height_range[1] - height_range[0] > 1e-9:
        height01 = np.clip((y - height_range[0]) / (height_range[1] - height_range[0]), 0.0, 1.0)
    else:
        height01 = _norm01(y)
    cx, cz = axis_xz if axis_xz is not None else ((x.min() + x.max()) / 2.0, (z.min() + z.max()) / 2.0)
    dx, dz = x - cx, z - cz
    radius = np.hypot(dx, dz)
    rmax = float(radius.max())
    radius01 = radius / rmax if rmax > 1e-9 else np.zeros(n)
    angle = np.mod(np.arctan2(dz, dx), 2.0 * math.pi)
    if path_order is None:
        path01 = np.arange(n, dtype=float) / max(1, n - 1)
    else:
        path01 = _norm01(np.asarray(path_order, dtype=float))
    if isinstance(origin, str):
        if origin == "center":
            o = np.array([(x.min() + x.max()) / 2.0, (y.min() + y.max()) / 2.0, (z.min() + z.max()) / 2.0])
        else:  # base_center
            o = np.array([(x.min() + x.max()) / 2.0, y.min(), (z.min() + z.max()) / 2.0])
    else:
        o = np.asarray(origin, dtype=float).reshape(3)
    dist = np.linalg.norm(xyz - o[None, :], axis=1)
    dmax = float(dist.max())
    distance01 = dist / dmax if dmax > 1e-9 else np.zeros(n)
    return SpatialCoords(xyz=xyz, height01=height01, radius01=radius01, angle=angle, path01=path01, distance01=distance01)


# ---------------------------------------------------------------------------
# Band interpolation and smoothing
# ---------------------------------------------------------------------------


def interpolate_bands(position01: np.ndarray, band_values: Sequence[float] | np.ndarray) -> np.ndarray:
    """Linear interpolation of N band values placed evenly on 0..1."""
    bands = np.asarray(band_values, dtype=float).reshape(-1)
    pos = np.clip(np.asarray(position01, dtype=float), 0.0, 1.0)
    if bands.size == 1:
        return np.full(pos.shape, float(bands[0]))
    anchors = np.linspace(0.0, 1.0, bands.size)
    return np.interp(pos, anchors, bands)


def spatial_smooth(values: np.ndarray, positions: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian kernel smoothing over a 1-D pixel coordinate (Nadaraya-Watson).

    ``sigma`` is in the units of ``positions`` (usually 0..1). Works for
    unevenly spaced pixels; chunked so large models stay cheap.
    """
    v = np.asarray(values, dtype=float)
    p = np.asarray(positions, dtype=float)
    if sigma <= 0.0 or v.size < 2:
        return v.copy()
    out = np.empty_like(v)
    chunk = 2048
    for start in range(0, v.size, chunk):
        sub = p[start:start + chunk, None]
        w = np.exp(-0.5 * ((sub - p[None, :]) / sigma) ** 2)
        out[start:start + chunk] = (w @ v) / np.maximum(w.sum(axis=1), 1e-12)
    return out


# ---------------------------------------------------------------------------
# Field primitives (all return 0..1 intensity per point)
# ---------------------------------------------------------------------------


def height_mapped_spectrum(
    height01: np.ndarray,
    band_values: Sequence[float] | np.ndarray,
    *,
    mode: str = "energy",
    sigma: float = 0.0,
    floor: float = 0.0,
) -> np.ndarray:
    """Low bands at the base, high bands at the tips.

    ``energy``: each pixel glows with the band at its height.
    ``meter``: each band owns a horizontal slice and fills it from the
    bottom of the slice up to the band level (a stacked VU look).
    """
    h = np.clip(np.asarray(height01, dtype=float), 0.0, 1.0)
    bands = np.clip(np.asarray(band_values, dtype=float).reshape(-1), 0.0, 1.0)
    if mode == "meter":
        n = bands.size
        slot = np.minimum((h * n).astype(int), n - 1)
        within = h * n - slot
        out = (within <= bands[slot] + 1e-9).astype(float) * np.maximum(bands[slot], 0.15)
        out = np.where(bands[slot] <= 1e-6, 0.0, out)
    else:
        out = interpolate_bands(h, bands)
    if sigma > 0.0:
        out = spatial_smooth(out, h, sigma)
    return np.clip(np.maximum(out, floor if np.any(bands > 0) else 0.0), 0.0, 1.0)


def helix_phase_wave(
    path01: np.ndarray,
    angle: np.ndarray,
    t_s: float,
    *,
    turns: float = 3.0,
    speed_hz: float = 0.5,
    strands: int = 2,
    sharpness: float = 6.0,
    energy: float = 1.0,
    phase_offset: float = 0.0,
) -> np.ndarray:
    """DNA / spiral wave travelling along a strand.

    Phase advances ``turns`` cycles over the strand and moves at
    ``speed_hz``; ``strands`` copies are spaced evenly in phase (2 = DNA).
    Pixel angle is added so a physical spiral lines up with its wrap.
    """
    s = np.asarray(path01, dtype=float)
    a = np.asarray(angle, dtype=float)
    base_phase = 2.0 * math.pi * (turns * s - speed_hz * t_s) + a + phase_offset
    out = np.zeros_like(s)
    for k in range(max(1, int(strands))):
        ph = base_phase + 2.0 * math.pi * k / max(1, int(strands))
        out = np.maximum(out, ((1.0 + np.cos(ph)) * 0.5) ** sharpness)
    return np.clip(out * float(np.clip(energy, 0.0, 1.0)), 0.0, 1.0)


def radial_bloom(
    distance01: np.ndarray,
    t_since_s: float,
    *,
    speed: float = 1.6,
    width: float = 0.12,
    decay_s: float = 0.6,
    strength: float = 1.0,
    fill: bool = False,
) -> np.ndarray:
    """An expanding ring (or filled disc) from the origin, fading with time."""
    d = np.asarray(distance01, dtype=float)
    if t_since_s < 0.0:
        return np.zeros_like(d)
    front = speed * t_since_s
    amp = strength * math.exp(-t_since_s / max(1e-6, decay_s))
    if fill:
        core = np.where(d <= front, 1.0, np.exp(-0.5 * ((d - front) / max(1e-6, width)) ** 2))
    else:
        core = np.exp(-0.5 * ((d - front) / max(1e-6, width)) ** 2)
    return np.clip(core * amp, 0.0, 1.0)


def distance_wave(
    distance01: np.ndarray,
    t_s: float,
    events: Iterable[tuple[float, float]],
    *,
    speed: float = 1.6,
    width: float = 0.10,
    decay_s: float = 0.7,
    horizon_s: float = 3.0,
) -> np.ndarray:
    """Superpose blooms from ``(event_time_s, strength)`` events (max-combined)."""
    d = np.asarray(distance01, dtype=float)
    out = np.zeros_like(d)
    for when, strength in events:
        dt = t_s - float(when)
        if dt < 0.0 or dt > horizon_s:
            continue
        out = np.maximum(out, radial_bloom(d, dt, speed=speed, width=width, decay_s=decay_s, strength=float(strength)))
    return out


def arrival_delay_s(distance01: np.ndarray, speed: float) -> np.ndarray:
    """When a wave front launched at t=0 reaches each point."""
    return np.asarray(distance01, dtype=float) / max(1e-6, float(speed))


# ---------------------------------------------------------------------------
# Color
# ---------------------------------------------------------------------------


def band_centroid01(band_values: Sequence[float] | np.ndarray) -> float:
    b = np.clip(np.asarray(band_values, dtype=float).reshape(-1), 0.0, None)
    if b.size <= 1 or b.sum() <= 1e-9:
        return 0.0
    return float((b * np.linspace(0.0, 1.0, b.size)).sum() / b.sum())


def frequency_to_hue(band_values: Sequence[float] | np.ndarray, *, hue_low: float = 0.0, hue_high: float = 0.78) -> float:
    """Bass-heavy -> red, treble-heavy -> violet (hue in 0..1)."""
    c = band_centroid01(band_values)
    return float(hue_low + (hue_high - hue_low) * c) % 1.0


def chroma_to_hue(chroma_frame: Sequence[float] | np.ndarray, *, circle_of_fifths: bool = True) -> float:
    """Dominant pitch class -> hue. Fifths ordering keeps related keys close."""
    c = np.asarray(chroma_frame, dtype=float).reshape(-1)
    if c.size != 12 or c.sum() <= 1e-12:
        return 0.0
    pc = int(np.argmax(c))
    if circle_of_fifths:
        pc = (pc * 7) % 12
    return pc / 12.0


def hsv_to_rgb(h: np.ndarray | float, s: np.ndarray | float, v: np.ndarray | float) -> np.ndarray:
    """Vectorized HSV (0..1) -> RGB (0..1); returns shape (..., 3)."""
    h = np.mod(np.asarray(h, dtype=float), 1.0)
    s = np.clip(np.asarray(s, dtype=float), 0.0, 1.0)
    v = np.clip(np.asarray(v, dtype=float), 0.0, 1.0)
    h, s, v = np.broadcast_arrays(h, s, v)
    i = np.floor(h * 6.0).astype(int) % 6
    f = h * 6.0 - np.floor(h * 6.0)
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    r = np.choose(i, [v, q, p, p, t, v])
    g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return np.stack([r, g, b], axis=-1)


def hex_color(h: float, s: float = 1.0, v: float = 1.0) -> str:
    r, g, b = (int(round(c * 255)) for c in hsv_to_rgb(h, s, v))
    return f"#{r:02X}{g:02X}{b:02X}"
