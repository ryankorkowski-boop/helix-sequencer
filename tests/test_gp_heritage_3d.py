"""Electrical, geometry and deterministic serialization gates for actual GP assets."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from gp_export_preview import export, inspect_footprint, REVIEW_ONLY
from gp_geometry_manifest import build, ARCHES, RETIRED, GROUPS
from gp_show_sequence import prepare, safe_sequence, UNAVAILABLE


def models(root):
    return root.findall("./models/model")


@pytest.fixture(scope="module")
def show(tmp_path_factory):
    path=tmp_path_factory.mktemp("gp-heritage")/"xlights_rgbeffects.xml"
    export(ROOT/"xlights_rgbeffects.xml",path)
    return path


def test_source_backup_and_slot_identity(show):
    assert (ROOT/"xlights_rgbeffects.xml").read_bytes()==(ROOT/"helixville3/xlights_rgbeffects.source_backup.xml").read_bytes()
    old=ET.parse(ROOT/"xlights_rgbeffects.xml").getroot()
    new=ET.parse(show).getroot()
    assert inspect_footprint(models(old))==inspect_footprint(models(new))
    assert len(models(new))==256
    assert len(new.find("modelGroups"))==59
    assert [(g.tag,g.attrib) for g in old.find("modelGroups")]==[(g.tag,g.attrib) for g in new.find("modelGroups")]
    corrections=[int(a.get("StartChannel")) for a,b in zip(models(old),models(new),strict=True) if a.get("StringType")!=b.get("StringType")]
    assert corrections==[164]
    for b in models(new):
        assert b.get("StringType").startswith("Single Color ")
        assert (b.get("LayoutGroup")==REVIEW_ONLY)==(int(b.get("StartChannel")) in UNAVAILABLE)


def test_legacy_sequence_model_list_stays_compatible(show):
    root=ET.parse(ROOT/"template.xsq").getroot()
    layout=ET.parse(show).getroot()
    bound={m.get("name") for m in models(layout)}|{g.get("name") for g in layout.find("modelGroups")}
    xsq={e.get("name") for e in root.find("ElementEffects") if e.get("type")=="model"}
    original=ET.parse(ROOT/"xlights_rgbeffects.xml").getroot()
    original_bound={m.get("name") for m in models(original)}|{g.get("name") for g in original.find("modelGroups")}
    assert xsq & bound == xsq & original_bound
    assert "Roof Top White C9s" in (xsq-bound)  # Pre-existing legacy alias, not a new fixture.


def test_tree_geometry_and_shared_intensity_node(show):
    d=build()
    assert len(d["trees"])==12
    by_channel={int(m.get("StartChannel")):m for m in models(ET.parse(show).getroot())}
    for label,(count,chs) in GROUPS.items():
        trees=[t for t in d["trees"] if t["group"]==label]
        assert len(trees)==count
        for t in trees:
            assert t["crown_turns"]==2.5
            assert 20<=t["height"]<=25
            assert t["final_crown_drop"]==1.25*t["original_two_turn_drop"]
            assert t["original_two_turn_radius"]<t["final_crown_radius"]
            assert t["final_crown_drop"]<t["final_crown_radius"]
        payloads=[by_channel[c].get("CustomModel") for c in chs]
        assert len(set(payloads))==1
        assert set(payloads[0])<=set("1,;|")
        assert payloads[0].count("1")>count*200
        assert int(by_channel[chs[0]].get("parm3"))>1


def test_arch_order_and_diagnostics_never_target_retired_or_unknown(show,tmp_path):
    layout=ET.parse(show).getroot()
    by_channel=inspect_footprint(models(layout)); by_name={v:k for k,v in by_channel.items()}
    for i,channels in enumerate(ARCHES,1):
        assert channels==tuple(by_name[f"Arch {i} Sec {s}"] for s in (1,2,3,4,6,7,8,9))
        assert by_name[f"Arch {i} Sec 5"]==RETIRED[i-1]
    for diag in ("perimeter","mega-arches","candy","placement"):
        xsq=tmp_path/f"{diag}.xsq"
        prepare(ROOT/"template.xsq",show,xsq,diagnostic=diag)
        root=ET.parse(xsq).getroot()
        active={by_name[e.get("name")] for e in root.find("ElementEffects") if e.findall(".//Effect")}
        assert active.isdisjoint(UNAVAILABLE)
        if diag=="mega-arches":
            assert {c for a in ARCHES for c in a}<=active
        if diag=="candy": assert active==set(range(193,225))


def test_no_unsafe_native_rows_or_time_modification(show,tmp_path):
    src=tmp_path/"original.xsq"
    prepare(ROOT/"template.xsq",show,src,diagnostic="candy")
    mutated=ET.parse(src)
    root=mutated.getroot()
    groups=root.find("ElementEffects")
    row=groups.find(".//Effect")
    start=row.get("startTime")
    extra=ET.SubElement(groups,"Element",type="model",name="02_ARCHES")
    ET.SubElement(ET.SubElement(extra,"EffectLayer"),"Effect",name="On",startTime="0",endTime="3000")
    mutated.write(src)
    target=tmp_path/"safe.xsq"
    report=safe_sequence(src,show,target,"review.wav")
    assert report["stripped_unsafe_rows"]=={"02_ARCHES":1}
    repaired=ET.parse(target).getroot()
    assert repaired.find("ElementEffects").find(".//Effect").get("startTime")==start
    assert repaired.find("head/mediaFile").text=="review.wav"


def test_deterministic(show,tmp_path):
    second=tmp_path/"second.xml"
    export(ROOT/"xlights_rgbeffects.xml",second,documents=False)
    assert show.read_bytes()==second.read_bytes()
    with pytest.raises(ValueError):
        export(show,show)
