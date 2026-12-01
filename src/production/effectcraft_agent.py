"""
Dedicated EffectCraft Director & Compositor Agent (`EffectCraftCompositorAgent`)
and 4-Subagent Choreography Architecture:
  1. `SceneDepthArchitect`      - Configures Z-planes, Null rig, two-node 3D Camera & palette mood
  2. `VFXLightingArtist`        - Injects EffectCraft 308-effect GPU shaders (CC Spotlight Screen,
                                  32-bit HDR Glow, Camera Lens Blur bokeh, Flight Blur, Vignette)
  3. `CameraDoFChoreographer`   - Locks kinetic directional/radial flight blur & DoF rack focus
                                  to entry/exit motion windows while keeping reading holds crisp
  4. `VisualQARenderer`         - Runs GPU `.ecproj` rendering via `effectcraft-cli.exe --gpu`,
                                  assembles contact sheets & side-by-side comparison strips.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw

from src.audit.visual_slop_linter import VisualSlopLinter
from src.production.effectcraft_bridge import EffectCraftBridge


# Maps Spatial Flight Vectors -> Kinetic EffectCraft Blur Mode & Angle (degrees)
FLIGHT_BLUR_MAP: Dict[str, Tuple[str, float]] = {
    "PAN_LEFT": ("directional", 90.0),      # horizontal motion streak
    "PAN_RIGHT": ("directional", 90.0),
    "DROP_DOWN": ("directional", 0.0),      # vertical elevator streak
    "RISE_UP": ("directional", 0.0),
    "FLY_THROUGH_Z": ("radial_zoom", 0.0),  # Z-dive radial fast blur
    "DIAGONAL_NE": ("directional", 45.0),
    "DIAGONAL_SE": ("directional", 135.0),
}


class SceneDepthArchitect:
    """Subagent 1: Initializes composition geometry, Null rig, and 3D Camera."""

    @staticmethod
    def build_stage_commands(
        comp_name: str,
        width: int,
        height: int,
        duration: float,
        fps: int,
        plate_image_path: Path,
        fov_scale: float = 103.5,
    ) -> List[Dict[str, Any]]:
        resolved = str(plate_image_path.resolve())
        layer_name = plate_image_path.name
        cx, cy = width / 2.0, height / 2.0
        return [
            {
                "command": "comp.new",
                "params": {
                    "name": comp_name,
                    "width": width,
                    "height": height,
                    "duration": duration,
                    "frameRate": fps,
                },
            },
            {"command": "file.import", "params": {"paths": [resolved], "addToComp": True}},
            {
                "command": "layer.setSwitch",
                "params": {"layers": [layer_name], "switch": "threeD", "value": True},
            },
            {
                "command": "prop.set",
                "params": {"layer": layer_name, "path": "transform/position", "value": [cx, cy, 0.0]},
            },
            {
                "command": "prop.set",
                "params": {"layer": layer_name, "path": "transform/scale", "value": [fov_scale, fov_scale, 100.0]},
            },
            {
                "command": "layer.newCamera",
                "params": {
                    "name": "EC_Optical_Cam",
                    "type": "twoNode",
                    "preset": "35mm",
                    "dof": True,
                    "focusDistance": 1050,
                    "aperture": 24,
                    "position": [cx, cy, -1050.0],
                    "poi": [cx, cy, 0.0],
                },
            },
        ]


class VFXLightingArtist:
    """Subagent 2: Applies palette-aware GPU VFX (HDR Glow, Screen CC Spotlight sweep, Vignette)."""

    @staticmethod
    def build_lighting_commands(
        comp_w: int,
        comp_h: int,
        duration: float,
        spotlight_hex: str = "#38BDF8",
        is_light_surface: bool = False,
        glow_threshold: float = 86.0,
        glow_intensity: float = 0.34,
        spotlight_opacity: float = 15.0,
        vignette_amount: float = 7.0,
    ) -> List[Dict[str, Any]]:
        # Convert hex spotlight color -> normalized RGB float color [r, g, b, 1.0]
        hx = spotlight_hex.lstrip("#")
        rgb = [int(hx[i : i + 2], 16) / 255.0 for i in (0, 2, 4)] if len(hx) == 6 else [0.35, 0.72, 1.0]
        rgba = [round(rgb[0], 3), round(rgb[1], 3), round(rgb[2], 3), 1.0]

        # On bright stone/cream slides, disable additive glow & tighten vignette so paper never washes out
        th = 99.0 if is_light_surface else glow_threshold
        gl_int = 0.0 if is_light_surface else glow_intensity
        spot_op = 6.0 if is_light_surface else spotlight_opacity
        vig = 4.0 if is_light_surface else vignette_amount

        from_left = [round(comp_w * 0.20, 1), round(comp_h * 0.10, 1)]
        from_right = [round(comp_w * 0.80, 1), round(comp_h * 0.14, 1)]
        from_end = [round(comp_w * 0.24, 1), round(comp_h * 0.10, 1)]
        to_a = [round(comp_w * 0.46, 1), round(comp_h * 0.52, 1)]
        to_b = [round(comp_w * 0.54, 1), round(comp_h * 0.48, 1)]

        cmds: List[Dict[str, Any]] = [
            # Additive / Screen Studio Spotlight Solid using "Light Only" (render=1) with pixel coordinates
            {
                "command": "layer.newSolid",
                "params": {"name": "EC_Studio_Spot", "color": "#000000", "width": comp_w, "height": comp_h},
            },
            {
                "command": "layer.setBlendMode",
                "params": {"layers": ["EC_Studio_Spot"], "mode": "Screen"},
            },
            {
                "command": "prop.set",
                "params": {"layer": "EC_Studio_Spot", "path": "transform/opacity", "value": spot_op},
            },
            {
                "command": "effect.apply",
                "params": {"effect": "ec.perspective.ccspotlight", "layers": ["EC_Studio_Spot"]},
            },
            {"command": "prop.set", "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/render", "value": 1}},
            {"command": "prop.set", "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/coneAngle", "value": 38.0}},
            {"command": "prop.set", "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/edgeSoftness", "value": 80.0}},
            {"command": "prop.set", "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/height", "value": 85.0}},
            {"command": "prop.set", "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/intensity", "value": 82.0}},
            {"command": "prop.set", "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/color", "value": rgba}},
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/from", "time": 0.0, "timeBase": "comp", "value": from_left},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/from", "time": duration * 0.5, "timeBase": "comp", "value": from_right},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/from", "time": duration, "timeBase": "comp", "value": from_end},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/to", "time": 0.0, "timeBase": "comp", "value": to_a},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Studio_Spot", "path": "effects/#1/to", "time": duration * 0.5, "timeBase": "comp", "value": to_b},
            },
            # Global Optical Adjustment Layer (calibrated wide vignette so headlines stay 100% pure white)
            {"command": "layer.newAdjustment", "params": {"name": "EC_Optical_Grade"}},
            {"command": "effect.apply", "params": {"effect": "ec.stylize.glow", "layers": ["EC_Optical_Grade"]}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#1/threshold", "value": th}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#1/radius", "value": 26.0}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#1/intensity", "value": gl_int}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#1/glowOperation", "value": 3}},
            {"command": "effect.apply", "params": {"effect": "ec.stylize.ccvignette", "layers": ["EC_Optical_Grade"]}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#2/amount", "value": vig}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#2/angleOfView", "value": 118.0}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#2/pinHighlights", "value": 80.0}},
        ]
        return cmds


class CameraDoFChoreographer:
    """
    Subagent 3: Couples optical Lens Bokeh (`ec.blur.cameralens`) & Directional/Radial Flight
    Blur to each slide's matched Entry/Exit trajectory while locking hold frames to 0 blur.
    """

    @staticmethod
    def build_camera_and_blur_commands(
        comp_w: int,
        comp_h: int,
        duration: float,
        entry_dir: str,
        exit_dir: str,
        is_light_surface: bool = False,
    ) -> List[Dict[str, Any]]:
        cx, cy = comp_w / 2.0, comp_h / 2.0
        enter_hold = min(1.05, duration * 0.14)
        exit_start = max(enter_hold + 1.0, duration - 1.0)
        entry_mode, entry_angle = FLIGHT_BLUR_MAP.get(entry_dir, ("directional", 90.0))
        exit_mode, exit_angle = FLIGHT_BLUR_MAP.get(exit_dir, ("directional", 90.0))

        # Disable synthetic specular bloom on bright paper plates so #F5F2EB never clips to white during blur
        spec_bright = 0.0 if is_light_surface else 14.0
        spec_thresh = 250.0 if is_light_surface else 235.0
        blur_entry = 2.6 if is_light_surface else 4.2
        blur_exit = 3.2 if is_light_surface else 5.2
        radial_zoom_mode = 0  # Standard (non-additive) preserves parchment & dark surface fidelity cleanly

        cmds: List[Dict[str, Any]] = [
            # Perspective entry sweep -> static 0-deg full-front readable hold -> exit departure
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Optical_Cam", "path": "transform/position", "time": 0.0, "timeBase": "comp", "value": [round(cx - 120.0, 1), round(cy - 40.0, 1), -1010.0]},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Optical_Cam", "path": "transform/position", "time": enter_hold, "timeBase": "comp", "value": [cx, cy, -1050.0]},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Optical_Cam", "path": "transform/position", "time": exit_start, "timeBase": "comp", "value": [cx, cy, -1050.0]},
            },
            {
                "command": "prop.addKey",
                "params": {"layer": "EC_Optical_Cam", "path": "transform/position", "time": duration, "timeBase": "comp", "value": [round(cx + 120.0, 1), round(cy + 30.0, 1), -1010.0]},
            },
            # Effect #3 on EC_Optical_Grade: Camera Lens Blur (Hexagonal Iris + Specular Bokeh)
            # Crisp 0.0px on hold frames [1.05..exit_start], gentle optical bokeh on entry/exit flight
            {"command": "effect.apply", "params": {"effect": "ec.blur.cameralens", "layers": ["EC_Optical_Grade"]}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/irisProperties/irisShape", "value": 3}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/highlight/specularBrightness", "value": spec_bright}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/highlight/specularThreshold", "value": spec_thresh}},
            {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/repeatEdge", "value": True}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/blurRadius", "time": 0.0, "timeBase": "comp", "value": blur_entry}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/blurRadius", "time": enter_hold, "timeBase": "comp", "value": 0.0}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/blurRadius", "time": exit_start, "timeBase": "comp", "value": 0.0}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#3/blurRadius", "time": duration, "timeBase": "comp", "value": blur_exit}},
            # Effect #4: Directional Kinetic Streak Blur (strictly entry/exit only, 0.0 on holds)
            {"command": "effect.apply", "params": {"effect": "ec.blur.directional", "layers": ["EC_Optical_Grade"]}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/direction", "time": 0.0, "timeBase": "comp", "value": entry_angle}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/direction", "time": enter_hold, "timeBase": "comp", "value": entry_angle}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/direction", "time": exit_start, "timeBase": "comp", "value": exit_angle}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/direction", "time": duration, "timeBase": "comp", "value": exit_angle}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/length", "time": 0.0, "timeBase": "comp", "value": 12.0 if entry_mode == "directional" else 0.0}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/length", "time": enter_hold, "timeBase": "comp", "value": 0.0}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/length", "time": exit_start, "timeBase": "comp", "value": 0.0}},
            {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#4/length", "time": duration, "timeBase": "comp", "value": 15.0 if exit_mode == "directional" else 0.0}},
        ]

        # Effect #5 if either flight uses Z-portal zoom: CC Radial Fast Blur
        if "radial_zoom" in (entry_mode, exit_mode):
            cmds.extend(
                [
                    {"command": "effect.apply", "params": {"effect": "ec.blur.ccradialfast", "layers": ["EC_Optical_Grade"]}},
                    {"command": "prop.set", "params": {"layer": "EC_Optical_Grade", "path": "effects/#5/zoom", "value": radial_zoom_mode}},
                    {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#5/amount", "time": 0.0, "timeBase": "comp", "value": 14.0 if entry_mode == "radial_zoom" else 0.0}},
                    {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#5/amount", "time": enter_hold, "timeBase": "comp", "value": 0.0}},
                    {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#5/amount", "time": exit_start, "timeBase": "comp", "value": 0.0}},
                    {"command": "prop.addKey", "params": {"layer": "EC_Optical_Grade", "path": "effects/#5/amount", "time": duration, "timeBase": "comp", "value": 18.0 if exit_mode == "radial_zoom" else 0.0}},
                ]
            )
        return cmds


class EffectCraftCompositorAgent:
    """
    Coordinates all 4 EffectCraft subagents to turn raw video beats or rendered WebGL/HTML
    carousel plates into GPU-accelerated optical VFX compositions + contact sheets.
    """

    def __init__(self, workspace_root: str = ".", use_gpu: bool = True):
        self.workspace = Path(workspace_root)
        self.bridge = EffectCraftBridge(workspace_root=str(self.workspace), use_gpu=use_gpu)
        self.linter = VisualSlopLinter()

    def build_carousel_frame_vfx_job(
        self,
        job_id: str,
        raw_plate_path: Path,
        duration: float = 8.0,
        sample_time: float = 4.15,
        entry_dir: str = "PAN_LEFT",
        exit_dir: str = "PAN_LEFT",
        spotlight_hex: str = "#38BDF8",
        is_light_surface: bool = False,
        out_png_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Subagent orchestration for a single high-res carousel plate at `sample_time`,
        rendering through EffectCraft GPU (`--gpu` Vulkan) and returning output metadata.
        """
        comp_name = f"Comp_{job_id}"
        cmds: List[Dict[str, Any]] = []
        cmds.extend(
            SceneDepthArchitect.build_stage_commands(
                comp_name=comp_name,
                width=1080,
                height=1350,
                duration=duration,
                fps=30,
                plate_image_path=raw_plate_path,
            )
        )
        cmds.extend(
            VFXLightingArtist.build_lighting_commands(
                comp_w=1080,
                comp_h=1350,
                duration=duration,
                spotlight_hex=spotlight_hex,
                is_light_surface=is_light_surface,
            )
        )
        cmds.extend(
            CameraDoFChoreographer.build_camera_and_blur_commands(
                comp_w=1080,
                comp_h=1350,
                duration=duration,
                entry_dir=entry_dir,
                exit_dir=exit_dir,
                is_light_surface=is_light_surface,
            )
        )

        ecproj_data = {
            "version": "1.3",
            "beat_id": job_id,
            "composition": {"name": comp_name, "width": 1080, "height": 1350, "fps": 30, "duration": duration},
            "cli_commands": cmds,
        }
        res = self.bridge.render_project(
            beat_id=job_id,
            ecproj_data=ecproj_data,
            execute_cli=True,
            render_mp4=False,
            preview_time_sec=sample_time,
        )
        if out_png_path and res.get("preview_png_path"):
            out_png_path = Path(out_png_path)
            out_png_path.parent.mkdir(parents=True, exist_ok=True)
            Path(res["preview_png_path"]).replace(out_png_path) if out_png_path != Path(res["preview_png_path"]) else None
            res["final_png_path"] = str(out_png_path)
        return res

    @staticmethod
    def _is_light_plate(image_path: Path) -> bool:
        """Deterministically classifies whether a slide surface is light architectural stone/paper vs dark studio."""
        try:
            with Image.open(image_path) as im:
                arr = np.asarray(im.convert("L").resize((64, 80)), dtype=np.float32)
                return float(np.median(arr)) > 135.0
        except Exception:
            return False

    def build_and_render_carousel_slide_vfx(
        self,
        carousel_id: str,
        slide_index: int,
        timed_plate_paths: List[Tuple[float, Path]],
        out_frames_dir: Path,
        duration: float = 8.0,
        entry_dir: str = "PAN_LEFT",
        exit_dir: str = "PAN_LEFT",
        spotlight_hex: str = "#38BDF8",
    ) -> Dict[str, Any]:
        """
        Subagent orchestration for a complete carousel slide across multiple timestamps
        in ONE GPU `.ecproj` composition: swaps plates crisply at time midpoints while driving
        continuous `EC_Optical_Cam` 2.5D motion, `EC_Studio_Spot` light sweep, `Glow`, `CC Vignette`,
        `Camera Lens Blur` iris bokeh, and directional/radial flight blur at entry/exit windows.
        """
        job_id = f"{carousel_id}_s{slide_index}_v4"
        comp_name = f"Comp_{job_id}"
        ordered = sorted(timed_plate_paths, key=lambda x: x[0])
        mid_plate = ordered[len(ordered) // 2][1]
        is_light = self._is_light_plate(mid_plate)

        cmds: List[Dict[str, Any]] = [
            {
                "command": "comp.new",
                "params": {"name": comp_name, "width": 1080, "height": 1350, "duration": duration, "frameRate": 30},
            },
            {"command": "layer.newNull", "params": {"name": "EC_Camera_Rig"}},
            {"command": "layer.setSwitch", "params": {"layers": ["EC_Camera_Rig"], "switch": "threeD", "value": True}},
        ]

        # Import timed plates trimmed to strictly non-overlapping frame-snapped [in, out] windows (100% solid opacity, 0 ghosting)
        for idx, (ts, p_path) in enumerate(ordered):
            resolved = str(p_path.resolve())
            lname = f"Plate_s{slide_index}_{idx}"
            win_start = 0.0 if idx == 0 else round(((ordered[idx - 1][0] + ts) / 2.0) * 30.0) / 30.0
            win_end = duration + 0.1 if idx == len(ordered) - 1 else round(((ts + ordered[idx + 1][0]) / 2.0) * 30.0) / 30.0
            cmds.extend(
                [
                    {"command": "file.import", "params": {"paths": [resolved], "addToComp": True}},
                    {"command": "layer.rename", "params": {"layer": p_path.name, "name": lname}},
                    {"command": "layer.setSwitch", "params": {"layers": [lname], "switch": "threeD", "value": True}},
                    {"command": "prop.set", "params": {"layer": lname, "path": "transform/position", "value": [540.0, 675.0, 0.0]}},
                    {"command": "prop.set", "params": {"layer": lname, "path": "transform/scale", "value": [101.5, 101.5, 100.0]}},
                    {"command": "layer.timing", "params": {"layers": [lname], "in": win_start, "out": win_end}},
                ]
            )

        cmds.extend(
            [
                {
                    "command": "layer.newCamera",
                    "params": {
                        "name": "EC_Optical_Cam",
                        "type": "twoNode",
                        "preset": "35mm",
                        "dof": False,
                        "position": [540.0, 675.0, -1040.0],
                        "poi": [540.0, 675.0, 0.0],
                    },
                },
            ]
        )

        cmds.extend(
            VFXLightingArtist.build_lighting_commands(
                comp_w=1080,
                comp_h=1350,
                duration=duration,
                spotlight_hex=spotlight_hex,
                is_light_surface=is_light,
            )
        )
        cmds.extend(
            CameraDoFChoreographer.build_camera_and_blur_commands(
                comp_w=1080,
                comp_h=1350,
                duration=duration,
                entry_dir=entry_dir,
                exit_dir=exit_dir,
                is_light_surface=is_light,
            )
        )

        ecproj_data = {
            "version": "1.3",
            "beat_id": job_id,
            "composition": {"name": comp_name, "width": 1080, "height": 1350, "fps": 30, "duration": duration},
            "cli_commands": cmds,
        }
        times = [t for t, _ in ordered]
        res = self.bridge.render_project(
            beat_id=job_id,
            ecproj_data=ecproj_data,
            execute_cli=True,
            render_mp4=False,
            render_times=times,
            frames_out_dir=out_frames_dir,
        )
        res["is_light_surface"] = is_light
        return res

    def enhance_video_clip(
        self,
        job_id: str,
        source_clip_path: Path,
        out_mp4_path: Path,
        width: int = 1080,
        height: int = 1920,
        duration: float = 4.0,
        fps: int = 30,
        entry_dir: str = "PAN_LEFT",
        exit_dir: str = "PAN_LEFT",
        spotlight_hex: str = "#38BDF8",
        is_light_surface: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Universal EffectCraft GPU VFX + 3D Camera + DoF enhancement pass for ANY workflow clip
        (Reels `9:16` cutaways, Split-Screen top plates, B-roll segments, or `16:9` longform inserts).
        """
        src = Path(source_clip_path).resolve()
        out_mp4 = Path(out_mp4_path).resolve()
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        if not self.bridge.cli_available or not src.is_file():
            return {"ok": False, "reason": "cli_or_source_missing", "mp4_path": str(src)}

        light_flag = (
            bool(is_light_surface)
            if is_light_surface is not None
            else (self._is_light_plate(src) if src.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else False)
        )
        comp_name = f"Comp_{job_id}"
        cmds: List[Dict[str, Any]] = []
        cmds.extend(
            SceneDepthArchitect.build_stage_commands(
                comp_name=comp_name,
                width=width,
                height=height,
                duration=duration,
                fps=fps,
                plate_image_path=src,
                fov_scale=102.0,
            )
        )
        cmds.extend(
            VFXLightingArtist.build_lighting_commands(
                comp_w=width,
                comp_h=height,
                duration=duration,
                spotlight_hex=spotlight_hex,
                is_light_surface=light_flag,
            )
        )
        cmds.extend(
            CameraDoFChoreographer.build_camera_and_blur_commands(
                comp_w=width,
                comp_h=height,
                duration=duration,
                entry_dir=entry_dir,
                exit_dir=exit_dir,
                is_light_surface=light_flag,
            )
        )
        ecproj_data = {
            "version": "1.3",
            "beat_id": job_id,
            "composition": {"name": comp_name, "width": width, "height": height, "fps": fps, "duration": duration},
            "cli_commands": cmds,
        }
        res = self.bridge.render_project(
            beat_id=job_id,
            ecproj_data=ecproj_data,
            execute_cli=True,
            render_mp4=True,
        )
        rendered_mp4 = res.get("mp4_path")
        if rendered_mp4 and Path(rendered_mp4).is_file():
            Path(rendered_mp4).replace(out_mp4)
            res["mp4_path"] = str(out_mp4)
            res["ok"] = True
        else:
            res["mp4_path"] = str(src)
            res["ok"] = False
        res["is_light_surface"] = light_flag
        return res

    def build_granular_continuous_world_carousel(
        self,
        job_id: str,
        world_bg_path: Path,
        world_center_xy: Tuple[float, float],
        slide_specs: List[Dict[str, Any]],
        out_dir: Path,
        comp_w: int = 1080,
        comp_h: int = 1350,
        slide_duration: float = 8.0,
        fps: int = 30,
        camera_hold_start: float = 1.05,
        camera_hold_end: float = 7.15,
        spotlight_hex: str = "#D9481E",
        render_slides: bool = True,
        render_showcase: bool = True,
    ) -> Dict[str, Any]:
        """
        True Multi-Layer Granular EffectCraft 3D World Compositor:
          1. Places an oversized continuous non-linear World Canvas at Z = +260 (extending
             across all stepped slide stations so dramatic 3D camera angles NEVER reveal empty black bars).
          2. Imports each slide's separated alpha assets (`ghost` Z=+115, `hero` Z=0,
             `cutout` Z=-35, `typo` Z=-80) on independent 3D layers with mathematically
             calibrated full-front scale compensation (`100 * (Z + 1050) / 1050`).
          3. Programs one continuous Two-Node 3D Camera across the entire N*8s board:
             - [0.00s -> 1.05s]: Dramatic 3D perspective angle showing real Z-parallax across layers
             - [1.05s -> 7.15s]: Locked FULL FRONT 0.0-deg readable hold (6.10s = 76% of each slide)
             - [7.15s -> 8.00s]: Dynamic banked flight toward the next station `(X_{k+1}, Y_{k+1})`
          4. Exports each 8s slide MP4 via `--start / --end` plus the unbroken showcase MP4 on GPU.
        """
        out_dir = Path(out_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        total_dur = float(len(slide_specs)) * float(slide_duration)
        comp_name = f"Comp_{job_id}_World"
        ec_zoom = 1050.0  # EffectCraft 35mm camera zoom on 1080x1350 comp

        def z_scale(z_val: float) -> float:
            return round(100.0 * (ec_zoom + float(z_val)) / ec_zoom, 4)

        cmds: List[Dict[str, Any]] = [
            {
                "command": "comp.new",
                "params": {
                    "name": comp_name,
                    "width": comp_w,
                    "height": comp_h,
                    "duration": total_dur,
                    "frameRate": fps,
                },
            }
        ]

        # 1. Continuous Non-Linear World Canvas Backing (Z = +260, 100% scale preserves 1:1 world alignment per station + real parallax)
        bg_resolved = str(Path(world_bg_path).resolve())
        bg_name = Path(world_bg_path).name
        bg_z = 260.0
        bg_s = 100.0
        cmds.extend(
            [
                {"command": "file.import", "params": {"paths": [bg_resolved], "addToComp": True}},
                {"command": "layer.setSwitch", "params": {"layers": [bg_name], "switch": "threeD", "value": True}},
                {"command": "layer.timing", "params": {"layers": [bg_name], "op": "moveInToStart"}},
                {"command": "layer.timing", "params": {"layers": [bg_name], "op": "moveOutToEnd"}},
                {"command": "prop.set", "params": {"layer": bg_name, "path": "transform/position", "value": [float(world_center_xy[0]), float(world_center_xy[1]), bg_z]}},
                {"command": "prop.set", "params": {"layer": bg_name, "path": "transform/scale", "value": [bg_s, bg_s, 100.0]}},
            ]
        )

        # 2. Granular Per-Slide Assets sorted Back -> Front (Z descending per slide)
        layer_idx_counter = 0
        for s_idx, spec in enumerate(slide_specs):
            t0 = round(s_idx * slide_duration, 3)
            t1 = round((s_idx + 1) * slide_duration, 3)
            cx, cy = float(spec["center_xy"][0]), float(spec["center_xy"][1])

            for lspec in spec.get("layers", []):
                lpath = Path(lspec["path"]).resolve()
                if not lpath.is_file():
                    raise FileNotFoundError(f"Granular layer asset missing: {lpath}")
                layer_idx_counter += 1
                unique_name = f"S{s_idx + 1}_{lspec.get('role', 'layer')}_{layer_idx_counter}"
                z_val = float(lspec.get("z", 0.0))
                ox, oy = lspec.get("offset_xy", (0.0, 0.0))
                mul = float(lspec.get("scale_mult", 1.0))
                comp_sc = round(z_scale(z_val) * mul, 4)
                is_video = lpath.suffix.lower() in {".mov", ".mp4", ".webm", ".mkv", ".avi"}

                cmds.extend(
                    [
                        {"command": "file.import", "params": {"paths": [str(lpath)], "addToComp": True}},
                        # Newly added layer sits at index 1 (#1) at import time
                        {"command": "layer.rename", "params": {"layer": "#1", "name": unique_name}},
                        {"command": "layer.setSwitch", "params": {"layers": [unique_name], "switch": "threeD", "value": True}},
                        {"command": "prop.set", "params": {"layer": unique_name, "path": "transform/position", "value": [round(cx + ox, 2), round(cy + oy, 2), z_val]}},
                        {"command": "prop.set", "params": {"layer": unique_name, "path": "transform/scale", "value": [comp_sc, comp_sc, 100.0]}},
                    ]
                )

                # Timing: videos start at exact slide t0; stills span whole board or active neighborhood cleanly
                if is_video:
                    cmds.append(
                        {
                            "command": "layer.timing",
                            "params": {"layers": [unique_name], "start": t0, "in": t0, "out": t1},
                        }
                    )
                else:
                    cmds.extend(
                        [
                            {"command": "layer.timing", "params": {"layers": [unique_name], "op": "moveInToStart"}},
                            {"command": "layer.timing", "params": {"layers": [unique_name], "op": "moveOutToEnd"}},
                        ]
                    )

                # Optional gentle ambient micro-float on hero cutout objects inside EffectCraft
                if lspec.get("float_cutout"):
                    y0 = round(cy + oy, 2)
                    cmds.extend(
                        [
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/position", "time": t0 + 1.1, "timeBase": "comp", "value": [round(cx + ox, 2), y0 + 6.0, z_val]}},
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/position", "time": t0 + 4.1, "timeBase": "comp", "value": [round(cx + ox, 2), y0 - 8.0, z_val]}},
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/position", "time": t0 + 7.1, "timeBase": "comp", "value": [round(cx + ox, 2), y0 + 6.0, z_val]}},
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/rotationY", "time": t0, "timeBase": "comp", "value": -12.0}},
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/rotationY", "time": t0 + camera_hold_start, "timeBase": "comp", "value": -4.0}},
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/rotationY", "time": t0 + 4.1, "timeBase": "comp", "value": 6.0}},
                            {"command": "prop.addKey", "params": {"layer": unique_name, "path": "transform/rotationY", "time": t0 + camera_hold_end, "timeBase": "comp", "value": -2.0}},
                        ]
                    )

        # 3. Unparented Two-Node 3D Camera (exact 1:1 math, 0 corner drift)
        p0x, p0y = float(slide_specs[0]["center_xy"][0]), float(slide_specs[0]["center_xy"][1])
        entry0 = slide_specs[0].get("entry_offset", (-290.0, -105.0, 95.0))
        cmds.append(
            {
                "command": "layer.newCamera",
                "params": {
                    "name": "EC_World_Cam",
                    "type": "twoNode",
                    "preset": "35mm",
                    "dof": False,
                    "position": [round(p0x + entry0[0], 1), round(p0y + entry0[1], 1), round(-ec_zoom + entry0[2], 1)],
                    "poi": [p0x, p0y, 0.0],
                },
            }
        )

        # Keyframe Trajectory: Angle Arrival -> 6.1s Locked Full-Front Hold -> Continuous Travel
        pos_keys_to_hold: List[float] = []
        for s_idx, spec in enumerate(slide_specs):
            t0 = round(s_idx * slide_duration, 3)
            cx, cy = float(spec["center_xy"][0]), float(spec["center_xy"][1])
            t_hold_in = round(t0 + camera_hold_start, 3)
            t_hold_out = round(t0 + camera_hold_end, 3)
            t_end = round((s_idx + 1) * slide_duration, 3)

            if s_idx == 0:
                cmds.extend(
                    [
                        {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/position", "time": 0.0, "timeBase": "comp", "value": [round(cx + entry0[0], 1), round(cy + entry0[1], 1), round(-ec_zoom + entry0[2], 1)]}},
                        {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/poi", "time": 0.0, "timeBase": "comp", "value": [round(cx + 22.0, 1), round(cy + 12.0, 1), 0.0]}},
                    ]
                )

            # Settle into locked 0-deg full front
            cmds.extend(
                [
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/position", "time": t_hold_in, "timeBase": "comp", "value": [cx, cy, -ec_zoom]}},
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/poi", "time": t_hold_in, "timeBase": "comp", "value": [cx, cy, 0.0]}},
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/position", "time": t_hold_out, "timeBase": "comp", "value": [cx, cy, -ec_zoom]}},
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/poi", "time": t_hold_out, "timeBase": "comp", "value": [cx, cy, 0.0]}},
                ]
            )
            pos_keys_to_hold.append(t_hold_in)

            # Boundary keyframe at t_end = (s_idx+1)*8.0s: continuous sweep toward next slide!
            if s_idx + 1 < len(slide_specs):
                nx, ny = float(slide_specs[s_idx + 1]["center_xy"][0]), float(slide_specs[s_idx + 1]["center_xy"][1])
                mid_x = round((cx + nx) * 0.5, 1)
                mid_y = round((cy + ny) * 0.5, 1)
                # Slight lateral orbital banking at midpoint -> next slide arrives angled from flight direction!
                bank_dx = float(slide_specs[s_idx + 1].get("mid_bank_dx", -110.0))
                bank_dy = float(slide_specs[s_idx + 1].get("mid_bank_dy", -65.0))
                cmds.extend(
                    [
                        {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/position", "time": t_end, "timeBase": "comp", "value": [round(mid_x + bank_dx, 1), round(mid_y + bank_dy, 1), round(-ec_zoom + 135.0, 1)]}},
                        {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/poi", "time": t_end, "timeBase": "comp", "value": [mid_x, mid_y, 0.0]}},
                    ]
                )
            else:
                exit_off = spec.get("exit_offset", (-260.0, -70.0, 95.0))
                cmds.extend(
                    [
                        {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/position", "time": t_end, "timeBase": "comp", "value": [round(cx + exit_off[0], 1), round(cy + exit_off[1], 1), round(-ec_zoom + exit_off[2], 1)]}},
                        {"command": "prop.addKey", "params": {"layer": "EC_World_Cam", "path": "transform/poi", "time": t_end, "timeBase": "comp", "value": [cx, cy, 0.0]}},
                    ]
                )

        # Lock interpolation strictly to linear/hold between t_hold_in and t_hold_out so holds never wobble
        for t_h in pos_keys_to_hold:
            for p_name in ("transform/position", "transform/poi"):
                cmds.extend(
                    [
                        {"command": "keys.select", "params": {"keys": [{"layer": "EC_World_Cam", "prop": p_name, "time": t_h}], "timeBase": "comp"}},
                        {"command": "keys.interpolation", "params": {"in": "bezier", "out": "hold"}},
                    ]
                )

        # 4. Subtle 2D Screen Adjustment Optical Effects (0.0 blur during EVERY full-front hold!)
        cmds.extend(
            [
                {"command": "layer.newAdjustment", "params": {"name": "EC_World_Grade"}},
                {"command": "layer.timing", "params": {"layers": ["EC_World_Grade"], "op": "moveInToStart"}},
                {"command": "layer.timing", "params": {"layers": ["EC_World_Grade"], "op": "moveOutToEnd"}},
                {"command": "effect.apply", "params": {"effect": "ec.stylize.ccvignette", "layers": ["EC_World_Grade"]}},
                {"command": "prop.set", "params": {"layer": "EC_World_Grade", "path": "effects/#1/amount", "value": 4.0}},
                {"command": "prop.set", "params": {"layer": "EC_World_Grade", "path": "effects/#1/angleOfView", "value": 122.0}},
                {"command": "effect.apply", "params": {"effect": "ec.blur.cameralens", "layers": ["EC_World_Grade"]}},
                {"command": "prop.set", "params": {"layer": "EC_World_Grade", "path": "effects/#2/irisProperties/irisShape", "value": 3}},
                {"command": "prop.set", "params": {"layer": "EC_World_Grade", "path": "effects/#2/repeatEdge", "value": True}},
            ]
        )
        for s_idx in range(len(slide_specs)):
            t0 = round(s_idx * slide_duration, 3)
            t_hold_in = round(t0 + camera_hold_start, 3)
            t_hold_out = round(t0 + camera_hold_end, 3)
            t_end = round((s_idx + 1) * slide_duration, 3)
            cmds.extend(
                [
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Grade", "path": "effects/#2/blurRadius", "time": t0, "timeBase": "comp", "value": 2.4}},
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Grade", "path": "effects/#2/blurRadius", "time": t_hold_in, "timeBase": "comp", "value": 0.0}},
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Grade", "path": "effects/#2/blurRadius", "time": t_hold_out, "timeBase": "comp", "value": 0.0}},
                    {"command": "prop.addKey", "params": {"layer": "EC_World_Grade", "path": "effects/#2/blurRadius", "time": t_end, "timeBase": "comp", "value": 2.8}},
                ]
            )

        # Save .ecproj cleanly via effectcraft-cli
        ecproj_path = self.bridge.output_dir / f"{job_id}_world.ecproj"
        if not self.bridge.cli_available:
            return {"ok": False, "reason": "cli_missing"}

        save_res = subprocess.run(
            [str(self.bridge.cli_path), "--empty", "--json", "run", "--commands", "-", "--save-as", str(ecproj_path)],
            input=json.dumps(cmds),
            text=True,
            capture_output=True,
            check=False,
        )
        if save_res.returncode != 0 or not ecproj_path.is_file():
            return {"ok": False, "reason": "save_failed", "stderr": save_res.stderr[:500]}

        gpu_flags = ["--gpu"] if self.bridge.use_gpu else []
        slide_mp4s: Dict[str, str] = {}
        if render_slides:
            for s_idx, spec in enumerate(slide_specs):
                sname = spec["name"]
                t0 = s_idx * slide_duration
                t1 = (s_idx + 1) * slide_duration
                clip_out = out_dir / f"raw_{sname}.mp4"
                r_proc = subprocess.run(
                    [
                        str(self.bridge.cli_path),
                        "--project",
                        str(ecproj_path),
                        *gpu_flags,
                        "render",
                        "--comp",
                        comp_name,
                        "--format",
                        "h264",
                        "--fps",
                        str(fps),
                        "--start",
                        f"{t0:.3f}",
                        "--end",
                        f"{t1:.3f}",
                        "--out",
                        str(clip_out),
                    ],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                if r_proc.returncode != 0 or not clip_out.is_file():
                    return {"ok": False, "reason": f"slide_render_failed:{sname}", "stderr": r_proc.stderr[:500]}
                slide_mp4s[sname] = str(clip_out)

        showcase_mp4 = ""
        if render_showcase:
            sc_out = out_dir / f"raw_{job_id}_full_showcase.mp4"
            sc_proc = subprocess.run(
                [
                    str(self.bridge.cli_path),
                    "--project",
                    str(ecproj_path),
                    *gpu_flags,
                    "render",
                    "--comp",
                    comp_name,
                    "--format",
                    "h264",
                    "--fps",
                    str(fps),
                    "--start",
                    "0",
                    "--end",
                    f"{total_dur:.3f}",
                    "--out",
                    str(sc_out),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            if sc_proc.returncode == 0 and sc_out.is_file():
                showcase_mp4 = str(sc_out)

        return {
            "ok": True,
            "ecproj_path": str(ecproj_path),
            "slide_mp4s": slide_mp4s,
            "showcase_mp4": showcase_mp4,
        }

    @staticmethod
    def build_v3_vs_v4_comparison(
        v3_sheet_path: Path,
        v4_sheet_path: Path,
        out_compare_path: Path,
        label_left: str = "PREVIEWS v3 (WebGL/Canvas)",
        label_right: str = "PREVIEWS v4 (EffectCraft GPU VFX + DoF)",
    ) -> Path:
        """Creates a crisp side-by-side contact sheet comparison image for visual inspection."""
        with Image.open(v3_sheet_path) as im3, Image.open(v4_sheet_path) as im4:
            a3 = im3.convert("RGB")
            a4 = im4.convert("RGB")
            tw, th = a3.size
            if a4.size != (tw, th):
                a4 = a4.resize((tw, th), Image.Resampling.LANCZOS)
            header_h = 54
            gap = 20
            board = Image.new("RGB", (tw * 2 + gap, th + header_h), (14, 17, 23))
            board.paste(a3, (0, header_h))
            board.paste(a4, (tw + gap, header_h))
            draw = ImageDraw.Draw(board)
            draw.text((24, 18), label_left, fill=(180, 194, 214))
            draw.text((tw + gap + 24, 18), label_right, fill=(96, 210, 255))
            out_compare_path.parent.mkdir(parents=True, exist_ok=True)
            board.save(str(out_compare_path), quality=92)
        return out_compare_path

    @staticmethod
    def build_ffmpeg_contact_sheet(
        ordered_frame_paths: List[Path],
        out_sheet_path: Path,
        cols: int = 6,
        cell_w: int = 270,
        cell_h: int = 338,
    ) -> Path:
        """Assembles `rows x cols` contact sheet matching v3 dimensions (`1620x1690`)."""
        out_sheet_path.parent.mkdir(parents=True, exist_ok=True)
        args = ["ffmpeg", "-y", "-loglevel", "error"]
        for p in ordered_frame_paths:
            args.extend(["-i", str(p)])
        scaled = ";".join(f"[{k}:v]scale={cell_w}:{cell_h}[v{k}]" for k in range(len(ordered_frame_paths)))
        inputs_concat = "".join(f"[v{k}]" for k in range(len(ordered_frame_paths)))
        layout = "|".join(f"{(k % cols) * cell_w}_{(k // cols) * cell_h}" for k in range(len(ordered_frame_paths)))
        args.extend(
            [
                "-filter_complex",
                f"{scaled};{inputs_concat}xstack=inputs={len(ordered_frame_paths)}:layout={layout}[o]",
                "-map",
                "[o]",
                "-q:v",
                "3",
                str(out_sheet_path),
            ]
        )
        subprocess.run(args, check=True)
        return out_sheet_path
