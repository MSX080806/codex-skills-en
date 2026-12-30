"""Prepare a self-contained Cinema 4D script and execute it with Maxon's c4dpy."""
from pathlib import Path
import argparse
import ast
import json
import subprocess
import time
import tempfile
import os

EXE = os.environ.get("C4DPY")


def launch(exe, program, timeout):
    with tempfile.TemporaryDirectory(prefix="c4djob_") as temp:
        log = Path(temp) / "console.log"
        with log.open("wb") as stream:
            proc = subprocess.Popen([str(exe), str(program)], cwd=temp,
                                    stdin=subprocess.DEVNULL, stdout=stream,
                                    stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            start = time.monotonic()
            try:
                while proc.poll() is None:
                    time.sleep(0.6)
                    with log.open("rb") as f:
                        f.seek(max(0, log.stat().st_size - 4096))
                        data = f.read().replace(b"\0", b"").lower()
                    if any(msg in data for msg in (b"enter the license method", b"unable to contact maxonapp",
                              b"please fix the license", b"error running authentication", b"invalid license")):
                        raise RuntimeError("c4dpy is waiting for a valid Maxon license. "
                                           "Prepared script retained. No activation was attempted.")
                    if time.monotonic()-start > timeout:
                        raise TimeoutError(f"c4dpy exceeded {timeout} seconds. Inspect any partial outputs.")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=20)
        if proc.returncode:
            raise RuntimeError(f"c4dpy exit {proc.returncode}\n" + log.read_bytes()[-2200:].decode("utf8","replace"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("task",type=Path,help="Trusted local UTF-8 Python defining build(doc, c4d)")
    ap.add_argument("output",type=Path,help="New .c4d path")
    ap.add_argument("--source",type=Path,help="Optional local .c4d to load into a separate document")
    ap.add_argument("--exe",type=Path,default=EXE)
    ap.add_argument("--timeout",type=int,default=300)
    ap.add_argument("--no-preview",action="store_true")
    ap.add_argument("--prepare-only",action="store_true")
    a = ap.parse_args()
    if not a.prepare_only and not a.exe:
        ap.error("Set C4DPY or pass --exe with the path to c4dpy.exe")
    if not a.prepare_only and not a.exe.is_file():
        ap.error("c4dpy executable not found. Use --prepare-only to generate a script offline.")
    out = a.output.resolve()
    if out.suffix.lower() != ".c4d" or a.timeout <= 0:
        ap.error("Choose a new .c4d output path and positive timeout.")
    source = a.source.resolve(strict=True) if a.source else None
    if source and (not source.is_file() or source.suffix.lower() != ".c4d"):
        ap.error("--source expects a Cinema 4D file")
    script = out.with_suffix(".build.py")
    report = out.with_suffix(".c4d.check.json")
    image = out.with_suffix(".render.png")
    for path in [out,script,report]+([] if a.no_preview else [image]):
        if path.exists():
            raise FileExistsError(path)
    task = a.task.read_text(encoding="utf-8-sig")
    module = ast.parse(task, feature_version=(3,11))
    definitions = [node for node in module.body
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "build"]
    if len(definitions) != 1 or isinstance(definitions[0], ast.AsyncFunctionDef):
        ap.error("Define one synchronous build(doc, c4d)")
    if any(isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
           and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__"
           for node in module.body):
        ap.error("Remove the script entry point. The Cinema 4D wrapper calls build.")
    args = definitions[0].args
    positional = len(args.posonlyargs) + len(args.args)
    if (positional - len(args.defaults) > 2 or (positional < 2 and not args.vararg)
            or any(default is None for default in args.kw_defaults)):
        ap.error("build must accept exactly two supplied positional arguments (doc, c4d)")
    template = Path(__file__).with_name("worker.py").read_text(encoding="utf-8")
    code = template.replace("# JOB_CONFIG", "DEST = " + repr(str(out)) + "\nSOURCE = " +
                            repr(str(source) if source else None) + "\nRENDER = " + repr(not a.no_preview))
    code = code.replace("# JOB_FUNCTION", task)
    ast.parse(code, feature_version=(3,11))
    compile(code, script.name, "exec")
    out.parent.mkdir(parents=True,exist_ok=True)
    with script.open("x",encoding="utf-8") as f:
        f.write(code)
    print(f"Prepared {script}",flush=True)
    if a.prepare_only:
        print("PREPARED ONLY | No .c4d or render was generated.")
        return
    launch(a.exe.resolve(strict=True), script, a.timeout)
    if not out.is_file() or out.stat().st_size < 64 or not report.is_file():
        raise RuntimeError("Native file or reopen report missing. Check c4dpy authorization and task code.")
    info = json.loads(report.read_text(encoding="utf-8"))
    if info.get("reopened") is not True or not info.get("objects"):
        raise RuntimeError("Reopen verification incomplete")
    if not a.no_preview:
        from PIL import Image
        with Image.open(image) as im:
            im.load()
            if im.format != "PNG" or list(im.size) != info["render_px"]:
                raise ValueError("Render validation failed")
    print(f"Cinema 4D {info['version']} | {len(info['objects'])} objects | {out}")


if __name__ == "__main__":
    main()
