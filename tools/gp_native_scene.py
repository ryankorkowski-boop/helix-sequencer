"""Unpowered native xLights scenery and 3D camera presets for the GP show."""
from pathlib import Path
from math import cos, sin, tau
import xml.etree.ElementTree as ET

# All geometry is original, muted and inferred from visible proportions.
MATERIALS={
    "snow":(.15,.18,.20),"boulevard":(.10,.14,.16),"asphalt":(.045,.054,.070),
    "driveway":(.068,.070,.076),"house":(.092,.11,.128),"garage":(.10,.12,.132),
    "roof":(.045,.054,.071),"frame":(.12,.14,.18),"window":(.033,.036,.054),
    "door":(.06,.064,.08),"projection":(.070,.076,.091),"wood":(.085,.059,.044),
    "ribbon_face":(.84,.89,.96),"ribbon_edge":(.52,.73,.95),"support_cable":(.21,.24,.27),
}

VIEWS={
    "street":((-3,13,21),4,-2,960),
    "cane_close":((-22,3,16),32,-34,365),
    "driveway_review":((-10,10,20),18,-16,930),
    "elevated":((0,10,24),25,-27,1175),
    "overhead":((0,2,25),87,0,1150),
    "side":((0,12,24),8,-87,1100),
    "tree":((-43,14,14),13,-19,325),
}


def add_native_scene(root,target,design,*,view="driveway_review"):
    """Write only view_objects: no element can render as a controller address."""
    folder=Path(target).parent
    obj=["# GP Heritage: schematic building, landscape and unpowered screen","mtllib gp_property.mtl"]
    vertex_count=0
    def surface(material,*points):
        nonlocal vertex_count
        obj.append("usemtl "+material)
        for x,y,z in points:
            obj.append(f"v {8*x:.4f} {8*y:.4f} {-8*z:.4f}")
        obj.append("f "+" ".join(str(i) for i in range(vertex_count+1,vertex_count+1+len(points))))
        vertex_count+=len(points)
    def flat(mat,y,a,b,f,g):
        surface(mat,(a,y,f),(b,y,f),(b,y,g),(a,y,g))
    def wall(mat,z,a,b,y0,y1):
        surface(mat,(a,y0,z),(b,y0,z),(b,y1,z),(a,y1,z))
    def side(mat,x,z0,z1,y0,y1):
        surface(mat,(x,y0,z0),(x,y1,z0),(x,y1,z1),(x,y0,z1))
    def peaked(bounds,mat):
        a,b,f,g,eave,ridge=bounds; mid=(a+b)/2
        wall(mat,f,a,b,0,eave);wall(mat,g,a,b,0,eave)
        side(mat,a,f,g,0,eave);side(mat,b,f,g,0,eave)
        surface(mat,(a,eave,f),(b,eave,f),(mid,ridge,f))
        surface(mat,(b,eave,g),(a,eave,g),(mid,ridge,g))
        surface("roof",(a,eave,f),(mid,ridge,f),(mid,ridge,g),(a,eave,g))
        surface("roof",(mid,ridge,f),(b,eave,f),(b,eave,g),(mid,ridge,g))
    def front_window(x,y,z,w,h):
        wall("frame",z,x-w*.5,x+w*.5,y,y+h)
        wall("window",z-.08,x-w*.41,x+w*.41,y+.15,y+h-.15)
        wall("frame",z-.1,x-.05,x+.05,y+.10,y+h-.10)

    flat("snow",-.21,-64,64,-.15,68)
    flat("boulevard",-.14,-67,67,-9.6,0)
    flat("asphalt",-.28,-71,72,-18,-9.6)
    da,db=design["landscape"]["driveway_edges"]
    flat("driveway",-.13,da,db,-9.6,34)
    peaked(design["landscape"]["garage"],"garage")
    peaked(design["landscape"]["house"],"house")
    wall("frame",33.89,-28.7,-12,0,7.4);wall("door",33.81,-28.45,-12.25,.3,7.15)
    for i in range(1,4): wall("frame",33.77,-28.35,-12.35,i*1.75,i*1.75+.09)
    for xx in (-10,4,12): front_window(xx,13.6,38.89,3.1,3.9)
    for xx in (-3,5): front_window(xx,6.5,38.89,4.2,4.1)
    wall("frame",38.82,10.3,13.9,0,7.8);wall("door",38.74,10.51,13.69,.12,7.59)
    side("window",19.11,42,47,12.6,16.5);side("window",19.11,51,55,12.6,16.5)
    cx,cy,cz=design["landscape"]["projection_center"]
    ww=design["landscape"]["projection_width"]
    wall("projection",cz,cx-ww/2,cx+ww/2,cy-3.0,cy+3.0)
    obj.append("g unpowered_roof_to_left_star_cable")
    for a,b in zip(design["star_cable"],design["star_cable"][1:]):
        surface("support_cable",a,b,(b[0],b[1]-.075,b[2]),(a[0],a[1]-.075,a[2]))
    # Preview-only ribbon tree. 16 visible sections are owner-confirmed as a
    # count, not as an electrical order. Never add a controller-model row.
    scenery_obj=obj
    obj=["# GP Heritage: unpowered ribbon tree preview", "mtllib gp_property.mtl"]
    vertex_count=0
    ribbon=design["ribbon_tree"]
    assert ribbon["section_count"]==16 and ribbon["channel_addresses"] is None
    rx,ry,rz=ribbon["center"]
    h,r=ribbon["height"],ribbon["radius"]
    def ribbon_point(t,angle):
        radius=max(.13,r*(1-t))
        return rx+radius*cos(angle),ry+.12+h*t,rz+radius*sin(angle)
    for tier in range(4):
        for sector in range(4):
            obj.append(f"g ribbon_preview_section_{1+tier*4+sector:02d}")
            for i in range(7):
                angle0=tau*(sector/4+(.035+i*.133)/4+tier*.048)
                angle1=angle0+tau*.133/4
                t0=tier*.245+.028+i*.020
                t1=t0+.057
                surface("ribbon_face" if sector%2==0 else "ribbon_edge",
                        ribbon_point(t0,angle0),ribbon_point(t0,angle1),
                        ribbon_point(t1,angle1),ribbon_point(t1,angle0))
    (folder/"gp_ribbon_tree.obj").write_text("\n".join(obj)+"\n")
    obj=scenery_obj
    obj_path=folder/"gp_property.obj"
    obj_path.write_text("\n".join(obj)+"\n")
    (folder/"gp_property.mtl").write_text("".join(f"newmtl {mat}\nKa {c[0]} {c[1]} {c[2]}\nKd {c[0]} {c[1]} {c[2]}\nKs 0 0 0\nillum 1\n" for mat,c in MATERIALS.items()))
    scenery=root.find("view_objects")
    for node in scenery:
        if node.get("DisplayAs")=="Gridlines": node.set("Active","0")
    ET.SubElement(scenery,"view_object",name="GP Property and Unpowered Projection Screen",
        DisplayAs="Mesh",ObjFile="gp_property.obj",MeshOnly="0",Brightness="100",
        LayoutGroup="Default",Active="1",WorldPosX="640",WorldPosY="215",WorldPosZ="0",
        ScaleX="1.0000",ScaleY="1.0000",ScaleZ="1.0000",versionNumber="7")
    ET.SubElement(scenery,"view_object",name="GP LED Ribbon Tree (unwired visual reference)",
        DisplayAs="Mesh",ObjFile="gp_ribbon_tree.obj",MeshOnly="0",Brightness="100",
        LayoutGroup="Default",Active="1",WorldPosX="640",WorldPosY="215",WorldPosZ="0",
        ScaleX="1.0000",ScaleY="1.0000",ScaleZ="1.0000",versionNumber="7")
    v=root.find("Viewpoints")
    if v is None: v=ET.SubElement(root,"Viewpoints")
    for key,(target,pitch,yaw,d) in VIEWS.items():
        x,y,z=target
        a=dict(name="GP "+key,posX=str(-(640+8*x)),posY=str(-(215+8*y)),posZ=str(8*z),
            angleX=str(pitch),angleY=str(yaw%360),angleZ="0",distance=str(-d),zoom="1",
            panx="0",pany="0",panz="0",zoom_corrx="0",zoom_corry="0",is_3d="1")
        ET.SubElement(v,"Camera",a)
        if key==view: ET.SubElement(v,"DefaultCamera3D",{**a,"name":"DEFAULT3D"})
    mode=root.find("settings/LayoutMode3D")
    if mode is None: mode=ET.SubElement(root.find("settings"),"LayoutMode3D")
    mode.set("value","1")
