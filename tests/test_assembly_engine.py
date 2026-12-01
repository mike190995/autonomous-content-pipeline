"""
Unit tests for DeclarativeAssemblyEngine.
Validates manifest validation, storyboard generation, HITL gate blocking,
approval unblocking, and conforming MP4 export naming conventions.
"""

import pytest
from pathlib import Path
from src.production.engine import DeclarativeAssemblyEngine
from src.production.pre_render_checkpoint import PreRenderGateError


@pytest.fixture
def test_engine(tmp_path):
    return DeclarativeAssemblyEngine(
        workspace_root=tmp_path,
        exports_dir=tmp_path / "exports",
        scratch_dir=tmp_path / "scratch"
    )


@pytest.fixture
def valid_manifest():
    return {
        "project_id": "Solar_Inverter_Fail",
        "niche": "Renewable_Energy",
        "hook_type": "BOLD_CLAIM",
        "target_resolution": [1080, 1920],
        "hitl_gate_enforced": True,
        "segments": [
            {
                "clip": None,
                "in_sec": 0.0,
                "out_sec": 3.5,
                "layout": "A_ROLL_WIDE",
                "label": "Hook: Inverter failures are 90% preventable.",
                "graphic": None,
                "sfx": ["sfx_whoosh.wav"]
            },
            {
                "clip": None,
                "in_sec": 3.5,
                "out_sec": 7.0,
                "layout": "A_ROLL_PUNCH",
                "label": "Punch: The heat sinks are improperly rated for tropical ambient air.",
                "graphic": None,
                "sfx": ["sfx_pop.wav"]
            }
        ],
        "audio": {
            "master_dialogue": None,
            "background_music": None
        }
    }


def test_manifest_validation(test_engine):
    """Test validation of manifest structure."""
    # Valid manifest
    is_valid, errors = test_engine.validate_manifest({
        "project_id": "Valid_Project",
        "segments": [{"in_sec": 0.0, "out_sec": 2.0}]
    })
    assert is_valid is True
    assert len(errors) == 0

    # Missing project_id
    is_valid, errors = test_engine.validate_manifest({
        "segments": [{"in_sec": 0.0, "out_sec": 2.0}]
    })
    assert is_valid is False
    assert any("project_id" in err for err in errors)

    # Inverted timecode window
    is_valid, errors = test_engine.validate_manifest({
        "project_id": "Bad_Times",
        "segments": [{"in_sec": 5.0, "out_sec": 2.0}]
    })
    assert is_valid is False
    assert any("invalid time window" in err for err in errors)


def test_storyboard_generation(test_engine, valid_manifest):
    """Verify engine generates pre-render storyboard."""
    sb_res = test_engine.generate_storyboard(valid_manifest)
    assert sb_res["status"] == "STORYBOARD_PENDING_APPROVAL"
    assert Path(sb_res["html_gallery"]).is_file()
    assert Path(sb_res["contact_sheet"]).is_file()


def test_hitl_gate_blocks_assembly_when_pending(test_engine, valid_manifest):
    """Verify engine blocks render if storyboard is not yet approved."""
    test_engine.generate_storyboard(valid_manifest)

    # Attempt to render without approval must raise PreRenderGateError
    with pytest.raises(PreRenderGateError) as exc_info:
        test_engine.assemble(valid_manifest)

    assert "PRE-RENDER GATE ENFORCED" in str(exc_info.value)



def test_hitl_gate_allows_assembly_when_approved(test_engine, valid_manifest):
    """Verify approving storyboard unlocks rendering."""
    test_engine.generate_storyboard(valid_manifest)
    test_engine.checkpoint_mgr.approve_storyboard(valid_manifest["project_id"], approved_by="Director")

    # Now assemble should succeed
    res = test_engine.assemble(valid_manifest)
    assert res["status"] == "ASSEMBLY_COMPLETE"
    assert Path(res["export_path"]).is_file()
    assert "_Renewable_Energy_BOLD_CLAIM_APPROVED.mp4" in res["export_filename"]


def test_dry_run_assembly(test_engine, valid_manifest):
    """Verify dry-run mode returns execution plan without rendering."""
    res = test_engine.assemble(valid_manifest, dry_run=True)
    assert res["status"] == "DRY_RUN_SUCCESS"
    assert res["total_segments"] == 2
    assert res["resolution"] == "1080x1920"
