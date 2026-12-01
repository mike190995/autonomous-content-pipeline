"""
Unit tests for PaperEditSelector.
Validates countdown/false-start stripping, acoustic lead-in boundaries,
delivery cadence scoring, beat-by-beat take selection, EDL manifest compilation,
and real raw transcript ingestion.
"""

import json
import pytest
from pathlib import Path
from src.production.paper_edit_selector import PaperEditSelector


@pytest.fixture
def selector(tmp_path):
    return PaperEditSelector(output_dir=tmp_path / "paper_edits")


def test_strip_countdown_and_trim_boundaries(selector):
    """Verify that leading countdown '3, 2, 1' is cleanly stripped with acoustic anticipation."""
    words = [
        {"word": "3,", "start": 1.48, "end": 2.16, "probability": 0.50},
        {"word": "2,", "start": 2.16, "end": 2.84, "probability": 0.85},
        {"word": "1.", "start": 3.76, "end": 3.96, "probability": 0.99},
        {"word": "If", "start": 4.54, "end": 5.08, "probability": 0.92},
        {"word": "you", "start": 5.08, "end": 5.20, "probability": 0.95},
        {"word": "check", "start": 5.20, "end": 5.60, "probability": 0.90},
        {"word": "solar.", "start": 5.60, "end": 6.10, "probability": 0.94}
    ]

    cleaned_words, in_sec, out_sec = selector.strip_countdown_and_trim_boundaries(words)

    assert len(cleaned_words) == 4
    assert cleaned_words[0]["word"] == "If"
    # in_sec should be 4.54 - 0.09 = 4.45s
    assert in_sec == pytest.approx(4.45, 0.01)
    # out_sec should be 6.10 + 0.03 = 6.13s
    assert out_sec == pytest.approx(6.13, 0.01)


def test_compute_delivery_metrics(selector):
    """Verify WPM, pacing scores, hesitation detection, and false start penalties."""
    # Good delivery: ~150 WPM, no hesitations
    good_words = [
        {"word": f"word{i}", "start": i * 0.4, "end": (i * 0.4) + 0.35, "probability": 0.95}
        for i in range(10)
    ]
    good_metrics = selector.compute_delivery_metrics(good_words, in_sec=0.0, out_sec=4.0)
    assert good_metrics["wpm"] == 150.0
    assert good_metrics["pacing_score"] == 1.0
    assert good_metrics["hesitations_detected"] == 0
    assert good_metrics["false_start"] is False
    assert good_metrics["take_score"] > 80.0

    # Stumble take: large hesitation (>0.65s) and repeated start words
    stumble_words = [
        {"word": "if", "start": 0.0, "end": 0.3, "probability": 0.8},
        {"word": "you", "start": 0.3, "end": 0.5, "probability": 0.8},
        {"word": "if", "start": 1.5, "end": 1.8, "probability": 0.8},  # 1.0s hesitation gap!
        {"word": "you", "start": 1.8, "end": 2.0, "probability": 0.8},
        {"word": "check", "start": 2.0, "end": 2.3, "probability": 0.8}
    ]
    stumble_metrics = selector.compute_delivery_metrics(stumble_words, in_sec=0.0, out_sec=2.3)
    assert stumble_metrics["hesitations_detected"] >= 1
    assert stumble_metrics["false_start"] is True
    assert stumble_metrics["take_score"] < good_metrics["take_score"]


def test_select_best_takes_for_beats(selector):
    """Verify candidate take ranking and winning selection per beat."""
    candidates = [
        # Hook Beat - Take 1 (Low score: sluggish & hesitation)
        {
            "clip_name": "CAM_0005.MP4",
            "take_id": "take_1",
            "target_beat": "hook",
            "cleaned_text": "If you check... electric bill.",
            "in_sec": 4.5,
            "out_sec": 9.5,
            "duration_sec": 5.0,
            "wpm": 110.0,
            "mean_confidence": 0.82,
            "hesitations_detected": 1,
            "false_start": False,
            "take_score": 62.0
        },
        # Hook Beat - Take 2 (Winner: crisp cadence 160 WPM, 92 score)
        {
            "clip_name": "CAM_0005.MP4",
            "take_id": "take_2",
            "target_beat": "hook",
            "cleaned_text": "If you check your electric bill in the Caribbean, 70% goes to one machine.",
            "in_sec": 12.0,
            "out_sec": 16.5,
            "duration_sec": 4.5,
            "wpm": 160.0,
            "mean_confidence": 0.95,
            "hesitations_detected": 0,
            "false_start": False,
            "take_score": 92.5
        }
    ]

    res = selector.select_best_takes_for_beats(candidates, required_beats=["hook"])
    assert res["beats_evaluated"] == 1
    hook_selection = res["selection_by_beat"]["hook"]
    assert hook_selection["selected"]["take_id"] == "take_2"
    assert hook_selection["selected"]["selection_status"] == "SELECTED"
    assert len(hook_selection["alternatives"]) == 1
    assert hook_selection["alternatives"][0]["take_id"] == "take_1"
    assert "Lower score" in hook_selection["alternatives"][0]["rationale"]


def test_generate_edl_manifest(selector):
    """Verify EDL manifest adheres to Rule 5 layout cycling and SFX cues."""
    selected_takes = [
        {
            "clip_name": "CAM_0005.MP4",
            "target_beat": "hook",
            "in_sec": 4.5,
            "out_sec": 8.5,
            "cleaned_text": "Check your electric bill."
        },
        {
            "clip_name": "CAM_0006.MP4",
            "target_beat": "punch",
            "in_sec": 1.0,
            "out_sec": 5.0,
            "cleaned_text": "70% goes to your air conditioner."
        }
    ]

    manifest = selector.generate_edl_manifest(
        project_id="Solar_AC_Test",
        selected_takes=selected_takes,
        niche="Renewable_Energy",
        hook_type="NEGATIVE_FRAMING"
    )

    assert manifest["project_id"] == "Solar_AC_Test"
    assert manifest["hitl_gate_enforced"] is True
    assert len(manifest["segments"]) == 2
    assert manifest["segments"][0]["layout"] == "A_ROLL_WIDE"
    assert manifest["segments"][1]["layout"] == "A_ROLL_PUNCH"
    assert "sfx_whoosh.wav" in manifest["segments"][0]["sfx"]
    assert "sfx_pop.wav" in manifest["segments"][1]["sfx"]


def test_generate_paper_edit_report(selector):
    """Verify markdown report generation."""
    evaluation = {
        "beats_evaluated": 1,
        "selection_by_beat": {
            "hook": {
                "selected": {
                    "clip_name": "CAM_0005.MP4",
                    "take_id": "take_2",
                    "target_beat": "hook",
                    "in_sec": 4.5,
                    "out_sec": 8.5,
                    "duration_sec": 4.0,
                    "wpm": 155.0,
                    "take_score": 91.2,
                    "mean_confidence": 0.94,
                    "cleaned_text": "Electric bill reality check.",
                    "rationale": "Highest scoring delivery"
                },
                "alternatives": []
            }
        }
    }

    report_path = selector.generate_paper_edit_report("Solar_Test", evaluation)
    assert report_path.is_file()
    content = report_path.read_text(encoding="utf-8")
    assert "[AI PAPER EDIT REPORT] Solar_Test" in content
    assert "Electric bill reality check" in content
    assert "91.2/100" in content


def test_real_raw_takes_transcripts_ingestion(selector):
    """Test evaluating real footage takes from the repo's actual raw transcripts."""
    raw_json_path = Path("data/output/audio/raw_takes_transcripts.json")
    if not raw_json_path.exists():
        pytest.skip("raw_takes_transcripts.json not found")

    with open(raw_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Ingest CAM_20260922170042_0005_D
    take_data = data["CAM_20260922170042_0005_D"]
    all_words = []
    for seg in take_data["segments"]:
        all_words.extend(seg.get("words", []))

    eval_result = selector.evaluate_take(
        clip_name="CAM_20260922170042_0005_D.MP4",
        take_id="take_01",
        words=all_words,
        text=take_data["full_text"],
        target_beat="hook"
    )

    # Countdown words ('3, 2, 1.') must have been cleanly removed
    assert not eval_result["cleaned_text"].startswith("3, 2, 1.")
    assert eval_result["in_sec"] >= 4.0  # Dialogue actually starts around ~4.45s
    assert eval_result["take_score"] > 50.0
    assert eval_result["wpm"] > 100.0
