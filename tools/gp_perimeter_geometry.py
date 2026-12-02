"""Geometry prototype; feet, Y vertical. Does not alter xLights addresses."""
from math import sin, cos, pi

GROUPS = {"LEFT_TREE": (4, (21,22,23)), "BLVD_LEFT": (2,(32,30,31)),
          "BLVD_RIGHT": (3,(110,108,109)), "RIGHT_LINDEN": (3,(90,101,102))}
ARCHES = ((129,130,131,132,134,135,136,137),
          (138,139,140,141,143,144,145,146),
          (147,148,149,150,152,153,154,155),
          (156,157,158,159,2,3,4,25))
RETIRED = (133,142,151,160)

def spiral(x=0,z=0,height=22,trunk_radius=.35,crown_radius=4,drop=5.3):
    """Extend the original compressed two-turn crown by half a turn.
    crown_radius and drop refer to the original two-turn endpoint.
    Dimensions other than trunk pitch are provisional.
    """
    n = round(height*24)
    trunk = [(x+trunk_radius*cos(2*pi*height*i/n),height*i/n,
              z+trunk_radius*sin(2*pi*height*i/n)) for i in range(n+1)]
    crown = []
    for i in range(1,301):
        t=i/240
        a=2*pi*height+4*pi*t
        r=trunk_radius+(crown_radius-trunk_radius)*t
        crown.append((x+r*cos(a),height-drop*t,z+r*sin(a)))
    return trunk+crown

def validate():
    assert sum(n for n,_ in GROUPS.values()) == 12
    active = [c for a in ARCHES for c in a]
    assert len(set(active)) == 32 and not set(active)&set(RETIRED)
    assert len(spiral()) == 829

if __name__ == "__main__":
    validate()
