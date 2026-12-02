"""Export a review candidate; never overwrite the source layout."""
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from gp_geometry_manifest import build

def export(source, target):
    if Path(source).resolve()==Path(target).resolve():
        raise ValueError("Refusing to overwrite original")
    tree=ET.parse(source)
    models={m.get("name"):m for m in tree.iter("model")}
    before={n:m.get("StartChannel") for n,m in models.items()}
    d=build()
    # One disconnected voxel model per existing color circuit. No connecting lines.
    for group in sorted({t["group"] for t in d["trees"]}):
        members=[t for t in d["trees"] if t["group"]==group]
        pts=[p for t in members for p in t["points"]]
        scale=2
        low=[min(p[i] for p in pts) for i in range(3)]
        vox={(round((p[0]-low[0])*scale),round((p[1]-low[1])*scale),round((p[2]-low[2])*scale)) for p in pts}
        w,h,z=[max(p[i] for p in vox)+1 for i in range(3)]
        # All bulbs share one intensity channel, using repeated custom node 1.
        data="|".join(";".join(",".join("1" if (x,y,k) in vox else "" for x in range(w)) for y in reversed(range(h))) for k in range(z))
        for channel in members[0]["channels"].values():
            matches=[m for m in models.values() if m.get("StartChannel")==str(channel)]
            assert len(matches)==1
            m=matches[0]
            m.set("DisplayAs","Custom")
            m.set("CustomModel",data)
            m.set("parm1",str(w));m.set("parm2",str(h));m.set("parm3",str(z))
            for key in ("X2","Y2","Z2","NumPoints","PointData","cPointData"):
                m.attrib.pop(key,None)
    assert before=={n:m.get("StartChannel") for n,m in models.items()}
    tree.write(target,encoding="UTF-8",xml_declaration=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source");p.add_argument("target")
    a=p.parse_args();export(a.source,a.target)
