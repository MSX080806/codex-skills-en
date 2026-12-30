"""Portable checks. No desktop application is launched."""
from pathlib import Path
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
PS = SKILLS / "photoshop-local-en/scripts/run_ps.py"
C4D = SKILLS / "cinema4d-local-en/scripts/run_c4d.py"
SCULTA = SKILLS / "sculta-local-en/scripts/build.mjs"


class SkillChecks(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)

    def run_tool(self, *args, error=None):
        result = subprocess.run(args, cwd=self.work, capture_output=True, timeout=45,
                                text=True, encoding="utf-8", errors="replace")
        if error is None:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
        return result.stdout

    def test_cinema_script_only(self):
        task = self.work / "task.py"
        task.write_text("def build(doc, c4d): pass", encoding="utf-8")
        args = [sys.executable, "-B", C4D, task, "demo.c4d", "--prepare-only"]
        self.assertIn("PREPARED ONLY", self.run_tool(*args))
        self.assertFalse((self.work / "demo.c4d").exists())
        self.assertTrue((self.work / "demo.build.py").is_file())
        self.run_tool(*args, error="FileExistsError")

    def test_cinema_bad_signature(self):
        task = self.work / "task.py"
        task.write_text("def build(doc): pass", encoding="utf-8")
        self.run_tool(sys.executable, "-B", C4D, task, "bad.c4d", "--prepare-only",
                      error="build must accept")
        self.assertFalse((self.work / "bad.build.py").exists())

    def test_photoshop_inputs_only(self):
        task = self.work / "task.jsx"
        task.write_text("function edit(doc, kit) {}", encoding="utf-8")
        args = [sys.executable, "-B", PS, task, "test.psd", "--check-only"]
        self.assertIn("INPUTS CHECKED", self.run_tool(*args, "--size", "640", "480"))
        self.run_tool(*args, "--source", "missing.png", error="Missing input file")
        self.run_tool(*args, "--size", "0", "480", error="Invalid PSD")
        self.assertEqual(list(self.work.iterdir()), [task])

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("PIL","numpy","cv2")),
                         "Install Pillow, numpy and opencv-python")
    def test_calibration(self):
        spec = importlib.util.spec_from_file_location(
            "pixels", SKILLS / "image-to-autocad-en/scripts/pixels.py")
        pixels = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pixels)
        xy = pixels.calibration((10, 210), (410, 210), 80)
        self.assertEqual(xy((10, 10)), (0, 40))
        pixels.check_span(xy, (10, 210), (10, 10), 40, tolerance=.3)
        with self.assertRaises(ValueError):
            pixels.check_span(xy, (10, 210), (10, 10), 45, tolerance=.3)
        with self.assertRaises(ValueError):
            xy((float("nan"), 10))

    @unittest.skipUnless(shutil.which("node") and
                         (SCULTA.parents[1] / "node_modules/sculta-3d").is_dir(),
                         "Install Node.js and sculta-3d in skills/sculta-local-en")
    def test_part_dimensions(self):
        part = self.work / "sample.sculta"
        part.write_text('units("mm")\nplate = box(120,60,8)\n', encoding="utf-8")
        args = ["node", SCULTA, part, "sample", "glb"]
        self.run_tool(*args, "--expect=plate:120,60,9,0.01", error="differs from")
        self.assertFalse((self.work / "sample.glb").exists())
        self.run_tool(*args, "--expect=plate:120,60,8,0.01")
        info = json.loads((self.work / "sample.sculta.check.json").read_text("utf-8"))
        self.assertEqual(info["units"], "mm")
        self.assertEqual(info["dimensions"][0]["actual"], [120, 60, 8])
        self.run_tool(*args, error="Choose a new output name")
