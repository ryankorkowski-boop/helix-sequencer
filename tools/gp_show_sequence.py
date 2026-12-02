"""Prepare a safe 256-address template and deterministic hardware-isolation diagnostics."""
from __future__ import annotations
import argparse
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from gp_export_preview import inspect_footprint, RIBBON_CHANNELS
from gp_perimeter_geometry import ARCHES, GROUPS, RETIRED

# These circuits are not eligible for new choreography until individually proven.
UNAVAILABLE=set(RETIRED)|set(range(225,257))
# Only this small set of infrastructure circuits gets Helix's own dim gap beds.
# White note/key/strobe targets are excluded; no cue is generated or retimed here.
BED_ADDRESSES={1,6,9,11,22,31,44,53,89,101,109,121,174}

WHITE="C_BUTTON_Palette1=#FFFFFF,C_CHECKBOX_Palette1=1"
ON="E_TEXTCTRL_Eff_On_Start=100,E_TEXTCTRL_Eff_On_End=100"


def prepare(source_template, layout, destination, audio=None, diagnostic=None):
    source_template,layout,destination=map(Path,(source_template,layout,destination))
    if source_template.resolve()==destination.resolve():
        raise ValueError("refusing to overwrite the source XSQ")
    root=ET.parse(source_template).getroot()
    xml=ET.parse(layout).getroot()
    names=inspect_footprint(xml.findall("models/model"))
    unsafe={names[c] for c in UNAVAILABLE}
    head=root.find("head")
    head.find("sequenceType").text="Media" if audio else "Animation"
    head.find("sequenceDuration").text="3.000" if diagnostic else "30.000"
    head.find("mediaFile").text=str(Path(audio).resolve()) if audio else ""
    head.find("song").text=Path(audio).stem if audio else f"GP diagnostic {diagnostic}"
    head.find("version").text="2026.21"
    display=root.find("DisplayElements"); effect=root.find("ElementEffects")
    display.clear(); effect.clear()
    root.find("ColorPalettes").clear(); root.find("EffectDB").clear()
    data=root.find("DataLayers"); data.clear()
    ET.SubElement(data,"DataLayer",name="Nutcracker",source="xLights",data="",lorParams="0")
    for n in names.values():
        if n not in unsafe:
            ET.SubElement(display,"Element",type="model",name=n,visible="1")
            elem=ET.SubElement(effect,"Element",type="model",name=n)
            ET.SubElement(elem,"EffectLayer")
    if diagnostic:
        ET.SubElement(root.find("ColorPalettes"),"ColorPalette").text=WHITE
        ET.SubElement(root.find("EffectDB"),"Effect").text=ON
        targets={}
        def cue(ch,start,end):
            assert ch not in UNAVAILABLE
            targets.setdefault(ch,[]).append((start,end))
        if diagnostic=="perimeter":
            for i,channels in enumerate(x[1] for x in GROUPS.values()):
                for j,ch in enumerate(channels):
                    start=i*700+j*200
                    cue(ch,start,start+200)
        elif diagnostic=="mega-arches":
            for i,segments in enumerate(ARCHES):
                for n,ch in enumerate(segments):
                    start=i*500+n*50
                    cue(ch,start,start+150)
            for i in range(8):
                for ch in (113+i,(85,106,105,124,125,126,127,128)[i],(81,82,83,84,121,122,123,95)[i]):
                    cue(ch,2000+i*100,2150+i*100)
            cue(89,2700,3000)
            cue(96,2850,2900)
        elif diagnostic=="candy":
            # Channel isolation only, not a pitch-detector test.
            for i in range(16):
                at=i*100
                cue(193+i,at,at+100);cue(224-i,at,at+100)
            for i in (0,4,7,12):
                cue(193+i,1800,2250);cue(224-i,1800,2250)
            for i in range(3):
                cue(201,2350+i*200,2450+i*200)
                cue(216,2350+i*200,2450+i*200)
        elif diagnostic=="facade":
            # Diagnostic only: show independently wired roof colors, wreath,
            # and the scale contrast between the garage minis and lawn row.
            for i, addresses in enumerate(((9,1,6),(71,176,26),(78,168,27))):
                for ch in addresses:
                    cue(ch,i*900,(i+1)*900)
            for ch in (9,1,71,176,78,168,6,*range(193,225)):
                cue(ch,2700,3000)
            for m in xml.findall("models/model"):
                if re.fullmatch(r"(?i)(?:(?:Line Tree|Garage Trees) White \d+|star \d+|sf\d+)",m.get("name")):
                    cue(int(m.get("StartChannel")),0,3000)
            for _,channels in GROUPS.values():
                cue(channels[0],0,3000)
            for bank in ARCHES:
                for ch in bank:
                    cue(ch,0,3000)
        elif diagnostic=="ribbon":
            assert all(name in names.values() for name in RIBBON_CHANNELS.values()), "export with preview ribbon first"
            for i,ch in enumerate(RIBBON_CHANNELS):
                cue(ch,100+i*100,300+i*100)
            for ch in RIBBON_CHANNELS:
                cue(ch,2250,2900)
        elif diagnostic=="placement":
            for ch in range(1,225):
                if ch not in UNAVAILABLE: cue(ch,0,3000)
        else:
            raise ValueError(diagnostic)
        lookup={e.get("name"):e.find("EffectLayer") for e in effect}
        for ch, cues in targets.items():
            for start,end in cues:
                ET.SubElement(lookup[names[ch]],"Effect",name="On",ref="0",palette="0",
                              startTime=str(start),endTime=str(end),selected="0",id=str(ch))
    destination.parent.mkdir(parents=True,exist_ok=True)
    ET.ElementTree(root).write(destination,encoding="utf-8",xml_declaration=True)


def safe_sequence(source,layout,target,audio,*,heritage_roof_colors=False):
    """Fail closed on unresolved addresses; do not author or retime effects."""
    r=ET.parse(source).getroot()
    xml=ET.parse(layout).getroot()
    names=inspect_footprint(xml.findall("models/model"))
    permitted={name for ch,name in names.items() if ch not in UNAVAILABLE}
    group_nodes={g.get("name"): [n.strip() for n in g.get("models","").split(",") if n.strip()]
                 for g in xml.findall("modelGroups/modelGroup")}
    def leaves(name, ancestry=frozenset()):
        if name in ancestry:
            return {name}
        if name not in group_nodes:
            return {name}
        return set().union(*(leaves(n,ancestry|{name}) for n in group_nodes[name]))
    def eligible_target(name):
        if name in permitted:
            return True
        if name not in group_nodes:
            return False
        footprint=leaves(name)
        # Shared single string props remain legal. Group passes covering
        # piano keys hide real note identity; reserved addresses also fail closed.
        return (bool(footprint) and footprint<=permitted and len(footprint)<48
                and not any(" Candy Cane " in n for n in footprint))
    # Native AC conversion makes the white roof and wreath beds a solid ON.
    bed_addresses=BED_ADDRESSES-({1,6,9} if heritage_roof_colors else set())
    bed_names={names[c] for c in bed_addresses}; retained_bed=0
    rejected={}; counts={}; routes={}; background=0
    layers=r.find("ElementEffects")
    for e in layers:
        if e.get("type") not in {"model","modelGroup","submodel"}: continue
        n=e.get("name"); effects=e.findall(".//Effect")
        if not eligible_target(n):
            if effects: rejected[n]=len(effects)
            for l in list(e): l.clear()
            continue
        for layer in list(e):
            if layer.get("name")=="Helix Bed" and n in bed_names:
                retained_bed+=len(layer.findall("Effect"))
            elif layer.get("name")=="Helix Bed":
                background+=len(layer.findall("Effect"))
                e.remove(layer)
        effects=e.findall(".//Effect")
        for row in effects:
            kind=row.get("name")
            counts[kind]=counts.get(kind,0)+1
        if effects: routes[n]=len(effects)
    h=r.find("head")
    h.find("mediaFile").text=Path(audio).name
    h.find("version").text="2026.21"
    ET.ElementTree(r).write(target,encoding="utf-8",xml_declaration=True)
    return dict(effects_by_type=counts,effects_by_circuit=routes,stripped_unsafe_rows=rejected,
                removed_universal_bed_effects=background,
                retained_bed_effects=retained_bed,bed_addresses=sorted(bed_addresses))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source_template");p.add_argument("layout")
    p.add_argument("destination");p.add_argument("--audio")
    p.add_argument("--diagnostic",choices=["perimeter","mega-arches","candy","placement","facade","ribbon"])
    a=p.parse_args();prepare(a.source_template,a.layout,a.destination,a.audio,a.diagnostic)
