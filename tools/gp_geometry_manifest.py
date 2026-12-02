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
    "LEFT_TREE": [(-53,18,24,.48,4.9,3.4),(-58,29,21,.38,4.2,2.9),(-57,41,25,.49,4.8,3.1),(-56,58,23,.44,5.0,3.5)],
    "BLVD_LEFT": [(-52,-5,23,.43,4.6,3.0),(-31,-5,25,.52,5.0,3.5)],
    "BLVD_RIGHT": [(25,-5,21,.34,3.7,2.8),(43,-4,23,.44,4.1,2.9),(59,-4,22,.36,4.3,3.2)],
    "RIGHT_LINDEN": [(48,24,23,.43,4.2,3.2),(53,39,25,.48,4.8,3.1),(54,54,22,.40,4.6,3.0)],
}

# Owner correction: keep the four-arch row behind and left of its initial placement.
# Translation estimated in feet from street view; sizes, yaw and section addresses unchanged.
ARCH_PLACEMENT = [(-58,25,10.8,5.1,.14),(-45,23,10.6,5.1,.08),(-32,22,10.6,5.2,.01),(-19,22,10.2,4.9,-.10)]
MEGA = (29,45,23,6.3) # x, z, height, radius
GARAGE = (-33,-3,34,51,9.4,13.5) # left, right, facade, back, eave, ridge
HOUSE = (-13,19,39,60,19.2,25.7)
# Projection wreath and screen at the garage/main roof break, ahead of both façades.
WREATH_CENTER = (GARAGE[1]-1.0, 9.5, GARAGE[2]-2.0)
STAR_CABLE_LEFT = (-53.0, 22.7, 18.0)
STAR_CABLE_ROOF = (2.4, 25.6, 38.8)
STAR_CABLE_SAG = 3.15


def star_cable(t):
    a,b=STAR_CABLE_LEFT,STAR_CABLE_ROOF
    return (a[0]+(b[0]-a[0])*t,
            a[1]+(b[1]-a[1])*t-4*STAR_CABLE_SAG*t*(1-t),
            a[2]+(b[2]-a[2])*t)


def roof_snowflake_centers():
    # Reconstruct the two staggered rows of small flakes without replacing the
    # separate oversized snowflakes on the garage and upper fixtures.
    centers=[]
    for row in (0,1):
        for col in range(7):
            x=1.25+2.53*col+row*.42
            roof_y=HOUSE[4]+(HOUSE[5]-HOUSE[4])*(1-(x-3)/16) if x>=3 else HOUSE[5]
            centers.append((x, roof_y+1.0+row*1.85, 38.27-row*.20))
    return centers


# Visible proportions from the late Nutrocker frames: smaller repeated cones
# along the right frontage; tighter, slightly taller group at the garage.
LINE_MINIS = [(16.8,12.7,2.6,1.05),(20.0,12.3,2.5,1.0),(23.1,12.2,2.65,1.03),
              (26.4,12.2,2.48,1.0),(29.7,12.3,2.55,1.0),(33.0,12.5,2.7,1.08),
              (36.3,12.7,2.55,1.04),(39.5,13.0,2.50,.99),(42.8,13.5,2.60,1.03)]
GARAGE_MINIS = [(-13.4,29.2,3.4,1.13),(-16.8,29.0,3.25,1.10),
                (-20.1,28.5,3.45,1.16),(-23.6,28.2,3.28,1.13)]
RIBBON_TREE = dict(center=[-45.8,0,5.2],height=8.7,radius=3.0,
                   section_count=16,channel_addresses=None,
                   confidence="16 circuits and left front yard owner confirmed; shape and exact footing provisional")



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
    # A long, straight stem with a tight rounded hook and a visible downturn.
    # The archive diagram used vertical line symbols, not scaled cane drawings.
    r=.36; h=2.19
    face=lambda t: (x+direction*t*.978, z+t*.209)
    ax,az=face(2*r)
    stem=path((x,.05,z),(x,h,z),step=.098)
    hook=[(face(t)[0],h+r*sin(pi*i/16),face(t)[1])
          for i in range(1,17) for t in [r*(1-cos(pi*i/16))]]
    return stem+hook+path((ax,h-.063,az),(ax,h-.32,az),step=.085)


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


# Two original 16-circuit banks along the edges of the actual garage driveway.
# Preserve the electrical order and reflect the matching note across the lane.
DRIVEWAY_EDGE = (-30,-12)
CANE_DEPTHS = tuple(1.9+i*1.93 for i in range(16))
def apron(z):
    return .52 * max(0., (11.-z)/9.1)**2
NORTH_CANES = [(-28.65-apron(z),z) for z in CANE_DEPTHS]
SOUTH_CANES = [(-13.15+apron(z),z) for z in reversed(CANE_DEPTHS)]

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
    # The original plan includes the sag and physical left-to-right order;
    # numerical names alone would swap Star 5 and Star 6.
    cable_rows=sorted((m for m in models if re.fullmatch(r"(?i)star \d+",m.get("name"))),
                      key=lambda m: float(m.get("WorldPosX")))
    assert len(cable_rows)==15
    cable_stars={m.get("name"):star_cable((i+1)/16) for i,m in enumerate(cable_rows)}
    small_flakes=roof_snowflake_centers()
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

    # The original White/Red/Green circuits already exist on both roofs.
    # Use separate adjacent strings so one color cannot visually hide the others.
    for roof, name, channels in [(HOUSE,"Upper roof",(9,71,78)),
                                  (GARAGE,"Lower garage roof",(1,176,168))]:
        rake, eave=building_lines(roof)
        for ch,color,dy in zip(channels,("White","Red","Green"),(.23,0,-.27),strict=True):
            runs=[(x,y+dy,z-.34) for x,y,z in rake+eave]
            place([ch],runs,name+" "+color,"original AC roof circuit verified; mounting offsets estimated")
    place([172,173,174],path((3,13.9,38.99),(19,13.9,38.99),(19,13.9,59)),"Office eaves")
    for ch,vertices in [(65,[(-33,9.2,33.7),(-3,9.2,33.7)]),(73,[(-13,18.9,38.7),(19,18.9,38.7),(19,18.9,60)])]:
        points=path(*vertices,step=.6)
        place([ch],points+[(x,y-.14-(i%3)*.15,z) for i,(x,y,z) in enumerate(points)],"Icicles")
    # Separate concentric strings retain the visible aperture. Coincident AC
    # model geometry can hide an active color behind the other two dark strings.
    for ch,radii in [(6,(5.02,5.77)),(26,(5.27,6.02)),(27,(5.52,6.27))]:
        wreath=[point for radius in radii for point in circle(*WREATH_CENTER,radius,n=140)]
        place([ch],wreath,"Main projection wreath",
              "roof transition and ten-foot aperture owner confirmed; height and setback estimated")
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
            xx,zz,h0,r0=(LINE_MINIS if kind=="Line Tree" else GARAGE_MINIS)[idx]
            place([c],mini(xx,zz,h0,r0,colorphase[color]),kind,"reference silhouette/grouping, exact footing estimated")
        elif m:=cane_re.fullmatch(n):
            bank,idx=m.groups(); idx=int(idx)-1; xx,zz=(NORTH_CANES if bank=="North" else SOUTH_CANES)[idx]
            place([c],cane(xx,zz,+1),f"{bank} candy cane",
                  "driveway owner confirmed; slimmer front-facing hooks, footing spacing and hook direction inferred")
        elif re.fullmatch(r'(?i)star \d+',n):
            xx,yy,zz=cable_stars[n]
            place([c],star(xx,yy-.63,zz,.63),"Suspended roof-to-left-yard stars",
                  "cable owner confirmed; sag and anchors inferred, source physical order retained")
        elif re.fullmatch(r'sf\d+',n):
            idx=int(n[2:])-1
            place([c],snowflake(*small_flakes[idx],.61),"Snowflakes above roof right of wreath",
                  "owner-confirmed zone; grouping from source layout and footage; exact attachment points inferred")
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
                       street=[-72,73,-18,-10], driveway_edges=DRIVEWAY_EDGE, projection_center=[WREATH_CENTER[0],WREATH_CENTER[1],WREATH_CENTER[2]+.22], projection_width=10),
        ribbon_tree=RIBBON_TREE,
        star_cable=[star_cable(i/60) for i in range(61)],
        star_cable_order=list(cable_stars),
        roof_snowflakes=small_flakes,
        cameras={"street":{"eye":[-8,8,-125],"target":[0,11,26]},
                 "elevated":{"eye":[96,63,-101],"target":[0,10,24]},
                 "overhead":{"eye":[0,147,27],"target":[0,0,27]},
                 "side":{"eye":[117,16,22],"target":[0,12,25]},
                 "tree_detail":{"eye":[-72,14,-10],"target":[-43,12,19]}})

if __name__ == "__main__":
    p=argparse.ArgumentParser(); p.add_argument("--source",type=Path);args=p.parse_args()
    print(json.dumps(build(args.source),indent=2))
