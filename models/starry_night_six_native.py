"""Six physically distinct HELIX Starry Night native xLights review layouts.

All geometry is editable xLights model data; all effects are assigned by the
existing HELIX source-bound production sequencer. No synthetic song events.
"""
from __future__ import annotations

import math
import numpy as np

from models.ultimate_showcase import Garden
from models.approval_layouts import house, structures
from models.showcase_flavors import _move
from models.full_song_layouts import canonical_owner_band
from models.approval_layouts import allocate
from models.approved_concepts import Structures
from tools.source_role_routing import configure_advanced_spatial_routes

NAMES = (
    "A Signature Estate",
    "B Van Gogh Starry Night Forest",
    "C Festival Village",
    "D Modern Spatial Showcase",
    "E Enchanted Magic Kingdom",
    "F Parade and Performance",
)
PALETTE = ("#45B6FF", "#E6B94F", "#9459E8")
TREE_STYLES = ("Tree 360", "Tree 180", "Tree Flat", "Tree Ribbon")


def music(g, first, role, zone, *, axis="x", phase=0, direction=1):
    for n, model in enumerate(g.models[first:]):
        model.zone = zone
        model.details.update(
            musical_role=role,
            spatial_axis=axis,
            spatial_phase=(phase + n*.037) % 1.,
            spatial_direction=direction,
            propagation_delay_ms=int(14*n + phase*37),
            source_display_floor=.12,
        )
        model.attrs["PixelSize"] = "10"
        model.attrs["BlackTransparency"] = "100"
        if role == "drummer":
            model.details["percussion_component"] = ("kick", "snare", "hihat", "cymbal")[n % 4]


def centerpiece(g):
    # Slender 20-foot DNA ladder: 1.5 turns, 6-foot diameter, 88 note levels.
    t=np.linspace(0,1,880)
    theta=math.tau*1.5*t
    a=np.c_[3*np.cos(theta),20*t,4+3*np.sin(theta)]
    b=np.c_[-3*np.cos(theta),20*t,4-3*np.sin(theta)]
    points=[*a,*b]
    colors=["#45B6FF"]*880+["#9459E8"]*880
    subs={"STRAND_A":list(range(1,881)),"STRAND_B":list(range(881,1761)),"RUNGS":[]}
    for idx in np.linspace(0,879,88,dtype=int):
        ids=list(range(len(points)+1,len(points)+6))
        points.extend(np.linspace(a[idx],b[idx],7)[1:-1])
        colors.extend(["#E6B94F"]*5)
        subs["RUNGS"].extend(ids)
    g.custom("HELIX_HERO_20FT_PIANO_DOUBLE_HELIX",points,"HELIX_NOTE_LADDER",
             "Slender 1.5-turn double helix with 88 crossbars",colors,subs,
             details={"double_helix":True,"ring":False,"strand_nodes":880,
                      "rung_count":88,"height_ft":20,"turns":1.5})
    m=g.models[-1]
    from models.approval_layouts import pitch_rungs
    pitch_rungs(m)
    music(g,len(g.models)-1,"keyboardist","HELIX_NOTE_LADDER",axis="y")
    m.details.update(showcase_group="00_CENTERPIECE_PIANO",keyboard_pitch_rungs=True,
                     physical_height_ft=20,diameter_ft=6,vertical_note_intent=True)
    g.star("HELIX_HERO_NORTH_STAR",0,25,4,5,"HERO_CROWN",tips=8)
    music(g,len(g.models)-1,"keyboardist","HERO_CROWN")


def forest(g, *, flavor, rows=3, density=8, depth=-8, spread=130):
    styles = TREE_STYLES
    for row in range(rows):
        z = depth - row*13
        for lane in range(density):
            x = -spread/2 + (lane+.5)*spread/density + (row%2)*2
            height = 9 + ((lane*3+row*7+flavor)%5)*2.4
            if abs(x) < 11 and row == 0:
                continue
            sty = styles[(lane+row+flavor)%4]
            spiral = (2.2+row*.25) if (lane+flavor)%3 == 0 else 0
            group = ("BASS_CYPRESS", "MELODY_SPIRALS", "HARMONY_MEGA", "ARPEGGIO_RIBBONS")[row%4]
            first = len(g.models)
            g.tree(f"SN_{flavor}_{group}_{row+1:02}_{lane+1:02}_{sty.replace(' ','_')}",
                   x, z, height, height*.19, spiral, 8 if spiral else 12,
                   42 if spiral else 28, group, display=sty,
                   color=PALETTE[(row+lane)%3])
            music(g, first, ("bassist","keyboardist","guitarist")[row%3], group,
                  axis="y", phase=lane/max(density,1),
                  direction=(-1)**(row+flavor))
        for side in (-1,1):
            x = side*(spread/2+8)
            g.star(f"SN_{flavor}_STAR_{row}_{side}",x,12+row*3,z,5,"STARFIELD",
                   tips=5+(row+flavor)%3)
            music(g,len(g.models)-1,"drummer","STARFIELD",phase=row/rows)


def sky(g, s, *, variant, depth=-55):
    # Real 3D swirling arcs crossing X and Z, plus independent golden suns.
    for i in range(5):
        z = depth-i*8
        x = -39+i*19
        points = []
        for j in range(160):
            t=j/159*math.tau*(1.35+i*.10)
            r=2+15*j/159
            points.append((x+r*math.cos(t),17+i*2+r*.45*math.sin(t),z+3*math.sin(t/2)))
        first=len(g.models)
        g.poly(f"STARRY_SKY_SWIRL_{variant}_{i}", points, 240, "STARRY_SKY",
               "Volumetric starry-night illuminated spiral stroke",
               PALETTE[0 if i%2==0 else 2])
        music(g,first,"keyboardist","STARRY_SKY",axis="z",phase=i/5)
        g.star(f"STARRY_SKY_SUN_{variant}_{i}",x,28+i*2,z,4.5,"CELESTIAL_CROWNS",
               tips=7 if i%2 else 6,color=PALETTE[1])
        music(g,len(g.models)-1,"drummer","CELESTIAL_CROWNS")


def estate(g, s):
    for i,(x,z,scale) in enumerate(((-69,-62,.78),(0,-66,.94),(69,-62,.78))):
        first=len(g.models)
        house(g,x,z,scale,prefix=f"ESTATE_{i+1}_ILLUMINATED")
        music(g,first,("guitarist","keyboardist","bassist")[i],
              f"ESTATES_{i+1}",phase=i/3)
    for i,x in enumerate((-63,-32,32,63)):
        first=len(g.models)
        s.arch((x,0,19),20,8,i%3,zone="ESTATE_PROMENADE")
        music(g,first,"drummer","ESTATE_PROMENADE",phase=i/4)
    for side in (-1,1):
        first=len(g.models)
        s.mesh(f"ESTATE_REFLECTING_POND_{side}",(side*49,2,1),23,8,"PONDS")
        music(g,first,"keyboardist","PONDS")


def forest_hero(g,s):
    for i in range(11):
        x=-59+i*12
        z=-29-6*math.sin(i*.8)
        first=len(g.models)
        g.tree(f"CYPRESS_SKYLINE_{i:02}",x,z,16+i%3*3,3.7,1.5 if i%3 else 0,
               10,42,"CYPRESS_SKYLINE",display="Tree 360",color="#1D88CE")
        music(g,first,"bassist","CYPRESS_SKYLINE",axis="y",phase=i/11)
    for i,z in enumerate((-13,-35,-57)):
        first=len(g.models)
        s.ring(f"VANGOGH_SKY_HALO_{i}",(0,23+i*2,z),24+i*8,7+i*4,
               "SKY_HALO",i,plane="xz",count=150)
        music(g,first,"keyboardist","SKY_HALO",axis="z",phase=i/3)


def festival(g,s):
    for i,x in enumerate((-81,-40,40,81)):
        first=len(g.models)
        house(g,x,-63,.55+(i%2)*.12,prefix=f"VILLAGE_COTTAGE_{i+1}")
        music(g,first,"guitarist",f"VILLAGE_COTTAGE_{i+1}",phase=i/4)
        first=len(g.models)
        s.starburst((x,27,-63),4,color=i,zone="VILLAGE_STAR_TOPS")
        music(g,first,"drummer","VILLAGE_STAR_TOPS")
    for i in range(7):
        first=len(g.models)
        s.arch((-77+i*25,0,23),17,8,i%3,zone="VILLAGE_LUMINOUS_PATH")
        music(g,first,"keyboardist","VILLAGE_LUMINOUS_PATH",phase=i/7)


def modern(g,s):
    for i,x in enumerate((-82,82)):
        for j in range(3):
            z=-68+j*19
            size=22-3*j
            first=len(g.models)
            g.poly(f"MODERN_CUBE_{i}_{j}_ROOFLINE",
                  [(x-size,-1,z),(x-size,15+j*2,z),(x+size,15+j*2,z),
                   (x+size,-1,z),(x-size,-1,z)],180,
                  "MODERN_CUBES","Modern cubist outline","#65CFFF")
            music(g,first,"guitarist","MODERN_CUBES",phase=j/3)
            first=len(g.models)
            s.mesh(f"MODERN_GLASS_MATRIX_{i}_{j}",(x,5+j*2,z),20,22,
                   "MODERN_FACADE_MATRICES",j, wave=2+j, yaw=12 if i else -12)
            music(g,first,"keyboardist","MODERN_FACADE_MATRICES")
    for j,z in enumerate((-43,-24,0)):
        first=len(g.models)
        s.ring(f"MODERN_DEPTH_ORBIT_{j}",(0,13,z),18+j*4,8+j*2,
               "MODERN_DEPTH_ORBITS",j,plane="xz",count=110)
        music(g,first,"bassist","MODERN_DEPTH_ORBITS",axis="z")


def kingdom(g,s):
    for i,x in enumerate((-85,-61,-38,38,61,85)):
        h=22+(i%3)*3
        first=len(g.models)
        g.poly(f"KINGDOM_GOTHIC_SPIRE_{i}",
               [(x-7,0,-63),(x-7,h-6,-63),(x,h+8,-63),(x+7,h-6,-63),
                (x+7,0,-63)],230,"GOTHIC_TOWERS","Illuminated Gothic spire",
               "#A46CFF")
        music(g,first,"guitarist","GOTHIC_TOWERS",phase=i/6)
        first=len(g.models)
        g.star(f"KINGDOM_SPIRE_CROWN_{i}",x,h+11,-63,6,
               "CASTLE_CROWNS",tips=7)
        music(g,first,"drummer","CASTLE_CROWNS")
    for i,z in enumerate((-38,-19,0,20)):
        first=len(g.models)
        s.arch((0,0,z),91-i*16,38-i*7,i%3,pointed=True,zone="KINGDOM_DEPTH_PORTALS")
        music(g,first,"keyboardist","KINGDOM_DEPTH_PORTALS",axis="z",phase=i/4)


def parade(g,s):
    for i,x in enumerate((-82,82)):
        z=-55
        first=len(g.models)
        g.poly(f"PARADE_PIXEL_VAN_{i}_BODY",
               [(x-26,0,z),(x-26,12,z),(x-12,21,z),
                (x+21,21,z),(x+27,8,z),(x+27,0,z),(x-26,0,z)],
               250,"PARADE_VANS","3D illuminated parade van outline","#67D7FF")
        music(g,first,"guitarist","PARADE_VANS",phase=i/2)
        first=len(g.models)
        s.mesh(f"PARADE_VAN_MATRIX_{i}",(x,8,z),24,13,"PARADE_SCREENS")
        music(g,first,"keyboardist","PARADE_SCREENS")
    for i in range(5):
        first=len(g.models)
        s.arch((-52+i*26,0,27),21,11,i%3,zone="PARADE_PROCESSION")
        music(g,first,"drummer","PARADE_PROCESSION",phase=i/5)


def build(number, plan, *, duration, native_extended_mouths=False):
    if number not in range(1,7):
        raise ValueError("Six layouts required")
    g=Garden(title=NAMES[number-1],slug=f"starry_native_{number:02}",palette=PALETTE)
    s=structures(g)
    centerpiece(g)
    forest(g,flavor=number,rows=4 if number==2 else 3,
           density=13 if number==2 else 8,
           depth=-12, spread=150 if number==2 else 140)
    sky(g,s,variant=number)
    (estate,forest_hero,festival,modern,kingdom,parade)[number-1](g,s)
    if number in (1,6):
        # Canonical six snowmen, never humans or a seventh mallet player.
        cast=canonical_owner_band(g,plan,duration=duration,
                                  native_extended_mouths=native_extended_mouths)
    else:
        cast=None
    for m in g.models:
        m.attrs.setdefault("PixelSize","10")
        m.attrs.setdefault("BlackTransparency","100")
        m.details.setdefault("source_display_floor",.12)
        if not m.submodels:
            m.submodels["ALL"]=list(range(1,len(m.points)+1))
    configure_advanced_spatial_routes(g.models)
    allocate(g)
    return g,cast
