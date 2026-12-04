"""E06: role-aware layering, blend keys, groups and submodels as xLights loads them.

xLights reads ``EffectDB[ref]`` (or element text) and ignores Helix's inline
``settings`` attribute, so these tests validate the native rows.
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET
from pathlib import Path

from core.effect_layering_engine import EffectCandidate, build_layering_plan
from core.musical_bed import apply_musical_bed
from core.vivid_style import apply_vivid_style
from tools.validate_native_layering import main as validate_main
from tools.validate_native_layering import plan_layer_overlaps, validate_root, validate_xsq
from xlights.layer_blend import stamp_native_blends
from xlights.layout_sync import sync_xsq_to_layout
from xlights.xml_io import materialize_native_effect_tables, sync_native_effect_refs
from xlights.xsq_writer import XsqIndex

BAND = Path("fixtures/layout_bench/band_stage/xlights_rgbeffects.xml")
ROLES = ("base", "texture", "motion", "accent", "focus")


def _native_sequence(path: Path) -> Path:
    """A materialized sequence, as core.effect_engine writes it before post passes."""
    root = ET.Element("xsequence")
    head = ET.SubElement(root, "head")
    ET.SubElement(head, "sequenceDuration").text = "10.000"
    ET.SubElement(root, "ColorPalettes")
    ET.SubElement(root, "EffectDB")
    ET.SubElement(root, "DisplayElements")
    effects = ET.SubElement(root, "ElementEffects")
    for name, effect, settings in (
        ("Arch", "Shockwave", "E_SLIDER_Shockwave_Accel=3"),
        ("Tree", "On", "E_TEXTCTRL_Eff_On_Start=100,E_TEXTCTRL_Eff_On_End=100"),
    ):
        element = ET.SubElement(effects, "Element", {"type": "model", "name": name})
        layer = ET.SubElement(element, "EffectLayer")
        ET.SubElement(layer, "Effect", {
            "name": effect, "startTime": "1000", "endTime": "1200", "settings": settings,
            "palette": "C_BUTTON_Palette1=#FF0000,C_CHECKBOX_Palette1=1",
        })
        ET.SubElement(layer, "Effect", {
            "name": "On", "startTime": "3000", "endTime": "4500",
            "settings": "E_TEXTCTRL_Eff_On_Start=100,E_TEXTCTRL_Eff_On_End=100",
            "palette": "C_BUTTON_Palette1=#00FF00,C_CHECKBOX_Palette1=1",
        })
    materialize_native_effect_tables(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    return path


def _native_settings(root: ET.Element, effect: ET.Element) -> str:
    return root.findall("./EffectDB/Effect")[int(effect.get("ref"))].text or ""


def test_musical_bed_blends_and_dim_level_reach_effectdb(tmp_path: Path):
    path = _native_sequence(tmp_path / "bed.xsq")
    report = apply_musical_bed(path, 10000, 0.5)
    root = ET.parse(path).getroot()
    beds = [e for e in root.iter("Effect") if e.get("source") == "HelixMusicalBed"]
    assert beds and report["beds"] == len(beds)
    for bed in beds:
        native = _native_settings(root, bed)
        assert "T_CHOICE_LayerMethod=Average" in native
        assert f"E_TEXTCTRL_Eff_On_Start={report['level']}" in native
    shock = next(e for e in root.iter("Effect") if e.get("name") == "Shockwave")
    native = _native_settings(root, shock)
    assert native.startswith("E_SLIDER_Shockwave_Accel=3,")
    assert "T_CHECKBOX_Canvas=1" in native and "T_LayersSelected=1" in native
    assert validate_root(root)["passed"]


def test_vivid_fades_and_blends_reach_effectdb(tmp_path: Path):
    path = _native_sequence(tmp_path / "vivid.xsq")
    apply_musical_bed(path, 10000, 0.5)
    apply_vivid_style(path, None, keep_bed=False)
    root = ET.parse(path).getroot()
    report = validate_root(root)
    assert report["passed"], report
    vivid = [e for e in root.iter("Effect") if e.get("source") == "HelixVivid"]
    assert vivid
    for effect in vivid:
        native = _native_settings(root, effect)
        assert "E_TEXTCTRL_Eff_On_End=0" in native
        assert "T_CHOICE_LayerMethod=Normal" in native


def test_validator_flags_pre_fix_post_pass_output(tmp_path: Path):
    """Reproduces the shipped defect: inline-only edits after materialization."""
    path = _native_sequence(tmp_path / "stale.xsq")
    root = ET.parse(path).getroot()
    layer = root.find("ElementEffects/Element/EffectLayer")
    ET.SubElement(layer, "Effect", {"name": "On", "startTime": "6000", "endTime": "7000",
                                    "settings": "E_TEXTCTRL_Eff_On_Start=20,E_TEXTCTRL_Eff_On_End=20"})
    stamp_native_blends(root)
    report = validate_root(root)
    assert not report["passed"]
    assert report["counts"]["missing_ref"] == 1
    assert report["counts"]["stale_ref"] == 4
    sync_native_effect_refs(root)
    assert validate_root(root)["passed"]


def test_stamp_keeps_native_only_settings(tmp_path: Path):
    root = ET.Element("xsequence")
    ET.SubElement(ET.SubElement(root, "EffectDB"), "Effect").text = "E_SLIDER_Wave_Speed=17"
    layer = ET.SubElement(ET.SubElement(ET.SubElement(root, "ElementEffects"), "Element",
                                        {"type": "model", "name": "Arch"}), "EffectLayer")
    effect = ET.SubElement(layer, "Effect", {"name": "Wave", "ref": "0", "startTime": "0", "endTime": "500"})
    stamp_native_blends(root)
    sync_native_effect_refs(root)
    native = _native_settings(root, effect)
    assert native.startswith("E_SLIDER_Wave_Speed=17,")
    assert "T_CHOICE_LayerMethod=Layered" in native
    assert root.findall("./EffectDB/Effect")[0].text == "E_SLIDER_Wave_Speed=17"


def test_sync_reuses_rows_and_is_idempotent(tmp_path: Path):
    path = _native_sequence(tmp_path / "idem.xsq")
    root = ET.parse(path).getroot()
    rows = len(root.findall("./EffectDB/Effect"))
    first = sync_native_effect_refs(root)
    assert first["repointed"] == 0 and first["settings_added"] == 0
    assert len(root.findall("./EffectDB/Effect")) == rows
    before = ET.tostring(root)
    sync_native_effect_refs(root)
    assert ET.tostring(root) == before


def test_same_role_slot_is_not_reused_while_busy():
    plan = build_layering_plan([
        EffectCandidate("Matrix", "Bars", 0, 1000, "motion", 0.6),
        EffectCandidate("Matrix", "Wave", 500, 2000, "motion", 0.6),
        EffectCandidate("Matrix", "Spirals", 1200, 2500, "motion", 0.6),
    ], max_layers=3)
    names = {(e.effect, e.layer_name) for e in plan.layered_effects}
    assert names == {("Bars", "motion_01"), ("Wave", "motion_02"), ("Spirals", "motion_01")}
    assert plan_layer_overlaps(plan.layered_effects) == []


def test_layering_never_overlaps_one_native_layer():
    for seed in range(600):
        rng = random.Random(seed)
        candidates = []
        for _ in range(rng.randint(3, 25)):
            start = rng.randrange(0, 8000, 50)
            candidates.append(EffectCandidate(
                rng.choice(("A", "B")), rng.choice(("On", "Bars", "Wave", "Spirals")),
                start, start + rng.randrange(50, 3000, 50), rng.choice(ROLES), round(rng.random(), 2),
            ))
        plan = build_layering_plan(candidates, max_layers=rng.randint(1, 5))
        assert plan_layer_overlaps(plan.layered_effects) == [], seed


def test_layering_plan_is_deterministic():
    rng = random.Random(7)
    candidates = []
    for _ in range(40):
        start = rng.randrange(0, 8000, 50)
        candidates.append(EffectCandidate("Tree", "Wave", start, start + 900, rng.choice(ROLES), 0.7))
    first = build_layering_plan(candidates, max_layers=3).to_dict()
    second = build_layering_plan(list(reversed(candidates)), max_layers=3).to_dict()
    assert first == second


def test_role_blend_methods_are_official_labels():
    plan = build_layering_plan(
        [EffectCandidate("Matrix", "Shockwave", 0, 500, role, intensity)
         for role in ROLES for intensity in (0.3, 0.9)],
        max_layers=5,
    )
    root = ET.Element("xsequence")
    ET.SubElement(root, "EffectDB")
    element = ET.SubElement(ET.SubElement(root, "ElementEffects"), "Element", {"type": "model", "name": "Matrix"})
    for effect in plan.layered_effects:
        layer = ET.SubElement(element, "EffectLayer")
        ET.SubElement(layer, "Effect", {"name": effect.effect, "startTime": str(effect.start_ms),
                                        "endTime": str(effect.end_ms), "settings": effect.native_xsq_settings()})
    sync_native_effect_refs(root)
    report = validate_root(root)
    assert report["passed"], report
    assert set(report["layer_methods"]) <= {"Normal", "Average", "Additive", "Highlight", "Layered"}
    assert report["canvas_effects"] == len(plan.layered_effects)


def test_group_and_submodel_rows_match_layout(tmp_path: Path):
    root = ET.Element("xsequence")
    ET.SubElement(root, "DisplayElements")
    ET.SubElement(root, "ElementEffects")
    xsq = XsqIndex(tree=ET.ElementTree(root), root=root, elements={}, on_tpl=None, ramp_tpl=None)
    sync_xsq_to_layout(xsq, BAND)
    report = validate_root(root, BAND)
    assert report["counts"]["element_type_mismatch"] == 0, report["examples"]
    root.find("ElementEffects/Element[@name='Snowman Band']").set("type", "model")
    report = validate_root(root, BAND)
    assert report["failures"] == {"element_type_mismatch": 1}


def test_cli_reports_and_exits_nonzero_on_failure(tmp_path: Path, capsys):
    good = _native_sequence(tmp_path / "good.xsq")
    assert validate_main([str(good), "--json", str(tmp_path / "r.json")]) == 0
    assert validate_xsq(good)["passed"]
    root = ET.parse(good).getroot()
    root.find(".//EffectLayer/Effect").attrib.pop("ref")
    ET.ElementTree(root).write(tmp_path / "bad.xsq")
    assert validate_main([str(tmp_path / "bad.xsq")]) == 1
    assert '"missing_ref": 1' in capsys.readouterr().out
