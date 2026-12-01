"""
Unit tests for Phase 3: Media Assembly & Production.
Tests Voiceover failover synthesis, Envato asset search & mock catalog,
multimodal asset evaluation thresholding, and multitrack timeline generation.
"""

import pytest
from pathlib import Path
from src.production.voiceover import VoiceoverSynthesizer
from src.production.envato_client import EnvatoClient
from src.production.asset_evaluator import AssetEvaluator
from src.production.timeline_builder import MediaTimelineBuilder


def test_voiceover_offline_fallback(tmp_path):
    """Test voiceover synthesis using offline fallback when external keys are not provided."""
    synth = VoiceoverSynthesizer(output_dir=str(tmp_path / "audio"))
    res = synth.synthesize(
        text="Stop buying solar batteries before you check their temperature rating.",
        filename_prefix="test_hook"
    )
    assert res["status"] == "SUCCESS"
    assert res["provider"] in ["OFFLINE_FALLBACK", "GCP_TEXT_TO_SPEECH", "ELEVENLABS"]
    assert Path(res["audio_file_path"]).exists()
    assert res["word_count"] > 5
    assert res["estimated_duration_sec"] > 0


def test_envato_catalog_search():
    """Test searching Envato catalog for stock footage and SFX."""
    client = EnvatoClient()

    # Search Stock Video
    videos = client.search_assets("solar panels", category="stock-video", limit=2)
    assert len(videos) > 0
    assert "title" in videos[0]
    assert "preview_url" in videos[0]

    # Search Audio SFX
    audio = client.search_assets("whoosh transition", category="audio", limit=2)
    assert len(audio) > 0
    assert "whoosh" in audio[0]["title"].lower() or "sfx" in audio[0].get("category", "").lower()


def test_asset_evaluator_scoring():
    """Verify multimodal Quality & Style Verification Pass formulas and thresholds."""
    evaluator = AssetEvaluator()

    mock_good_asset = {
        "id": "asset_101",
        "title": "Solar Panels on Tropical Villa Roof",
        "tags": ["solar", "caribbean", "tropical", "roof"],
        "resolution": "3840x2160",
        "fps": 30,
        "duration_sec": 8.0,
        "aesthetic_attributes": {"lighting": "bright_sunlight"}
    }

    eval_good = evaluator.evaluate_asset(
        asset=mock_good_asset,
        script_context="Solar panels installed on an island roof in the Caribbean"
    )

    assert eval_good["asset_id"] == "asset_101"
    assert eval_good["combined_score"] >= 0.78
    assert eval_good["status"] == "APPROVED"
    assert eval_good["is_approved"]

    # Low-relevance asset
    mock_bad_asset = {
        "id": "asset_999",
        "title": "Snowboarding in the Swiss Alps Winter",
        "tags": ["snow", "winter", "ski", "cold"],
        "resolution": "640x480",
        "fps": 24,
        "duration_sec": 30.0,
        "aesthetic_attributes": {"lighting": "dark"}
    }

    eval_bad = evaluator.evaluate_asset(
        asset=mock_bad_asset,
        script_context="Solar panels installed on an island roof in the Caribbean"
    )

    assert eval_bad["combined_score"] < 0.78 or not eval_bad["is_approved"]
    assert eval_bad["status"] == "REJECTED"


def test_media_timeline_builder(tmp_path):
    """Test assembling the composite multitrack timeline and Remotion caption layout."""
    builder = MediaTimelineBuilder(
        output_dir=str(tmp_path / "timelines"),
        exports_dir=str(tmp_path / "exports")
    )

    script_payload = {
        "topic": "Solar Battery Thermal Runaway",
        "niche": "Renewable Energy (Caribbean)",
        "target_duration_sec": 60,
        "hook_matrix": {
            "archetype": "NEGATIVE_FRAMING",
            "layers": {
                "verbal_hook": {"script_line": "Stop installing lithium batteries without cooling."},
                "written_hook": {"overlay_text": "DON'T INSTALL THIS WRONG ⚠️"}
            }
        },
        "body_points": [
            {"timestamp": "0:05 - 0:20", "talking_point": "Ambient island heat degrades cells quickly."},
            {"timestamp": "0:20 - 0:40", "talking_point": "Use LFP chemistry instead of NMC."},
            {"timestamp": "0:40 - 0:60", "talking_point": "Check cooling ventilation clearances."}
        ]
    }

    timeline = builder.build_timeline(script_payload=script_payload, aspect_ratio="9:16")

    assert timeline["status"] == "READY_FOR_RENDER"
    assert timeline["aspect_ratio"] == "9:16"
    assert timeline["dimensions"] == {"width": 1080, "height": 1920}
    assert Path(timeline["local_timeline_json"]).exists()
    assert len(timeline["multitrack_composition"]) >= 6

    # Verify Remotion captions spec
    caption_spec = timeline["remotion_specification"]
    assert caption_spec["remotion_component"] == "KineticCaptionsVertical"
    assert len(caption_spec["word_cues"]) > 5
