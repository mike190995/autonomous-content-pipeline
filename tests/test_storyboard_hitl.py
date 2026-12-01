"""
Unit tests for Pre-Render Storyboard Checkpoint & HITL Gatekeeper.
Validates keyframe extraction, contact sheet assembly, HTML review gallery generation,
and strict rendering gate enforcement.
"""

import pytest
import json
from pathlib import Path
from PIL import Image

from src.production.storyboard_generator import StoryboardGenerator, format_timestamp
from src.production.pre_render_checkpoint import PreRenderCheckpointManager, PreRenderGateError


@pytest.fixture
def temp_output_dir(tmp_path):
    out = tmp_path / "storyboards"
    out.mkdir(parents=True, exist_ok=True)
    return out


def test_timestamp_formatting():
    """Verify timestamp formatting to MM:SS.cc"""
    assert format_timestamp(0.0) == "00:00.00"
    assert format_timestamp(4.25) == "00:04.25"
    assert format_timestamp(65.5) == "01:05.50"


def test_storyboard_generator_from_edl(temp_output_dir):
    """Verify storyboard generation from a raw EDL list."""
    gen = StoryboardGenerator(output_root=str(temp_output_dir))

    sample_edl = [
        ("non_existent_clip_1.mp4", 0.0, 3.5, "non_existent_clip_1.mp4", 0.0, 3.5, "A_ROLL_WIDE", "Cold hook verbal delivery"),
        ("non_existent_clip_2.mp4", 3.5, 7.0, "non_existent_clip_2.mp4", 3.5, 7.0, "A_ROLL_PUNCH", "First major shock metric"),
        {
            "clip": "non_existent_clip_3.mp4",
            "in_sec": 7.0,
            "out_sec": 12.0,
            "layout": "SPLIT_SCREEN",
            "label": "Telemetry diagram comparison",
            "sfx": ["sfx_whoosh.wav", "sfx_pop.wav"]
        }
    ]

    manifest = gen.generate_storyboard(
        project_name="Test_EDL_Project",
        edl_or_timeline=sample_edl,
        canvas_size=(360, 640)
    )

    assert manifest["project_name"] == "Test_EDL_Project"
    assert manifest["total_shots"] == 3
    assert manifest["status"] == "STORYBOARD_PENDING_APPROVAL"

    # Verify contact sheet exists and is a valid image
    contact_sheet_path = Path(manifest["contact_sheet"])
    assert contact_sheet_path.is_file()
    with Image.open(contact_sheet_path) as img:
        assert img.size[0] > 100
        assert img.size[1] > 100

    # Verify HTML gallery exists and contains shot elements
    html_path = Path(manifest["html_gallery"])
    assert html_path.is_file()
    html_content = html_path.read_text(encoding="utf-8")
    assert "PRE-RENDER STORYBOARD CHECKPOINT" in html_content
    assert "Cold hook verbal delivery" in html_content
    assert "A_ROLL_PUNCH" in html_content

    # Verify Markdown summary
    md_path = Path(manifest["markdown_summary"])
    assert md_path.is_file()
    assert "STORYBOARD_PENDING_APPROVAL" in md_path.read_text(encoding="utf-8")


def test_storyboard_generator_from_timeline_dict(temp_output_dir):
    """Verify storyboard generation from a TimelineBuilder JSON dictionary."""
    gen = StoryboardGenerator(output_root=str(temp_output_dir))

    sample_timeline = {
        "status": "READY_FOR_RENDER",
        "production_id": "prod_solar_test",
        "project_name": "Solar Battery Breakdown",
        "duration_sec": 12.0,
        "multitrack_composition": [
            {
                "track_id": 1,
                "type": "video_base",
                "name": "A-Roll",
                "source": "missing_base.mp4",
                "start_sec": 0.0,
                "duration_sec": 12.0
            },
            {
                "track_id": 2,
                "type": "video_broll",
                "name": "B-Roll Cutaway",
                "source": "missing_broll.mp4",
                "start_sec": 4.0,
                "duration_sec": 4.0
            },
            {
                "track_id": 3,
                "type": "overlay_alpha",
                "name": "Telemetry Badge",
                "source": "missing_overlay.webm",
                "start_sec": 8.0,
                "duration_sec": 3.0
            },
            {
                "track_id": 7,
                "type": "audio_sfx",
                "name": "sfx_whoosh.wav",
                "start_sec": 4.0
            }
        ]
    }

    manifest = gen.generate_storyboard(
        project_name="Solar_Battery_Breakdown",
        edl_or_timeline=sample_timeline,
        canvas_size=(360, 640)
    )

    assert manifest["total_shots"] >= 3
    assert Path(manifest["contact_sheet"]).is_file()
    assert Path(manifest["html_gallery"]).is_file()


def test_pre_render_gatekeeper_lifecycle(temp_output_dir):
    """Verify checkpoint gate prevents rendering until explicitly approved by human."""
    mgr = PreRenderCheckpointManager(output_root=str(temp_output_dir))
    project_id = "Client_Promo_Video"

    sample_edl = [
        ("clip_a.mp4", 0.0, 4.0, "clip_a.mp4", 0.0, 4.0, "A_ROLL_WIDE", "Barber shop monologue"),
        ("clip_b.mp4", 4.0, 8.0, "clip_b.mp4", 4.0, 8.0, "A_ROLL_PUNCH", "Guyana expansion line")
    ]

    # 1. Initiate checkpoint
    mgr.initiate_checkpoint(project_id=project_id, edl_or_timeline=sample_edl)

    status = mgr.get_checkpoint_status(project_id)
    assert status["status"] == "STORYBOARD_PENDING_APPROVAL"
    assert status["can_render"] is False

    # 2. Hard Gate: Attempting to render must raise PreRenderGateError
    with pytest.raises(PreRenderGateError) as exc_info:
        mgr.verify_can_render(project_id)
    assert "PRE-RENDER GATE ENFORCED" in str(exc_info.value)

    # 3. Revision Request
    rev = mgr.request_revisions(project_id, feedback_notes="Make font size larger on shot 2", requested_by="Director")
    assert rev["status"] == "REVISION_REQUESTED"
    assert rev["can_render"] is False

    with pytest.raises(PreRenderGateError):
        mgr.verify_can_render(project_id)

    # 4. Human Approval
    app = mgr.approve_storyboard(project_id, approved_by="Director", notes="Checked fonts, looks clean!")
    assert app["status"] == "STORYBOARD_APPROVED"
    assert app["can_render"] is True

    # 5. Gate now unlocks successfully
    assert mgr.verify_can_render(project_id) is True

    # Status check confirms approval
    status_final = mgr.get_checkpoint_status(project_id)
    assert status_final["status"] == "STORYBOARD_APPROVED"
    assert status_final["can_render"] is True
