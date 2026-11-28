"""Solid stage bodies aligned to the retained canonical native model coordinates."""

from functools import lru_cache

import numpy as np
import trimesh

from models.final_band_scene import FinalBandScene

from .geometry import ring


@lru_cache(maxsize=3)
def primitive(kind):
    if kind=="sphere":
        return trimesh.creation.icosphere(subdivisions=2)
    if kind=="cylinder":
        return trimesh.creation.cylinder(radius=1,height=1,sections=20)
    if kind=="box":
        return trimesh.creation.box()
    raise ValueError(f"Unsupported solid band primitive {kind}")


def cast_material(scene, color):
    color=np.clip(np.round(np.asarray(color)*31)*255/31,0,255).astype(int)
    code="".join(f"{value:02x}" for value in color)
    name="cast_"+code
    scene.materials[name]=(code,.16,.56)
    return name


def add_cast(scene, band, to_site):
    """Reuse canonical meshes while leaving the native performance lanes addressable."""
    source=FinalBandScene(full_keyboard=True)
    models={role:model for model, _, role in band}
    moving_arms={index for rig in source.rigs if rig["role"] not in ("lead","harmony") for index in rig["ids"]}

    def add_mesh(role, mesh, color):
        model=models[role]
        world=mesh.vertices*5*model.details["infinity_scale"]+model.details["infinity_offset"]
        scene.mesh("Cast",cast_material(scene,color),to_site(world),mesh.faces)

    for index,item in enumerate(source.instances):
        name=item["name"]
        role=item.get("performer_role") or name.split("_",1)[0]
        if role not in models or role=="drummer" or index in moving_arms:
            continue
        if item["kind"] in ("hidden","lip_ring") or item.get("mouth_role"):
            continue
        mesh=primitive(item["kind"]).copy()
        mesh.apply_transform(item["matrix"])
        add_mesh(role,mesh,item["color"])
    instrument_roles={"upright_bass":"bass","electric_guitar":"guitar"}
    for item in source.custom:
        for prefix,role in instrument_roles.items():
            if item["name"].startswith(prefix):
                add_mesh(role,item["mesh"],item["color"])

    # Preserve the original drummer's rest silhouette and front contact plane.
    # Solid hardware behind that plane follows the nine authored native regions.
    drummer=models["drummer"]
    points=to_site(drummer.points)
    pitch_x,_,pitch_z=np.ptp(points,axis=0)/(95,1,71)
    for node in drummer.submodels["BASE_DIM"]:
        code=drummer.colors[node-1].removeprefix("#")
        color=np.array([int(code[i:i+2],16) for i in (0,2,4)])/255
        scene.box("Cast",cast_material(scene,color),points[node-1]+(0,.081,0),
                  (pitch_x*1.04,.13,pitch_z*1.04))

    cymbals=("HI_HAT","RIDE","CYMBAL_LEFT","CYMBAL_RIGHT")
    for part in ("KICK","SNARE","TOM_HIGH","TOM_MID","TOM_FLOOR",*cymbals):
        ids=drummer.submodels["HX_SNOWMAN_DRUMMER_V3_"+part+"_SURFACE"]
        surface=points[np.asarray(ids)-1]
        x,y,z=(surface.min(axis=0)+surface.max(axis=0))/2
        rx,_,rz=np.ptp(surface,axis=0)/2
        is_cymbal=part in cymbals
        front=ring(x,y+.035,z,rx+.035,rz+.035,n=40,vertical=True)
        back=front+(0,.35 if is_cymbal else .76,0)
        scene.shell("Cast","gold" if is_cymbal else "chrome",[front,back])
        if not is_cymbal:
            inner=ring(x,y+.023,z,rx*.87,rz*.86,n=36,vertical=True)
            scene.shell("Cast","slate" if part=="KICK" else "warm_glass",[inner,inner+(0,.016,0)])
            scene.tube("Cast","chrome",np.r_[front,front[:1]],.073,sides=8)
        if part!="KICK":
            scene.tube("Cast","chrome",[(x,y+.47,3.23),(x,y+.42,z-max(rz*.61,.05))],.063)
            for dx in (-.52,.52):
                scene.tube("Cast","chrome",[(x+dx,y+.57,3.23),(x,y+.47,3.96)],.038)
