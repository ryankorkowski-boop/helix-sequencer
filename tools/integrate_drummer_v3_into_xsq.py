from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from animation.cymbal_lighting import DECAY_MS, SHIMMER_SOFT_GAIN, decay_intervals

from audio.drummer_v3 import analyze_drummer_audio as _analyze_real_audio
from audio.drummer_v3 import ANALYSIS_ENGINE, DrumDetectionConfig
from tools.drummer_v3_visual_masks import load_spec
from mapping.drum_mapper import (
    DRUMMER_COMPONENTS,
    OWNER_NINE_COMPONENTS,
    SNARE_LEFT,
    SNARE_RIGHT,
    DrumMappingConfig,
    drum_event_identity,
    drum_pose_identity,
    map_events_to_drummer_v3_poses,
    resolve_drum_streams,
)

ROOT = Path(__file__).resolve().parents[1]
DRUMMER_V3_MODEL = "HX_SNOWMAN_DRUMMER_V3"
DRUMMER_TARGETS = set(DRUMMER_COMPONENTS)
XMODEL = ROOT / "fixtures" / "band_geometry" / "models" / "HX_SNOWMAN_DRUMMER_V3.xmodel"

COMPONENT_HEX = {
    f"{DRUMMER_V3_MODEL}_KICK": "#DC2D1C",
    f"{DRUMMER_V3_MODEL}_SNARE": "#D65CBE",
    f"{DRUMMER_V3_MODEL}_HI_HAT": "#DCA416",
    f"{DRUMMER_V3_MODEL}_TOM_HIGH": "#2CB242",
    f"{DRUMMER_V3_MODEL}_TOM_MID": "#2CB242",
    f"{DRUMMER_V3_MODEL}_TOM_FLOOR": "#2CB242",
    f"{DRUMMER_V3_MODEL}_CYMBAL_LEFT": "#DCA416",
    f"{DRUMMER_V3_MODEL}_CYMBAL_RIGHT": "#DCA416",
    f"{DRUMMER_V3_MODEL}_RIDE": "#DCA416",
}


def component_visual_parts(snare_hand: str = "left") -> dict:
    source_colors = {node.get("name"): node.get("HelixSourceColor")
                     for node in ET.parse(XMODEL).getroot().findall("./subModels/subModel")}
    result = {}
    for item in load_spec()["lighting_targets"]:
        component = f"{DRUMMER_V3_MODEL}_{item['id']}"
        parts = [(f"{DRUMMER_V3_MODEL}_{item['surface']}", COMPONENT_HEX[component])]
        actuators = item.get("actuator_variants", {}).get(snare_hand, item["actuators"])
        for actuator in actuators:
            name = f"{DRUMMER_V3_MODEL}_{actuator}"
            if actuator.endswith("_ARM_STICK"):
                for suffix in ("NEUTRAL", "WOOD"):
                    part = f"{name}_{suffix}"
                    color = source_colors.get(part)
                    if not color:
                        raise ValueError(f"Missing native source-color partition: {part}")
                    parts.append((part, color))
            else:
                parts.append((name, "#805825"))  # subtle source-brown pedal/foot
        result[component] = tuple(parts)
    return result


# Compatibility value; injection refreshes it from the current generated xmodel.
COMPONENT_VISUAL_PARTS = component_visual_parts()



def owner_nine_visual_parts() -> dict:
    """Reuse original snare surface with independently authored strike arms.

    Geometry adapter only: caller must verify logical layout targets before
    enabling the owner kit. A second kick cannot be inferred from this art.
    """
    left = component_visual_parts("left")
    right = component_visual_parts("right")
    snare = f"{DRUMMER_V3_MODEL}_SNARE"
    result = {target: left[target] for target in OWNER_NINE_COMPONENTS
              if target not in {SNARE_LEFT, SNARE_RIGHT}}
    result[SNARE_LEFT] = left[snare]
    result[SNARE_RIGHT] = right[snare]
    return result

def _find_or_create_element_effects(root: ET.Element) -> ET.Element:
    existing = root.find("ElementEffects")
    return existing if existing is not None else ET.SubElement(root, "ElementEffects")


def _element_map(container: ET.Element) -> dict[str, ET.Element]:
    return {
        element.get("name", ""): element
        for element in container.findall("Element")
        if element.get("name")
    }


def _layer_for(
    container: ET.Element,
    elements: dict[str, ET.Element],
    name: str,
    layer_name: str,
    *,
    visible: bool,
) -> ET.Element:
    element = elements.get(name)
    if element is None:
        element = ET.SubElement(container, "Element", {"type": "model", "name": name})
        elements[name] = element
    for layer in element.findall("EffectLayer"):
        if layer.get("name") == layer_name:
            layer.set("visible", "1" if visible else "0")
            return layer
    return ET.SubElement(
        element,
        "EffectLayer",
        {"name": layer_name, "visible": "1" if visible else "0"},
    )


def _clear_layer(layer: ET.Element) -> None:
    for child in list(layer):
        layer.remove(child)


def _brightness_percent(intensity: float) -> int:
    value = max(0.0, min(1.0, float(intensity)))
    return int(round(68.0 + 32.0 * math.sqrt(value)))


def _add_on(
    layer: ET.Element,
    start_ms: int,
    end_ms: int,
    intensity: float,
    *,
    palette_hex: str,
    source_component: str,
    source_type: str,
    source_pose: str,
    role: str,
    source_detector: str = ANALYSIS_ENGINE,
    source_hand: str | None = None,
) -> None:
    brightness = _brightness_percent(intensity)
    if role == "visual_pedal":
        brightness = round(brightness * 0.32)
    ET.SubElement(
        layer,
        "Effect",
        {
            "name": "On",
            "startTime": str(max(0, int(start_ms))),
            "endTime": str(max(int(start_ms) + 50, int(end_ms))),
            "settings": (
                f"E_CHECKBOX_OverlayBkg=0,E_SLIDER_Brightness={brightness},"
                f"HELIX_DrummerIntensity={max(0.0, min(1.0, float(intensity))):.3f}"
            ),
            "palette": ",".join(
                f"C_BUTTON_Palette{index}={palette_hex}"
                for index in (1, 2, 3)
            ),
            "source": "HelixDrummerV3",
            "sourceModel": DRUMMER_V3_MODEL,
            "sourceComponent": source_component,
            "sourceDrumType": source_type,
            "sourcePose": source_pose,
            "sourceRole": role,
            "sourceDetector": source_detector,
            **({"sourceHand": source_hand} if source_hand else {}),
        },
    )


def event_audit(typed_events, pose_events) -> list[dict[str, object]]:
    assignments = {drum_pose_identity(row): row for row in pose_events}
    rows = []
    for event in typed_events:
        mapped = assignments.get(drum_event_identity(event.timestamp_ms, event.drum_type, event.frequency_band_info, event.cluster_id))
        rows.append({"timestamp": event.timestamp, "type": event.drum_type,
                     "confidence": event.confidence, "velocity": event.velocity,
                     "source_onset_index": event.frequency_band_info.get("onset_index"),
                     **event.frequency_band_info,
                     "physical_component": mapped["component"] if mapped else None,
                     "scheduled": mapped is not None})
    return rows


def _add_cymbal_shimmer(layer: ET.Element, rows: list[dict], engine: str) -> int:
    """Stock On uses start/end levels and alternates two enabled gold colours."""
    if not rows:
        return 0
    info = rows[0]
    color = str(info["palette_hex"])
    rgb = [int(color[i:i+2], 16) for i in (1, 3, 5)]
    soft = "#" + "".join(f"{round(value * SHIMMER_SOFT_GAIN):02X}" for value in rgb)
    intervals = decay_intervals((int(row["start_ms"]), float(row["intensity"])) for row in rows)
    for start, end, peak, finish in intervals:
        ET.SubElement(layer, "Effect", {
            "name": "On", "startTime": str(start), "endTime": str(end),
            "settings": (f"E_TEXTCTRL_Eff_On_Start={round(peak * 100)},"
                         f"E_TEXTCTRL_Eff_On_End={round(finish * 100)},"
                         "E_TEXTCTRL_On_Cycles=1,E_CHECKBOX_On_Shimmer=1,"
                         "E_CHECKBOX_OverlayBkg=0,E_SLIDER_Brightness=100,"
                         f"HELIX_CymbalDecayMs={DECAY_MS}"),
            "palette": (f"C_BUTTON_Palette1={color},C_CHECKBOX_Palette1=1,"
                        f"C_BUTTON_Palette2={soft},C_CHECKBOX_Palette2=1,C_CHECKBOX_Palette3=0"),
            "source": "HelixDrummerV3", "sourceModel": DRUMMER_V3_MODEL,
            "sourceComponent": str(info["source_component"]),
            "sourceDrumType": "cymbal", "sourcePose": "cymbal_shimmer_decay",
            "sourceRole": "visual_cymbal_decay", "sourceDetector": engine,
        })
    return len(intervals)


def _visual_submodel_names() -> set[str]:
    root = ET.parse(XMODEL).getroot()
    return {
        node.get("name", "")
        for node in root.findall("./subModels/subModel")
        if node.get("name")
    }


def _separate_snare_surface_events(
    rows: list[dict[str, object]], frame_ms: int,
) -> list[dict[str, object]]:
    """Keep distinct strike attacks on the shared snare surface.

    Where two strikes occupy adjacent render frames, a full dark frame would
    erase the earlier strike. Keep both cues and leave no forced gap there.
    """
    strikes: dict[int, dict[str, object]] = {}
    for row in sorted(rows, key=lambda item: int(item["start_ms"])):
        start = int(row["start_ms"])
        frame = round(start / frame_ms)
        previous = strikes.get(frame)
        if previous is None:
            strikes[frame] = dict(row)
        elif float(row["intensity"]) > float(previous["intensity"]):
            previous["intensity"] = row["intensity"]
            previous["end_ms"] = max(int(row["end_ms"]), int(previous["end_ms"]))
    frames = sorted(strikes)
    for frame, following in zip(frames, frames[1:]):
        row = strikes[frame]
        release = frame_ms if following - frame >= 2 else 0
        boundary_ms = following * frame_ms - release
        row["end_ms"] = min(int(row["end_ms"]), boundary_ms)
    return [strikes[frame] for frame in frames]


def _merge_visual_events(
    rows: list[dict[str, object]],
) -> list[dict[str, object]]:
    if not rows:
        return []
    ordered = sorted(rows, key=lambda row: (int(row["start_ms"]), int(row["end_ms"])))
    if all(row.get('source_type')=='kick' for row in ordered):
        # Kick has no shared arm geometry. Merging overlapping holds hides
        # repeated acoustic attacks and causes review decoders to drop the union.
        # Keep each observed onset, with a release gap before the next attack.
        separate=[]
        for row in ordered:
            if separate and row['start_ms']==separate[-1]['start_ms']:
                if float(row['intensity'])>float(separate[-1]['intensity']):
                    separate[-1]=dict(row)
            else:separate.append(dict(row))
        for current,following in zip(separate,separate[1:]):
            gap=int(following['start_ms'])-int(current['start_ms'])
            if int(current['end_ms'])>=int(following['start_ms']):
                release=min(50,max(1,gap//2))
                current['end_ms']=max(int(current['start_ms'])+1,int(following['start_ms'])-release)
        return separate
    merged: list[dict[str, object]] = []
    for row in ordered:
        if not merged or int(row["start_ms"]) > int(merged[-1]["end_ms"]):
            merged.append(dict(row))
            continue
        previous = merged[-1]
        previous["end_ms"] = max(int(previous["end_ms"]), int(row["end_ms"]))
        if float(row["intensity"]) > float(previous["intensity"]):
            previous["intensity"] = row["intensity"]
        previous["source_type"] = "composite"
        previous["source_pose"] = "shared_actuator_union"
    return merged


def inject_drummer_v3(
    base_xsq: str | Path,
    output_xsq: str | Path,
    audio_path: str | Path,
    *,
    layer_name: str = "AUTO_Drummer_V3",
    transcription_path: str | Path | None = None,
    review_path: str | Path | None = None,
    calibration_path: str | Path | None = None,
    kit: str = "legacy",
    strict_ambiguous_metal: bool = False,
) -> dict[str, object]:
    base_xsq = Path(base_xsq)
    output_xsq = Path(output_xsq)
    audio_path = Path(audio_path)
    if not base_xsq.exists() or not audio_path.exists():
        raise FileNotFoundError("Missing XSQ or audio input")

    if kit not in {"legacy", "owner_nine"}:
        raise ValueError("Native exporter supports legacy and owner_nine only")
    targets = set(OWNER_NINE_COMPONENTS) if kit == "owner_nine" else DRUMMER_TARGETS
    colors = dict(COMPONENT_HEX)
    colors[SNARE_LEFT] = colors[SNARE_RIGHT] = colors[f"{DRUMMER_V3_MODEL}_SNARE"]
    if kit == "owner_nine":
        # Never manufacture missing logical models in an existing layout.
        source_root = ET.parse(base_xsq).getroot()
        names = {node.get("name") for node in source_root.iter("Element")}
        if not targets <= names:
            raise ValueError(f"Owner kit missing logical targets: {sorted(targets - names)}")
        geometry = owner_nine_visual_parts()
        required = {name for parts in geometry.values() for name, _ in parts}
        if not required <= _visual_submodel_names():
            raise ValueError("Owner kit missing native visual geometry")

    if transcription_path is None:
        if review_path is not None or calibration_path is not None:
            raise ValueError("Review and calibration require a source-bound drum transcription")
        if strict_ambiguous_metal:
            typed_events, diagnostics = _analyze_real_audio(
                audio_path, config=DrumDetectionConfig(strict_ambiguous_metal=True))
        else:
            typed_events, diagnostics = _analyze_real_audio(audio_path)
    else:
        if strict_ambiguous_metal:
            raise ValueError("The metal uncertainty guard applies to automatic audio detection, not a supplied transcription.")
        from audio.drum_transcription import load_drum_transcription
        typed_events, diagnostics = load_drum_transcription(transcription_path, audio_path, review_path, calibration_path)
    engine = diagnostics.get("analysis_engine", ANALYSIS_ENGINE)
    streams = {
        "kick_events": [event for event in typed_events if event.drum_type == "kick"],
        "snare_events": [event for event in typed_events if event.drum_type == "snare"],
        "tom_events": [event for event in typed_events if event.drum_type == "tom"],
        "hihat_events": [event for event in typed_events if event.drum_type == "hihat"],
        "cymbal_events": [event for event in typed_events if event.drum_type == "cymbal"],
        "drum_bus_events": [],
    }
    # The onset classifier already performs the false-intro quality gate.  Do
    # not suppress isolated but genuine opening kick/hat events a second time.
    resolved = resolve_drum_streams(
        streams,
        config=DrumMappingConfig(intro_gate_enabled=False),
        kit=kit,
    )
    pose_events = resolved["drummer_v3_pose_events"]
    assignments = {}
    for e in pose_events:
        assignments.setdefault((e["timestamp_ms"], e["drum_type"]), []).append(e)
    for row in diagnostics.get("onset_audit", []):
        if row["rejection_reason"] is None:
            candidates = assignments.get((round(row["timestamp"]*1000),row["drum_family"]), [])
            mapped = candidates[0] if len(candidates) == 1 else None
            if len(candidates) > 1:
                row["scheduler_decision"] = "multiple_targets_require_source_identity"
                row["physical_targets"] = [p["component"] for p in candidates]
                row["physical_target"] = None
                continue
            row["scheduler_decision"] = "scheduled" if mapped else "merge_or_clutter_suppressed"
            row["physical_target"] = mapped["component"] if mapped else None


    if output_xsq.resolve() != base_xsq.resolve():
        output_xsq.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(base_xsq, output_xsq)

    tree = ET.parse(output_xsq)
    root = tree.getroot()
    container = _find_or_create_element_effects(root)
    elements = _element_map(container)

    # Re-injection must retire generated generic-arm layers from earlier V3
    # versions; otherwise both the old raised arm and the new strike illuminate.
    for element in container.findall("Element"):
        for layer in list(element.findall("EffectLayer")):
            if layer.get("name") in {layer_name, f"{layer_name}_LOGIC"}:
                element.remove(layer)

    # Eight public lanes remain the logical contract, but they are hidden in the
    # native renderer. Visible effects are placed on exact surface/actuator
    # geometry so a green tom never turns the drummer's arm green.
    logical_layer_name = f"{layer_name}_LOGIC"
    logical_layers: dict[str, ET.Element] = {}
    for component in sorted(targets):
        logical_layers[component] = _layer_for(
            container,
            elements,
            component,
            logical_layer_name,
            visible=False,
        )
        _clear_layer(logical_layers[component])

    visual_parts = component_visual_parts()
    right_visual_parts = component_visual_parts("right")
    if kit == "owner_nine":
        visual_parts = right_visual_parts = owner_nine_visual_parts()
    required_visual = {
        name
        for parts in (*visual_parts.values(), *right_visual_parts.values())
        for name, _ in parts
    }
    available_visual = _visual_submodel_names()
    missing_visual = required_visual - available_visual
    if missing_visual:
        raise ValueError(f"Drummer xmodel missing visual submodels: {sorted(missing_visual)}")

    visual_layers: dict[str, ET.Element] = {}
    for name in sorted(required_visual):
        visual_layers[name] = _layer_for(
            container,
            elements,
            name,
            layer_name,
            visible=True,
        )
        _clear_layer(visual_layers[name])

    component_counts = {component: 0 for component in sorted(targets)}
    visual_rows: dict[str, list[dict[str, object]]] = {
        name: [] for name in required_visual
    }

    for event in pose_events:
        component = str(event["component"])
        if component not in targets:
            raise ValueError(f"Non-canonical drummer target emitted: {component}")
        start_ms = int(event["timestamp_ms"])
        end_ms = int(event["end_ms"])
        intensity = float(event["intensity"])
        drum_type = str(event["drum_type"])
        pose = str(event["pose"])
        hand = event.get("hand")

        _add_on(
            logical_layers[component],
            start_ms,
            end_ms,
            intensity,
            palette_hex=colors[component],
            source_component=component,
            source_type=drum_type,
            source_pose=pose,
            role="logical_component",
            source_detector=engine,
            source_hand=hand,
        )
        component_counts[component] += 1

        event_parts = right_visual_parts if hand == "right" else visual_parts
        for visual_name, visual_color in event_parts[component]:
            visual_rows[visual_name].append(
                {
                    "start_ms": start_ms,
                    "end_ms": end_ms,
                    "intensity": intensity,
                    "palette_hex": visual_color,
                    "source_component": component,
                    "source_type": drum_type,
                    "source_pose": pose,
                    "source_hand": hand,
                }
            )

    timing = re.fullmatch(r"\s*([1-9]\d*)\s*ms\s*", root.findtext("head/sequenceTiming") or "")
    frame_ms = int(timing.group(1)) if timing else 50
    visual_placements = 0
    for visual_name, rows in visual_rows.items():
        if visual_name.endswith(("_CYMBAL_LEFT_SURFACE", "_CYMBAL_RIGHT_SURFACE")):
            visual_placements += _add_cymbal_shimmer(visual_layers[visual_name], rows, engine)
            continue
        if kit == "owner_nine" and visual_name == f"{DRUMMER_V3_MODEL}_SNARE_SURFACE":
            emitted_rows = _separate_snare_surface_events(rows, frame_ms)
        else:
            emitted_rows = _merge_visual_events(rows)
        for row in emitted_rows:
            _add_on(
                visual_layers[visual_name],
                int(row["start_ms"]),
                int(row["end_ms"]),
                float(row["intensity"]),
                palette_hex=str(row["palette_hex"]),
                source_component=str(row["source_component"]),
                source_type=str(row["source_type"]),
                source_pose=str(row["source_pose"]),
                role="visual_pedal" if visual_name.endswith("_HI_HAT_FOOT") else "visual_geometry",
                source_detector=engine,
                source_hand=row.get("source_hand"),
            )
            visual_placements += 1

    if layer_name not in {node.get("name") for node in root.findall("timingtrack")}:
        ET.SubElement(root, "timingtrack", {"name": layer_name})
    ET.indent(tree, space="  ")
    tree.write(output_xsq, encoding="utf-8", xml_declaration=True)

    scheduled_counts = {
        kind: sum(1 for event in resolved["events"] if event.drum_type == kind)
        for kind in ("kick", "snare", "tom", "hihat", "cymbal")
    }
    first_ms = min(
        (int(event["timestamp_ms"]) for event in pose_events),
        default=None,
    )
    early_5s = sum(1 for event in pose_events if int(event["timestamp_ms"]) < 5000)
    early_10s = sum(1 for event in pose_events if int(event["timestamp_ms"]) < 10000)

    return {
        "schema": "helix.drummer_v3_xsq_integration.v11",
        "model": DRUMMER_V3_MODEL,
        "base_xsq": str(base_xsq),
        "output_xsq": str(output_xsq),
        "audio": str(audio_path),
        "layer": layer_name,
        "logical_layer": logical_layer_name,
        "detector": engine,
        "fallback_mode": resolved["fallback_mode"],
        "intro_gate_start_ms": resolved.get("intro_gate_start_ms"),
        "intro_gate_suppressed_count": int(resolved.get("intro_gate_suppressed_count", 0) or 0),
        "ambiguous_bus_rejected_count": int(resolved.get("ambiguous_bus_rejected_count", 0) or 0),
        "first_scheduled_event_ms": first_ms,
        "early_event_count_5s": early_5s,
        "early_event_count_10s": early_10s,
        "event_count": len(pose_events),
        "visual_placement_count": visual_placements,
        "scheduled_drum_type_counts": scheduled_counts,
        "component_counts": component_counts,
        "targets": sorted(targets),
        "target_count": len(targets),
        "kit": kit,
        "visual_submodels": sorted(required_visual),
        "analysis": diagnostics,
        "event_audit": event_audit(typed_events, pose_events),
        "xlights_brightness_scale": "68..100 percent, sqrt velocity curve",
        "cymbal_lighting": {"decay_ms": DECAY_MS, "soft_shimmer_gain": SHIMMER_SOFT_GAIN,
                            "surface_only": True, "native_effect": "On fade with two lit gold shimmer colours"},
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inject conservative audio-detected Drummer V3 events into the canonical eight-component contract."
    )
    parser.add_argument("base_xsq", type=Path)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--layer", default="AUTO_Drummer_V3")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--drum-events", type=Path, help="Source-hash-verified polyphonic drum transcription JSON")
    parser.add_argument("--drum-review", type=Path, help="Source-bound reviewed identities for existing tom attacks")
    parser.add_argument("--drum-calibration", type=Path, help="Source-bound attack/body tom exemplars for unresolved identities")
    parser.add_argument("--kit", choices=("legacy", "owner_nine"), default="legacy")
    parser.add_argument("--strict-ambiguous-metal", action="store_true",
                        help="Withhold a hi-hat/cymbal cue when the same onset has competing snare evidence.")
    args = parser.parse_args()

    report = inject_drummer_v3(
        args.base_xsq,
        args.output,
        args.audio,
        layer_name=args.layer,
        transcription_path=args.drum_events,
        review_path=args.drum_review,
        calibration_path=args.drum_calibration,
        kit=args.kit,
        strict_ambiguous_metal=args.strict_ambiguous_metal,
    )
    payload = json.dumps(report, indent=2, sort_keys=True)
    print(json.dumps({k:v for k,v in report.items() if k not in {"analysis", "event_audit"}}, indent=2))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(payload + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
