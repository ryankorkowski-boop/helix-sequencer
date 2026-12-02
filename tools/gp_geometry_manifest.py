"""Generate reviewable geometry manifest, not a native xLights export."""
import json
from gp_perimeter_geometry import spiral, GROUPS, ARCHES, RETIRED, validate

# Provisional ground coordinates in feet; front is z=0.
POSITIONS = {
    "LEFT_TREE": [(0,10),(0,25),(0,40),(0,55)],
    "BLVD_LEFT": [(12,0),(24,0)],
    "BLVD_RIGHT": [(48,0),(60,0),(72,0)],
    "RIGHT_LINDEN": [(84,15),(84,35),(84,55)],
}
def build():
    validate()
    trees=[]
    for group,(count,channels) in GROUPS.items():
        assert len(POSITIONS[group]) == count
        for i,(x,z) in enumerate(POSITIONS[group]):
            trees.append(dict(id=f"{group}_{i+1}",group=group,
                channels=dict(zip(("white","red","green"),channels)),
                points=spiral(x,z,height=22+(i%3))))
    return dict(status="provisional geometry; not native validated",
        units="feet",vertical_axis="Y",trees=trees,
        arches=ARCHES,retired=RETIRED,
        preserve_unmodified=["BLVD_CENTER"],mega_tree_target="back right")

if __name__ == "__main__":
    print(json.dumps(build(),indent=2))
