"""Preview the opt-in spatial audio visualizer without xLights.

Writes two PNGs:

* ``<name>_bands.png``  - mel-band heatmap (sub-bass at the bottom), onset
  novelty with its adaptive threshold, picked onsets and section labels.
* ``<name>_frames.png`` - a frame strip of per-pixel fields on a synthetic
  DNA double helix, a cone pixel tree and a 32x16 matrix (plus the layout's
  model centres when ``--layout`` is given): height-mapped mel spectrum,
  DNA phase wave and radial bloom from the base on accents, coloured by the
  frequency/chroma hue.

Examples::

    python tools/spatial_viz_preview.py --synthetic --out preview/
    python tools/spatial_viz_preview.py --audio "song.mp3" --start 60 --duration 4 \
        --layout path/to/xlights_rgbeffects.xml --out preview/
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from audio.mel_features import MelFeatureConfig, MelFeatures, compute_mel_features  # noqa: E402
from helix_spatial.audio_mapping import (  # noqa: E402
    SpatialCoords,
    chroma_to_hue,
    coords_from_points,
    distance_wave,
    frequency_to_hue,
    height_mapped_spectrum,
    helix_phase_wave,
    hsv_to_rgb,
)
from helix_viz.composition import section_scale_curve, select_accents  # noqa: E402

SECTION_COLORS = {"break": (60, 60, 90), "verse": (40, 110, 200), "build": (230, 140, 30), "chorus": (220, 40, 120)}


def synthetic_clip(seconds: float = 12.0, sr: int = 22050, seed: int = 7) -> tuple[np.ndarray, int]:
    """Kick on beats, bass line, hats on eighths, a chord that gets louder."""
    rng = np.random.RandomState(seed)
    t = np.arange(int(seconds * sr)) / sr
    y = np.zeros_like(t)
    bpm = 120.0
    beat = 60.0 / bpm
    for k in np.arange(0.0, seconds, beat):
        i = int(k * sr)
        n = min(len(t) - i, int(0.18 * sr))
        tt = np.arange(n) / sr
        y[i:i + n] += 0.9 * np.sin(2 * np.pi * (55 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
    for k in np.arange(beat / 2, seconds, beat / 2):
        i = int(k * sr)
        n = min(len(t) - i, int(0.04 * sr))
        y[i:i + n] += 0.25 * rng.randn(n) * np.exp(-np.arange(n) / (0.01 * sr))
    bass = 0.25 * np.sin(2 * np.pi * 55.0 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / (4 * beat)))
    swell = np.clip(t / seconds, 0, 1)
    chord = sum(np.sin(2 * np.pi * f * t) for f in (261.6, 329.6, 392.0, 523.3)) * 0.06 * (0.2 + swell)
    y = y + bass + chord
    return (y / max(1e-9, np.abs(y).max()) * 0.9).astype(np.float64), sr


# ---------------------------------------------------------------------------
# Synthetic geometry
# ---------------------------------------------------------------------------


def dna_helix(points_per_strand: int = 120, turns: float = 4.0) -> SpatialCoords:
    s = np.linspace(0.0, 1.0, points_per_strand)
    pts, path = [], []
    for strand in range(2):
        ang = 2 * np.pi * turns * s + strand * np.pi
        pts.append(np.stack([np.cos(ang), s * 6.0, np.sin(ang)], axis=1))
        path.append(s)
    return coords_from_points(np.vstack(pts), path_order=np.concatenate(path), origin="base_center")


def cone_tree(strings: int = 16, nodes: int = 40) -> SpatialCoords:
    pts, path = [], []
    for k in range(strings):
        ang = 2 * np.pi * k / strings
        h = np.linspace(0.0, 1.0, nodes)
        r = 1.0 - h
        pts.append(np.stack([r * np.cos(ang), h * 5.0, r * np.sin(ang)], axis=1))
        path.append((k + h) / strings)
    return coords_from_points(np.vstack(pts), path_order=np.concatenate(path), origin="base_center")


def matrix_grid(w: int = 32, h: int = 16) -> SpatialCoords:
    xs, ys = np.meshgrid(np.arange(w, dtype=float), np.arange(h, dtype=float))
    pts = np.stack([xs.ravel(), ys.ravel(), np.zeros(w * h)], axis=1)
    return coords_from_points(pts, path_order=xs.ravel(), origin="base_center")


# ---------------------------------------------------------------------------
# Field composite
# ---------------------------------------------------------------------------


def frame_colors(coords: SpatialCoords, features: MelFeatures, t: float, accents: list[tuple[float, float]], scale: np.ndarray, kind: str) -> np.ndarray:
    f = features.frame_at(t)
    bands = features.bands_smooth[:, f]
    sc = float(scale[f])
    spectrum = height_mapped_spectrum(coords.height01, bands, mode="meter" if kind == "matrix" else "energy", sigma=0.04) * sc
    low = float(bands[: max(1, len(bands) // 3)].mean())
    beat_speed = (features.tempo_bpm or 110.0) / 60.0 / 4.0
    dna = helix_phase_wave(coords.path01, coords.angle if kind != "matrix" else np.zeros(coords.count), t,
                           turns=3.0, speed_hz=beat_speed, strands=2, sharpness=5.0, energy=0.35 + 0.65 * low * sc)
    bloom = distance_wave(coords.distance01, t, accents, speed=1.4, width=0.09, decay_s=0.5)
    # hue from ~2 s of context (the XSQ planner uses whole segments), so the
    # colour follows the harmony instead of flickering frame to frame
    lo, hi = max(0, f - int(features.fps)), min(features.n_frames, f + int(features.fps) + 1)
    if features.chroma is not None:
        hue = chroma_to_hue(features.chroma[:, lo:hi].mean(axis=1))
    else:
        hue = frequency_to_hue(features.bands_smooth[:, lo:hi].mean(axis=1))
    h = np.where(dna > spectrum, hue + 0.5, hue + 0.35 * coords.height01)
    h = np.where(bloom > np.maximum(dna, spectrum), hue + 0.15, h)
    v = np.clip(np.maximum.reduce([spectrum * 0.8, dna, bloom]), 0.0, 1.0)
    return hsv_to_rgb(h, np.where(bloom > 0.6, 0.4, 1.0), v)


def _draw_points(img, box, coords: SpatialCoords, rgb: np.ndarray, *, dot: int = 2) -> None:
    from PIL import ImageDraw

    draw = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    xyz = coords.xyz
    xs = xyz[:, 0]
    ys = xyz[:, 1]
    zs = xyz[:, 2]
    def n(a):
        lo, hi = float(a.min()), float(a.max())
        return (a - lo) / (hi - lo) if hi - lo > 1e-9 else np.full_like(a, 0.5)
    px = x0 + 6 + n(xs) * (x1 - x0 - 12)
    py = y1 - 6 - n(ys) * (y1 - y0 - 12)
    depth = 0.55 + 0.45 * (1.0 - n(zs)) if np.ptp(zs) > 1e-9 else np.ones_like(zs)
    order = np.argsort(-zs, kind="stable")
    for i in order:
        c = tuple(int(255 * float(v) * float(depth[i])) for v in rgb[i])
        draw.ellipse([px[i] - dot, py[i] - dot, px[i] + dot, py[i] + dot], fill=c)


def render_frames(features: MelFeatures, start: float, duration: float, frames: int, out_png: Path, layout: Path | None = None) -> Path:
    from PIL import Image, ImageDraw

    models = [("DNA helix", dna_helix(), "helix", (110, 220)), ("pixel tree", cone_tree(), "tree", (110, 200)), ("matrix 32x16", matrix_grid(), "matrix", (150, 80))]
    if layout is not None:
        models.append(("layout scene", _layout_scene(layout), "scene", (220, 120)))
    accents = select_accents(features.onset_times_s, features.onset_strength, features.sections, min_strength=0.3)
    scale = section_scale_curve(features.times_s, features.sections)
    label_w = 90
    width = label_w + sum(0 for _ in models) + frames * max(m[3][0] for m in models) + 10
    tile_w = max(m[3][0] for m in models)
    rows_h = [m[3][1] for m in models]
    img = Image.new("RGB", (label_w + frames * tile_w + 10, 24 + sum(rows_h) + 8 * len(models)), (8, 8, 12))
    draw = ImageDraw.Draw(img)
    times = [start + duration * i / max(1, frames - 1) for i in range(frames)]
    for c, t in enumerate(times):
        draw.text((label_w + c * tile_w + 4, 6), f"{t:6.2f}s {features.section_at(t)[:6]}", fill=(200, 200, 200))
    y = 24
    for name, coords, kind, (w, h) in models:
        draw.text((6, y + h // 2 - 6), name, fill=(220, 220, 220))
        for c, t in enumerate(times):
            rgb = frame_colors(coords, features, t, accents, scale, "helix" if kind == "scene" else kind)
            _draw_points(img, (label_w + c * tile_w, y, label_w + c * tile_w + w, y + h), coords, rgb, dot=1 if kind == "matrix" else 2)
        y += h + 8
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def _layout_scene(layout: Path) -> SpatialCoords:
    from core import model_parser as xmp
    from helix_viz.targets import select_targets

    parsed = xmp.parse_layout(layout)
    targets = select_targets(parsed, parsed.models.keys())
    pts = np.array([t.center_xyz for t in targets], dtype=float) if targets else np.zeros((1, 3))
    return coords_from_points(pts, path_order=[t.path01 for t in targets] if targets else None, origin="base_center")


def render_bands(features: MelFeatures, out_png: Path, *, px_per_s: float = 20.0) -> Path:
    from PIL import Image, ImageDraw

    n_bands, n_frames = features.bands_smooth.shape
    width = max(200, int(features.duration_s * px_per_s))
    band_h, flux_h, sec_h = 22, 60, 14
    height = n_bands * band_h + flux_h + sec_h + 30
    img = Image.new("RGB", (width + 80, height), (10, 10, 14))
    draw = ImageDraw.Draw(img)
    cols = np.clip((np.arange(width) / px_per_s * features.fps).astype(int), 0, n_frames - 1)
    heat = features.bands_smooth[:, cols]
    rgb = (hsv_to_rgb(0.75 - 0.75 * heat, 1.0, 0.15 + 0.85 * heat) * 255).astype(np.uint8)
    for b in range(n_bands):
        row = rgb[b]
        y0 = 10 + (n_bands - 1 - b) * band_h  # sub-bass at the bottom
        strip = Image.fromarray(np.repeat(row[None, :, :], band_h - 2, axis=0), "RGB")
        img.paste(strip, (80, y0))
        draw.text((4, y0 + 4), features.band_names[b][:10], fill=(220, 220, 220))
    fy = 10 + n_bands * band_h + 4
    flux = features.flux[cols]
    th = features.flux_threshold[cols]
    for x in range(width):
        draw.line([(80 + x, fy + flux_h), (80 + x, fy + flux_h - int(flux[x] * flux_h))], fill=(90, 160, 255))
        ty = fy + flux_h - int(min(1.0, th[x]) * flux_h)
        draw.point((80 + x, ty), fill=(255, 200, 60))
    for t in features.onset_times_s:
        x = 80 + int(t * px_per_s)
        draw.line([(x, fy), (x, fy + 6)], fill=(255, 255, 255))
    draw.text((4, fy + 20), "flux", fill=(220, 220, 220))
    sy = fy + flux_h + 6
    for sec in features.sections:
        x0, x1 = 80 + int(sec.start_s * px_per_s), 80 + int(sec.end_s * px_per_s)
        draw.rectangle([x0, sy, max(x0, x1 - 1), sy + sec_h], fill=SECTION_COLORS.get(sec.label, (90, 90, 90)))
        draw.text((x0 + 2, sy + 1), sec.label, fill=(255, 255, 255))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--synthetic", action="store_true", help="use a generated 12 s test clip")
    ap.add_argument("--layout", type=Path, help="xlights_rgbeffects.xml: adds a scene row of model centres")
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--duration", type=float, default=4.0)
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--bands", type=int, default=6)
    ap.add_argument("--out", type=Path, default=Path("spatial_viz_preview"))
    args = ap.parse_args(argv)
    if args.synthetic or args.audio is None:
        y, sr = synthetic_clip()
        name = "synthetic"
    else:
        import librosa

        y, sr = librosa.load(str(args.audio), sr=None, mono=True)
        name = args.audio.stem.replace(" ", "_")
    features = compute_mel_features(y, sr, MelFeatureConfig(n_bands=args.bands))
    start = args.start
    if start is None:
        chorus = [s for s in features.sections if s.label == "chorus"]
        start = chorus[0].start_s if chorus else max(0.0, features.duration_s / 2 - args.duration / 2)
    start = float(min(max(0.0, start), max(0.0, features.duration_s - args.duration)))
    bands_png = render_bands(features, args.out / f"{name}_bands.png")
    frames_png = render_frames(features, start, args.duration, args.frames, args.out / f"{name}_frames.png", layout=args.layout)
    print(f"bands:  {bands_png}")
    print(f"frames: {frames_png}")
    print(f"tempo={features.tempo_bpm:.1f} onsets={len(features.onset_frames)} sections={[s.label for s in features.sections]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
