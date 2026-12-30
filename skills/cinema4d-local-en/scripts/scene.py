"""Local Y-up meshes in centimetres. Export grouped OBJ+MTL and self-contained GLB."""
from pathlib import Path
import json
import re
import struct
import numpy as np


def unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12)


def linear(color):
    srgb = np.array(list(bytes.fromhex(color.lstrip("#")))) / 255.
    if srgb.shape != (3,):
        raise ValueError("Supply an RGB hex color")
    return np.where(srgb <= .04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)


def check(name,items):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",name) or name in items:
        raise ValueError("Use unique letters, digits, _ or - for identifiers: "+str(name))


class Scene:
    def __init__(self):
        self.materials = {}
        self.parts = {}

    def material(self,name,rgb,rough=.5,metal=0.,glow=0.):
        check(name,self.materials)
        if not all(0<=v<=1 for v in (rough,metal,glow)):
            raise ValueError("Material coefficients must be in [0,1]")
        self.materials[name]=(linear(rgb),rough,metal,glow)

    def mesh(self,name,vertices,triangles,mat,*,normals=None):
        check(name,self.parts)
        v=np.asarray(vertices,dtype=float)
        t=np.asarray(triangles,dtype=np.int64)
        if mat not in self.materials or not len(t) or v.shape[1:]!=(3,) or t.shape[1:]!=(3,):
            raise ValueError("Check material, vertices and triangle data for "+name)
        if t.min()<0 or t.max()>=len(v) or not np.isfinite(v).all():
            raise ValueError("Invalid coordinates or indices for "+name)
        fn=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]])
        if np.any(np.linalg.norm(fn,axis=1)<1.e-10):
            raise ValueError("Zero area triangles in "+name)
        if normals is None:
            n=np.zeros_like(v)
            for ids in t.T:
                np.add.at(n,ids,unit(fn))
        else:
            n=np.asarray(normals,dtype=float)
        if n.shape!=v.shape or not np.isfinite(n).all() or np.any(np.linalg.norm(n,axis=1)<1.e-10):
            raise ValueError("Invalid or unused normals for "+name)
        self.parts[name]=(v,t,unit(n),mat)

    def lathe(self,name,profile,mat,*,at=(0,0,0),steps=80):
        """Revolve a bottom-to-top (radius,y) outline. Close caps with radius 0."""
        if steps<3 or len(profile)<2:
            raise ValueError("Insufficient profile samples")
        pts,tri=[],[]
        last=None
        angle=np.arange(steps)*2*np.pi/steps
        for r,y in profile:
            if r<0:
                raise ValueError("Negative radius")
            if r==0:
                ring=[len(pts)]*steps
                pts.append([0,y,0])
            else:
                ring=list(range(len(pts),len(pts)+steps))
                pts.extend(zip(r*np.cos(angle),np.full(steps,y),-r*np.sin(angle)))
            if last is not None:
                for i in range(steps):
                    j=(i+1)%steps
                    if last[i]!=last[j]: tri.append((last[i],last[j],ring[j]))
                    if ring[i]!=ring[j]: tri.append((last[i],ring[j],ring[i]))
            last=ring
        self.mesh(name,np.array(pts)+at,tri,mat)

    def box(self,name,center,size,mat):
        if min(size)<=0:
            raise ValueError("Invalid box size")
        v,t=[],[]
        for i in range(3):
            a,b,c=np.roll(np.eye(3),-i,axis=0)
            for sign in (-1,1):
                k=len(v)
                v.extend([sign*a+x*b+y*sign*c for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))])
                t.extend([(k,k+1,k+2),(k,k+2,k+3)])
        self.mesh(name,np.array(v)*np.array(size)/2+center,t,mat)

    def export(self,path):
        path=Path(path).resolve()
        if not self.parts or path.suffix.lower()!=".obj":
            raise ValueError("Select a new .obj for a nonempty scene")
        mtl,glb=path.with_suffix(".mtl"),path.with_suffix(".glb")
        for p in (path,mtl,glb):
            if p.exists(): raise FileExistsError(p)
        path.parent.mkdir(parents=True,exist_ok=True)
        g=dict(asset={"version":"2.0","generator":"Local scene exporter"},scene=0,
               scenes=[{"nodes":list(range(len(self.parts)))}],nodes=[],meshes=[],materials=[],
               accessors=[],bufferViews=[],buffers=[])
        blob=bytearray()
        def add(data,kind):
            values=np.ascontiguousarray(data,dtype="<u4" if kind=="SCALAR" else "<f4")
            idx=len(g["accessors"])
            g["bufferViews"].append(dict(buffer=0,byteOffset=len(blob),byteLength=values.nbytes))
            g["accessors"].append(dict(bufferView=idx,type=kind,count=len(values),
               componentType=5125 if kind=="SCALAR" else 5126,
               min=values.min(axis=0).reshape(-1).tolist(),max=values.max(axis=0).reshape(-1).tolist()))
            blob.extend(values.tobytes())
            return idx
        with mtl.open("x",encoding="utf8") as f:
            for name,(col,rough,metal,glow) in self.materials.items():
                pbr=dict(baseColorFactor=col.tolist()+[1.],roughnessFactor=rough,metallicFactor=metal)
                g["materials"].append(dict(name=name,pbrMetallicRoughness=pbr,emissiveFactor=(glow*col).tolist()))
                rgb=" ".join(f"{c:.7f}" for c in col)
                f.write(f"newmtl {name}\nKd {rgb}\nNs {max(2,1000*(1-rough)**4):.3f}\n")
                f.write("Ks "+" ".join(f"{c:.7f}" for c in (.04*(1-metal)+col*metal))+"\n")
                f.write("Ke "+" ".join(f"{c:.7f}" for c in glow*col)+"\nillum 2\n\n")
        with path.open("x",encoding="utf8") as f:
            f.write(f"# centimetres, Y up\nmtllib {mtl.name}\n")
            offset=1
            for name,(v,t,n,mat) in self.parts.items():
                f.write(f"o {name}\nusemtl {mat}\n")
                np.savetxt(f,v,fmt="v %.8f %.8f %.8f")
                np.savetxt(f,n,fmt="vn %.8f %.8f %.8f")
                for a,b,c in t+offset:
                    f.write(f"f {a}//{a} {b}//{b} {c}//{c}\n")
                offset+=len(v)
                attrs=dict(POSITION=add(v*.01,"VEC3"),NORMAL=add(n,"VEC3"))
                prim=dict(attributes=attrs,indices=add(t.reshape(-1),"SCALAR"),material=list(self.materials).index(mat))
                g["nodes"].append(dict(name=name,mesh=len(g["meshes"])))
                g["meshes"].append(dict(name=name,primitives=[prim]))
        g["buffers"].append(dict(byteLength=len(blob)))
        header=json.dumps(g,separators=(",",":"),allow_nan=False).encode("utf8")
        header+=b" "*(-len(header)%4)
        with glb.open("xb") as f:
            f.write(struct.pack("<4sIIII",b"glTF",2,28+len(header)+len(blob),len(header),0x4E4F534A))
            f.write(header)
            f.write(struct.pack("<II",len(blob),0x004E4942))
            f.write(blob)
        return glb
