---
name: photoshop-local-en
description: "Use local Photoshop on Windows to retouch, mask, composite or lay out an image and deliver a layered PSD and PNG preview. Use when editable text, smart objects or Photoshop-specific changes are requested."
---

# Layered Photoshop Editing

## Check the brief

Identify the source, style references, editable text, dimensions, resolution, transparency and regions to preserve. For localized changes, use masks and compare protected areas with the original. Ask for missing assets when needed. Never claim to recover hidden details or original layers from a flattened image. For scientific figures, preserve the measured content and stated scales.

## Define a task

On Windows, install Pillow and pywin32 and use a Photoshop version with COM and ExtendScript support. Open Photoshop or set `PHOTOSHOP_EXE` to its executable. The launcher also accepts `--exe`. Check for existing dialogs before retrying.

Write a trusted UTF-8 ExtendScript task defining `function edit(doc, kit)`. Use ES3 syntax and omit host directives and includes. Leave opening, saving, closing and restoring preferences to [run_ps.py](scripts/run_ps.py) and [job.jsx](scripts/job.jsx). Only operate on the supplied document.

The following `layout.jsx` example assumes a new transparent canvas created with `--size`.

```javascript
function edit(doc, kit) {
    var blank = doc.activeLayer;  // Only for a blank canvas created with --size
    kit.rect("Background", 0, 0, 1440, 1800, "132738");
    blank.remove();
    kit.text("Title", "City at Dawn", 110, 240, 94, "F5EDDB", "Arial-BoldMT");
}
```

Use the first command below with a separate `edit.jsx` task written for the source image. Use the second command with the blank-canvas example. Append `--check-only` to validate the input files, output names, canvas parameters and function declaration without running Photoshop. This cannot verify the JSX runtime, fonts or visual output.

```powershell
$psRun = Join-Path $HOME '.agents\skills\photoshop-local-en\scripts\run_ps.py'

python -B $psRun .\edit.jsx .\output_v01.psd --source .\source.jpg --asset .\logo.png

python -B $psRun .\layout.jsx .\poster_v01.psd --size 1440 1800 --dpi 72
```

## Preserve editability

Coordinates are pixels from the upper left. The text y-coordinate is the baseline. Supply an installed PostScript font name. Use `kit.rect` and `kit.polygon` for separate pixel layers, `kit.color(hex)` for a SolidColor and `kit.place(index, name)` for embedded smart objects. Asset indices start at zero in command-line order. Keep text editable and group layers by purpose. Preserve relative links and check for missing fonts and linked assets.

## Verify

Choose a new filename. The launcher edits a temporary copy and compares dimensions, layer order, depth, names, types and visibility after reopening the PSD. Check `layers` in the report for the expected editable text layers and inspect the preview at full resolution. The PNG may use an 8-bit RGB conversion. For PSB, spot colors or other special requirements, use an appropriate save and verification workflow without silently resizing or converting the source.
