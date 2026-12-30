---
name: image-to-autocad-en
description: "Reconstruct editable 2D drawings from a sketch, scan, dimensioned drawing or photograph. Use for calibrated DXF geometry, native DWG conversion, dimensions and drawing verification. For a 3D solid or STEP file, use a solid modeling tool."
---

# Sketch to AutoCAD

## Read the drawing

Inspect the source and detail views before drawing. If an editable source exists, preserve its geometry and unit system. Identify the datum, views, orientation, overall dimensions, hole centers, fillets, annotations and tolerances. Calibrate each view separately. Use explicit dimensions and consistent dimension chains first. Do not rescale printed dimensions by the sheet scale.

Build model space at 1:1. Distinguish labeled, derived, estimated and unknown values. Request a known length and its two endpoints when a real scale is missing. Continue with unambiguous geometry while the user resolves conflicts. An oblique photo cannot establish hidden thickness or exact back-face geometry. A unitless outline is appropriate if only proportions matter.

## Check calibration

[pixels.py](scripts/pixels.py) maps pixel centers from a top-left origin into CAD coordinates using translation, uniform scale and rotation. The following example uses 400 pixels for 80 mm and checks an independent 40 mm span. Choose a tolerance appropriate to image resolution and picking error. This tolerance does not establish manufacturing accuracy.

```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path.home()/".agents"/"skills"/"image-to-autocad-en"/"scripts"))
from pixels import calibration, check_span
xy = calibration((10, 210), (410, 210), 80)
check_span(xy, (10, 210), (10, 10), 40, tolerance=0.3)
```

If the check fails, inspect the view, perspective, endpoints and units. Avoid stretching one axis to force agreement. For filled silhouettes use `regions(path, light=False, threshold=None, min_area=10, simplify=1.0)`. The returned contours have pixel coordinates, area, an ID and a parent ID. Follow contour nesting to distinguish holes from islands. For thin linework fit the centerline and reconstruct arcs and circles as native entities.

## Build and export

Run a trusted UTF-8 script in the task directory. The examples assume installation under the user skills directory. Adjust the import path if needed. Install `ezdxf==1.4.5 PyMuPDF Pillow numpy opencv-python` in the active Python environment.

```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path.home()/".agents"/"skills"/"image-to-autocad-en"/"scripts"))
from cad import drawing, DIM, publish

doc = drawing("mm", text_height=2.5, precision=2)
m = doc.modelspace()
edge = {"layer": "Outline"}
m.add_lwpolyline([(0,0), (80,0), (80,40), (0,40)], close=True, dxfattribs=edge)
m.add_circle((20,20), 6, dxfattribs=edge)
m.add_linear_dim(base=(0,-10), p1=(0,0), p2=(80,0), **DIM).render()
m.add_diameter_dim((20,20), radius=6, location=(34,30),
                   override={"dimtoh":1,"dimtad":0,"dimtofl":0}, **DIM).render()
print(publish(doc, Path("output")/"example_v01.dxf"))
```

[cad.py](scripts/cad.py) supports `mm`, `cm`, `m`, `in`, `ft` and `unitless`. Use the Outline, Centerlines, Hidden, Dimensions, Text and Hatch layers as needed. Keep dimensions tied to actual geometry and call `.render()`. Check closed profiles, duplicates and self-intersections. Keep source images and untrusted commands out of the generated drawing.

For DWG, change the output suffix to `.dwg` and set `ACCORECONSOLE` to the full path of accoreconsole.exe or pass `console=path`. Set `ACAD_LANGUAGE` to the installed console language, normally `en-US` or `zh-CN`. The default DWG version is 2018. Supported alternatives include 2007, 2010 and 2013. DXF mode needs no AutoCAD installation.

## Verify

Use a new output name. Inspect the PNG and check report. For DWG, the helper reopens the file in AutoCAD, runs AUDIT and exports a companion DXF. Compare units, layer counts, dimensions and common geometry. Inspect text, blocks, hatches and curves visually. A clean file audit cannot establish that the geometry matches the original image. Deliver the requested files with assumptions and any missing checks.
