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
    for diag in ("perimeter","mega-arches","candy","placement","facade"):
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

def test_facade_geometry_and_unassigned_ribbon(show):
    from gp_geometry_manifest import HOUSE, GARAGE, WREATH_CENTER, LINE_MINIS, GARAGE_MINIS
    design=build()
    layout=ET.parse(show).getroot()
    rows={int(m.get("StartChannel")):m for m in models(layout)}
    assert [rows[c].get("StringType") for c in (9,71,78,1,176,168)] == [
        f"Single Color {color}" for color in ("White","Red","Green")*2]
    for channels in ((9,71,78),(1,176,168)):
        assert len({rows[c].get("WorldPosY") for c in channels})==3
        assert all(len(design["bindings"][c]["points"])>100 for c in channels)
    screen=design["landscape"]["projection_center"]
    assert screen[0]==WREATH_CENTER[0] and screen[1]==WREATH_CENTER[1]
    assert abs(screen[0]-GARAGE[1])<=1 and screen[2]<min(GARAGE[2],HOUSE[2])
    assert design["landscape"]["projection_width"]==10
    assert len({rows[c].get("CustomModel") for c in (6,26,27)})==3
    assert len(LINE_MINIS)==9 and len(GARAGE_MINIS)==4
    assert max(p[2] for p in LINE_MINIS)<min(p[2] for p in GARAGE_MINIS)
    assert all(t["center"][0]<=-53 for t in design["trees"] if t["group"]=="LEFT_TREE")
    for group in ("BLVD_LEFT","BLVD_RIGHT"):
        xs=sorted(t["center"][0] for t in design["trees"] if t["group"]==group)
        assert all(b-a>=16 for a,b in zip(xs,xs[1:]))
    assert design["ribbon_tree"]["section_count"]==16
    assert design["ribbon_tree"]["channel_addresses"] is None
    obj=(show.parent/"gp_ribbon_tree.obj").read_text()
    assert sum(line.startswith("g ribbon_preview_section_") for line in obj.splitlines())==16
    assert not any("ribbon" in m.get("name").lower() for m in rows.values())

def test_suspended_star_cable_and_right_roof_flakes(show):
    from gp_geometry_manifest import GARAGE, HOUSE, WREATH_CENTER
    design=build()
    cable=design["star_cable"]
    assert cable[0][0]<GARAGE[0] and cable[-1][0]>WREATH_CENTER[0]
    assert cable[len(cable)//2][1] < min(cable[0][1],cable[-1][1])
    assert len(design["star_cable_order"])==15
    order=design["star_cable_order"]
    assert order.index("Star 6") < order.index("Star 5")
    assert all(WREATH_CENTER[0]<x<=HOUSE[1] and y>HOUSE[4] and z<HOUSE[2]
               for x,y,z in design["roof_snowflakes"])
    assert len(design["roof_snowflakes"])==14
    assert "g unpowered_roof_to_left_star_cable" in (show.parent/"gp_property.obj").read_text()

def test_driveway_canes_mirror_in_place_and_ribbon_is_left():
    from gp_geometry_manifest import NORTH_CANES, SOUTH_CANES, DRIVEWAY_EDGE
    assert len(NORTH_CANES)==len(SOUTH_CANES)==16
    assert [z for _,z in NORTH_CANES] == [z for _,z in reversed(SOUTH_CANES)]
    assert all(DRIVEWAY_EDGE[0] < x < DRIVEWAY_EDGE[1] for x,_ in NORTH_CANES+SOUTH_CANES)
    assert build()["ribbon_tree"]["center"][0] < DRIVEWAY_EDGE[0]


def test_optional_ribbon_adds_only_new_review_addresses(show,tmp_path):
    from gp_export_preview import RIBBON_CHANNELS
    layout=tmp_path/"xlights_rgbeffects.xml"
    manifest=export(ROOT/"xlights_rgbeffects.xml",layout,preview_ribbon=True)
    old=ET.parse(show).getroot()
    after=ET.parse(layout).getroot()
    before={int(m.get("StartChannel")):m.attrib for m in models(old)}
    assert len(after.find("models"))==272
    assert all(m.attrib==before[c] for m in models(after) if (c:=int(m.get("StartChannel")))<=256)
    assert [a.attrib for a in old.find("modelGroups")]==[b.attrib for b in after.find("modelGroups")]
    assert {c:manifest[c]["name"] for c in range(257,273)}==RIBBON_CHANNELS
    assert all(manifest[c]["status"]=="preview_addition" for c in RIBBON_CHANNELS)
    network=(layout.parent/"xlights_networks.xml").read_text()
    assert 'Active="xLights Only"' in network and 'MaxChannels="272"' in network


def test_cane_slim_hook_has_downturned_tip():
    from gp_geometry_manifest import cane, NORTH_CANES, SOUTH_CANES
    for bank in (NORTH_CANES,SOUTH_CANES):
        for x,z in bank:
            pts=cane(x,z,1)
            assert max(p[0] for p in pts)-x<.75
            assert pts[-1][1]<max(p[1] for p in pts)-.5
            assert pts[-1][0]>x+.65
        assert all(abs(a[1]-b[1])>1.9 for a,b in zip(bank,bank[1:]))
