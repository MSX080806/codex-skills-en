"""Execute with Blender -b --factory-startup --disable-autoexec -P job.py -- TASK OUTPUT."""
from pathlib import Path
import argparse
import json
import os
import runpy
import struct
import sys
import tempfile

import bpy


def inventory(scene):
    bpy.context.view_layer.update()
    return {
        "units": [scene.unit_settings.system, scene.unit_settings.length_unit,
                  scene.unit_settings.scale_length],
        "resolution": [scene.render.resolution_x, scene.render.resolution_y,
                       scene.render.resolution_percentage],
        "hierarchy": {obj.name: obj.parent.name if obj.parent else None for obj in scene.objects},
        "objects": sorted([obj.name,obj.type,len(getattr(obj.data,"vertices",()))]
                          for obj in scene.objects),
        "materials": sorted(m.name for m in bpy.data.materials if m.users),
        "actions": sorted(a.name for a in bpy.data.actions if a.users),
        "camera": scene.camera.name if scene.camera else None,
        "frames": [scene.frame_start, scene.frame_end, scene.frame_step],
        "fps": scene.render.fps / scene.render.fps_base,
    }


def check_assets():
    missing=[]
    for p in bpy.utils.blend_paths(absolute=True, packed=False):
        if p and "<UDIM>" not in p and not Path(p).exists():
            missing.append(p)
    return sorted(set(missing))


def has_file_output(tree, seen=None):
    if not tree:
        return False
    seen = set() if seen is None else seen
    if tree.as_pointer() in seen:
        return False
    seen.add(tree.as_pointer())
    for node in tree.nodes:
        if node.mute:
            continue
        if node.type == "OUTPUT_FILE":
            return True
        if node.type == "GROUP" and has_file_output(node.node_tree, seen):
            return True
    return False


def render_movie(scene, movie, percent, samples):
    r=scene.render
    r.resolution_percentage=percent
    if samples and r.engine=="CYCLES":
        scene.cycles.samples=samples
    if any(int(k*percent/100)%2 for k in (r.resolution_x,r.resolution_y)):
        raise ValueError("H.264 requires even pixel dimensions")
    r.image_settings.media_type="VIDEO"
    r.image_settings.file_format="FFMPEG"
    r.ffmpeg.format="MPEG4"
    r.ffmpeg.codec="H264"
    r.ffmpeg.constant_rate_factor="HIGH"
    r.image_settings.color_mode="RGB"
    r.use_file_extension=True
    with tempfile.TemporaryDirectory(prefix="movie_",dir=movie.parent) as temp:
        r.filepath=str(Path(temp)/"output")
        if "FINISHED" not in bpy.ops.render.render(animation=True):
            raise RuntimeError("Animation failed")
        files=list(Path(temp).glob("*.mp4"))
        if len(files)!=1 or files[0].stat().st_size<128:
            raise RuntimeError("Expected a single MP4")
        if movie.exists(): raise FileExistsError(movie)
        files[0].rename(movie)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("task",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--asset",action="append",type=Path,default=[])
    parser.add_argument("--frame",type=int)
    parser.add_argument("--no-still",action="store_true")
    parser.add_argument("--pack",action="store_true")
    parser.add_argument("--movie",action="store_true")
    parser.add_argument("--movie-percent",type=int,default=100)
    parser.add_argument("--movie-samples",type=int)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    out=args.output.resolve()
    if args.movie_samples is not None and args.movie_samples < 1:
        parser.error("--movie-samples must be positive")
    if args.source and args.source.suffix.lower() != ".blend":
        parser.error("--source must be a .blend project. Use --asset for imported geometry.")
    if out.suffix.lower()!=".blend" or not 1<=args.movie_percent<=100:
        parser.error("Choose a .blend target and 1..100% movie resolution")
    png,video,report=[out.with_suffix(s) for s in (".png",".mp4",".blend.check.json")]
    for path in [out,report]+([] if args.no_still else [png])+([video] if args.movie else []):
        if path.exists(): raise FileExistsError(path)
    task=args.task.resolve(strict=True)
    assets=[p.resolve(strict=True) for p in args.asset]
    out.parent.mkdir(parents=True,exist_ok=True)
    if args.source:
        status = bpy.ops.wm.open_mainfile(filepath=str(args.source.resolve(strict=True)),
                                          load_ui=False, use_scripts=False)
        if "FINISHED" not in status:
            raise RuntimeError("Source project could not be opened")
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    sys.path.insert(0,str(task.parent))
    runpy.run_path(str(task),run_name="blender_task")["build"](bpy.context.scene,assets)
    scene=bpy.context.scene
    if not scene.objects:
        raise ValueError("No objects")
    if (not args.no_still or args.movie) and scene.camera is None:
        raise ValueError("Set scene.camera for rendering")
    if args.frame is not None:
        scene.frame_set(args.frame)
    if not args.source:
        scene.render.filepath="//renders/"
    if args.pack:
        bpy.ops.file.pack_all()
    original=inventory(scene)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out),check_existing=False,
                                                     compress=True,relative_remap=True):
        raise RuntimeError("Blender save failed")
    if "FINISHED" not in bpy.ops.wm.open_mainfile(filepath=str(out),load_ui=False,use_scripts=False):
        raise RuntimeError("Blender reopen failed")
    scene=bpy.context.scene
    result=inventory(scene)
    if result!=original:
        raise ValueError("Scene inventory changed on reopen")
    result.update(blender=bpy.app.version_string, reopened=True, engine=scene.render.engine,
                  missing_files=check_assets(), still_frame=scene.frame_current)
    if result["missing_files"]:
        raise ValueError("Missing linked assets: "+str(result["missing_files"][:10]))
    r=scene.render
    if args.movie or not args.no_still:
        for scene_item in bpy.data.scenes:
            tree=getattr(scene_item,"compositing_node_group",None)
            if has_file_output(tree):
                raise ValueError("Review compositor output paths before rendering this scene")
    if not args.no_still:
        r.image_settings.media_type="IMAGE"
        r.image_settings.file_format="PNG"
        r.image_settings.color_mode="RGBA" if r.film_transparent else "RGB"
        r.filepath=str(png)
        if "FINISHED" not in bpy.ops.render.render(write_still=True) or not png.exists():
            raise RuntimeError("Still render failed")
        with png.open("rb") as stream:
            header = stream.read(24)
        if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
            raise RuntimeError("Expected a PNG preview with an IHDR header")
        result["still_px"] = list(struct.unpack(">II", header[16:24]))
        result["still"]=png.name
    if args.movie:
        render_movie(scene,video,args.movie_percent,args.movie_samples)
        result["movie"]=video.name
    with report.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2,ensure_ascii=False)
    print("VERIFIED",out,len(scene.objects),"objects",len(result["actions"]),"actions")


if __name__=="__main__":
    main()
