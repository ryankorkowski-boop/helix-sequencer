"""Write planned ``VizEffect`` rows into an XSQ element tree."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter
from typing import Callable, Mapping, Sequence

from helix_viz.composition import LAYER_NAMES, LAYER_ORDER, VizEffect
from helix_viz.value_curves import custom_value_curve

# xLights colour-panel brightness slider range (100 = unchanged).
BRIGHTNESS_MAX = 400.0

PaletteRegistrar = Callable[[ET.Element, str], str]


def palette_text(
    colors: Sequence[str],
    brightness: int = 100,
    brightness_curve: Sequence[tuple[float, float]] | None = None,
) -> str:
    parts: list[str] = []
    for i, color in enumerate(colors[:8], start=1):
        parts.append(f"C_BUTTON_Palette{i}={color}")
        parts.append(f"C_CHECKBOX_Palette{i}=1")
    if int(brightness) != 100:
        parts.append(f"C_SLIDER_Brightness={int(brightness)}")
    if brightness_curve:
        # y is brightness as a fraction of 100%; the curve is normalised to 0..400.
        scale = 100.0 / BRIGHTNESS_MAX
        pts = [(float(x), round(min(1.0, max(0.0, float(y) * scale)), 4)) for x, y in brightness_curve]
        parts.append(custom_value_curve("Brightness", pts, 0.0, BRIGHTNESS_MAX, prefix="C"))
    return ",".join(parts)


def register_palette(root: ET.Element, text: str) -> str:
    """Append a ColorPalette when needed and return its index.

    Same contract as ``core.effect_engine.register_palette_index``: xLights
    renders the ColorPalettes entry selected by a numeric effect palette.
    """
    parent = None
    for child in list(root):
        if str(child.tag).endswith("ColorPalettes"):
            parent = child
            break
    if parent is None:
        parent = ET.Element("ColorPalettes")
        insert_at = 0
        for index, child in enumerate(list(root)):
            if str(child.tag).endswith("head"):
                insert_at = index + 1
                break
        root.insert(insert_at, parent)
    existing = [c for c in list(parent) if str(c.tag).endswith("ColorPalette")]
    wanted = text.strip()
    for index, child in enumerate(existing):
        if (child.text or "").strip() == wanted:
            return str(index)
    node = ET.SubElement(parent, "ColorPalette")
    node.text = wanted
    return str(len(existing))


def _layer_tag(element: ET.Element) -> str:
    for child in list(element):
        if str(child.tag).endswith("EffectLayer"):
            return child.tag
    return "EffectLayer"


def _layer_slot(key: str, position: str) -> str:
    if position == "split":
        return "bottom" if key == "bed" else "top"
    return "bottom" if position == "bottom" else "top"


def ensure_viz_layers(element: ET.Element, position: str = "split") -> dict[str, ET.Element]:
    """Create (or reuse) the three viz layers on one model row.

    ``top``: accent, motion, bed become layers 0..2 above the existing show.
    ``bottom``: all three are appended below every existing layer.
    ``split`` (default): accent and motion on top, the bed underneath, so the
    bed fills dark moments without tinting what the main show already lights.
    """
    found: dict[str, ET.Element] = {}
    wanted = {name: key for key, name in LAYER_NAMES.items()}
    for child in list(element):
        if str(child.tag).endswith("EffectLayer") and child.attrib.get("name") in wanted:
            found[wanted[child.attrib["name"]]] = child
    if len(found) == len(LAYER_ORDER):
        return found
    tag = _layer_tag(element)
    children = list(element)
    top_at = next((i for i, c in enumerate(children) if str(c.tag).endswith("EffectLayer")), len(children))
    for key in LAYER_ORDER:
        if key in found:
            continue
        layer = ET.Element(tag)
        layer.attrib["name"] = LAYER_NAMES[key]
        layer.attrib["visible"] = "1"
        if _layer_slot(key, position) == "top":
            element.insert(top_at, layer)
            top_at += 1
        else:
            element.append(layer)
        found[key] = layer
    return found


def apply_effects(
    root: ET.Element,
    elements: Mapping[str, ET.Element],
    effects: Sequence[VizEffect],
    *,
    position: str = "split",
    registrar: PaletteRegistrar | None = None,
) -> dict[str, object]:
    register = registrar or register_palette
    by_model: dict[str, list[VizEffect]] = {}
    for eff in effects:
        by_model.setdefault(eff.model, []).append(eff)
    written = Counter()
    lanes = Counter()
    palette_cache: dict[str, str] = {}
    for model in sorted(by_model):
        element = elements.get(model)
        if element is None:
            continue
        layers = ensure_viz_layers(element, position)
        for eff in sorted(by_model[model], key=lambda e: (LAYER_ORDER.index(e.layer), e.start_ms)):
            text = palette_text(eff.palette, eff.brightness, eff.brightness_curve)
            if text not in palette_cache:
                palette_cache[text] = register(root, text)
            node = ET.SubElement(layers[eff.layer], "Effect")
            node.attrib["name"] = eff.name
            node.attrib["startTime"] = str(int(eff.start_ms))
            node.attrib["endTime"] = str(int(max(eff.start_ms + 1, eff.end_ms)))
            node.attrib["palette"] = palette_cache[text]
            node.attrib["settings"] = eff.settings
            node.attrib["label"] = f"spatial_viz:{eff.lane}"
            written[eff.layer] += 1
            lanes[eff.lane] += 1
    return {
        "effects_written": int(sum(written.values())),
        "by_layer": dict(sorted(written.items())),
        "by_lane": dict(sorted(lanes.items())),
        "models_painted": len([m for m in by_model if m in elements]),
        "palettes_used": len(palette_cache),
    }
