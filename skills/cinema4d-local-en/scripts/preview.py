"""Render an orthographic mesh proof locally without opening Cinema 4D."""
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from scene import unit, linear


def preview(scene, path, *, size=1000, view=(.5,.24,1.), background="F4F1E9"):
    """Simple studio shading and projected floor shadow. No external renderer."""
    path=Path(path)
    if path.exists(): raise FileExistsError(path)
    if not scene.parts or not 128<=size<=2400:
        raise ValueError("Use a nonempty scene and preview size 128..2400")
    dim=int(size*1.5)
    eye=unit(np.array(view,dtype=float))
    right=unit(np.cross([0,1,0],eye))
    if np.linalg.norm(right)<.5: raise ValueError("Choose a nonvertical camera")
    basis=np.stack((right,-np.cross(eye,right),eye)).T
    src=np.vstack([part[0] for part in scene.parts.values()])
    p=src@basis
    origin=(p.min(0)+p.max(0))*.5
    scale=dim*.76/max(np.ptp(p,axis=0)[:2])
    def project(v):
        return (v@basis-origin)*scale+[dim*.5,dim*.49,0]
    base=src[:,1].min()
    bg=np.array(linear(background),np.float32)
    color=np.empty((dim,dim,3),np.float32)
    color[:]=bg
    light=unit(np.array([-.65,1.1,.8]))
    def shadow(direction,blur,strength):
        mask=np.zeros((dim,dim),np.uint8)
        for v,t,n,material in scene.parts.values():
            ground=v-(v[:,1:2]-base)*direction
            pts=np.int32(project(ground)[:,:2])
            for tri in pts[t]:
                cv2.fillConvexPoly(mask,tri,255)
        small=cv2.resize(mask,(dim//4,dim//4),interpolation=cv2.INTER_AREA)
        spread=cv2.GaussianBlur(small,(0,0),max(dim*blur/4,.5))
        color[:]*=1-strength*cv2.resize(spread,(dim,dim))[:,:,None].astype(np.float32)/255
    shadow([-.43,1.,.47],.046,.20)
    shadow([.04,1.,-.04],.013,.18)
    depth=np.full((dim,dim),-np.inf,np.float32)
    ns=np.empty_like(color)
    ids=np.full((dim,dim),-1,np.int16)
    materials=list(scene.materials.values())
    for v,t,n,mat in scene.parts.values():
        vs=project(v)
        mid=list(scene.materials).index(mat)
        for a,b,c in t:
            p0,p1,p2=vs[[a,b,c]]
            ax,ay,az=p0
            ux,uy,uz=p1-p0
            vx,vy,vz=p2-p0
            det=ux*vy-vx*uy
            if det>=-1.e-10: continue
            x0,x1=int(min(ax,p1[0],p2[0])),int(max(ax,p1[0],p2[0]))+1
            y0,y1=int(min(ay,p1[1],p2[1])),int(max(ay,p1[1],p2[1]))+1
            region=np.s_[y0:y1,x0:x1]
            yy,xx=np.ogrid[y0:y1,x0:x1]
            dx=xx-ax
            dy=yy-ay
            u=(dx*vy-dy*vx)/det
            w=(dy*ux-dx*uy)/det
            z=az+u*uz+w*vz
            sel=(u>=-1e-7)&(w>=-1e-7)&(u+w<=1.0000001)&(z>depth[region])
            if sel.any():
                ns[region][sel]=n[a]+u[sel,None]*(n[b]-n[a])+w[sel,None]*(n[c]-n[a])
                depth[region][sel]=z[sel]
                ids[region][sel]=mid
    for i,(albedo,rough,metal,glow) in enumerate(materials):
        sel=ids==i
        if not sel.any(): continue
        n=unit(ns[sel])
        nl=np.maximum(0,n@light)
        nv=np.clip(n@eye,0,1)
        diffuse=.26+.14*n[:,1]+.66*nl+.14*np.clip(n@unit(np.array([1,.2,-.1])),0,1)
        diffuse=diffuse*(1-metal*.67)+glow
        reflect=2*n*nv[:,None]-eye
        spec=np.clip(reflect@light,0,1)**(7+50*(1-rough)**2)
        rim=np.clip(reflect@unit(np.array([1,.5,-.4])),0,1)**10
        env=.4*np.clip(reflect[:,1]+.5,0,1)
        coeff=(.2*(1-rough)+.055+metal*.35)
        value=albedo*diffuse[:,None]+(.95*spec+.65*rim+.25*env)[:,None]*coeff*(1-metal+metal*albedo)
        value+=.14*((1-nv)**3)[:,None]*bg
        color[sel]=value
    rgb=np.clip(color,0,1)
    rgb=np.where(rgb<=.0031308,rgb*12.92,1.055*np.power(rgb,1/2.4)-.055)
    out=cv2.resize(np.uint8(rgb*255+.5),(size,size),interpolation=cv2.INTER_AREA)
    if not np.any(ids>=0): raise ValueError("Check triangle winding and camera")
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        Image.fromarray(out).save(f,format="PNG")
