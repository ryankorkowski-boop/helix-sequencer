"""Three-dimensional GP Heritage geometry, preserving the source electrical identities.

Units are feet, Y is up, and positive Z is away from the street. This is a
measured-proportion reconstruction, not a survey; see the handoff's evidence table.
"""
from __future__ import annotations
import argparse
import json
from math import cos, hypot, pi, sin, tau
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from gp_perimeter_geometry import ARCHES, GROUPS, RETIRED, spiral, validate

# x, depth, trunk height, trunk radius, two-turn crown radius, two-turn drop
PERIMETER = {
    "LEFT_TREE": [(-45,18,24,.48,4.9,3.4),(-50,29,21,.38,4.2,2.9),(-49,41,25,.49,4.8,3.1),(-48,58,23,.44,5.0,3.5)],
    "BLVD_LEFT": [(-41,-5,23,.43,4.6,3.0),(-30,-5,25,.52,5.0,3.5)],
    "BLVD_RIGHT": [(31,-5,21,.34,3.7,2.8),(43,-4,23,.44,4.1,2.9),(54,-4,22,.36,4.3,3.2)],
    "RIGHT_LINDEN": [(48,24,23,.43,4.2,3.2),(53,39,25,.48,4.8,3.1),(54,54,22,.40,4.6,3.0)],
}

# Owner correction: keep the four-arch row behind and left of its initial placement.
# Translation estimated in feet from street view; sizes, yaw and section addresses unchanged.
ARCH_PLACEMENT = [(-58,25,10.8,5.1,.14),(-45,23,10.6,5.1,.08),(-32,22,10.6,5.2,.01),(-19,22,10.2,4.9,-.10)]
MEGA = (29,45,23,6.3) # x, z, height, radius
GARAGE = (-33,-3,34,51,9.4,13.5) # left, right, facade, back, eave, ridge
HOUSE = (-13,19,39,60,19.2,25.7)


def path(*vertices, step=.42):
    """Sample each line without joining separate runs."""
    points = []
    for a,b in zip(vertices,vertices[1:]):
        n=max(1,round(hypot(*(b[k]-a[k] for k in range(3)))/step))
        points.extend(tuple(a[k]+(b[k]-a[k])*i/n for k in range(3)) for i in range(n))
    return points + list(vertices[-1:])


def circle(x,y,z,r,n=100,ry=None):
    return [(x+r*cos(tau*i/n),y+(ry if ry is not None else r)*sin(tau*i/n),z) for i in range(n)]


def star(x,y,z,r,inner=.43,n=5):
    v=[(x+r*(inner if i%2 else 1)*sin(pi*i/n),y+r*(inner if i%2 else 1)*cos(pi*i/n),z) for i in range(2*n)]
    return path(*v,v[0])


def snowflake(x,y,z,r):
    out=[]
    for i in range(6):
        a=i*tau/6
        def p(rad,ang): return x+rad*cos(ang),y+rad*sin(ang),z
        out.extend(path((x,y,z),p(r,a),step=.27))
        for rad in (.55,.76):
            for s in (-1,1): out.extend(path(p(rad*r,a),p((rad+.17)*r,a+s*.26),step=.18))
    return out


def cane(x,z,direction):
    r=.57; h=2.3; stem=path((x,0,z),(x,h,z),step=.23)
    return stem+[(x+direction*r*(1-cos(pi*i/12)),h+r*sin(pi*i/12),z) for i in range(1,13)]


def mini(x,z,h,r,offset):
    out=[]
    for j in range(6):
        a=j*tau/6+offset
        out.extend(path((x+r*cos(a),.10,z+r*sin(a)),(x,h,z),step=.29))
    return out


def arch(index, sec):
    x,z,w,h,yaw=ARCH_PLACEMENT[index]
    k=(1,2,3,4,6,7,8,9).index(sec)
    a0=pi*(1-k/8); a1=pi*(1-(k+1)/8)
    return [(x+w*.5*cos(a)*cos(yaw),.12+h*sin(a),z+w*.5*cos(a)*sin(yaw))
            for a in [a0+(a1-a0)*j/17 for j in range(1,17)]]


def shrub_bands(x,z,r,h):
    return [(x+r*cos(tau*i/40),y,z+r*sin(tau*i/40)) for y in (.2,.6,1.0,h) for i in range(40)]


def building_lines(bounds):
    a,b,f,back,eave,ridge=bounds
    mid=(a+b)/2
    return [path((a,eave,f),(mid,ridge,f),(b,eave,f),(b,eave,back),(mid,ridge,back),(mid,ridge,f)),
            path((a,eave,f),(b,eave,f),(b,eave,back))]


def light_string_column(x,z,h=7):
    return [(x+(.24 if i%2 else -.24),.55+i*.23,z) for i in range(round(h/.23))]


# Uneven physical ordering retained independently of the musical pitch order.
NORTH_CANES=[(-48,32),(-48,27),(-48,22),(-48,17),(-47,13),(-42,12),(-37,11),(-32,10),(-27,9),(-22,9),(-17,10),(-12,11),(-7,13),(-5,18),(-4,23),(-3,27)]
SOUTH_CANES=[(6,25),(5,21),(5,16),(9,13),(14,11),(20,10),(26,10),(32,11),(38,12),(44,13),(50,14),(53,18),(52,23),(48,26),(43,27),(38,29)]

# Original character identities are encoded by their names; keep recognizable outlines.
GLYPH={
'M':[(0,0),(0,1),(.5,.48),(1,1),(1,0)], 'E':[(1,1),(0,1),(0,0),(1,0),None,(0,.5),(.8,.5)],
'R':[(0,0),(0,1),(.75,1),(1,.8),(.75,.52),(0,.52),None,(.51,.52),(1,0)],
'Y':[(0,1),(.5,.51),(1,1),None,(.5,.51),(.5,0)], 'C':[(1,.91),(.24,1),(0,.73),(0,.23),(.24,0),(1,.08)],
'H':[(0,0),(0,1),None,(1,0),(1,1),None,(0,.51),(1,.51)], 'I':[(.08,1),(.92,1),None,(.5,1),(.5,0),None,(.08,0),(.92,0)],
'S':[(1,.91),(.4,1),(0,.73),(.3,.5),(.8,.44),(1,.22),(.72,0),(0,.1)], 'T':[(0,1),(1,1),None,(.5,1),(.5,0)],
'A':[(0,0),(.5,1),(1,0),None,(.25,.49),(.75,.49)],
}


def letter(idx):
    char='MERRYCHRISTMAS'[idx-1]
    x=-11+(idx-1)*1.36+(0 if idx<=5 else .55)
    points=[]; previous=None
    for point in GLYPH[char]:
        if point and previous:
            points.extend(path((x+previous[0]*.91,11.6+previous[1]*1.17,38.4),(x+point[0]*.91,11.6+point[1]*1.17,38.4),step=.16))
        previous=point
    return points


def build(source=None):
    validate()
    source=source or Path(__file__).resolve().parents[1]/'xlights_rgbeffects.xml'
    root=ET.parse(source).getroot()
    models=root.findall('./models/model')
    trees=[]; bindings={}
    def place(channels, points, family, confidence="reference proportions; dimensions inferred"):
        for channel in channels:
            if channel in bindings:
                raise ValueError(f'duplicate physical geometry for {channel}')
            bindings[channel] = dict(points=points, family=family, confidence=confidence)

    for group,(count,channels) in GROUPS.items():
        assert len(PERIMETER[group]) == count
        points=[]
        for i,(x,z,h,tr,cr,drop) in enumerate(PERIMETER[group],1):
            tp=spiral(x,z,h,tr,cr,drop)
            trees.append(dict(id=f"{group}_{i}",group=group, center=[x,0,z], height=h,
                crown_turns=2.5, original_two_turn_radius=cr, original_two_turn_drop=drop,
                final_crown_radius=tr+(cr-tr)*1.25, final_crown_drop=drop*1.25,
                channels=dict(zip(("white","red","green"),channels)),points=tp))
            points.extend(tp)
        place(channels,points,group,"owner-confirmed count, topology and crown; individual placement inferred")
    for n,channels in enumerate(ARCHES,1):
        for section,channel in zip((1,2,3,4,6,7,8,9),channels,strict=True):
            place([channel],arch(n-1,section),f"Arch {n}","layout section order verified; street alignment estimated")

    roof_top, top_eave=building_lines(HOUSE)
    roof_low, low_eave=building_lines(GARAGE)
    place([9,71,78],roof_top,"Upper hip/gable roof")
    place([1,168,176],roof_low,"Lower garage roof")
    place([172,173,174],path((3,13.9,38.99),(19,13.9,38.99),(19,13.9,59)),"Office eaves")
    for ch,vertices in [(65,[(-33,9.2,33.7),(-3,9.2,33.7)]),(73,[(-13,18.9,38.7),(19,18.9,38.7),(19,18.9,60)])]:
        points=path(*vertices,step=.6)
        place([ch],points+[(x,y-.14-(i%3)*.15,z) for i,(x,y,z) in enumerate(points)],"Icicles")
    wreath=[]
    for rr in (5.02,5.52,6.06): wreath+=circle(14,7.1,36,rr,n=116)
    place([6,26,27],wreath,"Main projection wreath","position and proportions inferred; ten-foot aperture owner confirmed")
    place([46,47,48],circle(-27,8.1,33.6,1.32,n=44),"Side-door wreath")
    place([8],snowflake(-18,10.8,33.6,1.65),"Garage snowflake")
    place([16],snowflake(3,19,38.7,2.25),"Roof snowflake")
    place([167],star(1.1,25,38.6,2.05),"Roof star")
    place([175], star(.65,27.65,38.7,1.37,inner=.33,n=4)+path((.65,26.3,38.7),(.65,23.7,38.7),step=.26),"Bethlehem star")
    place([88],light_string_column(43,16,h=5.1),"Beat Stick A","placement provisional")
    place([94],light_string_column(8,17,h=7.9),"Beat Stick B","tall foreground illuminated column visible; circuit association provisional")
    place([29],path((-33,2,1),(-28,2,1),(-28,3.6,1),(-33,3.6,1),(-33,2,1)),"FM sign")
    place([86,87,104],path((3,0,-3),(3,9,-3),step=.34),"Center boulevard","visual proxy only; original circuits are independent and physical fixture is unresolved")
    place([192],[(x,.32,z) for x in (-23,-10,3,14,24,38) for z in (13,24,34)],"Ground strobes")
    colorphase={"Red":.08,"Green":.19,"White":0}
    mega_re=re.compile(r"Mega Tree (Red|Green|White) (\d+)$")
    mini_re=re.compile(r"(Line Tree|Garage Trees) (Red|Green|White) (\d+)$")
    cane_re=re.compile(r"(North|South) Candy Cane (\d+)$")
    x,z,h,r=MEGA
    place([89],star(x,h+1.2,z-.24,1.38),"Mega tree star")
    place([96],[(x+rr*cos(i*tau/8),h*yy,z+rr*sin(i*tau/8))
        for yy,rr in ((.25,4.2),(.52,2.9),(.78,1.5)) for i in range(8)],"Mega tree strobes")

    for model in models:
        n=model.get("name"); c=int(model.get("StartChannel"))
        if c in bindings or c in RETIRED or c>=225: continue
        if m:=mega_re.fullmatch(n):
            color,idx=m.groups(); idx=int(idx)-1
            pts=[]
            for i in range(5):
                a=tau*(idx+(i+.15)/5)/8+colorphase[color]*.27
                pts.extend(path((x+r*cos(a),.25,z+r*sin(a)),(x+.16*cos(a),h,z+.16*sin(a)),step=.29))
            place([c],pts,"Mega tree sector","back-right supported by visual reference, handedness is provisional")
        elif m:=mini_re.fullmatch(n):
            kind,color,idx=m.groups(); idx=int(idx)-1
            if kind=="Line Tree": xx,zz,h0,r0=1.5+idx*4.35,24.4+idx*.57,3.35,1.19
            else: xx,zz,h0,r0=-7.5-idx*5.3,28.3-idx*.6,3.8,1.34
            place([c],mini(xx,zz,h0,r0,colorphase[color]),kind)
        elif m:=cane_re.fullmatch(n):
            bank,idx=m.groups(); idx=int(idx)-1; xx,zz=(NORTH_CANES if bank=="North" else SOUTH_CANES)[idx]
            place([c],cane(xx,zz,+1 if bank=="North" else -1),f"{bank} candy cane")
        elif re.fullmatch(r'(?i)star \d+',n):
            idx=int(n.split()[-1])-1; xx=-42+idx*5.25
            place([c],star(xx,15.0+3.2*(idx/14)**2,34.8+idx*.32,1.0),"Star field")
        elif re.fullmatch(r'sf\d+',n):
            idx=int(n[2:])-1; xx=3+(idx%7)*2.1; yy=14.1+(idx//7)*3.0
            place([c],snowflake(xx,yy,38.5,.64),"House snowflake field")
        elif 'merry' in n.lower():
            place([c],letter(int(n.split()[-1])),"Merry Christmas")
        elif 'flood' in n.lower():
            wx=-31+(c*17%47); zz=32.8 if wx< -4 else 38.3
            place([c],[(wx+(j%5)*.27,(j//5)*.32+.4,zz) for j in range(45)],"Flood cue footprint","housewash contact points provisional; not separate pixel addresses")
        else:
            raise ValueError(f"unhandled mapped circuit {c}: {n}")
    missing=[int(m.get("StartChannel")) for m in models if int(m.get("StartChannel")) not in bindings]
    assert set(missing)==set(RETIRED)|set(range(225,257))
    return dict(status="provisional physical proportions; see native test and evidence handoff",
        units="feet", axes="X right from street, Y up, Z toward back of lot",
        trees=trees, arches=ARCHES, retired=RETIRED, unknown=list(range(225,257)),
        mega=dict(center=[x,0,z],height=h,radius=r), bindings=bindings,
        landscape=dict(house=HOUSE,garage=GARAGE, ground=[-64,64,-10,68],
                       street=[-72,73,-18,-10], projection_center=[14,7.1,36.3], projection_width=10),
        cameras={"street":{"eye":[-8,8,-125],"target":[0,11,26]},
                 "elevated":{"eye":[96,63,-101],"target":[0,10,24]},
                 "overhead":{"eye":[0,147,27],"target":[0,0,27]},
                 "side":{"eye":[117,16,22],"target":[0,12,25]},
                 "tree_detail":{"eye":[-72,14,-10],"target":[-43,12,19]}})

if __name__ == "__main__":
    p=argparse.ArgumentParser(); p.add_argument("--source",type=Path);args=p.parse_args()
    print(json.dumps(build(args.source),indent=2))
