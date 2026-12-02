"""Pick the layout models the spatial visualizers may paint.

Targets are root RGB pixel models that have a row in the sequence. Band and
character props (singers, drummer, piano, guitar/bass characters) are left
alone so the canonical band keeps its own choreography. Each target gets
scene-normalized coordinates from ``helix_spatial.audio_mapping``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

import numpy as np

from core.orchestration_balance import model_role
from helix_spatial.audio_mapping import coords_from_points

KINDS = ("helix", "tree", "matrix", "line", "prop")
TALL_KINDS = {"helix", "tree", "matrix"}


@dataclass(frozen=True)
class VizTarget:
    name: str
    kind: str
    role: str
    center_xyz: tuple[float, float, float]
    extents_xyz: tuple[float, float, float]
    pixels: int
    height01: float = 0.0
    distance01: float = 0.0
    angle: float = 0.0
    path01: float = 0.0

    @property
    def tall(self) -> bool:
        return self.kind in TALL_KINDS


def classify_kind(name: str, display_as: str, extents_xyz: Sequence[float] = (0.0, 0.0, 0.0)) -> str:
    text = f"{name} {display_as}".lower().replace("_", " ").replace("-", " ")
    disp = (display_as or "").lower()
    if any(tok in text for tok in ("helix", "dna", "spiral")):
        return "helix"
    if "tree" in disp or " tree" in f" {text}":
        return "tree"
    if "matrix" in disp or any(tok in text for tok in ("matrix", "panel", "screen", "p10", "p5 ")):
        return "matrix"
    if any(tok in disp for tok in ("arch", "candy", "icicle", "single line", "poly line", "window", "polyline")):
        return "line"
    if any(tok in text for tok in ("arch", "cane", "roof", "eave", "icicle", "line", "outline")):
        return "line"
    ex = list(extents_xyz) + [0.0, 0.0, 0.0]
    if ex[1] > 1.6 * max(ex[0], ex[2], 1e-6) and ex[1] > 0:
        return "tree"
    return "prop"


def _excluded(name: str, role: str, excluded_roles: Iterable[str]) -> bool:
    norm = name.lower()
    if role in set(excluded_roles):
        return True
    return any(tok in norm for tok in ("hx_snow", "snowman", "face", "mouth", "eyes", "drum", "phoneme", "lyric"))


def select_targets(
    parsed_layout: object,
    element_names: Iterable[str],
    *,
    excluded_roles: Sequence[str] = ("singer", "percussion", "piano", "character"),
    max_targets: int = 400,
) -> list[VizTarget]:
    """Targets sorted by name, with scene coordinates filled in.

    ``parsed_layout`` is a ``core.model_parser.ParsedLayout``.
    """
    from core import spatial_scene

    scene = spatial_scene.build_scene(parsed_layout)  # type: ignore[arg-type]
    models: Mapping[str, object] = getattr(parsed_layout, "models", {})
    rows = set(element_names)
    picked: list[VizTarget] = []
    for name in sorted(models):
        model = models[name]
        if name not in rows:
            continue
        if getattr(model, "is_submodel", False):
            continue
        try:
            if not (model.is_pixel_model() and model.is_rgb_capable()):  # type: ignore[attr-defined]
                continue
        except Exception:
            continue
        role = model_role(name)
        if _excluded(name, role, excluded_roles):
            continue
        node = scene.nodes.get(name)
        if node is None:
            continue
        kind = classify_kind(name, getattr(model, "display_as", ""), node.extents_xyz)
        picked.append(
            VizTarget(
                name=name,
                kind=kind,
                role=role,
                center_xyz=tuple(float(v) for v in node.center_xyz),  # type: ignore[arg-type]
                extents_xyz=tuple(float(v) for v in node.extents_xyz),  # type: ignore[arg-type]
                pixels=int(getattr(model, "total_pixels", 0) or 0),
            )
        )
    picked = _limit(picked, max_targets)
    return place_targets(picked)


def _limit(targets: list[VizTarget], max_targets: int) -> list[VizTarget]:
    if len(targets) <= max_targets:
        return targets
    order = sorted(targets, key=lambda t: (0 if t.tall else 1, -t.pixels, t.name))
    keep = {t.name for t in order[:max_targets]}
    return [t for t in targets if t.name in keep]


def place_targets(targets: Sequence[VizTarget]) -> list[VizTarget]:
    """Fill in scene-normalized coordinates (height, distance, angle, path)."""
    if not targets:
        return []
    pts = np.array([t.center_xyz for t in targets], dtype=float)
    order = np.lexsort((pts[:, 2], pts[:, 0]))  # left -> right, then depth
    path_rank = np.empty(len(targets), dtype=float)
    path_rank[order] = np.arange(len(targets), dtype=float)
    coords = coords_from_points(pts, path_order=path_rank, origin="base_center")
    out: list[VizTarget] = []
    for i, t in enumerate(targets):
        out.append(
            VizTarget(
                name=t.name,
                kind=t.kind,
                role=t.role,
                center_xyz=t.center_xyz,
                extents_xyz=t.extents_xyz,
                pixels=t.pixels,
                height01=float(coords.height01[i]),
                distance01=float(coords.distance01[i]),
                angle=float(coords.angle[i]),
                path01=float(coords.path01[i]),
            )
        )
    return out
