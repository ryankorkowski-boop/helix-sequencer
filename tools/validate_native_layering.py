"""E06: validate role, spatial, group/submodel and blend output natively.

Checks what xLights will actually load from an XSQ, not Helix's inline
``settings`` attribute:

* every placed effect resolves to a valid ``EffectDB`` row (``ref``);
* the inline Helix settings, when present, equal that native row, so blend
  keys, dim levels and fades written by post passes are not dropped;
* blend keys use official xLights 2026.19 labels, and Canvas effects name
  their source layers;
* no two effects overlap on one native layer;
* with a layout, each Element's ``type`` matches the layout
  (model / modelGroup / submodel).

Usage::

    python -m tools.validate_native_layering show.xsq [--layout xlights_rgbeffects.xml] [--json out.json]

Exit status is 1 when any check fails. Deterministic; no audio or render.
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable

from xlights.layer_blend import XLIGHTS_LAYER_METHODS

_LAYER_TAGS = {"EffectLayer", "SubModelEffectLayer"}


def _settings_map(value: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in (value or "").split(","):
        if "=" in part:
            key, _, val = part.partition("=")
            out[key] = val
    return out


def _ms(effect: ET.Element, key: str) -> int:
    try:
        return int(float(effect.get(key, "0") or 0))
    except ValueError:
        return 0


def _layers(root: ET.Element) -> Iterable[tuple[ET.Element, int, ET.Element]]:
    effects_root = root.find("ElementEffects")
    if effects_root is None:
        return
    for element in effects_root.findall("Element"):
        if (element.get("type") or "") == "timing":
            continue
        index = 0
        for layer in element:
            if layer.tag in _LAYER_TAGS:
                yield element, index, layer
                index += 1


def validate_root(root: ET.Element, layout_path: Path | None = None, *, max_examples: int = 20) -> dict[str, Any]:
    database = [node.text or "" for node in root.findall("./EffectDB/Effect")]
    counts = {
        "effects": 0,
        "missing_ref": 0,
        "invalid_ref": 0,
        "stale_ref": 0,
        "invalid_layer_method": 0,
        "canvas_without_layers": 0,
        "same_layer_overlaps": 0,
        "element_type_mismatch": 0,
    }
    methods: dict[str, int] = {}
    canvas = 0
    examples: dict[str, list[str]] = {key: [] for key in counts if key != "effects"}

    def note(kind: str, text: str) -> None:
        counts[kind] += 1
        if len(examples[kind]) < max_examples:
            examples[kind].append(text)

    for element, index, layer in _layers(root):
        name = element.get("name") or ""
        where = f"{name}#{index}:{layer.get('name') or ''}"
        spans: list[tuple[int, int, str]] = []
        for effect in layer.findall("Effect"):
            counts["effects"] += 1
            start, end = _ms(effect, "startTime"), _ms(effect, "endTime")
            label = f"{where} {effect.get('name')}@{start}"
            spans.append((start, end, label))
            ref = effect.get("ref")
            native: str | None = None
            if ref is None:
                note("missing_ref", label)
            elif not ref.isdigit() or int(ref) >= len(database):
                note("invalid_ref", f"{label} ref={ref}")
            else:
                native = database[int(ref)]
                inline = effect.get("settings")
                if inline is not None and inline != native:
                    note("stale_ref", label)
            keys = _settings_map(native if native is not None else "")
            method = keys.get("T_CHOICE_LayerMethod")
            if method is not None:
                methods[method] = methods.get(method, 0) + 1
                if method not in XLIGHTS_LAYER_METHODS:
                    note("invalid_layer_method", f"{label} {method}")
            if keys.get("T_CHECKBOX_Canvas") == "1":
                canvas += 1
                if not keys.get("T_LayersSelected"):
                    note("canvas_without_layers", label)
        spans.sort()
        for (s0, e0, l0), (s1, e1, l1) in zip(spans, spans[1:]):
            if s1 < e0:
                note("same_layer_overlaps", f"{l0} / {l1}")

    if layout_path is not None:
        from core.model_parser import parse_layout

        layout = parse_layout(Path(layout_path))
        effects_root = root.find("ElementEffects")
        for element in effects_root.findall("Element") if effects_root is not None else []:
            kind = element.get("type") or ""
            name = element.get("name") or ""
            if kind == "timing":
                continue
            known = layout.model_for(name) is not None or name in layout.groups
            if not known:
                continue
            expected = layout.sequence_element_type(name)
            if kind != expected:
                note("element_type_mismatch", f"{name}: {kind} != {expected}")

    failures = {key: value for key, value in counts.items() if key != "effects" and value}
    return {
        "passed": not failures,
        "counts": counts,
        "layer_methods": dict(sorted(methods.items())),
        "canvas_effects": canvas,
        "failures": failures,
        "examples": {key: value for key, value in examples.items() if value},
    }


def validate_xsq(path: Path, layout_path: Path | None = None) -> dict[str, Any]:
    return validate_root(ET.parse(path).getroot(), layout_path)


def plan_layer_overlaps(layered_effects: Iterable[Any]) -> list[tuple[str, str, int, int]]:
    """Overlaps between LayeredEffect rows that share model and layer name."""
    by_layer: dict[tuple[str, str], list[Any]] = {}
    for effect in layered_effects:
        by_layer.setdefault((effect.model, effect.layer_name), []).append(effect)
    out = []
    for (model, layer), rows in sorted(by_layer.items()):
        rows.sort(key=lambda row: (row.start_ms, row.end_ms))
        for first, second in zip(rows, rows[1:]):
            if second.start_ms < first.end_ms:
                out.append((model, layer, first.start_ms, second.start_ms))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("xsq", type=Path)
    parser.add_argument("--layout", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)
    report = validate_xsq(args.xsq, args.layout)
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.json:
        args.json.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
