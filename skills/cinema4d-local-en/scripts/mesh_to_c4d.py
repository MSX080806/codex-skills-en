"""Task for run_c4d.py. Reads the adjacent same-stem GLB produced by scene.py only."""
import math
import struct
import json
from pathlib import Path


def read_local_mesh(path):
    data=Path(path).read_bytes()
    sig,v,total,n,kind=struct.unpack_from("<4sIIII",data)
    if (sig,v,total,kind)!=(b"glTF",2,len(data),0x4E4F534A):
        raise ValueError("Unexpected GLB header")
    info=json.loads(data[20:20+n].decode("utf8"))
    size,typ=struct.unpack_from("<II",data,20+n)
    binary=memoryview(data)[28+n:]
    if (typ,size)!=(0x004E4942,len(binary)) or info["asset"]["generator"]!="Local scene exporter":
        raise ValueError("Expected a mesh from scene.py")
    def read(idx,fmt):
        acc=info["accessors"][idx]
        view=info["bufferViews"][acc["bufferView"]]
        start=view["byteOffset"]
        raw=binary[start:start+view["byteLength"]]
        if len(raw)!=view["byteLength"] or acc["count"]*struct.calcsize(fmt)!=len(raw):
            raise ValueError("Invalid buffer")
        return list(struct.iter_unpack(fmt,raw))
    meshes=[]
    for mesh in info["meshes"]:
        prim=mesh["primitives"][0]
        pts=read(prim["attributes"]["POSITION"],"<3f")
        ids=[i[0] for i in read(prim["indices"],"<I")]
        if len(ids)%3 or max(ids)>=len(pts):
            raise ValueError("Invalid triangle indices")
        meshes.append((mesh["name"],pts,ids,prim["material"]))
    return info["materials"],meshes


def build(doc,c4d):
    materials,parts=read_local_mesh(Path(DEST).with_suffix(".glb"))
    V=c4d.Vector
    mats=[]
    for item in materials:
        mat=c4d.BaseMaterial(c4d.Mmaterial)
        mat.SetName(item["name"])
        mat[c4d.MATERIAL_COLOR_COLOR]=V(*item["pbrMetallicRoughness"]["baseColorFactor"][:3])
        if max(item["emissiveFactor"])>0.:
            mat[c4d.MATERIAL_USE_LUMINANCE]=True
            mat[c4d.MATERIAL_LUMINANCE_COLOR]=V(*item["emissiveFactor"])
        doc.InsertMaterial(mat)
        mats.append(mat)
    xyz=[]
    for name,pts,idx,material in parts:
        obj=c4d.PolygonObject(len(pts),len(idx)//3)
        obj.SetName(name)
        coords=[(100*x,100*y,-100*z) for x,y,z in pts]
        xyz.extend(coords)
        obj.SetAllPoints([V(*p) for p in coords])
        for i in range(0,len(idx),3):
            obj.SetPolygon(i//3,c4d.CPolygon(idx[i],idx[i+2],idx[i+1]))
        obj.Message(c4d.MSG_UPDATE)
        obj.SetPhong(True,True,math.radians(54))
        obj.MakeTag(c4d.Ttexture).SetMaterial(mats[material])
        doc.InsertObject(obj)
    spans=[(min(values),max(values)) for values in zip(*xyz)]
    center=V(*[(a+b)/2 for a,b in spans])
    scale=max(b-a for a,b in spans)
    cam=c4d.BaseObject(c4d.Ocamera)
    cam.SetName("Studio Camera")
    cam.SetAbsPos(center+V(.3,.55,-3.6)*scale)
    cam.SetAbsRot(c4d.utils.VectorToHPB(center-cam.GetAbsPos()))
    cam[c4d.CAMERAOBJECT_FOCUS]=75.
    doc.InsertObject(cam)
    doc.GetActiveBaseDraw().SetSceneCamera(cam)
    for name,x,y,z,power in [("Key",-1.4,2.,-1.6,1.),("Fill",1.5,.6,-.8,.35),("Rim",.6,1.,1.4,.45)]:
        light=c4d.BaseObject(c4d.Olight)
        light.SetName(name)
        light.SetAbsPos(center+V(x,y,z)*scale)
        light[c4d.LIGHT_BRIGHTNESS]=power
        if name=="Key": light[c4d.LIGHT_SHADOWTYPE]=c4d.LIGHT_SHADOWTYPE_SOFT
        doc.InsertObject(light)
    rd=doc.GetActiveRenderData()
    rd[c4d.RDATA_RENDERENGINE]=c4d.RDATA_RENDERENGINE_STANDARD
    rd[c4d.RDATA_XRES]=1200
    rd[c4d.RDATA_YRES]=1200
    rd[c4d.RDATA_FILMASPECT]=1.
