---
name: sculta-local-en
description: "Build dimensioned parts, brackets, housings and assemblies with Sculta. Use for editable .sculta sources, mechanical geometry, mesh checks, 3D printing and STEP, STL, GLB or 3MF export."
---

# Parametric Parts with Sculta

## Establish geometry

Read the drawing, identify the datum and axes, and distinguish given dimensions from estimates. Keep unknown wall thicknesses, hole sizes and clearances as parameters. Ask for dimensions that affect fit or fabrication. For assemblies, list each expected part and its dimensions. Use the same source geometry for exchange files and rendering.

## Set up

Use Node.js 18 or newer. In the installed `sculta-local-en` folder run `npm.cmd install --ignore-scripts --no-audit --no-fund` for sculta-3d 0.4.6. Return to the task folder and run these PowerShell commands.

```powershell
$root = Join-Path $HOME '.agents\skills\sculta-local-en'
$sc = Join-Path $root 'node_modules\.bin\sculta.cmd'
$node = (Get-Command node.exe).Source
$helpers = Join-Path $root 'scripts'
& $sc version
& $sc spec
```

Consult `& $sc spec --topic scene` for the installed version. Write UTF-8 source with a single explicit units declaration and Z up. Save this example as `plate.sculta`. Its 8 mm thickness is illustrative.

```text
units("mm")
depth = 8
plate = box(120,60,depth)
  | bevel(vertical,8,segs=8)
  | cut(cyl(8,depth+4,segs=128),at=[(-36,-6,0),(36,-6,0)])
  | mat("teal",color=(0.065,0.29,0.37),metallic=0.62,roughness=0.28)
  | smooth(angle=35)
section(plate,0)
```

Prefix construction helpers with an underscore. Keep assembly members separate and use cutters that extend beyond both faces. Avoid coplanar cuts. Check rounding resolution, warnings and critical sections.

## Evaluate and export

```powershell
& $sc eval --strict --critique --json .\plate.sculta
& $node "$helpers\build.mjs" .\plate.sculta .\output\plate_v01 step glb stl png svg
```

[build.mjs](scripts/build.mjs) evaluates once in strict mode and exports the full scene. Pass a fresh output stem without an extension. Default formats are STEP, GLB, PNG and SVG. The helper rejects existing files. When using the native CLI directly, specify `--scene` for the entire assembly.

For a known axis-aligned bounding box, add one `--expect=part:X,Y,Z,tolerance` option per part. The example uses a 0.01 mm numerical tolerance.

```powershell
& $node "$helpers\build.mjs" .\plate.sculta .\output\plate_v02 step glb --expect=plate:120,60,8,0.01
```

A missing part or excessive deviation stops export. Check `units`, `dimensions`, warnings, lint findings, connected components, volume, watertightness, normals and non-manifold edges in the .sculta.check.json report. The dimensions of a rotated bounding box depend on the axes. Inspect hole locations, wall thickness and clearance separately.

STEP may contain faceted geometry. Distinguish a file structure check from reimport through a CAD kernel. GLB stores positions in meters. Report model units for STL and OBJ. Manufacturing drawings still require dimensions and tolerances.

## Optional studio rendering

Install `blender-local-en` alongside this skill. Feed a single GLB to [studio.py](scripts/studio.py). It frames a typical opaque product with lights and a floor. Adjust the composition as needed.

```powershell
$bl = if ($env:BLENDER_BIN) { $env:BLENDER_BIN } else { (Get-Command blender.exe).Source }
$job = Join-Path $HOME '.agents\skills\blender-local-en\scripts\job.py'
& $bl -b --factory-startup --offline-mode --disable-autoexec --python-exit-code 1 -t 6 -P $job -- "$helpers\studio.py" .\output\plate_v01_studio.blend --asset .\output\plate_v01.glb --pack
```

Inspect the rendered PNG, Blender readback report and model dimensions. Deliver the editable source, requested exchange files and the checks actually performed.
