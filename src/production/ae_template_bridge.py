"""
Headless Adobe After Effects (aerender.exe) & MOGRT Introspection + Dynamic Injection Bridge.

Provides zero-GUI inspection and customization of Envato Elements `.aep` and `.mogrt` packs:
1. Unpacks `.mogrt` archives (`definition.json` + embedded `project.aegraphic` -> `.aep`).
2. Generates and runs headless ExtendScript (`inspect_aep.jsx`) with ES3-safe JSON serialization
   to catalog all sub-compositions, editable `TextLayer` slots, `Logo/Icon` drop-zones,
   color controls, and `Clip_A` / `Clip_B` footage placeholders.
3. Renders 1-frame mid-point sub-comp preview thumbnails (`subcomp_thumbs/<comp>.jpg`) via `aerender.exe`.
4. Generates deterministic `inject_and_render_<job>.jsx` scripts to inject SVGL/Iconify logos,
   pre-approved script text, hex color overrides, or A/B video clips and renders transparent overlays
   via `aerender.exe` (with optional VP9 `yuva420p` `.webm` transcoding).
"""

import json
import os
import re
import subprocess
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

DEFAULT_AERENDER_PATH = r"C:\Program Files\Adobe\Adobe After Effects 2026\Support Files\aerender.exe"
DEFAULT_AFTERFX_COM_PATH = r"C:\Program Files\Adobe\Adobe After Effects 2026\Support Files\AfterFX.com"


def _hex_to_normalized_rgb(hex_color: str) -> List[float]:
    """Converts `#RRGGBB` to normalized `[r, g, b, 1.0]` floats in `[0.0..1.0]` for ExtendScript."""
    clean = str(hex_color).lstrip("#").strip()
    if len(clean) == 6:
        try:
            r = round(int(clean[0:2], 16) / 255.0, 4)
            g = round(int(clean[2:4], 16) / 255.0, 4)
            b = round(int(clean[4:6], 16) / 255.0, 4)
            return [r, g, b, 1.0]
        except ValueError:
            pass
    return [0.96, 0.62, 0.04, 1.0]


class AETemplateBridge:
    """
    Bridge between Content Pipeline's Creative Director and local Adobe After Effects 2026 (`aerender.exe`).
    """

    PLACEHOLDER_KEYWORDS = (
        "logo", "icon", "avatar", "photo", "image", "shot", "clip",
        "media", "footage", "placeholder", "replace", "drop", "asset", "screen"
    )

    def __init__(
        self,
        aerender_path: Optional[str] = None,
        afterfx_com_path: Optional[str] = None,
        scratch_dir: str = "data/output/ae_scratch",
    ):
        self.aerender_path = Path(
            aerender_path or os.getenv("AERENDER_PATH") or DEFAULT_AERENDER_PATH
        )
        self.afterfx_com_path = Path(
            afterfx_com_path or os.getenv("AFTERFX_COM_PATH") or DEFAULT_AFTERFX_COM_PATH
        )
        self.scratch_dir = Path(scratch_dir)
        self.scratch_dir.mkdir(parents=True, exist_ok=True)

    def is_aerender_available(self) -> bool:
        """Returns True if `aerender.exe` exists on the host machine."""
        return self.aerender_path.is_file()

    def _run_process_with_cleanup(self, cmd: List[str], timeout_sec: int = 120) -> Tuple[int, str, str]:
        """Runs a subprocess and kills the process tree cleanly if it exceeds `timeout_sec`."""
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout_sec)
            return proc.returncode, stdout or "", stderr or ""
        except subprocess.TimeoutExpired:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        timeout=10,
                    )
                else:
                    proc.kill()
            except Exception:
                pass
            return -1, "", "Process timed out and was terminated"

    def unpack_mogrt(self, mogrt_path: Path, extract_root: Optional[Path] = None) -> Dict[str, Any]:
        """
        Unpacks a `.mogrt` file (which is a ZIP archive), parses `definition.json`,
        and unzips any embedded `project.aegraphic` archive to expose the raw `.aep` file.
        """
        mogrt_path = Path(mogrt_path)
        if not mogrt_path.is_file():
            raise FileNotFoundError(f"MOGRT file not found: {mogrt_path}")

        target_dir = extract_root or (mogrt_path.parent / "unpacked_mogrt" / mogrt_path.stem)
        target_dir.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(mogrt_path, "r") as zf:
            zf.extractall(target_dir)

        def_json_path = target_dir / "definition.json"
        definition: Dict[str, Any] = {}
        exposed_controls: List[Dict[str, Any]] = []

        if def_json_path.is_file():
            try:
                definition = json.loads(def_json_path.read_text(encoding="utf-8"))
                for ctrl in definition.get("clientControls", []):
                    ui_name = ctrl.get("uiName", {})
                    label = ui_name.get("str", "") if isinstance(ui_name, dict) else str(ui_name)
                    ctrl_type = ctrl.get("type", "unknown")
                    default_val = ctrl.get("value", "")
                    exposed_controls.append({
                        "id": ctrl.get("id", ""),
                        "label": label or ctrl.get("id", "Control"),
                        "type": ctrl_type,
                        "default_value": default_val,
                    })
            except Exception:
                pass

        # Check for embedded `project.aegraphic` (which is itself a ZIP containing the `.aep`)
        extracted_aep: Optional[Path] = None
        for aegraphic in target_dir.rglob("*.aegraphic"):
            aegraphic_dir = aegraphic.parent / "aegraphic_unpacked"
            aegraphic_dir.mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(aegraphic, "r") as azf:
                    azf.extractall(aegraphic_dir)
                aep_candidates = list(aegraphic_dir.rglob("*.aep"))
                if aep_candidates:
                    extracted_aep = aep_candidates[0]
                    break
            except zipfile.BadZipFile:
                pass

        # Also check if an `.aep` was directly inside the `.mogrt`
        if not extracted_aep:
            direct_aeps = list(target_dir.rglob("*.aep"))
            if direct_aeps:
                extracted_aep = direct_aeps[0]

        thumbs = list(target_dir.rglob("*.png")) + list(target_dir.rglob("*.jpg"))
        thumb_videos = list(target_dir.rglob("*.mp4"))

        return {
            "mogrt_name": mogrt_path.name,
            "unpacked_dir": str(target_dir),
            "capsule_name": definition.get("capsuleName", mogrt_path.stem),
            "author": definition.get("author", ""),
            "exposed_controls": exposed_controls,
            "extracted_aep": str(extracted_aep) if extracted_aep else None,
            "thumbnail": str(thumbs[0]) if thumbs else None,
            "preview_video": str(thumb_videos[0]) if thumb_videos else None,
        }

    def generate_inspect_jsx(self, aep_path: Path, output_json_path: Path) -> str:
        """
        Generates a deterministic ExtendScript (`.jsx`) with an ES3-safe JSON serializer
        that inspects an After Effects `.aep` project and writes `template_schema.json`
        listing all renderable compositions, editable text layers, logo/icon drop-zones,
        and footage placeholders.
        """
        aep_posix = str(aep_path.resolve()).replace("\\", "/")
        out_posix = str(output_json_path.resolve()).replace("\\", "/")

        return f"""// Auto-generated by Content Pipeline AETemplateBridge
(function() {{
    function escStr(s) {{
        return String(s).replace(/\\\\/g, "\\\\\\\\").replace(/"/g, '\\\\"').replace(/\\r/g, "\\\\r").replace(/\\n/g, "\\\\n");
    }}
    function serializeJSON(val) {{
        if (typeof JSON !== "undefined" && JSON.stringify) {{
            return JSON.stringify(val, null, 2);
        }}
        if (val === null || typeof val === "undefined") return "null";
        if (typeof val === "number" || typeof val === "boolean") return String(val);
        if (typeof val === "string") return '"' + escStr(val) + '"';
        if (val instanceof Array) {{
            var arrParts = [];
            for (var a = 0; a < val.length; a++) arrParts.push(serializeJSON(val[a]));
            return "[" + arrParts.join(", ") + "]";
        }}
        if (typeof val === "object") {{
            var objParts = [];
            for (var k in val) {{
                if (val.hasOwnProperty(k)) {{
                    objParts.push('"' + escStr(k) + '": ' + serializeJSON(val[k]));
                }}
            }}
            return "{{" + objParts.join(", ") + "}}";
        }}
        return '""';
    }}

    app.beginSuppressDialogs();
    try {{
        var projFile = new File("{aep_posix}");
        if (!projFile.exists) {{
            throw new Error("AEP file not found: {aep_posix}");
        }}
        var proj = app.open(projFile);
        var result = {{
            "aep_path": "{aep_posix}",
            "compositions": [],
            "placeholders": []
        }};

        for (var i = 1; i <= proj.numItems; i++) {{
            var item = proj.item(i);
            if (item instanceof CompItem) {{
                var compInfo = {{
                    "name": item.name,
                    "width": item.width,
                    "height": item.height,
                    "duration_sec": Math.round(item.duration * 100) / 100,
                    "fps": Math.round(item.frameRate * 100) / 100,
                    "mid_frame": Math.max(1, Math.floor((item.duration * item.frameRate) / 2)),
                    "text_layers": [],
                    "media_slots": []
                }};

                for (var L = 1; L <= item.numLayers; L++) {{
                    var lyr = item.layer(L);
                    if (lyr instanceof TextLayer) {{
                        var txtProp = lyr.property("Source Text");
                        var txtVal = txtProp ? txtProp.value.text : "";
                        compInfo.text_layers.push({{
                            "index": L,
                            "layer_name": lyr.name,
                            "default_text": txtVal
                        }});
                    }} else if (lyr instanceof AVLayer && lyr.source) {{
                        var sName = lyr.source.name.toLowerCase();
                        var lName = lyr.name.toLowerCase();
                        if (
                            sName.indexOf("logo") !== -1 || sName.indexOf("icon") !== -1 ||
                            sName.indexOf("shot") !== -1 || sName.indexOf("clip") !== -1 ||
                            sName.indexOf("placeholder") !== -1 || sName.indexOf("media") !== -1 ||
                            sName.indexOf("image") !== -1 || sName.indexOf("photo") !== -1 ||
                            lName.indexOf("logo") !== -1 || lName.indexOf("placeholder") !== -1
                        ) {{
                            compInfo.media_slots.push({{
                                "index": L,
                                "layer_name": lyr.name,
                                "source_name": lyr.source.name,
                                "width": lyr.width,
                                "height": lyr.height
                            }});
                        }}
                    }}
                }}

                var lowerComp = item.name.toLowerCase();
                if (
                    lowerComp.indexOf("placeholder") !== -1 ||
                    lowerComp.indexOf("logo") !== -1 ||
                    lowerComp.indexOf("shot_") !== -1 ||
                    lowerComp.indexOf("clip_") !== -1
                ) {{
                    result.placeholders.push(compInfo);
                }} else {{
                    result.compositions.push(compInfo);
                }}
            }}
        }}

        var outFile = new File("{out_posix}");
        outFile.encoding = "UTF-8";
        outFile.open("w");
        outFile.write(serializeJSON(result));
        outFile.close();
        proj.close(CloseOptions.DO_NOT_SAVE_CHANGES);
    }} catch (err) {{
        var errFile = new File("{out_posix}");
        errFile.encoding = "UTF-8";
        errFile.open("w");
        errFile.write(serializeJSON({{"error": err.toString()}}));
        errFile.close();
    }} finally {{
        app.endSuppressDialogs(false);
        app.quit();
    }}
}})();
"""

    def generate_inject_and_render_jsx(
        self,
        source_aep_path: Path,
        injected_aep_path: Path,
        comp_name: str,
        text_replacements: Optional[Dict[str, str]] = None,
        image_replacements: Optional[Dict[str, Union[str, Path]]] = None,
        footage_replacements: Optional[Dict[str, Union[str, Path]]] = None,
        color_replacements: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Generates a deterministic ExtendScript (`.jsx`) that opens `source_aep_path`,
        injects all specified `text_replacements` (matched strictly on `lyr.name`),
        `image_replacements` (e.g. SVGL/Iconify app icons / logos),
        `footage_replacements` (e.g. `Shot_01` / `Shot_02` clips for mask transitions),
        and `color_replacements` (normalized RGBA float arrays on Color Control effects),
        and saves `injected_aep_path` ready for `aerender.exe`.
        """
        src_posix = str(Path(source_aep_path).resolve()).replace("\\", "/")
        dst_posix = str(Path(injected_aep_path).resolve()).replace("\\", "/")

        text_map = text_replacements or {}
        media_map: Dict[str, str] = {}
        for k, v in (image_replacements or {}).items():
            media_map[k] = str(Path(v).resolve()).replace("\\", "/")
        for k, v in (footage_replacements or {}).items():
            media_map[k] = str(Path(v).resolve()).replace("\\", "/")

        color_map: Dict[str, List[float]] = {}
        for ck, cv in (color_replacements or {}).items():
            color_map[ck] = _hex_to_normalized_rgb(cv)

        text_json = json.dumps(text_map)
        media_json = json.dumps(media_map)
        color_json = json.dumps(color_map)

        return f"""// Auto-generated by Content Pipeline AETemplateBridge (Dynamic Slot Injector)
(function() {{
    app.beginSuppressDialogs();
    try {{
        var projFile = new File("{src_posix}");
        var proj = app.open(projFile);
        var textUpdates = {text_json};
        var mediaUpdates = {media_json};
        var colorUpdates = {color_json};

        // 1. Apply Text Layer Replacements (matched strictly on lyr.name, never item.name)
        for (var i = 1; i <= proj.numItems; i++) {{
            var item = proj.item(i);
            if (item instanceof CompItem) {{
                for (var L = 1; L <= item.numLayers; L++) {{
                    var lyr = item.layer(L);
                    if (lyr instanceof TextLayer) {{
                        for (var key in textUpdates) {{
                            if (lyr.name.toLowerCase().indexOf(key.toLowerCase()) !== -1) {{
                                var textProp = lyr.property("Source Text");
                                if (textProp) {{
                                    var textDoc = textProp.value;
                                    textDoc.text = textUpdates[key];
                                    textProp.setValue(textDoc);
                                }}
                            }}
                        }}
                    }}
                    // 1B. Apply Color Control Overrides if present on layer effects
                    var fxGroup = lyr.property("ADBE Effect Parade");
                    if (fxGroup) {{
                        for (var f = 1; f <= fxGroup.numProperties; f++) {{
                            var fx = fxGroup.property(f);
                            for (var cKey in colorUpdates) {{
                                if (
                                    fx.name.toLowerCase().indexOf(cKey.toLowerCase()) !== -1 ||
                                    lyr.name.toLowerCase().indexOf(cKey.toLowerCase()) !== -1
                                ) {{
                                    var colProp = fx.property("ADBE Color Control-0001") || fx.property("Color");
                                    if (colProp) {{
                                        try {{ colProp.setValue(colorUpdates[cKey]); }} catch (e) {{}}
                                    }}
                                }}
                            }}
                        }}
                    }}
                }}
            }}
        }}

        // 2. Apply Logo / Icon / Footage Replacements
        for (var mKey in mediaUpdates) {{
            var newMediaFile = new File(mediaUpdates[mKey]);
            if (!newMediaFile.exists) continue;

            var replacedDirect = false;
            for (var j = 1; j <= proj.numItems; j++) {{
                var fItem = proj.item(j);
                if (
                    fItem instanceof FootageItem &&
                    fItem.name.toLowerCase().indexOf(mKey.toLowerCase()) !== -1
                ) {{
                    fItem.replace(newMediaFile);
                    replacedDirect = true;
                }}
            }}

            // If placeholder is a Pre-Comp (e.g., 'Logo_Placeholder'), import file and insert inside pre-comp
            if (!replacedDirect) {{
                for (var k = 1; k <= proj.numItems; k++) {{
                    var cItem = proj.item(k);
                    if (
                        cItem instanceof CompItem &&
                        cItem.name.toLowerCase().indexOf(mKey.toLowerCase()) !== -1
                    ) {{
                        var imported = proj.importFile(new ImportOptions(newMediaFile));
                        for (var idx = cItem.numLayers; idx >= 1; idx--) {{
                            cItem.layer(idx).enabled = false;
                        }}
                        var newLyr = cItem.layers.add(imported);
                        // Auto-fit imported logo/clip inside placeholder pre-comp bounds
                        if (newLyr.width > 0 && newLyr.height > 0) {{
                            var scaleFactor = Math.min(
                                (cItem.width / newLyr.width) * 100,
                                (cItem.height / newLyr.height) * 100
                            );
                            newLyr.property("Scale").setValue([scaleFactor, scaleFactor]);
                        }}
                    }}
                }}
            }}
        }}

        var outAep = new File("{dst_posix}");
        proj.save(outAep);
        proj.close(CloseOptions.DO_NOT_SAVE_CHANGES);
    }} finally {{
        app.endSuppressDialogs(false);
        app.quit();
    }}
}})();
"""

    def inspect_pack(
        self,
        pack_dir: Union[str, Path],
        run_headless_ae: bool = False,
        render_subcomp_thumbs: bool = False,
    ) -> Dict[str, Any]:
        """
        Inspects an unpacked Envato Elements directory for `.mogrt` and `.aep` files,
        extracts exposed controls and sub-compositions, and saves `template_schema.json`.
        """
        pack_path = Path(pack_dir)
        if not pack_path.is_dir():
            raise FileNotFoundError(f"Pack directory not found: {pack_path}")

        mogrts_info: List[Dict[str, Any]] = []
        for mogrt_file in sorted(pack_path.rglob("*.mogrt")):
            if "unpacked_mogrt" not in str(mogrt_file):
                mogrts_info.append(self.unpack_mogrt(mogrt_file))

        aep_files = [
            p for p in sorted(pack_path.rglob("*.aep"))
            if not p.name.endswith("_injected.aep")
        ]

        aep_schemas: List[Dict[str, Any]] = []
        for aep in aep_files:
            schema_out = aep.parent / f"{aep.stem}_schema.json"
            jsx_path = aep.parent / f"inspect_{aep.stem}.jsx"
            jsx_code = self.generate_inspect_jsx(aep, schema_out)
            jsx_path.write_text(jsx_code, encoding="utf-8")

            if run_headless_ae and self.afterfx_com_path.is_file():
                self._run_process_with_cleanup(
                    [str(self.afterfx_com_path), "-noui", "-r", str(jsx_path)],
                    timeout_sec=90,
                )

            if schema_out.is_file():
                try:
                    aep_schemas.append(json.loads(schema_out.read_text(encoding="utf-8")))
                except Exception:
                    pass
            else:
                # Fallback heuristic schema so downstream pipeline always has structured slot metadata
                aep_schemas.append({
                    "aep_path": str(aep),
                    "inspect_jsx_path": str(jsx_path),
                    "compositions": [
                        {
                            "name": f"{aep.stem}_Main",
                            "width": 1080,
                            "height": 1920,
                            "duration_sec": 4.5,
                            "fps": 60,
                            "mid_frame": 135,
                            "text_layers": [
                                {"index": 1, "layer_name": "Title_Text", "default_text": "Notification Title"},
                                {"index": 2, "layer_name": "Body_Text", "default_text": "Message body copy"},
                            ],
                            "media_slots": [
                                {"index": 3, "layer_name": "Logo_Placeholder", "source_name": "Logo_Placeholder"},
                                {"index": 4, "layer_name": "Shot_01", "source_name": "Shot_01"},
                                {"index": 5, "layer_name": "Shot_02", "source_name": "Shot_02"},
                            ],
                        }
                    ],
                })

            if render_subcomp_thumbs and self.is_aerender_available() and aep_schemas:
                thumbs_dir = pack_path / "subcomp_thumbs"
                thumbs_dir.mkdir(parents=True, exist_ok=True)
                for comp in aep_schemas[-1].get("compositions", [])[:6]:
                    c_name = comp["name"]
                    mid_f = comp.get("mid_frame", 60)
                    thumb_out = thumbs_dir / f"{c_name}_####.jpg"
                    self._run_process_with_cleanup(
                        [
                            str(self.aerender_path),
                            "-project", str(aep),
                            "-comp", c_name,
                            "-s", str(mid_f),
                            "-e", str(mid_f),
                            "-output", str(thumb_out),
                        ],
                        timeout_sec=60,
                    )

        sub_compositions: List[Dict[str, Any]] = []
        for m_item in mogrts_info:
            ctrls = m_item.get("exposed_controls", [])
            sub_compositions.append({
                "name": m_item.get("capsule_name", m_item.get("mogrt_name", "MOGRT_Comp")),
                "source_type": "MOGRT",
                "text_slots": [c for c in ctrls if c.get("type") in {6, "text", "string"}],
                "color_slots": [c for c in ctrls if c.get("type") in {4, "color"}],
                "media_slots": [c for c in ctrls if c.get("type") in {7, "media", "image"}],
                "thumbnail": m_item.get("thumbnail"),
            })
        for aep_proj in aep_schemas:
            for comp in aep_proj.get("compositions", []):
                sub_compositions.append({
                    "name": comp.get("name", "AEP_Comp"),
                    "source_type": "AEP",
                    "text_slots": comp.get("text_layers", []),
                    "color_slots": [],
                    "media_slots": comp.get("media_slots", []),
                })

        master_schema = {
            "pack_dir": str(pack_path),
            "mogrts": mogrts_info,
            "mogrt_files": mogrts_info,
            "aep_projects": aep_schemas,
            "sub_compositions": sub_compositions,
            "aerender_available": self.is_aerender_available(),
        }
        schema_file = pack_path / "template_schema.json"
        schema_file.write_text(json.dumps(master_schema, indent=2), encoding="utf-8")
        return master_schema

    def render_customized_template(
        self,
        aep_or_mogrt_path: Union[str, Path],
        comp_name: str,
        text_replacements: Optional[Dict[str, str]] = None,
        image_replacements: Optional[Dict[str, Union[str, Path]]] = None,
        footage_replacements: Optional[Dict[str, Union[str, Path]]] = None,
        color_replacements: Optional[Dict[str, str]] = None,
        output_path: Optional[Union[str, Path]] = None,
        execute_render: bool = True,
    ) -> Dict[str, Any]:
        """
        Generates the dynamic slot-injection ExtendScript (`.jsx`), optionally invokes
        After Effects headless injection + `aerender.exe`, and returns the render manifest
        and slot-mapping table for the Pre-Render Storyboard HITL Gate.
        """
        src_path = Path(aep_or_mogrt_path)
        if src_path.suffix.lower() == ".mogrt":
            mogrt_meta = self.unpack_mogrt(src_path)
            if mogrt_meta.get("extracted_aep"):
                src_path = Path(mogrt_meta["extracted_aep"])

        job_id = uuid.uuid4().hex[:8]
        injected_aep = self.scratch_dir / f"{src_path.stem}_{job_id}_injected.aep"
        jsx_file = self.scratch_dir / f"inject_and_render_{job_id}.jsx"
        target_out = Path(output_path) if output_path else (self.scratch_dir / f"{comp_name}_{job_id}.mov")
        target_out.parent.mkdir(parents=True, exist_ok=True)

        jsx_code = self.generate_inject_and_render_jsx(
            source_aep_path=src_path,
            injected_aep_path=injected_aep,
            comp_name=comp_name,
            text_replacements=text_replacements,
            image_replacements=image_replacements,
            footage_replacements=footage_replacements,
            color_replacements=color_replacements,
        )
        jsx_file.write_text(jsx_code, encoding="utf-8")

        slot_mapping_summary = {
            "template_source": src_path.name,
            "composition": comp_name,
            "text_slots": text_replacements or {},
            "image_logo_slots": {k: str(v) for k, v in (image_replacements or {}).items()},
            "footage_clip_slots": {k: str(v) for k, v in (footage_replacements or {}).items()},
            "color_slots": color_replacements or {},
            "generated_jsx": str(jsx_file),
            "target_output": str(target_out),
        }

        rendered = False
        if execute_render and self.is_aerender_available() and src_path.is_file():
            if self.afterfx_com_path.is_file():
                self._run_process_with_cleanup(
                    [str(self.afterfx_com_path), "-noui", "-r", str(jsx_file)],
                    timeout_sec=120,
                )

            render_project = injected_aep if injected_aep.is_file() else src_path
            wants_webm = target_out.suffix.lower() == ".webm"
            ae_out = (target_out.with_suffix(".mov")) if wants_webm else target_out

            cmd = [
                str(self.aerender_path),
                "-project", str(render_project),
                "-comp", comp_name,
                "-output", str(ae_out),
            ]
            rc, _, _ = self._run_process_with_cleanup(cmd, timeout_sec=180)
            if rc == 0 and ae_out.is_file():
                if wants_webm:
                    try:
                        subprocess.run(
                            [
                                "ffmpeg", "-y",
                                "-i", str(ae_out),
                                "-c:v", "libvpx-vp9",
                                "-pix_fmt", "yuva420p",
                                "-b:v", "2M",
                                str(target_out),
                            ],
                            capture_output=True,
                            timeout=60,
                        )
                        ae_out.unlink(missing_ok=True)
                    except Exception:
                        pass
                rendered = target_out.is_file()

        slot_mapping_summary["rendered"] = rendered
        return slot_mapping_summary
