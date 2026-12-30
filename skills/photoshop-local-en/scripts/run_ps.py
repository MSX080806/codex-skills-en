"""Run a locally authored JSX edit in Photoshop, then reconcile the saved PSD and PNG."""
import os
import argparse
import re
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
from urllib.parse import unquote


EXE = os.environ.get("PHOTOSHOP_EXE")


def connect(exe):
    import pythoncom
    import win32com.client

    # The registered LocalServer32 may be stale. Use the running object table.
    def find():
        try:
            return win32com.client.GetActiveObject("Photoshop.Application")
        except pythoncom.com_error:
            return None
    app = find()
    if app is None:
        if not exe:
            raise ValueError("Start Photoshop, set PHOTOSHOP_EXE or pass --exe")
        if not exe.is_file():
            raise FileNotFoundError(exe)
        # Don't create a second launch when an existing session is still starting.
        tasks = subprocess.check_output(["tasklist.exe", "/NH", "/FI", "IMAGENAME eq Photoshop.exe"],
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        if b"photoshop.exe" not in tasks.lower():
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = subprocess.SW_HIDE
            subprocess.Popen([str(exe)], cwd=exe.parent, startupinfo=si,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(100):
        if app is None:
            app = find()
        if app is not None:
            try:
                if "Photoshop" in str(app.Name):
                    return app
            except pythoncom.com_error:
                app = None
        time.sleep(1)
    raise RuntimeError("Photoshop is unavailable. Check its startup or license dialog.")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsx", type=Path, help="Trusted UTF-8 JSX defining function edit(doc, kit)")
    parser.add_argument("output", type=Path, help="A new .psd filename")
    canvas = parser.add_mutually_exclusive_group(required=True)
    canvas.add_argument("--source", type=Path, help="Work on a temporary copy of a local file")
    canvas.add_argument("--size", nargs=2, type=int, metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--dpi", type=float, default=72)
    parser.add_argument("--asset", action="append", default=[], type=Path)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--check-only", action="store_true",
                        help="Check inputs without opening Photoshop or writing output")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.suffix.lower() != ".psd":
        parser.error("Expected an output .psd")
    if args.size and (min(args.size) <= 0 or max(args.size) > 30000 or not 1 <= args.dpi <= 10000):
        parser.error("Invalid PSD pixel dimensions or resolution")
    dest = {"psd": out, "png": out.with_suffix(".png"), "json": out.with_suffix(".check.json")}
    for f in dest.values():
        if f.exists():
            raise FileExistsError(f)
    body = args.jsx.read_text(encoding="utf-8-sig")
    if re.search(r"(?im)^\s*#(?:target(?:engine)?|include)\b", body):
        parser.error("Use a standalone edit function without #target or #include")
    if not re.search(r"(?m)^\s*function\s+edit\s*\(", body):
        parser.error("Define function edit(doc, kit) in the supplied JSX")
    for path in ([args.source] if args.source else []) + args.asset:
        if not path.is_file():
            parser.error("Missing input file: " + path.name)
    if args.check_only:
        print("INPUTS CHECKED | Photoshop was not started. JSX execution and PSD are unverified.")
        return
    from PIL import Image
    wrapper = Path(__file__).with_name("job.jsx").read_text(encoding="utf-8-sig")
    with tempfile.TemporaryDirectory(prefix="psjob_") as temp:
        work = Path(temp)
        src = None
        if args.source:
            src = work / ("source_" + work.name + args.source.suffix)
            shutil.copyfile(args.source.resolve(strict=True), src)
        stage = {k: work / (work.name + "." + k) for k in dest}
        params = dict(source=src.as_posix() if src else None, size=args.size, dpi=args.dpi,
                      assets=[p.resolve(strict=True).as_posix() for p in args.asset],
                      psd=stage["psd"].as_posix(), png=stage["png"].as_posix())
        code = wrapper.replace("/*JOB_PARAMS*/", json.dumps(params)).replace("/*EDIT_FUNCTION*/", body)
        app = connect(args.exe)
        version = str(app.Version)
        reply = str(app.DoJavaScript(code))
        fields = reply.splitlines()
        if len(fields) < 2 or not fields[0].startswith("OK|"):
            raise RuntimeError(reply[:1500])
        _, width, height, resolution = fields[0].split("|")
        layers = []
        for line in fields[1:]:
            depth, kind, visible, name = line.split("|", 3)
            layers.append(dict(depth=int(depth), kind=kind, visible=visible == "1", name=unquote(name)))
        with stage["psd"].open("rb") as f:
            sig, ver, channels, h, w, bits, mode = struct.unpack(">4sH6xHIIHH", f.read(26))
        if (sig,ver,w,h) != (b"8BPS",1,int(width),int(height)) or not layers:
            raise ValueError("PSD header or native layer checks failed")
        with Image.open(stage["png"]) as im:
            im.load()
            if im.format != "PNG" or im.size != (w,h):
                raise ValueError("PNG dimensions disagree with the PSD")
        report = dict(photoshop=version, width=w, height=h, dpi=float(resolution),
                      bits=bits, channels=channels, color_mode=mode, reopened=True, layers=layers,
                      sha256={dest[k].name:digest(stage[k]) for k in ("psd","png")})
        stage["json"].write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        out.parent.mkdir(parents=True, exist_ok=True)
        for k in dest:
            with stage[k].open("rb") as srcfile, dest[k].open("xb") as output:
                shutil.copyfileobj(srcfile, output)
        print(f"Photoshop {version} | {w} x {h} | {len(layers)} layers/groups | {out}")


if __name__ == "__main__":
    main()
