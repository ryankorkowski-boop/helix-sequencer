from __future__ import annotations

import xml.etree.ElementTree as ET

from audio.drum_classification import DrumEvent
from mapping.drum_mapper import (
    DRUMMER_COMPONENTS,
    map_events_to_drummer_components,
    map_events_to_drummer_v3_poses,
    resolve_drum_streams,
)

CANONICAL_TOMS = (
    "HX_SNOWMAN_DRUMMER_V3_TOM_HIGH",
    "HX_SNOWMAN_DRUMMER_V3_TOM_MID",
    "HX_SNOWMAN_DRUMMER_V3_TOM_FLOOR",
)


def test_canonical_drummer_has_exactly_nine_components() -> None:
    assert len(DRUMMER_COMPONENTS) == 9
    assert len(set(DRUMMER_COMPONENTS)) == 9
    assert DRUMMER_COMPONENTS[-1].endswith("_RIDE")
    assert all("STICK" not in name and "ARM" not in name for name in DRUMMER_COMPONENTS)
    assert CANONICAL_TOMS == DRUMMER_COMPONENTS[3:6]
    assert not any("TOM_4" in name for name in DRUMMER_COMPONENTS)


def test_component_mapper_uses_exact_detected_tom_class_and_cymbal_alternation() -> None:
    events = [
        DrumEvent(0.1, 0.8, 0.7, {}, 1, "kick"),
        DrumEvent(0.2, 0.9, 0.8, {}, 2, "snare"),
        DrumEvent(0.3, 0.6, 0.7, {}, 3, "hihat"),
        DrumEvent(0.4, 0.7, 0.8, {"tom_class": "high"}, 4, "tom"),
        DrumEvent(0.5, 0.7, 0.8, {"tom_class": "mid"}, 5, "tom"),
        DrumEvent(0.6, 0.7, 0.8, {"tom_class": "floor"}, 6, "tom"),
        DrumEvent(0.8, 0.8, 0.8, {}, 8, "cymbal"),
        DrumEvent(0.9, 0.8, 0.8, {}, 9, "cymbal"),
    ]
    mapped = map_events_to_drummer_components(events)
    assert [item["component"] for item in mapped] == [
        DRUMMER_COMPONENTS[0],
        DRUMMER_COMPONENTS[1],
        DRUMMER_COMPONENTS[2],
        *CANONICAL_TOMS,
        DRUMMER_COMPONENTS[6],
        DRUMMER_COMPONENTS[7],
    ]


def test_pose_adapter_names_the_three_toms_directly() -> None:
    events = [
        DrumEvent(0.1, 0.7, 0.9, {"tom_class": "high"}, 1, "tom"),
        DrumEvent(0.2, 0.7, 0.9, {"tom_class": "mid"}, 2, "tom"),
        DrumEvent(0.3, 0.7, 0.9, {"tom_class": "floor"}, 3, "tom"),
    ]
    mapped = map_events_to_drummer_v3_poses(events)
    assert [item["pose"] for item in mapped] == [
        "tom_high_hit",
        "tom_mid_hit",
        "tom_floor_hit",
    ]
    assert [item["component"] for item in mapped] == list(CANONICAL_TOMS)
    assert all(item["tom_class_source"] == "detected_tom_class" for item in mapped)


def test_high_energy_cymbal_does_not_fabricate_a_both_crash() -> None:
    event = DrumEvent(0.1, 1.0, 0.95, {}, 1, "cymbal")
    mapped = map_events_to_drummer_v3_poses([event])
    assert len(mapped) == 1
    assert mapped[0]["pose"] == "left_crash"
    assert mapped[0]["components"] == [DRUMMER_COMPONENTS[6]]


def test_ambiguous_bus_never_becomes_a_drummer_hit() -> None:
    streams = {
        "kick_events": [],
        "snare_events": [],
        "tom_events": [],
        "hihat_events": [],
        "cymbal_events": [],
        "drum_bus_events": [
            DrumEvent(0.1, 0.9, 0.2, {}, 1, "drum_bus"),
            DrumEvent(0.2, 0.9, 0.2, {}, 2, "drum_bus"),
        ],
    }
    resolved = resolve_drum_streams(streams)
    assert resolved["fallback_mode"] == "ambiguous_bus_rejected"
    assert resolved["events"] == []
    assert resolved["ambiguous_bus_rejected_count"] == 2


def test_injection_helper_preserves_existing_xlights_effect_container() -> None:
    from tools.integrate_drummer_v3_into_xsq import _find_or_create_element_effects

    root = ET.fromstring("<xsequence><ElementEffects><Element type='model' name='Existing'/></ElementEffects></xsequence>")
    container = _find_or_create_element_effects(root)
    assert container is root.find("ElementEffects")
    assert [element.get("name") for element in container.findall("Element")] == ["Existing"]


def test_injection_helper_creates_current_xlights_container_without_legacy_effects() -> None:
    from tools.integrate_drummer_v3_into_xsq import _find_or_create_element_effects

    root = ET.fromstring("<xsequence/>")
    container = _find_or_create_element_effects(root)
    assert container.tag == "ElementEffects"
    assert root.find("effects") is None


def test_xlights_effect_uses_percent_brightness_color_and_pose_metadata() -> None:
    from tools.integrate_drummer_v3_into_xsq import _add_on

    layer = ET.Element("EffectLayer")
    _add_on(
        layer,
        100,
        200,
        0.25,
        palette_hex="#DC2D1C",
        source_component=DRUMMER_COMPONENTS[0],
        source_type="kick",
        source_pose="kick_hit",
        role="logical_component",
    )
    effect = layer.find("Effect")
    assert effect is not None
    settings = effect.get("settings", "")
    brightness = int(settings.split("E_SLIDER_Brightness=", 1)[1].split(",", 1)[0])
    assert 68 <= brightness <= 100
    assert "#DC2D1C" in effect.get("palette", "")
    assert effect.get("sourcePose") == "kick_hit"
    assert effect.get("sourceDetector") == "v3_historical_hpss_onset_classifier"


def test_tom_identity_requires_a_resolved_pitch_and_never_cycles():
    import numpy as np
    from audio.drummer_v3 import _tom_class_from_spectrum
    freqs=np.linspace(0,1000,1001)
    for pitch, expected in [(130,"floor"),(310,"mid"),(480,"high")]:
        spectrum=np.exp(-((freqs-pitch)/8)**2)
        name,confidence,hz=_tom_class_from_spectrum(spectrum,freqs)
        assert name == expected
        assert abs(hz-pitch)<2 and confidence>.5
    assert _tom_class_from_spectrum(np.ones_like(freqs),freqs)[0] is None


def test_visual_geometry_keeps_instrument_color_separate_from_actuator() -> None:
    from tools.integrate_drummer_v3_into_xsq import COMPONENT_VISUAL_PARTS

    kick_parts = COMPONENT_VISUAL_PARTS[DRUMMER_COMPONENTS[0]]
    assert kick_parts == (("HX_SNOWMAN_DRUMMER_V3_KICK_SURFACE", "#DC2D1C"),)

    for tom in DRUMMER_COMPONENTS[3:6]:
        parts = COMPONENT_VISUAL_PARTS[tom]
        assert parts[0][0] == f"{tom}_SURFACE"
        assert parts[0][1] == "#2CB242"
        assert parts[1][0].endswith("_ARM_STICK_NEUTRAL")
        assert parts[2][0].endswith("_ARM_STICK_WOOD")
        assert parts[1][1] != parts[2][1]
        assert parts[1][1] != "#2CB242"

    hi_hat_parts = COMPONENT_VISUAL_PARTS[DRUMMER_COMPONENTS[2]]
    assert hi_hat_parts[1][0] == "HX_SNOWMAN_DRUMMER_V3_HI_HAT_FOOT"
    assert all("ARM_STICK" not in name for name, _ in hi_hat_parts)


def test_exporter_uses_selected_kit_for_alternating_snare_counts(tmp_path, monkeypatch):
    from tools import integrate_drummer_v3_into_xsq as exporter
    from mapping.drum_mapper import OWNER_NINE_COMPONENTS, SNARE_LEFT, SNARE_RIGHT

    for kit, targets, expected in (
        ("owner_nine", OWNER_NINE_COMPONENTS, {SNARE_LEFT: 1, SNARE_RIGHT: 1}),
        ("legacy", DRUMMER_COMPONENTS, {DRUMMER_COMPONENTS[1]: 2}),
    ):
        base = tmp_path / f"{kit}-in.xsq"
        out = tmp_path / f"{kit}-out.xsq"
        audio = tmp_path / "test.wav"
        audio.touch()
        root = ET.Element("xsequence")
        container = ET.SubElement(root, "ElementEffects")
        for target in targets:
            ET.SubElement(container, "Element", {"type": "model", "name": target})
        ET.ElementTree(root).write(base)
        monkeypatch.setattr(exporter, "_analyze_real_audio", lambda _: ([
            DrumEvent(0.1, 0.9, 0.9, {}, 1, "snare"),
            DrumEvent(0.5, 0.9, 0.9, {}, 2, "snare"),
        ], {}))

        receipt = exporter.inject_drummer_v3(base, out, audio, kit=kit)

        assert receipt["targets"] == sorted(targets)
        assert receipt["target_count"] == len(targets)
        assert set(receipt["component_counts"]) == set(targets)
        assert {k: v for k, v in receipt["component_counts"].items() if v} == expected
        rendered = ET.parse(out).getroot()
        surface = rendered.find(
            "./ElementEffects/Element[@name='HX_SNOWMAN_DRUMMER_V3_SNARE_SURFACE']/EffectLayer"
        )
        assert surface is not None
        assert [x.get("startTime") for x in surface.findall("Effect")] == ["100", "500"]
        assert receipt["visual_placement_count"] > 2


def test_split_snare_surface_retriggers_without_erasing_adjacent_frames(tmp_path, monkeypatch):
    from tools import integrate_drummer_v3_into_xsq as exporter
    from mapping.drum_mapper import OWNER_NINE_COMPONENTS

    audio = tmp_path / "strike.wav"
    audio.touch()
    for kit, targets, expected in (
        ("owner_nine", OWNER_NINE_COMPONENTS, [("2650", "2700"), ("2750", "2875")]),
        ("legacy", DRUMMER_COMPONENTS, [("2650", "2875")]),
    ):
        base = tmp_path / f"{kit}.xsq"
        out = tmp_path / f"{kit}-render.xsq"
        root = ET.Element("xsequence")
        ET.SubElement(ET.SubElement(root, "head"), "sequenceTiming").text = "50 ms"
        container = ET.SubElement(root, "ElementEffects")
        for target in targets:
            ET.SubElement(container, "Element", {"type": "model", "name": target})
        ET.ElementTree(root).write(base)
        monkeypatch.setattr(exporter, "_analyze_real_audio", lambda _: ([
            DrumEvent(2.65, 0.9, 0.9, {}, 1, "snare"),
            DrumEvent(2.75, 0.9, 0.9, {}, 2, "snare"),
        ], {}))
        receipt = exporter.inject_drummer_v3(base, out, audio, kit=kit)
        lanes = ET.parse(out).findall(
            "./ElementEffects/Element[@name='HX_SNOWMAN_DRUMMER_V3_SNARE_SURFACE']/EffectLayer/Effect"
        )
        assert [(f.get("startTime"), f.get("endTime")) for f in lanes] == expected, (kit, [(f.get("startTime"), f.get("endTime")) for f in lanes])
        assert receipt["event_count"] == 2
        assert receipt["scheduled_drum_type_counts"]["snare"] == 2

    rows = [{"start_ms": t, "end_ms": t + 140, "intensity": amp}
            for t, amp in [(100, .6), (112, .9), (150, .8), (300, .7)]]
    distinct = exporter._separate_snare_surface_events(rows, 50)
    assert [(r["start_ms"], r["end_ms"]) for r in distinct] == [(100, 150), (150, 250), (300, 440)]
    assert distinct[0]["intensity"] == .9
