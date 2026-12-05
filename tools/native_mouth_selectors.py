"""Conservative mouth activity selectors for numeric-start RGB node-range faces.

Only exclusive non-rest mouth nodes are counted. Closed-mouth phonemes
sharing REST geometry are not observable as activity and must be marked
unscorable by the caller. Never use this as singer identity evidence.
"""
import re
import xml.etree.ElementTree as ET


def nodes(value):
    result = set()
    for part in value.split(","):
        match = re.fullmatch(r"\s*([1-9][0-9]*)(?:\s*-\s*([1-9][0-9]*))?\s*", part)
        if not match:
            raise ValueError("Expected explicit positive node ranges")
        first = int(match[1])
        last = int(match[2] or first)
        if last < first or last > 1000000:
            raise ValueError("Invalid node range")
        result.update(range(first, last + 1))
    return result


def selectors(layout, model_name, face_name):
    root = ET.parse(layout).getroot()
    models = [m for m in root.iter("model") if m.get("name") == model_name]
    if len(models) != 1:
        raise ValueError("Expected exactly one named layout model")
    model = models[0]
    start = model.get("StartChannel", "")
    if not re.fullmatch(r"[1-9][0-9]*", start) or model.get("StringType") != "RGB Nodes":
        raise ValueError("Only absolute RGB node start channels supported")
    faces = [f for f in model.findall("faceInfo") if f.get("Name") == face_name]
    if len(faces) != 1 or faces[0].get("Type") != "NodeRange":
        raise ValueError("Expected one explicit NodeRange face")
    face = faces[0]
    mouths = {k[6:].upper(): nodes(v) for k,v in face.attrib.items()
              if k.startswith("Mouth-") and v.strip()}
    rest = mouths.get("REST", set()) | mouths.get("OFF", set())
    if not rest:
        raise ValueError("Explicit REST geometry required")
    excluded = set(rest)
    for k,v in face.attrib.items():
        if k.startswith("Eyes-") and v.strip():
            excluded.update(nodes(v))
    active = {k: v - excluded for k,v in mouths.items() if k not in ("REST","OFF")}
    if not active or not any(active.values()):
        raise ValueError("No distinguishable non-rest mouth nodes")
    channels = sorted(int(start)-1 + 3*(n-1)+c
                      for n in set().union(*active.values()) for c in range(3))
    return {"channels": channels, "unobservable_shapes": sorted(k for k,v in active.items() if not v),
            "basis": "layout_derived_candidate_requires_native_verification"}
