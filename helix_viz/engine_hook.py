"""Single entry point the sequencer calls when HELIX_SPATIAL_VIZ=1."""
from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Mapping

import numpy as np

from audio.mel_features import MelFeatureConfig, load_or_compute
from helix_viz.composition import StartBudget, burst_share, enforce_start_budget, resolve_layer_overlaps
from helix_viz.config import SpatialVizConfig, spatial_viz_enabled
from helix_viz.targets import select_targets
from helix_viz.visualizers import plan_all
from helix_viz.xsq_apply import PaletteRegistrar, apply_effects


def existing_start_windows(elements: Mapping[str, ET.Element], window_ms: int) -> tuple[int, dict[int, int]]:
    """Model rows in the sequence, and how many distinct rows start an effect per window."""
    per_window: dict[int, set[str]] = {}
    rows = 0
    for name, element in elements.items():
        if str(element.attrib.get("type", "model")).lower() != "model":
            continue
        rows += 1
        for layer in element:
            if not str(layer.tag).endswith("EffectLayer"):
                continue
            for eff in layer:
                if not str(eff.tag).endswith("Effect"):
                    continue
                try:
                    start = int(float(eff.attrib.get("startTime", "0")))
                except ValueError:
                    continue
                per_window.setdefault(start // window_ms, set()).add(name)
    return rows, {w: len(names) for w, names in per_window.items()}


def sidecar_path(out_path: Path) -> Path:
    return out_path.with_name(f"{out_path.stem}.spatial_viz.json")


def run_spatial_viz(
    *,
    xsq_root: ET.Element,
    elements: Mapping[str, ET.Element],
    parsed_layout: object,
    audio_path: Path,
    out_path: Path,
    y: np.ndarray | None = None,
    sr: int | None = None,
    log: Callable[[str], None] = print,
    registrar: PaletteRegistrar | None = None,
    env: Mapping[str, str] | None = None,
    use_cache: bool = True,
) -> dict[str, object] | None:
    if not spatial_viz_enabled(env):
        return None
    started = time.time()
    cfg = SpatialVizConfig.from_env(env)
    features = load_or_compute(Path(audio_path), MelFeatureConfig(), y=y, sr=sr, use_cache=use_cache)
    targets = select_targets(parsed_layout, elements.keys(), excluded_roles=cfg.excluded_roles, max_targets=cfg.max_targets)
    models = getattr(parsed_layout, "models", {})
    layout_model_count = sum(1 for name, m in models.items() if name in elements and not getattr(m, "is_submodel", False)) or len(targets)
    row_count, existing = existing_start_windows(elements, cfg.budget_window_ms)
    layout_cap = int(0.25 * row_count) if row_count else None
    segment_budget = StartBudget(existing, cap=layout_cap, window_ms=cfg.budget_window_ms)
    planned = resolve_layer_overlaps(plan_all(targets, features, cfg, segment_budget))
    kept, budget = enforce_start_budget(
        planned,
        layout_model_count=layout_model_count,
        window_ms=cfg.budget_window_ms,
        max_start_fraction=cfg.max_start_fraction,
        accent_start_fraction=cfg.accent_start_fraction,
        song_end_ms=int(round(features.duration_s * 1000)),
        existing_starts=existing,
        # whole-layout proxy: stay at or under 25% of all sequenced model rows
        whole_layout_cap=layout_cap,
    )
    kept = resolve_layer_overlaps(kept)
    written = apply_effects(xsq_root, elements, kept, position=cfg.layer_position, registrar=registrar)
    starts: dict[str, list[int]] = {}
    for eff in kept:
        starts.setdefault(eff.model, []).append(eff.start_ms)
    kinds: dict[str, int] = {}
    for t in targets:
        kinds[t.kind] = kinds.get(t.kind, 0) + 1
    summary: dict[str, object] = {
        "enabled": True,
        "config": cfg.as_dict(),
        "features": features.summary(),
        "targets": len(targets),
        "target_kinds": dict(sorted(kinds.items())),
        "layout_models": layout_model_count,
        "planned_effects": len(planned),
        "budget": budget,
        "viz_start_burst": burst_share(starts, layout_model_count, window_ms=500, threshold=0.25),
        **written,
        "runtime_s": round(time.time() - started, 2),
    }
    try:
        sidecar_path(Path(out_path)).write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    except OSError as exc:
        log(f"[WARN] Spatial viz sidecar not written: {exc!r}")
    log(
        "Spatial audio viz: "
        f"targets={len(targets)} effects={written['effects_written']} lanes={written['by_lane']} "
        f"dropped_accents={budget['dropped_accents']} burst_share={summary['viz_start_burst']['share']:.3f}"  # type: ignore[index]
    )
    return summary
