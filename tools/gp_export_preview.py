"""Export the GP Heritage show without modifying original geometry or configuration."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from math import cos,sin,tau
import xml.etree.ElementTree as ET

from gp_geometry_manifest import build
from gp_native_scene import add_native_scene

WORLD_PER_FOOT=8
X_ORIGIN=640
Y_ORIGIN=215
GRID_PER_FOOT=4
RIBBON_CHANNELS=dict(enumerate((f"GP Ribbon Section {i:02d}" for i in range(1,17)),257))
REVIEW_ONLY="GP Reserved Addresses"
LEGACY_RGB_ARTIFACT=(164,"merRy christmas 4")
SHAPE_FIELDS=("X2","Y2","Z2","NumPoints","PointData","cPointData","Sphere",
              "CustomModelCompressed","CustomModel","CustomStrings","StrandNames","NodeNames")


def number(num):
    return f"{num:.4f}"


def custom_model(model,points):
    vox={tuple(round(p[i]*GRID_PER_FOOT) for i in range(3)) for p in points}
    lo=[min(p[i] for p in vox) for i in range(3)]
    hi=[max(p[i] for p in vox) for i in range(3)]
    width,height,depth=(hi[i]-lo[i]+1 for i in range(3))
    # In xLights Custom layer 0 is +Z, i.e. nearest street in our frame.
    rows={}
    for x,y,z in vox:
        rows.setdefault((z-lo[2],hi[1]-y),[]).append(x-lo[0])
    layers=[]
    empty=","*(width-1)
    for z in range(depth):
        lines=[]
        for y in range(height):
            cols=rows.get((z,y))
            if not cols: lines.append(empty);continue
            buf=[""]*width
            for col in cols: buf[col]="1"
            lines.append(",".join(buf))
        layers.append(";".join(lines))
    for key in SHAPE_FIELDS:
        model.attrib.pop(key,None)
    mid=[(lo[i]+hi[i])/(2*GRID_PER_FOOT) for i in range(3)]
    model.attrib.update(DisplayAs="Custom",CustomModel="|".join(layers),
      parm1=str(width),parm2=str(height),parm3=str(depth),versionNumber="7",
      WorldPosX=number(X_ORIGIN+mid[0]*WORLD_PER_FOOT),
      WorldPosY=number(Y_ORIGIN+mid[1]*WORLD_PER_FOOT),
      WorldPosZ=number(-mid[2]*WORLD_PER_FOOT),
      ScaleX="2.0000",ScaleY="2.0000",ScaleZ="2.0000",
      RotateX="0.0000",RotateY="0.0000",RotateZ="0.0000",
      PixelSize="2",LayoutGroup="Default")
    # Original #000 is a design placeholder, not a physical fixture color.
    # Keep the Single Color Intensity electrical type but display it neutral.
    if model.get("StringType")=="Single Color Intensity" and model.get("CustomColor") in (None,"#000000"):
        model.set("CustomColor","#FFFFFF")
    return len(vox)


def native_cane(model, points):
    """A single AC string on a shaped polyline; real XYZ, no invented pixels."""
    origin=points[0]
    for key in SHAPE_FIELDS:
        model.attrib.pop(key,None)
    model.attrib.update(DisplayAs="Poly Line",parm1="1",parm2="30",parm3="1",
        WorldPosX=number(X_ORIGIN+origin[0]*WORLD_PER_FOOT),
        WorldPosY=number(Y_ORIGIN+origin[1]*WORLD_PER_FOOT),
        WorldPosZ=number(-origin[2]*WORLD_PER_FOOT),
        ScaleX="1.0000",ScaleY="1.0000",ScaleZ="1.0000",
        RotateX="0.0000",RotateY="0.0000",RotateZ="0.0000",
        NumPoints=str(len(points)),PointData=",".join(number((p[i]-origin[i])*WORLD_PER_FOOT*(1 if i<2 else -1))
            for p in points for i in range(3)),
        PixelSize="2",CustomColor="#FFFFFF",LayoutGroup="Default",versionNumber="7")
    return 30


def eligibility_layout(layout, target, reserved):
    """Separate engine view only; never change authored show groups or identities."""
    tree=ET.parse(layout)
    root=tree.getroot(); models=root.find("models")
    names={m.get("name").strip() for m in models if int(m.get("StartChannel")) in reserved}
    for m in list(models):
        if m.get("name").strip() in names: models.remove(m)
    groups=root.find("modelGroups")
    while True:
        empty=[]
        for g in groups:
            eligible=[x.strip() for x in g.get("models","").split(",") if x.strip() and x.strip() not in names]
            if not eligible: empty.append(g)
            else: g.set("models",",".join(eligible))
        if not empty: break
        for g in empty:
            names.add(g.get("name").strip())
            groups.remove(g)
    tree.write(target,encoding="utf-8",xml_declaration=True)


def inspect_footprint(models):
    by_channel={}
    for m in models:
        start=int(m.get("StartChannel"))
        if start in by_channel: raise ValueError(f"duplicate address {start}")
        by_channel[start]=m.get("name")
    count=len(by_channel)
    if count not in (256,272) or set(by_channel)!=set(range(1,count+1)):
        raise ValueError("expected original 256 slots, optionally followed by 16 review slots")
    if count==272 and {k:v for k,v in by_channel.items() if k>256}!=RIBBON_CHANNELS:
        raise ValueError("unexpected preview ribbon assignment")
    return by_channel


def export(source,target, *, documents=True, preview_ribbon=False):
    source=Path(source);target=Path(target)
    if source.resolve()==target.resolve():
        raise ValueError("Refusing to overwrite original")
    tree=ET.parse(source);root=tree.getroot()
    models=root.findall("./models/model")
    before=inspect_footprint(models)
    original_groups={g.get('name'): dict(g.attrib) for g in root.find("modelGroups")}
    design=build(source)
    unmapped=set(design["unknown"]);retired=set(design["retired"])
    manifest={}; pixel_stats={}
    layer=root.find("layoutGroups")
    for group in list(layer):
        group.attrib.pop("backgroundImage",None)
    if not any(g.get("name")==REVIEW_ONLY for g in layer):
        ET.SubElement(layer,"layoutGroup",name=REVIEW_ONLY)
    for m in models:
        name=m.get("name"); ch=int(m.get("StartChannel")); prior=m.get("StringType")
        status="mapped"
        if (ch,name)==LEGACY_RGB_ARTIFACT and prior=="RGB Nodes":
            # Source uses RGB at 164, overlapping the existing 165 and 166.
            # AC layout owner confirmed one circuit per address. Preserve name/
            # address, honor the AC requirement, flag the sole correction.
            m.set("StringType","Single Color Intensity")
        elif not prior.startswith("Single Color "):
            raise ValueError(f"unexpected electrical type: {name} / {prior}")
        if ch in retired or ch in unmapped:
            status="retired" if ch in retired else "unresolved"
            # Preserve address and model but hide historical floating placeholder
            # in a review-only layout view. No automated cue may target them.
            m.set("LayoutGroup",REVIEW_ONLY)
        else:
            points=design["bindings"][ch]["points"]
            pixel_stats[ch]=(native_cane if " Candy Cane " in name else custom_model)(m,points)
        manifest[ch]=dict(name=name,source_string_type=prior,
            reconstructed_string_type=m.get("StringType"),status=status,
            confidence=design["bindings"].get(ch,{}).get("confidence"),
            bulbs_on_same_circuit=pixel_stats.get(ch))
    if preview_ribbon:
        # Review-only bank. Never consumes one of the unresolved historical
        # 225–256 addresses and never alters the canonical 256 export.
        d=design["ribbon_tree"]
        x,y,z=d["center"]
        for channel,name in RIBBON_CHANNELS.items():
            tier,sector=divmod(channel-257,4)
            points=[]
            for i in range(29):
                t=tier*.246+.022+i*.21/28
                angle=tau*(sector/4+i*.233/28+tier*.045)
                radius=max(.14,d["radius"]*(1-t))
                for side in (0,.095,.19):
                    points.append((x+radius*cos(angle),y+.13+d["height"]*t+side,z+radius*sin(angle)))
            m=ET.SubElement(root.find("models"),"model",name=name,StartChannel=str(channel),
                            StringType="Single Color Intensity",CustomColor="#62BDFF",Antialias="1")
            bulbs=custom_model(m,points)
            m.set("PixelSize","3")
            models.append(m)
            manifest[channel]=dict(name=name,status="preview_addition",
                                   reconstructed_string_type=m.get("StringType"),
                                   confidence="new preview slot, not legacy wiring",bulbs_on_same_circuit=bulbs)
        d["preview_channel_addresses"]=list(RIBBON_CHANNELS)
    expected={**before,**(RIBBON_CHANNELS if preview_ribbon else {})}
    assert inspect_footprint(models)==expected
    assert original_groups=={g.get('name'): dict(g.attrib) for g in root.find("modelGroups")}
    assert all(m.get("StringType").startswith("Single Color ") for m in models)
    target.parent.mkdir(parents=True,exist_ok=True)
    root.find("settings").attrib.pop("backgroundImage",None)
    for s in root.find("settings"):
        if "back" in s.tag.lower(): s.set("value","")
    add_native_scene(root,target,design)
    tree.write(target,encoding="utf-8",xml_declaration=True)
    if documents:
        # Null transport is intentional: no real controller side effects or guessed
        # LOR units. Absolute slot identity is the portable channel contract.
        channels=len(expected)
        NET=f'<Networks computer="" GlobalFPPProxy=""><Controller Type="Null" Name="GP Heritage preview only" Active="xLights Only" Id="1" AutoSize="FALSE"><network NetworkType="NULL" ComPort="NotConnected" BaudRate="n/a" MaxChannels="{channels}" /></Controller></Networks>'
        (target.parent/'xlights_networks.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n'+NET+'\n')
        for name, data in [
          ("gp_geometry.json",design),
          ("gp_channel_map.json",dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),channels=manifest)),
          ("gp_camera_presets.json",design["cameras"])]:
            (target.parent/name).write_text(json.dumps(data,indent=2)+"\n")
    return manifest


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path);p.add_argument("target",type=Path)
    p.add_argument("--preview-ribbon",action="store_true")
    a=p.parse_args();export(a.source,a.target,preview_ribbon=a.preview_ribbon)
