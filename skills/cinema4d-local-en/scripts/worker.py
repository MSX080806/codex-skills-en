"""Template. Execute the generated .build.py inside a licensed Cinema 4D Python runtime."""
from pathlib import Path
import json
import c4d

# JOB_CONFIG

# JOB_FUNCTION


def _describe(doc):
    objects = []
    def visit(items, depth):
        for obj in items:
            objects.append([depth, obj.GetName(), obj.GetType()])
            visit(obj.GetChildren(), depth + 1)
    visit(doc.GetObjects(), 0)
    return objects, [[m.GetName(), m.GetType()] for m in doc.GetMaterials()]


def _load(path):
    doc = c4d.documents.LoadDocument(str(path), c4d.SCENEFILTER_OBJECTS | c4d.SCENEFILTER_MATERIALS)
    if doc is None:
        raise RuntimeError("Cannot load " + str(path))
    return doc


def _render(doc, image):
    frame = doc.GetActiveRenderData().GetData()
    w, h = int(frame[c4d.RDATA_XRES]), int(frame[c4d.RDATA_YRES])
    frame[c4d.RDATA_SAVEIMAGE] = False
    frame[c4d.RDATA_MULTIPASS_SAVEIMAGE] = False
    frame[c4d.RDATA_FRAMESEQUENCE] = c4d.RDATA_FRAMESEQUENCE_CURRENTFRAME
    bmp = c4d.bitmaps.BaseBitmap()
    if bmp.Init(w,h,24) != c4d.IMAGERESULT_OK:
        raise RuntimeError("Cannot allocate render buffer")
    status = c4d.documents.RenderDocument(doc, frame, bmp, c4d.RENDERFLAGS_EXTERNAL)
    if status != c4d.RENDERRESULT_OK:
        raise RuntimeError("Cinema 4D render error " + str(status))
    if bmp.Save(str(image), c4d.FILTER_PNG) != c4d.IMAGERESULT_OK:
        raise RuntimeError("Cannot write PNG")
    return [w,h]


def main():
    out = Path(DEST)
    image = out.with_suffix(".render.png")
    report = out.with_suffix(".c4d.check.json")
    for path in [out,report] + ([image] if RENDER else []):
        if path.exists():
            raise FileExistsError(str(path))
    doc = _load(SOURCE) if SOURCE else c4d.documents.BaseDocument()
    build(doc,c4d)
    doc.ExecutePasses(None,True,True,True,c4d.BUILDFLAGS_NONE)
    before = _describe(doc)
    if not before[0]:
        raise ValueError("No objects in the output scene")
    if not c4d.documents.SaveDocument(doc, str(out), c4d.SAVEDOCUMENTFLAGS_DONTADDTORECENTLIST,
                                      c4d.FORMAT_C4DEXPORT):
        raise RuntimeError("Cinema 4D could not save the scene")
    saved = _load(out)
    objects, materials = _describe(saved)
    if before != (objects,materials):
        raise RuntimeError("Reopened hierarchy or materials differ")
    result = dict(version=c4d.GetC4DVersion(), objects=objects, materials=materials,
                  reopened=True, render_px=None)
    if RENDER:
        result["render_px"] = _render(saved,image)
    with report.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,ensure_ascii=False)


if __name__ == "__main__":
    main()
