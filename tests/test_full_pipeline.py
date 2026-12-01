"""
End-to-End Integration Test for the Entire 3-Phase Content Pipeline:
Phase 1 (Intelligence Brief) -> Phase 2 (Skeletal Script & HITL Approval) -> Phase 3 (Media Assembly & Timeline)
"""

from pathlib import Path
from src.scripting.skeletal_builder import build_skeletal_script
from src.scripting.hitl_checkpoint import HITLCheckpointManager
from src.production.timeline_builder import MediaTimelineBuilder


def test_full_pipeline_handoff(tmp_path):
    """Test seamless data flow from Phase 1 intelligence output through Phase 2 script to Phase 3 timeline."""
    scripts_dir = tmp_path / "scripts"
    timelines_dir = tmp_path / "timelines"
    exports_dir = tmp_path / "exports"

    # Simulated Phase 1 Strategist & Quant Output
    phase1_intelligence = {
        "topic": "The Hidden Costs of Caribbean Solar Installations",
        "niche": "Renewable Energy (Caribbean & Island Perspective)",
        "outlier_score": 4.8,
        "primary_framework": "NEGATIVE_FRAMING",
        "top_friction": "High upfront import tariffs and inverter salt corrosion",
        "audience_questions": [
            "Why is my electric bill still $300 after installing solar panels?",
            "How do inverters survive Caribbean salt air?"
        ]
    }

    # Execute Phase 2: Skeletal Scripting
    script_result = build_skeletal_script(
        topic=phase1_intelligence["topic"],
        niche=phase1_intelligence["niche"],
        preferred_archetype=phase1_intelligence["primary_framework"],
        audience_questions=phase1_intelligence["audience_questions"],
        output_dir=str(scripts_dir)
    )

    assert script_result["status"] == "SUCCESS"
    assert script_result["document_status"] == "DRAFT"
    script_file = script_result["local_file_path"]
    assert Path(script_file).exists()

    # Execute Phase 2 HITL Checkpoint: Creator Reviews and Approves
    hitl = HITLCheckpointManager(scripts_dir=str(scripts_dir))
    app_res = hitl.update_script_status(script_file, "APPROVED")
    assert app_res["new_status"] == "APPROVED"

    # Simulate Creator uploading raw footage and setting READY_FOR_ASSEMBLY
    raw_take = tmp_path / "talking_head_take1.mov"
    raw_take.write_text("raw footage content")
    ready_res = hitl.update_script_status(script_file, "READY_FOR_ASSEMBLY", raw_footage_paths=[str(raw_take)])
    assert ready_res["new_status"] == "READY_FOR_ASSEMBLY"
    assert ready_res["ready_for_phase_3"]

    # Execute Phase 3: Media Assembly & Timeline Generation
    timeline_builder = MediaTimelineBuilder(
        output_dir=str(timelines_dir),
        exports_dir=str(exports_dir)
    )
    timeline = timeline_builder.build_timeline(
        script_payload=script_result,
        aspect_ratio="9:16",
        raw_footage_path=str(raw_take)
    )

    assert timeline["status"] == "READY_FOR_RENDER"
    assert timeline["aspect_ratio"] == "9:16"
    assert Path(timeline["local_timeline_json"]).exists()
    assert timeline["target_export_file"].endswith(".mp4")
    assert "NEGATIVE_FRAMING" in timeline["target_export_file"]
