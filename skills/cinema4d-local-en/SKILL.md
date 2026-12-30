---
name: cinema4d-local-en
description: "Create or edit a native Cinema 4D project, build a scene with Maxon Python or prepare a script for later execution. Use for .c4d files, materials, animation and renders in Cinema 4D."
---

# Cinema 4D Scene Builder

## Plan the deliverable

Distinguish a native project from a script for later execution. Preserve supplied scenes and textures. Identify the units, views, materials, moving parts and intended renderer. Do not infer hidden dimensions or motion from a single image.

Use a licensed Cinema 4D installation. Set `C4DPY` or pass `--exe` with the path to c4dpy.exe. If licensing is unavailable, use `--prepare-only` and leave activation to the user.

## Prepare and run

Save the following Python 3.11 example as `build.py`. Define one synchronous `build(doc, c4d)` and operate only on that document. The wrapper invokes the function. Do not add another executable entry point.

```python
def build(doc, c4d):
    cube = c4d.BaseObject(c4d.Ocube)
    cube.SetName("Body")
    cube[c4d.PRIM_CUBE_LEN] = c4d.Vector(80, 60, 40)
    doc.InsertObject(cube)
```

```powershell
$tools = Join-Path $HOME '.agents\skills\cinema4d-local-en\scripts'
python -B "$tools\run_c4d.py" .\build.py .\scene_v01.c4d
```

[run_c4d.py](scripts/run_c4d.py) combines the task with [worker.py](scripts/worker.py). Append `--prepare-only` to generate a .build.py file without starting Cinema 4D. For an existing project supply `--source original.c4d`. Use `--no-preview` to skip rendering or `--timeout 300` to limit execution. Review embedded paths before sharing a generated script.

| Available evidence | What to report |
| --- | --- |
| Only .build.py | Syntax and function signature checked. Native execution is unverified. |
| .c4d without successful readback | A file exists. Reopening still needs verification. |
| Successful readback | Compare hierarchy, object types and materials. Report the render separately. |

Inspect texture paths, dimensions, camera, lighting and intersections. For animation, preview motion and inspect key frames.

## Optional interchange route

If the user accepts a mesh fallback, add the skill's scripts directory to the Python import path and use [scene.py](scripts/scene.py) and [preview.py](scripts/preview.py). These utilities require NumPy, OpenCV and Pillow.

```python
from scene import Scene
from preview import preview
s = Scene()
s.material("Ceramic", "C65336", rough=.35)
s.lathe("Base", [(0,0),(5,0),(5,1),(4.8,1.2),(0,1.2)], "Ceramic")
s.export("Lamp.obj")
preview(s, "Lamp.png")
```

Use a right-handed Y-up coordinate system. OBJ coordinates are in centimeters and GLB positions are in meters. Use unique ASCII identifiers. Available constructors include `box`, `mesh` and `lathe`. Verify face orientation and closure. The preview is an orthographic rendering from the helper. For GLB files produced by this exporter only, [mesh_to_c4d.py](scripts/mesh_to_c4d.py) can rebuild basic materials, polygon meshes, lights and a camera in a same-stem .c4d project. Recheck material settings in the destination renderer.
