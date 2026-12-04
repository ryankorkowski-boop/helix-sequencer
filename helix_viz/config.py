"""Flag and tuning for the opt-in spatial visualizer."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Mapping

ENV_FLAG = "HELIX_SPATIAL_VIZ"
ENV_MODES = "HELIX_SPATIAL_VIZ_MODES"
ENV_LAYER = "HELIX_SPATIAL_VIZ_LAYER"
ENV_CONFIG = "HELIX_SPATIAL_VIZ_CONFIG"

ALL_MODES: tuple[str, ...] = ("spectrum", "dna", "bloom", "sparkle", "hue")
_TRUE = {"1", "true", "yes", "on"}


def spatial_viz_enabled(env: Mapping[str, str] | None = None) -> bool:
    source = os.environ if env is None else env
    return str(source.get(ENV_FLAG, "")).strip().lower() in _TRUE


@dataclass(frozen=True)
class SpatialVizConfig:
    modes: tuple[str, ...] = ALL_MODES
    # "split" (default): accent + motion above the existing show, the bed under
    # it; "top": all three above; "bottom": all three under.
    layer_position: str = "split"
    # Long, path-staggered segments: value curves carry the motion, and only
    # ~1/16 of the targets start a new bed effect in any 500 ms window.
    segment_s: float = 8.0
    vc_max_points: int = 120
    # Restraint (#212 idea): share of the whole layout allowed to *start* any
    # viz effect inside one window, and the extra share accents may use.
    budget_window_ms: int = 500
    max_start_fraction: float = 0.22
    accent_start_fraction: float = 0.10
    accent_min_strength: float = 0.30
    bloom_speed: float = 0.9          # scene distance units per second
    bloom_reach: float = 0.55         # how far one accent travels (0..1)
    bed_floor: float = 0.12
    # Ceiling of the colour bed's brightness, so accents still read above it.
    bed_max: float = 0.70
    # Window for local (rolling) contrast of the band levels. Whole-song
    # normalised mel levels sit high and flat in a dense mix; local contrast
    # restores the musical movement the value curves need.
    contrast_window_s: float = 4.0
    # Shorter window for the fast lanes (tree meter, DNA thickness).
    meter_window_s: float = 1.5
    max_targets: int = 400
    excluded_roles: tuple[str, ...] = ("singer", "percussion", "piano", "character")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "SpatialVizConfig":
        source = os.environ if env is None else env
        cfg = cls()
        path = str(source.get(ENV_CONFIG, "")).strip()
        if path:
            cfg = cfg.merged(json.loads(Path(path).read_text(encoding="utf-8")))
        modes = str(source.get(ENV_MODES, "")).strip()
        if modes:
            picked = tuple(m.strip().lower() for m in modes.split(",") if m.strip().lower() in ALL_MODES)
            cfg = replace(cfg, modes=picked)
        layer = str(source.get(ENV_LAYER, "")).strip().lower()
        if layer in {"top", "bottom", "split"}:
            cfg = replace(cfg, layer_position=layer)
        return cfg

    def merged(self, data: Mapping[str, object]) -> "SpatialVizConfig":
        known = {f.name for f in fields(self)}
        updates: dict[str, object] = {}
        for key, value in dict(data).items():
            if key not in known:
                continue
            current = getattr(self, key)
            if isinstance(current, tuple):
                updates[key] = tuple(value)  # type: ignore[arg-type]
            else:
                updates[key] = type(current)(value)  # type: ignore[call-arg]
        return replace(self, **updates)

    def as_dict(self) -> dict[str, object]:
        return {f.name: (list(getattr(self, f.name)) if isinstance(getattr(self, f.name), tuple) else getattr(self, f.name)) for f in fields(self)}
