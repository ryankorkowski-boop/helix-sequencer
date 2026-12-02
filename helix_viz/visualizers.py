"""Plan audio-reactive spatial effects for the XSQ (no XML here).

Per-pixel output is not something an XSQ can carry for arbitrary data, so each
visualizer pairs a *scene-level* spatial field (each model sampled at its
normalized height / distance / path position) with the closest native xLights
effect for the *in-model* structure, driven by custom value curves:

=============  =======================================  =========================================
visualizer     scene level (across models)              in-model (native effect + value curve)
=============  =======================================  =========================================
spectrum       low bands on low models, highs up top    Fill Up, Fill_Position = stacked mel meter,
                                                        palette gradient base->tip (tall models);
                                                        On, On_Transparency = band level (others)
dna            phase offset along the path              Spirals, 2-colour palette = two strands,
                                                        Thickness value curve = low-band energy
bloom          distance wave from a focal point         Shockwave from the base (tall models);
                                                        On fade (others); start = arrival time
sparkle        chorus only, staggered by path           Twinkle, Twinkle_Count value curve = treble
hue            chroma (or band centroid) per segment    palette colours
=============  =======================================  =========================================
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from audio.mel_features import MelFeatures, section_at
from helix_spatial.audio_mapping import chroma_to_hue, frequency_to_hue, hex_color
from helix_viz.composition import (
    DNA_TREE_SECTIONS,
    SPARKLE_SECTIONS,
    StartBudget,
    VizEffect,
    section_scale_curve,
    select_accents,
)
from helix_viz.config import SpatialVizConfig
from helix_viz.targets import VizTarget
from helix_viz.value_curves import custom_value_curve, simplify_curve

SECTION_BASE_HUE = {"break": 0.62, "verse": 0.58, "build": 0.08, "chorus": 0.92}


@dataclass(frozen=True)
class Segment:
    start_s: float
    end_s: float
    section: str


def _snap(t: float, beats: np.ndarray, tol: float = 0.3) -> float:
    if beats.size == 0:
        return t
    i = int(np.argmin(np.abs(beats - t)))
    return float(beats[i]) if abs(beats[i] - t) <= tol else t


def target_segments(
    target: VizTarget,
    features: MelFeatures,
    segment_s: float,
    budget: StartBudget | None = None,
) -> list[Segment]:
    """Fixed-length segments, offset by the target's path position.

    The offset spreads segment starts across the layout so the whole display
    never restarts at once; boundaries snap to the nearest beat. With a
    ``budget`` a boundary that would land in a full window moves to a later
    beat (up to 2 s) that still has room.
    """
    dur = float(features.duration_s)
    beats = np.asarray(features.beat_times_s, dtype=float)
    offset = (target.path01 % 1.0) * segment_s
    # Fade in left to right over the first few seconds instead of every
    # model starting at t=0 (that would read as one whole-layout start).
    lead = round((target.path01 % 1.0) * min(4.0, segment_s / 2.0), 3)
    lead = _fit(lead, beats, budget, dur, snap=False)
    bounds = [lead]
    t = offset
    while t < lead + 1.0:
        t += segment_s
    while t < dur - 1.0:
        snapped = _fit(_snap(t, beats), beats, budget, dur)
        if snapped - bounds[-1] >= 1.0 and snapped < dur - 0.25:
            bounds.append(snapped)
        t += segment_s
    if budget is not None:
        for b in bounds:
            budget.add(_ms(b))
    bounds.append(dur)
    segs: list[Segment] = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a < 0.25:
            continue
        mid = 0.5 * (a + b)
        segs.append(Segment(a, b, section_at(features.sections, mid)))
    return segs


def _fit(t: float, beats: np.ndarray, budget: StartBudget | None, dur: float, *, snap: bool = True, horizon: float = 2.0) -> float:
    if budget is None or budget.fits(_ms(t)):
        return t
    later = [float(b) for b in beats if t < b <= t + horizon] if snap else []
    later += [t + 0.5 * k for k in range(1, int(horizon / 0.5) + 1)]
    for cand in sorted(set(later)):
        if cand < dur - 0.25 and budget.fits(_ms(cand)):
            return cand
    return t


def _frames(features: MelFeatures, a: float, b: float) -> slice:
    return slice(features.frame_at(a), max(features.frame_at(a) + 2, features.frame_at(b) + 1))


def segment_hue(features: MelFeatures, seg: Segment, use_audio_hue: bool) -> float:
    if not use_audio_hue:
        return SECTION_BASE_HUE.get(seg.section, 0.58)
    sl = _frames(features, seg.start_s, seg.end_s)
    if features.chroma is not None:
        hue = chroma_to_hue(features.chroma[:, sl].mean(axis=1))
    else:
        hue = frequency_to_hue(features.bands_smooth[:, sl].mean(axis=1))
    return round(hue * 24.0) / 24.0  # quantized: bounded palette table


def _curve(features: MelFeatures, seg: Segment, values: np.ndarray, max_points: int) -> list[tuple[float, float]]:
    sl = _frames(features, seg.start_s, seg.end_s)
    t = features.times_s[sl]
    v = values[sl]
    x = (t - seg.start_s) / max(1e-6, seg.end_s - seg.start_s)
    return simplify_curve(x, v, max_points=max_points)


def _ms(t: float) -> int:
    return int(round(t * 1000.0))


SegmentMap = dict  # target name -> list[Segment]


def _segments_for(tgt: VizTarget, features: MelFeatures, cfg: SpatialVizConfig, segments: SegmentMap | None) -> list[Segment]:
    if segments is not None and tgt.name in segments:
        return segments[tgt.name]
    return target_segments(tgt, features, cfg.segment_s)


def plan_spectrum(targets: Sequence[VizTarget], features: MelFeatures, cfg: SpatialVizConfig, segments: SegmentMap | None = None) -> list[VizEffect]:
    scale = section_scale_curve(features.times_s, features.sections)
    bands = features.bands_smooth
    stacked = np.clip(bands.mean(axis=0), 0.0, 1.0) ** 0.8
    floor = float(cfg.bed_floor)
    use_hue = "hue" in cfg.modes
    out: list[VizEffect] = []
    for tgt in targets:
        if tgt.tall:
            level = floor + (1.0 - floor) * stacked * scale
        else:
            per_model = _band_at_height(bands, tgt.height01)
            level = floor + (1.0 - floor) * per_model * scale
        for seg in _segments_for(tgt, features, cfg, segments):
            hue = segment_hue(features, seg, use_hue)
            pts = _curve(features, seg, np.clip(level, 0.0, 1.0), cfg.vc_max_points)
            if tgt.tall:
                settings = ",".join([
                    "E_CHECKBOX_Fill_Color_Time=0",
                    "E_CHECKBOX_Fill_Offset_In_Pixels=0",
                    "E_CHECKBOX_Fill_Wrap=0",
                    "E_CHOICE_Fill_Direction=Up",
                    "E_SLIDER_Fill_Band_Size=0",
                    "E_SLIDER_Fill_Offset=0",
                    "E_SLIDER_Fill_Position=50",
                    custom_value_curve("Fill_Position", pts, 0.0, 100.0),
                    "E_SLIDER_Fill_Skip_Size=0",
                    "T_CHOICE_LayerMethod=Normal",
                ])
                palette = (hex_color(hue), hex_color(hue + 0.12), hex_color(hue + 0.25), hex_color(hue + 0.38))
                name = "Fill"
            else:
                trans = [(x, round(1.0 - y, 3)) for x, y in pts]
                settings = ",".join([
                    "E_CHECKBOX_On_Shimmer=0",
                    "E_TEXTCTRL_Eff_On_End=100",
                    "E_TEXTCTRL_Eff_On_Start=100",
                    "E_TEXTCTRL_On_Cycles=1.0",
                    "E_SLIDER_On_Transparency=0",
                    custom_value_curve("On_Transparency", trans, 0.0, 100.0),
                    "T_CHOICE_LayerMethod=Normal",
                ])
                palette = (hex_color(hue + 0.45 * tgt.height01),)
                name = "On"
            out.append(VizEffect(tgt.name, "bed", "spectrum", _ms(seg.start_s), _ms(seg.end_s), name, settings, palette))
    return out


def _band_at_height(bands: np.ndarray, height01: float) -> np.ndarray:
    """Scene-level height-mapped spectrum: interpolate bands at one height."""
    n = bands.shape[0]
    pos = float(np.clip(height01, 0.0, 1.0)) * (n - 1)
    lo = int(math.floor(pos))
    hi = min(n - 1, lo + 1)
    frac = pos - lo
    return (1.0 - frac) * bands[lo] + frac * bands[hi]


def plan_dna(targets: Sequence[VizTarget], features: MelFeatures, cfg: SpatialVizConfig, segments: SegmentMap | None = None) -> list[VizEffect]:
    bands = features.bands_smooth
    low = np.clip(bands[: max(1, bands.shape[0] // 3)].mean(axis=0), 0.0, 1.0)
    scale = section_scale_curve(features.times_s, features.sections)
    tempo = float(features.tempo_bpm) if features.tempo_bpm > 30 else 110.0
    use_hue = "hue" in cfg.modes
    out: list[VizEffect] = []
    for tgt in targets:
        if tgt.kind not in {"helix", "tree"}:
            continue
        wraps = 3.0 if tgt.kind == "helix" else 2.0
        direction = 1.0 if (int(round(tgt.path01 * 1000)) % 2 == 0) else -1.0
        for seg in _segments_for(tgt, features, cfg, segments):
            if seg.section == "break":
                continue
            if tgt.kind == "tree" and seg.section not in DNA_TREE_SECTIONS:
                continue
            seg_len = seg.end_s - seg.start_s
            cycles = float(np.clip(tempo / 60.0 * seg_len / 4.0, 0.5, 20.0)) * direction  # one turn per bar
            thick = np.clip(0.15 + 0.45 * low * scale, 0.0, 1.0)
            pts = _curve(features, seg, thick, cfg.vc_max_points)
            hue = segment_hue(features, seg, use_hue)
            sl = _frames(features, seg.start_s, seg.end_s)
            brightness = int(round(10 * np.clip(0.55 + 0.45 * float(scale[sl].mean()), 0.0, 1.0))) * 10
            settings = ",".join([
                "E_CHECKBOX_Spirals_3D=1",
                "E_CHECKBOX_Spirals_Blend=1",
                "E_CHECKBOX_Spirals_Grow=0",
                "E_CHECKBOX_Spirals_Reverse3D=0",
                "E_CHECKBOX_Spirals_Shrink=0",
                "E_SLIDER_Spirals_Count=1",
                f"E_SLIDER_Spirals_Rotation={int(round(wraps * 10))}",
                "E_SLIDER_Spirals_Thickness=30",
                custom_value_curve("Spirals_Thickness", pts, 0.0, 100.0),
                f"E_TEXTCTRL_Spirals_Movement={cycles:.1f}",
                "T_CHOICE_LayerMethod=Normal",
            ])
            palette = (hex_color(hue + 0.5), hex_color(hue + 0.5 + 1.0 / 3.0))
            out.append(VizEffect(tgt.name, "motion", "dna", _ms(seg.start_s), _ms(seg.end_s), "Spirals", settings, palette, brightness=brightness))
    return out


def _focal_points(targets: Sequence[VizTarget]) -> list[np.ndarray]:
    pts = np.array([t.center_xyz for t in targets], dtype=float)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    mid = (lo + hi) / 2.0
    base_y = lo[1]
    return [
        np.array([mid[0], base_y, mid[2]]),                      # centre base
        np.array([lo[0] + 0.2 * (hi[0] - lo[0]), base_y, mid[2]]),  # left
        np.array([lo[0] + 0.8 * (hi[0] - lo[0]), base_y, mid[2]]),  # right
    ]


def plan_bloom(targets: Sequence[VizTarget], features: MelFeatures, cfg: SpatialVizConfig, segments: SegmentMap | None = None) -> list[VizEffect]:
    if not targets:
        return []
    accents = select_accents(features.onset_times_s, features.onset_strength, features.sections, min_strength=cfg.accent_min_strength)
    pts = np.array([t.center_xyz for t in targets], dtype=float)
    span = float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0))) or 1.0
    focals = _focal_points(targets)
    use_hue = "hue" in cfg.modes
    out: list[VizEffect] = []
    dur_ms = int(round(features.duration_s * 1000))
    for k, (t, strength) in enumerate(accents):
        origin = focals[0] if features.section_at(t) == "chorus" and k % 2 == 0 else focals[k % len(focals)]
        dist = np.linalg.norm(pts - origin[None, :], axis=1) / span
        reach = cfg.bloom_reach * (0.6 + 0.4 * strength)
        seg = Segment(t, t + 0.5, features.section_at(t))
        hue = segment_hue(features, Segment(max(0.0, t - 2.0), t + 2.0, seg.section), use_hue)
        color = (hex_color(hue + 0.5), hex_color(hue + 0.5, 0.35, 1.0))
        peak = int(round(55 + 45 * strength))
        for i, tgt in enumerate(targets):
            if dist[i] > reach:
                continue
            start = t + float(dist[i]) / max(1e-6, cfg.bloom_speed)
            falloff = 1.0 - 0.6 * float(dist[i]) / max(1e-6, reach)
            length = 0.45 if seg.section == "chorus" else 0.6
            st, en = _ms(start), min(dur_ms, _ms(start + length))
            if en - st < 100:
                continue
            if tgt.tall:
                settings = ",".join([
                    "E_CHECKBOX_Shockwave_Blend_Edges=1",
                    "E_CHECKBOX_Shockwave_Scale=1",
                    "E_SLIDER_Shockwave_Accel=2",
                    "E_SLIDER_Shockwave_CenterX=50",
                    "E_SLIDER_Shockwave_CenterY=10",
                    "E_SLIDER_Shockwave_End_Radius=120",
                    "E_SLIDER_Shockwave_End_Width=6",
                    "E_SLIDER_Shockwave_Start_Radius=1",
                    "E_SLIDER_Shockwave_Start_Width=30",
                    "T_CHOICE_LayerMethod=Normal",
                ])
                name = "Shockwave"
            else:
                settings = ",".join([
                    "E_CHECKBOX_On_Shimmer=0",
                    "E_TEXTCTRL_Eff_On_End=0",
                    f"E_TEXTCTRL_Eff_On_Start={int(round(peak * falloff))}",
                    "E_TEXTCTRL_On_Cycles=1.0",
                    "T_CHOICE_LayerMethod=Normal",
                ])
                name = "On"
            out.append(VizEffect(tgt.name, "accent", "bloom", st, en, name, settings, color, strength=float(strength) * falloff))
    return out


def plan_sparkle(targets: Sequence[VizTarget], features: MelFeatures, cfg: SpatialVizConfig, segments: SegmentMap | None = None) -> list[VizEffect]:
    bands = features.bands_smooth
    treble = np.clip(bands[-max(1, bands.shape[0] // 3):].mean(axis=0), 0.0, 1.0)
    use_hue = "hue" in cfg.modes
    out: list[VizEffect] = []
    for sec in features.sections:
        if sec.label not in SPARKLE_SECTIONS or sec.end_s - sec.start_s < 2.0:
            continue
        stagger = min(4.0, (sec.end_s - sec.start_s) / 2.0)
        for tgt in targets:
            if tgt.kind in {"helix", "tree"}:
                continue  # those carry the DNA spiral in the motion layer
            start = sec.start_s + tgt.path01 * stagger
            seg = Segment(start, sec.end_s, sec.label)
            pts = _curve(features, seg, 0.1 + 0.5 * treble, cfg.vc_max_points)
            hue = segment_hue(features, seg, use_hue)
            settings = ",".join([
                "E_CHECKBOX_Twinkle_ReRandom=0",
                "E_CHECKBOX_Twinkle_Strobe=0",
                "E_CHOICE_Twinkle_Style=New Render Method",
                "E_SLIDER_Twinkle_Count=10",
                custom_value_curve("Twinkle_Count", pts, 2.0, 100.0),
                "E_SLIDER_Twinkle_Steps=30",
                "T_CHOICE_LayerMethod=Normal",
            ])
            out.append(VizEffect(tgt.name, "motion", "sparkle", _ms(start), _ms(sec.end_s), "Twinkle", settings, ("#F8FAFC", hex_color(hue, 0.4, 1.0)), brightness=80))
    return out


PLANNERS = {
    "spectrum": plan_spectrum,
    "dna": plan_dna,
    "bloom": plan_bloom,
    "sparkle": plan_sparkle,
}


def plan_all(
    targets: Sequence[VizTarget],
    features: MelFeatures,
    cfg: SpatialVizConfig,
    budget: StartBudget | None = None,
) -> list[VizEffect]:
    """All enabled lanes. Bed and DNA share one segment grid per target."""
    segments = {t.name: target_segments(t, features, cfg.segment_s, budget) for t in sorted(targets, key=lambda t: t.name)}
    effects: list[VizEffect] = []
    for mode in ("spectrum", "dna", "sparkle", "bloom"):
        if mode in cfg.modes:
            effects.extend(PLANNERS[mode](targets, features, cfg, segments))
    return effects
