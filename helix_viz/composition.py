"""Layer stack, section-aware intensity and the whole-layout start budget.

Layer stack (top to bottom inside the viz block)::

    accent  - bloom / distance-wave hits on strong onsets
    motion  - DNA spirals on helixes and trees, chorus sparkle on the rest
    bed     - mel spectrum (height-mapped), always on, value-curve driven

Restraint follows the #212 whole-layout flash-cap idea: in any
``budget_window_ms`` window only ``max_start_fraction`` of the *whole layout*
may start a viz effect, accents get at most ``accent_start_fraction`` of
that, and accents keep a per-section minimum gap. Bed and motion effects are
long, path-staggered segments, so they rarely spend budget at all.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from typing import Iterable, Sequence

import numpy as np

LAYER_ORDER: tuple[str, ...] = ("accent", "motion", "bed")
LAYER_NAMES: dict[str, str] = {
    "accent": "Helix Spatial Viz Accent",
    "motion": "Helix Spatial Viz Motion",
    "bed": "Helix Spatial Viz Bed",
}

SECTION_INTENSITY: dict[str, float] = {"break": 0.35, "verse": 0.6, "build": 0.8, "chorus": 1.0}
ACCENT_MIN_GAP_S: dict[str, float | None] = {"break": None, "verse": 3.0, "build": 1.5, "chorus": 1.0}
# which sections may run the DNA spiral on plain trees (helix models always may, except in a break)
DNA_TREE_SECTIONS = {"build", "chorus"}
SPARKLE_SECTIONS = {"chorus"}


@dataclass(frozen=True)
class VizEffect:
    model: str
    layer: str           # accent | motion | bed
    lane: str            # spectrum | dna | bloom | sparkle
    start_ms: int
    end_ms: int
    name: str            # xLights effect name
    settings: str
    palette: tuple[str, ...]
    brightness: int = 100
    strength: float = 1.0
    # Optional effect brightness envelope (x 0..1 over the effect, y = brightness
    # 0..1 where 1 = 100%). Written as the palette's C_VALUECURVE_Brightness,
    # which xLights applies on any layer (On_Transparency is ignored when the
    # effect is the only thing rendering on a model, so it cannot carry a level).
    brightness_curve: tuple[tuple[float, float], ...] | None = None

    def shifted(self, delta_ms: int) -> "VizEffect":
        return replace(self, start_ms=self.start_ms + delta_ms, end_ms=self.end_ms + delta_ms)


def section_scale_curve(times_s: np.ndarray, sections: Sequence[object]) -> np.ndarray:
    """Per-frame intensity multiplier; builds ramp up toward the next section."""
    t = np.asarray(times_s, dtype=float)
    out = np.full(t.shape, SECTION_INTENSITY["verse"])
    for sec in sections:
        start, end, label = float(sec.start_s), float(sec.end_s), str(sec.label)  # type: ignore[attr-defined]
        mask = (t >= start) & (t < end)
        if not np.any(mask):
            continue
        if label == "build":
            frac = (t[mask] - start) / max(1e-6, end - start)
            out[mask] = SECTION_INTENSITY["verse"] + (SECTION_INTENSITY["chorus"] - SECTION_INTENSITY["verse"]) * frac
        else:
            out[mask] = SECTION_INTENSITY.get(label, SECTION_INTENSITY["verse"])
    return out


def select_accents(
    onset_times_s: Sequence[float],
    onset_strength: Sequence[float],
    sections: Sequence[object],
    *,
    min_strength: float = 0.3,
) -> list[tuple[float, float]]:
    """Strong onsets that respect the per-section minimum gap."""
    from audio.mel_features import section_at

    picked: list[tuple[float, float]] = []
    last = -1e9
    for t, s in sorted(zip((float(v) for v in onset_times_s), (float(v) for v in onset_strength))):
        if s < min_strength:
            continue
        gap = ACCENT_MIN_GAP_S.get(section_at(sections, t))  # type: ignore[arg-type]
        if gap is None:
            continue
        if t - last < gap:
            continue
        picked.append((t, s))
        last = t
    return picked


class StartBudget:
    """Shared per-window count of models starting an effect.

    Seeded with the existing show's starts so long viz segments choose
    boundaries in windows that still have room under the whole-layout cap.
    """

    def __init__(self, existing: dict[int, int] | None = None, *, cap: int | None = None, window_ms: int = 500) -> None:
        self.window_ms = int(window_ms)
        self.cap = cap
        self.counts: dict[int, int] = defaultdict(int)
        for w, n in (existing or {}).items():
            self.counts[int(w)] = int(n)

    def fits(self, t_ms: int) -> bool:
        return self.cap is None or self.counts[int(t_ms) // self.window_ms] + 1 <= self.cap

    def add(self, t_ms: int) -> None:
        self.counts[int(t_ms) // self.window_ms] += 1


def window_start_counts(starts_ms: Iterable[int], window_ms: int) -> dict[int, int]:
    counts: dict[int, int] = defaultdict(int)
    for st in starts_ms:
        counts[int(st) // int(window_ms)] += 1
    return counts


def enforce_start_budget(
    effects: Sequence[VizEffect],
    *,
    layout_model_count: int,
    window_ms: int = 500,
    max_start_fraction: float = 0.22,
    accent_start_fraction: float = 0.10,
    max_delay_ms: int = 4000,
    song_end_ms: int | None = None,
    existing_starts: dict[int, int] | None = None,
    whole_layout_cap: int | None = None,
) -> tuple[list[VizEffect], dict[str, int]]:
    """Cap how many models may start a viz effect in any window.

    Bed and motion segments are placed first (they are staggered and long);
    sparkle effects that do not fit are delayed by whole windows; accents
    that do not fit, or exceed their own cap, are dropped. Deterministic:
    ties resolve by (start, model).

    ``existing_starts`` (window index -> models already starting an effect in
    the main show) plus ``whole_layout_cap`` make the check whole-layout: an
    accent or sparkle may not push a window past the cap when added to what
    the existing sequence already starts there.
    """
    cap_all = max(1, int(np.floor(max_start_fraction * max(1, layout_model_count))))
    cap_accent = max(1, int(np.floor(accent_start_fraction * max(1, layout_model_count))))
    total: dict[int, int] = defaultdict(int)
    accent: dict[int, int] = defaultdict(int)
    kept: list[VizEffect] = []
    stats = {"dropped_accents": 0, "delayed": 0, "dropped_other": 0, "cap_all": cap_all, "cap_accent": cap_accent}
    base = existing_starts or {}
    layout_cap = whole_layout_cap if whole_layout_cap is not None else 10**9
    stats["whole_layout_cap"] = int(min(layout_cap, 10**9))

    def fits(window: int) -> bool:
        return total[window] + 1 <= cap_all and base.get(window, 0) + total[window] + 1 <= layout_cap

    priority = {"bed": 0, "motion": 1, "accent": 2}
    lane_priority = {"spectrum": 0, "dna": 1, "sparkle": 2, "bloom": 3}
    ordered = sorted(
        effects,
        key=lambda e: (priority.get(e.layer, 9), lane_priority.get(e.lane, 9), -e.strength if e.layer == "accent" else 0.0, e.start_ms, e.model),
    )
    for eff in ordered:
        w = eff.start_ms // window_ms
        if eff.layer == "accent":
            if not fits(w) or accent[w] + 1 > cap_accent:
                stats["dropped_accents"] += 1
                continue
            total[w] += 1
            accent[w] += 1
            kept.append(eff)
            continue
        if eff.lane == "sparkle":
            moved = eff
            while not fits(moved.start_ms // window_ms) and moved.start_ms - eff.start_ms < max_delay_ms:
                moved = replace(moved, start_ms=moved.start_ms + window_ms)
            if not fits(moved.start_ms // window_ms) or moved.start_ms >= moved.end_ms - 200:
                stats["dropped_other"] += 1
                continue
            if moved is not eff:
                stats["delayed"] += 1
            total[moved.start_ms // window_ms] += 1
            kept.append(moved)
            continue
        total[w] += 1  # bed/motion: always kept (they are the continuous look)
        kept.append(eff)
    kept.sort(key=lambda e: (e.model, LAYER_ORDER.index(e.layer) if e.layer in LAYER_ORDER else 9, e.start_ms))
    return kept, stats


def resolve_layer_overlaps(effects: Sequence[VizEffect]) -> list[VizEffect]:
    """One effect at a time per (model, layer): trim the earlier one."""
    by_key: dict[tuple[str, str], list[VizEffect]] = defaultdict(list)
    for eff in effects:
        by_key[(eff.model, eff.layer)].append(eff)
    out: list[VizEffect] = []
    for key in sorted(by_key):
        row = sorted(by_key[key], key=lambda e: (e.start_ms, e.end_ms))
        cleaned: list[VizEffect] = []
        for eff in row:
            if cleaned and eff.start_ms < cleaned[-1].end_ms:
                prev = cleaned[-1]
                if eff.start_ms - prev.start_ms >= 100:
                    cleaned[-1] = replace(prev, end_ms=eff.start_ms)
                else:
                    continue  # the later one would be a sliver; keep the first
            if eff.end_ms - eff.start_ms >= 50:
                cleaned.append(eff)
        out.extend(cleaned)
    return out


def burst_share(starts_by_model: dict[str, list[int]], model_count: int, *, window_ms: int = 500, threshold: float = 0.25) -> dict[str, float]:
    """XSQ flash proxy: share of windows in which > threshold of models start."""
    windows: dict[int, set[str]] = defaultdict(set)
    last = 0
    for model, starts in starts_by_model.items():
        for st in starts:
            windows[int(st) // window_ms].add(model)
            last = max(last, int(st))
    n_windows = max(1, last // window_ms + 1)
    over = sum(1 for models in windows.values() if len(models) > threshold * max(1, model_count))
    peak = max((len(m) for m in windows.values()), default=0)
    return {"windows": n_windows, "over_threshold": over, "share": over / n_windows, "peak_fraction": peak / max(1, model_count)}
