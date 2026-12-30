---
name: blender-local-en
description: "Build or edit a Blender scene, create materials and lighting, render stills and animation, or convert mesh assets using local Blender. Use for .blend, GLB, OBJ or STL deliverables. Respect requests for native Cinema 4D projects or parametric solids."
---

# Blender Modeling and Rendering

## Choose the workflow

For instructions alone, explain the steps. For an existing project, pass `--source` to load a copy of the original .blend. Supply other assets with repeated `--asset` arguments and import them explicitly in the task. Preserve object hierarchy, dimensions and materials when changing lighting or framing. Record estimates for hidden geometry and request missing dimensions when precision matters.

Build actual geometry with named parts, editable modifiers and consistent units. Check the silhouette from multiple views. For moving assemblies, verify pivots and clearance. For characters, check anatomy, weight and contact. Set camera, materials, lights, shadows and background for the intended composition. Define frame rate, frame range and interpolation for animation.

## Run in Blender

Save the following task as `build.py`. The entry point receives the scene and an ordered list of asset paths. Use Blender's bundled Python. This example targets Blender 5.2.5 on Windows.

```python
import bpy
from mathutils import Vector
def build(scene, assets):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = "Body"
    bevel = obj.modifiers.new("Bevel","BEVEL")
    bevel.width, bevel.segments = .08, 5
    bpy.ops.object.light_add(type="AREA", location=(1,-2,3))
    lamp = bpy.context.object
    lamp.data.energy, lamp.data.size = 180, 3
    bpy.ops.object.camera_add(location=(2,-2.4,1.7))
    scene.camera = bpy.context.object
    for item in (scene.camera, lamp):
        item.rotation_euler = (Vector((0,0,0))-item.location).to_track_quat("-Z","Y").to_euler()
```

```powershell
$blender = if ($env:BLENDER_BIN) { $env:BLENDER_BIN } else { (Get-Command blender.exe).Source }
$job = Join-Path $HOME '.agents\skills\blender-local-en\scripts\job.py'
& $blender -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 1 -t 6 -P $job -- .\build.py .\output_v01.blend --pack
```

[job.py](scripts/job.py) saves to a new filename, reopens the project and checks its inventory. Use `--frame 24` to select the preview frame or `--no-still` for a project without a preview. Use `--pack` for eligible assets and separately inspect linked libraries, image sequences, fonts and simulation caches. Review scripts and project links before execution.

For animation add `--movie`. H.264 needs even pixel dimensions. To test timing at reduced cost, add `--movie-percent 50 --movie-samples 6`. Inspect the first, middle and last frames, contact points and transitions. Check looping playback when requested.

## Verify the result

Read the .blend.check.json report for scene units, parent relationships, frame range, missing links, render resolution and actual PNG dimensions. Inspect framing, material assignments and the preview itself. Review nested compositor file outputs before rendering. For GLB, FBX, OBJ or STL export, reimport the exported file separately and compare dimensions, normals and material assignments. State which formats were actually checked.
