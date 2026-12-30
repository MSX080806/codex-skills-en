"""Create an editable model, then verify a local AutoCAD DWG by reopening it."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import math
import os
import re
import shutil
import subprocess

import ezdxf
from ezdxf import bbox

CONSOLE = os.environ.get("ACCORECONSOLE")
VERSIONS = {"2018": "AC1032", "2013": "AC1027", "2010": "AC1024", "2007": "AC1021"}
UNITS = {"unitless": 0, "in": 1, "ft": 2, "mm": 4, "cm": 5, "m": 6}
DIM = {"dimstyle": "Standard", "dxfattribs": {"layer": "Dimensions"}}


def drawing(unit, text_height=2.5, precision=2):
    """Modelspace drawing. All lengths, including annotation height, are model units."""
    if unit not in UNITS:
        raise ValueError("Choose a drawing unit from " + ", ".join(UNITS))
    h = float(text_height)
    if not math.isfinite(h) or h <= 0 or precision not in range(9):
        raise ValueError("Check text_height and precision (0..8)")
    doc = ezdxf.new("R2018", units=UNITS[unit])
    doc.header["$INSUNITS"] = UNITS[unit]
    doc.header["$MEASUREMENT"] = int(unit not in ("in", "ft"))
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = precision
    doc.styles.get("Standard").dxf.font = "arial.ttf"
    doc.linetypes.add("CENTER", [6.4*h, 4*h, -0.8*h, 0.8*h, -0.8*h])
    doc.linetypes.add("HIDDEN", [2.25*h, 1.5*h, -0.75*h])
    doc.layers.add("Outline", color=7, lineweight=50)
    doc.layers.add("Centerlines", linetype="CENTER", color=4, true_color=0x59858A, lineweight=18)
    doc.layers.add("Hidden", linetype="HIDDEN", color=8, lineweight=25)
    doc.layers.add("Dimensions", color=4, true_color=0x13739B, lineweight=18)
    doc.layers.add("Text", color=7, lineweight=25)
    doc.layers.add("Hatch", color=8, lineweight=13)
    style = doc.dimstyles.get("Standard")
    style.update_dxf_attribs(dict(
        dimtxsty="Standard", dimtxt=h, dimasz=0.85*h, dimexe=0.55*h,
        dimexo=0.35*h, dimgap=0.32*h, dimdec=precision, dimzin=8,
        dimtad=1, dimtih=0, dimtoh=0, dimtmove=1, dimcen=0,
        dimdsep=46, dimlfac=1, dimlunit=2,
    ))
    return doc


def _run(cwd, source, commands, console):
    """Run only a fixed command sequence in the disposable work directory."""
    script = cwd / (source + ".scr")
    script.write_text("\n".join(commands) + "\n", encoding="ascii")
    log = cwd / (source + ".log")
    args = [str(console), "/i", str(cwd / source), "/s", str(script), "/l", os.environ.get("ACAD_LANGUAGE", "en-US")]
    with log.open("wb") as f:
        p = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=f,
                           stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                           timeout=90)
    raw = log.read_bytes()
    msg = raw.decode("utf-16-le" if b"\x00" in raw[:100] else "utf-8", "replace").replace("\r", "")
    if p.returncode:
        raise RuntimeError(f"AutoCAD exit {p.returncode}\n{msg[-1800:]}")
    return msg


def _convert(work, version, console):
    if not console.is_file():
        raise FileNotFoundError(f"AutoCAD Core Console not found at {console}")
    dwg, back = work / "model.dwg", work / "readback.dxf"
    log = _run(work, "input.dxf",
               ["_.ZOOM", "_Extents", "_.SAVEAS", version, "model.dwg", "_.QUIT"], console)
    if not dwg.is_file() or dwg.stat().st_size < 128:
        raise RuntimeError("No usable DWG\n" + log[-1800:])
    with dwg.open("rb") as f:
        if f.read(6) != VERSIONS[version].encode("ascii"):
            raise RuntimeError("Unexpected DWG version")
    log = _run(work, "model.dwg",
               ["_.AUDIT", "_No", "_.DXFOUT", "readback.dxf", "_Version",
                "2018", "16", "_.QUIT", "_Yes"], console)
    if not back.is_file() or not re.search(
            "\u5171\u53d1\u73b0\\s*0\\s*\u4e2a\u9519\u8bef|" r"(?:^|\s)0\s+errors?\s+found\b", log, re.I):
        raise RuntimeError("Could not confirm a clean DWG audit and DXF export\n" + log[-1800:])
    return dwg, back


def _key(entity):
    """Compare ordinary 2D primitives geometrically. Ignore handles and block IDs."""
    def coords(values):
        return tuple(round(float(x), 7) for x in values)

    t, d = entity.dxftype(), entity.dxf
    key = (d.layer, t)
    if t == "LINE":
        return key + (coords(d.start), coords(d.end))
    if t in ("CIRCLE", "ARC"):
        key += (coords(d.center), round(d.radius, 7))
        if t == "ARC":
            key += tuple(round(x, 7) % 360 for x in (d.start_angle, d.end_angle))
    elif t == "LWPOLYLINE":
        key += (entity.closed, tuple(coords(p) for p in entity.get_points("xyb")))
    elif t == "DIMENSION":
        key += (entity.dimtype, )
        if entity.dimtype in (0, 1, 2, 3, 4, 5):
            key += (round(entity.get_measurement(), 7), )
    elif t == "TEXT":
        key += (d.text, )
    return key


def _inspect(doc):
    audit = doc.audit()
    if audit.errors:
        raise ValueError([e.message for e in audit.errors[:8]])
    msp = doc.modelspace()
    if not len(msp):
        raise ValueError("Modelspace is empty")
    return Counter(_key(e) for e in msp), [e.message for e in audit.fixes]


def _preview(doc, path):
    from ezdxf.addons.drawing import Frontend, RenderContext, layout, pymupdf
    from ezdxf.addons.drawing.properties import LayoutProperties
    msp = doc.modelspace()
    props = LayoutProperties.from_layout(msp)
    props.set_colors("#ffffff", "#162C3E")
    backend = pymupdf.PyMuPdfBackend()
    Frontend(RenderContext(doc), backend).draw_layout(msp, layout_properties=props)
    size = bbox.extents(msp).size
    scale = 230 / max(size.x, size.y)
    page = layout.Page(20 + max(size.x*scale, 1), 20 + max(size.y*scale, 1),
                       margins=layout.Margins.all(10))
    path.write_bytes(backend.get_pixmap_bytes(page, dpi=195))


def publish(doc, target, *, version="2018", console=CONSOLE):
    """Write a new .dwg with round-trip .dxf, preview and check report. .dxf alone skips CAD."""
    target = Path(target).resolve()
    native = target.suffix.lower() == ".dwg"
    if not native and target.suffix.lower() != ".dxf":
        raise ValueError("Specify a new .dwg or .dxf path")
    if version not in VERSIONS or (not native and version != "2018"):
        raise ValueError("Select a supported DWG version. Companion DXF is R2018.")
    targets = {s: target.with_suffix(s) for s in (".dxf", ".png", ".check.json")}
    if native:
        targets[".dwg"] = target
    for path in targets.values():
        if path.exists():
            raise FileExistsError(path)
    expected, fixes = _inspect(doc)
    ext = bbox.extents(doc.modelspace())
    if not ext.has_data or max(ext.size.x, ext.size.y) <= 0:
        raise ValueError("No finite 2D model extents")
    doc.set_modelspace_vport(height=max(ext.size.x, ext.size.y)*1.12, center=ext.center)
    doc.modelspace().dxf.extmin = ext.extmin
    doc.modelspace().dxf.extmax = ext.extmax
    with TemporaryDirectory(prefix="imagecad_") as temp:
        work = Path(temp)
        dxf = work / "input.dxf"
        doc.saveas(dxf)
        files = {}
        if native:
            if not console:
                raise ValueError("Set ACCORECONSOLE or pass console=path to accoreconsole.exe")
            files[".dwg"], dxf = _convert(work, version, Path(console).resolve())
        files[".dxf"] = dxf
        actual = ezdxf.readfile(dxf)
        if actual.units != doc.units:
            raise ValueError(f"Unit code changed: {doc.units} -> {actual.units}")
        observed, output_fixes = _inspect(actual)
        if observed != expected:
            raise ValueError(f"Modelspace changed. Missing {str(expected-observed)[:500]}. "
                             f"Added {str(observed-expected)[:500]}")
        files[".png"] = work / "preview.png"
        _preview(actual, files[".png"])
        msp = actual.modelspace()
        report = {
            "dwg_format": version if native else None,
            "native_audit_errors": 0 if native else None,
            "console": Path(console).name if native else None,
            "unit": next((k for k, v in UNITS.items() if v == actual.units), "other"),
            "preview_source": "DWG re-export" if native else "DXF",
            "dxf_version": actual.dxfversion,
            "insunits": actual.units,
            "entities": dict(Counter(e.dxftype() for e in msp)),
            "layers": dict(Counter(e.dxf.layer for e in msp)),
            "measurements": [round(e.get_measurement(), 8) for e in msp.query("DIMENSION")
                             if e.dimtype in (0, 1, 2, 3, 4, 5)],
            "checks": "Units, modelspace layer/type counts, LINE/CIRCLE/ARC/LWPOLYLINE XY "
                      "geometry, common dimension values, TEXT content. Source image not compared.",
            "ezdxf_fixes": {"before": fixes, "readback": output_fixes},
            "sha256": {targets[s].name: hashlib.sha256(p.read_bytes()).hexdigest()
                       for s, p in files.items()},
        }
        files[".check.json"] = work / "report.json"
        files[".check.json"].write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)
        for suffix, src in files.items():
            with src.open("rb") as source, targets[suffix].open("xb") as out:
                shutil.copyfileobj(source, out)
    return report
