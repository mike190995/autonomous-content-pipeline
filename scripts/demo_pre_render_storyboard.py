"""
Demonstration runner for Pre-Render Storyboard HITL Checkpoint & MotionBridge.
Generates real keyframe extracts from existing footage, overlays Motion Studio graphics,
and compiles the interactive HTML Storyboard and Contact Sheet.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.production.motion_bridge import MotionBridge
from src.production.pre_render_checkpoint import PreRenderCheckpointManager



def main():
    print(">>> 1. Initializing Motion Studio Bridge & Pre-Render Checkpoint...")
    bridge = MotionBridge()
    checkpoint_mgr = PreRenderCheckpointManager()

    # Build a Level 4 Explainer Telemetry Overlay
    print(">>> 2. Building Level 4 Telemetry Rate Card Overlay...")
    gfx = bridge.build_explainer_overlay(
        project_name="The_400_Dollar_AC_Trap",
        title="PEAK SURCHARGE PENALTY",
        value="$480/MO",
        subtitle="Utility rate tariff for continuous day running",
        accent_color="#FF3B30",
        duration_sec=4.0
    )
    print(f"    Compiled GFX: {gfx['html_source']}")

    # Formulate EDL using real footage
    footage_dir = Path("data/input/raw_footage/the_400_dollar_ac_trap")
    clip_05 = footage_dir / "CAM_20260922170042_0005_D.MP4"
    clip_06 = footage_dir / "CAM_20260922170123_0006_D.MP4"
    clip_07 = footage_dir / "CAM_20260922170213_0007_D.MP4"

    edl = [
        {
            "clip": str(clip_05) if clip_05.exists() else None,
            "in_sec": 1.2,
            "out_sec": 5.0,
            "layout": "A_ROLL_WIDE",
            "label": "Hook: Running your AC during daytime is costing you a fortune.",
            "graphic": None,
            "sfx": ["sfx_whoosh.wav"]
        },
        {
            "clip": str(clip_05) if clip_05.exists() else None,
            "in_sec": 5.0,
            "out_sec": 9.5,
            "layout": "A_ROLL_PUNCH",
            "label": "Punch: Most island homeowners get hit with the tariff surcharge.",
            "graphic": gfx["clip_alpha"],
            "sfx": ["sfx_pop.wav"]
        },
        {
            "clip": str(clip_06) if clip_06.exists() else None,
            "in_sec": 2.0,
            "out_sec": 7.0,
            "layout": "SPLIT_SCREEN",
            "label": "Explainer: Solar Direct DC eliminates the inverter conversion loss.",
            "graphic": None,
            "sfx": ["sfx_whoosh.wav"]
        },
        {
            "clip": str(clip_07) if clip_07.exists() else None,
            "in_sec": 1.5,
            "out_sec": 6.0,
            "layout": "PIP_EXPLAINER",
            "label": "Closing: Take back control before the next rate hike cycle.",
            "graphic": None,
            "sfx": ["sfx_subbass.wav"]
        }
    ]

    print(">>> 3. Initiating Pre-Render Checkpoint & Generating Storyboard...")
    manifest = checkpoint_mgr.initiate_checkpoint(
        project_id="The_400_Dollar_AC_Trap",
        edl_or_timeline=edl,
        canvas_size=(1080, 1920)
    )

    print(">>> Checkpoint Complete!")
    print(f"    Status: {manifest['status']}")
    print(f"    Total Shots: {manifest['total_shots']}")
    print(f"    Contact Sheet: {manifest['contact_sheet']}")
    print(f"    Interactive HTML: {manifest['html_gallery']}")
    print(f"    Markdown Summary: {manifest['markdown_summary']}")


if __name__ == "__main__":
    main()
