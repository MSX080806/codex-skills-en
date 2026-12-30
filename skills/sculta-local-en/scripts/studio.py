"""Blender-local task. Frame one Sculta GLB on a neutral studio floor."""
import bpy
from mathutils import Vector

def build(scene, assets):
    if len(assets)!=1 or assets[0].suffix.lower()!=".glb":
        raise ValueError("Supply one Sculta GLB")
    bpy.ops.import_scene.gltf(filepath=str(assets[0]))
    bpy.context.view_layer.update()
    model=[o for o in scene.objects if o.type=='MESH']
    if not model:
        raise ValueError("No mesh in GLB")
    pts=[o.matrix_world @ Vector(v) for o in model for v in o.bound_box]
    low=Vector([min(v[i] for v in pts) for i in range(3)])
    high=Vector([max(v[i] for v in pts) for i in range(3)])
    d=(high-low).length
    if d<=0:
        raise ValueError("Empty bounds")
    center=(high+low)*.5
    scene.unit_settings.system="METRIC"
    scene.unit_settings.length_unit="MILLIMETERS" if d<1 else "METERS"
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=20
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.render.resolution_x=1280
    scene.render.resolution_y=960
    scene.render.resolution_percentage=100
    scene.world=bpy.data.worlds.new("Studio")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.84,.91,1,1)
    bg.inputs["Strength"].default_value=.57
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    studio=bpy.data.collections.new("Studio")
    scene.collection.children.link(studio)
    def position(obj,direction):
        studio.objects.link(obj)
        obj.location=center+Vector(direction)*d
        obj.rotation_euler=(center-obj.location).to_track_quat('-Z','Y').to_euler()
        return obj
    cam=position(bpy.data.objects.new("Camera",bpy.data.cameras.new("Product")), (.96,-1.65,1.56))
    cam.data.type='ORTHO'
    cam.data.clip_start=max(.00001,d*.001)
    cam.data.clip_end=max(10,d*30)
    bpy.context.view_layer.update()
    corners=[cam.matrix_world.inverted() @ pt for pt in pts]
    cam.data.ortho_scale=2.52*max(max(abs(v.x),abs(v.y)*4/3) for v in corners)
    scene.camera=cam
    for name,pos,power,width,height,shade in (
            ('Key',(-1.45,-.65,2.6),100,1.6,1.7,(1,.94,.88)),
            ('Fill',(1.8,-1.,1.3),38,1.8,.95,(.79,.87,1)),
            ('Strip',(.25,1.7,.98),90,2.1,.48,(1,1,1))):
        light=bpy.data.lights.new(name,'AREA')
        light.shape='RECTANGLE'
        light.size=width*d
        light.size_y=height*d
        light.energy=power*d*d
        light.color=shade
        position(bpy.data.objects.new(name,light),pos)
    bpy.ops.mesh.primitive_plane_add(size=20*d,location=(center.x,center.y,low.z-d*.0004))
    floor=bpy.context.object
    floor.name="Studio Ground"
    for c in list(floor.users_collection):c.objects.unlink(floor)
    studio.objects.link(floor)
    mat=bpy.data.materials.new('Warm gray')
    mat.use_nodes=True
    bs=mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(.69,.7,.71,1)
    bs.inputs["Roughness"].default_value=.81
    floor.data.materials.append(mat)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=model[0]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                view=area.spaces.active
                view.region_3d.view_perspective='CAMERA'
                view.overlay.show_overlays=False
                view.clip_start=max(.00001,d*.001)
                view.shading.color_type='MATERIAL'
