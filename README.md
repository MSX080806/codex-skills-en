# Codex Skills for Design and Modeling

[MIT license](LICENSE)

Five independently installable Codex skills for 2D drafting, 3D modeling, rendering and layered image editing. Each skill includes English instructions and worked examples for Windows PowerShell. The `-en` suffix allows the English edition to be installed alongside other editions.

| Skill | Output | Setup |
| --- | --- | --- |
| [image-to-autocad-en](skills/image-to-autocad-en/SKILL.md) | Editable DXF, annotated DWG and PNG previews | `python -m pip install ezdxf==1.4.5 PyMuPDF Pillow numpy opencv-python`. For DWG, set `ACCORECONSOLE` to accoreconsole.exe. The console defaults to English. Set `ACAD_LANGUAGE=zh-CN` for a Chinese installation. |
| [blender-local-en](skills/blender-local-en/SKILL.md) | Blender scenes, stills and animation | Set `BLENDER_BIN` or put blender.exe on PATH. Examples use Blender 5.2.5 and its Python runtime. |
| [cinema4d-local-en](skills/cinema4d-local-en/SKILL.md) | Scene scripts, native C4D projects and previews | Set `C4DPY` to a licensed c4dpy.exe or use `--prepare-only` for scripts. For previews and mesh utilities run `python -m pip install Pillow numpy opencv-python`. |
| [photoshop-local-en](skills/photoshop-local-en/SKILL.md) | Layered PSD files and PNG previews | Windows, Photoshop with COM and ExtendScript, and `python -m pip install Pillow pywin32`. Start Photoshop or set `PHOTOSHOP_EXE`. |
| [sculta-local-en](skills/sculta-local-en/SKILL.md) | Parametric solids, STEP, GLB and mesh checks | Node.js 18+. In the installed sculta-local-en directory run `npm.cmd install --ignore-scripts --no-audit --no-fund` for sculta-3d 0.4.6. Studio rendering also uses blender-local-en. |

## Install a skill

Choose one folder name from the table. The example installs image-to-autocad-en and stops if the destination exists.

```powershell
git clone https://github.com/MSX080806/codex-skills-en.git
Set-Location codex-skills-en
$name = 'image-to-autocad-en'
$root = Join-Path $HOME '.agents\skills'
New-Item -ItemType Directory -Force -Path $root | Out-Null
$dest = Join-Path $root $name
if (Test-Path -LiteralPath $dest) { throw "Already installed: $dest" }
Copy-Item -LiteralPath (Join-Path 'skills' $name) -Destination $dest -Recurse
```

After installing the dependencies, attach a sketch and try `$image-to-autocad-en Redraw this sketch as an editable DXF. The bottom edge measures 80 mm. Identify estimated dimensions.` If the skill does not appear, restart Codex. See [Codex skill locations](https://learn.chatgpt.com/docs/build-skills) for other installation options and adjust example paths accordingly.

Use Python 3.11+ in a virtual environment for standalone Python helpers. Set executable paths in the environment that starts Codex. Review scripts before running them and keep source files separate from outputs.

## Quick checks

Use `check_span` for an independent drawing dimension. The Blender report includes units, hierarchy and PNG dimensions. Use `--prepare-only` with Cinema 4D or `--check-only` with Photoshop to inspect inputs without launching either application. Sculta accepts `--expect=plate:120,60,8,0.01` for a bounding box check in model units.

Run `python -B -m unittest discover -s tests -v` from the repository root. Tests with missing optional dependencies are skipped.

## Verification and scope

Windows smoke tests covered a DWG round trip in AutoCAD 2021, a Blender save, reopen and render, and Sculta exports to STEP, GLB, PNG and SVG. The Cinema 4D test prepared a script only. The Photoshop test checked input validation without launching Photoshop. STEP was not independently reimported into a CAD kernel. Verify dimensions against the source drawing before manufacturing.

The original instructions and helper scripts are available under [MIT](LICENSE). Third-party applications and dependencies are installed separately and retain their own licenses.
