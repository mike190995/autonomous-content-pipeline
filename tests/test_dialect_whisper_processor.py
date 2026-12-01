"""
Unit tests for Dialect-Aware Whisper Post-Processor and HITL Transcript Checkpoint.
Validates:
- Phonetic hallucination detection & vernacular phrase matching
- Dual candidate generation (Vernacular Dialect vs Standard English)
- Proportionate acoustic timestamp preservation during word substitution
- Cinema-grade ASS kinetic subtitle generation
- Integration with Storyboard Checkpoint Manager & HTML gallery
"""

import json
from pathlib import Path
import pytest

from src.production.dialect_whisper_processor import DialectWhisperProcessor
from src.production.storyboard_generator import StoryboardGenerator
from src.production.pre_render_checkpoint import PreRenderCheckpointManager


@pytest.fixture
def sample_words():
    """Mock transcript words with acoustic timestamps."""
    return [
        {"word": "If", "start": 4.45, "end": 4.80, "probability": 0.95},
        {"word": "you", "start": 4.80, "end": 5.00, "probability": 0.98},
        {"word": "check", "start": 5.00, "end": 5.30, "probability": 0.99},
        {"word": "Bellini", "start": 5.35, "end": 5.80, "probability": 0.62},
        {"word": "Caribbean", "start": 5.82, "end": 6.30, "probability": 0.70},
        {"word": "there's", "start": 6.35, "end": 6.60, "probability": 0.90},
        {"word": "more", "start": 6.60, "end": 6.85, "probability": 0.92},
        {"word": "entry", "start": 6.85, "end": 7.10, "probability": 0.88},
        {"word": "on", "start": 7.10, "end": 7.30, "probability": 0.95},
        {"word": "Jarra", "start": 7.30, "end": 7.70, "probability": 0.55},
        {"word": "Salmon", "start": 7.70, "end": 8.10, "probability": 0.50},
    ]


def test_dialect_lexicon_detection(sample_words):
    """Test identifying phonetic slips and dialect tokens."""
    processor = DialectWhisperProcessor()
    full_text = "If you check Bellini Caribbean there's more entry on Jarra Salmon"

    res = processor.analyze_take_transcript(
        clip_name="CAM_0005.MP4",
        take_id="take_01",
        words=sample_words,
        full_text=full_text
    )

    assert res["total_candidates"] >= 2
    cand_ids = [c["lexicon_id"] for c in res["candidates"]]
    assert "bill_caribbean" in cand_ids
    assert "jarra_salmon" in cand_ids

    # Verify candidate options
    bill_cand = next(c for c in res["candidates"] if c["lexicon_id"] == "bill_caribbean")
    assert bill_cand["vernacular_option"] == "bill in d' Caribbean"
    assert bill_cand["standard_option"] == "electric bill in the Caribbean"
    assert bill_cand["category"] == "PHONETIC_SLIP"


def test_timestamp_preservation_on_resolution(sample_words):
    """Test that resolving words preserves the acoustic time span proportionally."""
    processor = DialectWhisperProcessor()
    candidates = [
        {
            "id": "c1",
            "matched_raw": "Bellini Caribbean",
            "vernacular_option": "bill in d' Caribbean",
            "standard_option": "electric bill in the Caribbean",
            "selected_option": "STANDARD"  # 5 words replacing 2 words
        }
    ]

    # Original time window for "Bellini Caribbean": 5.35s to 6.30s (0.95s total)
    orig_start = 5.35
    orig_end = 6.30
    orig_dur = orig_end - orig_start

    updated = processor.apply_resolutions_to_words(sample_words, candidates, default_preference="STANDARD")

    # Replaced 2 words with 5 words
    assert len(updated) == len(sample_words) - 2 + 5

    # Check words from replacement
    rep_words = [w for w in updated if w["word"].lower() in ["electric", "bill", "in", "the", "caribbean"]]
    assert len(rep_words) == 5

    # First word starts at orig_start, last word ends at orig_end
    assert pytest.approx(rep_words[0]["start"], abs=0.05) == orig_start
    assert pytest.approx(rep_words[-1]["end"], abs=0.05) == orig_end


def test_vernacular_vs_standard_selection(sample_words):
    """Test switching between Vernacular Dialect and Standard English preference."""
    processor = DialectWhisperProcessor()
    candidates = [
        {
            "id": "c1",
            "matched_raw": "Bellini Caribbean",
            "vernacular_option": "bill in d' Caribbean",
            "standard_option": "electric bill in the Caribbean",
            "selected_option": "VERNACULAR"
        }
    ]

    updated_vernacular = processor.apply_resolutions_to_words(sample_words, candidates)
    vernacular_text = " ".join(w["word"] for w in updated_vernacular)
    assert "bill in d' Caribbean" in vernacular_text

    # Now standard
    candidates[0]["selected_option"] = "STANDARD"
    updated_standard = processor.apply_resolutions_to_words(sample_words, candidates)
    standard_text = " ".join(w["word"] for w in updated_standard)
    assert "electric bill in the Caribbean" in standard_text


def test_generate_kinetic_ass_subtitles(sample_words, tmp_path):
    """Test ASS subtitle generation conforming to Rule 5 safe-zone and acoustic lead-in."""
    processor = DialectWhisperProcessor()
    out_ass = tmp_path / "test_captions.ass"

    res_path = processor.generate_kinetic_ass_subtitles(
        words=sample_words,
        output_path=out_ass,
        lead_in_ms=-90.0
    )

    assert res_path.exists()
    content = res_path.read_text(encoding="utf-8")

    assert "[Script Info]" in content
    assert "ScaledBorderAndShadow: yes" in content
    assert "PlayResX: 1080" in content
    assert "PlayResY: 1920" in content
    assert "KineticSub" in content
    assert "Dialogue: 0," in content
    # Word highlight tag verification
    assert r"{\c&H0015CCFA&}" in content


def test_storyboard_hitl_transcript_integration(tmp_path):
    """Test that Storyboard Checkpoint Manager renders the transcript inspector."""
    generator = StoryboardGenerator(output_root=str(tmp_path))

    edl = [
        {
            "shot_index": 1,
            "in_sec": 0.0,
            "out_sec": 5.0,
            "layout": "A_ROLL_WIDE",
            "dialogue": "If you check Bellini Caribbean"
        }
    ]

    transcript_review = {
        "candidates": [
            {
                "id": "cand_1",
                "matched_raw": "Bellini Caribbean",
                "vernacular_option": "bill in d' Caribbean",
                "standard_option": "electric bill in the Caribbean",
                "category": "PHONETIC_SLIP",
                "start_sec": 4.54,
                "end_sec": 6.20
            }
        ]
    }

    manifest = generator.generate_storyboard(
        project_name="Dialect_Test_Project",
        edl_or_timeline=edl,
        transcript_review=transcript_review
    )

    html_file = Path(manifest["html_gallery"])
    assert html_file.exists()
    html_content = html_file.read_text(encoding="utf-8")

    # Verify interactive transcript review UI in HTML
    assert "Interactive Transcript & Dialect Review" in html_content
    assert "Bellini Caribbean" in html_content
    assert "bill in d&#39; Caribbean" in html_content or "bill in d' Caribbean" in html_content
    assert "electric bill in the Caribbean" in html_content
    assert "dialect-select" in html_content

    # Verify markdown audit table
    md_file = Path(manifest["markdown_summary"])
    assert md_file.exists()
    md_content = md_file.read_text(encoding="utf-8")
    assert "## 2. Interactive Transcript & Dialect Review Audit" in md_content
    assert "Bellini Caribbean" in md_content


def test_real_raw_takes_transcript_dialect_analysis():
    """Test analyzing real footage dataset from 'The $400 AC Trap'."""
    transcripts_path = Path("data/output/audio/raw_takes_transcripts.json")
    if not transcripts_path.exists():
        pytest.skip("raw_takes_transcripts.json not found")

    with open(transcripts_path, "r", encoding="utf-8") as f:
        raw_takes = json.load(f)

    processor = DialectWhisperProcessor()
    total_detected = 0

    for clip_name, take_data in raw_takes.items():
        words = []
        for seg in take_data.get("segments", []):
            words.extend(seg.get("words", []))

        analysis = processor.analyze_take_transcript(
            clip_name=clip_name,
            take_id=clip_name,
            words=words,
            full_text=take_data.get("full_text", "")
        )
        total_detected += analysis["total_candidates"]

    # We know the real raw takes contain at least Bellini Caribbean, Nicaribian, telenia, TNT, train it out, solar easy
    assert total_detected >= 5


def test_user_custom_idiom_crappaud_smoke():
    """Test user custom translation for idioms like 'Crappaud smoke yuh pipe!'."""
    processor = DialectWhisperProcessor()
    
    # Speaker said: "if you do that, crap out smoke your pipe right there"
    test_words = [
        {"word": "if", "start": 1.0, "end": 1.2, "probability": 0.99},
        {"word": "you", "start": 1.2, "end": 1.4, "probability": 0.99},
        {"word": "do", "start": 1.4, "end": 1.6, "probability": 0.99},
        {"word": "that", "start": 1.6, "end": 1.9, "probability": 0.99},
        {"word": "crap", "start": 2.0, "end": 2.3, "probability": 0.95},
        {"word": "out", "start": 2.3, "end": 2.5, "probability": 0.90},
        {"word": "smoke", "start": 2.5, "end": 2.8, "probability": 0.98},
        {"word": "your", "start": 2.8, "end": 3.0, "probability": 0.98},
        {"word": "pipe", "start": 3.0, "end": 3.4, "probability": 0.99},
        {"word": "right", "start": 3.5, "end": 3.7, "probability": 0.99},
        {"word": "there", "start": 3.7, "end": 4.0, "probability": 0.99},
    ]

    # 1. Automatic detection from built-in idiom lexicon
    analysis = processor.analyze_take_transcript(
        clip_name="test_take",
        take_id="t1",
        words=test_words,
        full_text="if you do that crap out smoke your pipe right there"
    )
    assert analysis["total_candidates"] >= 1
    cand = analysis["candidates"][0]
    assert cand["category"] == "IDIOM"
    assert cand["vernacular_option"] == "crappaud smoke yuh pipe"

    # 2. User inputs their own custom interpretation: "you'll find yourself in serious trouble"
    cand["selected_option"] = "CUSTOM"
    cand["custom_override"] = "you'll find yourself in trouble"

    updated = processor.apply_resolutions_to_words(test_words, [cand])
    full_sentence = " ".join(w["word"] for w in updated)
    assert "you'll find yourself in trouble" in full_sentence

    # Check acoustic timeline lock: span was 2.0s to 3.4s (1.4s duration)
    rep_tokens = [w for w in updated if w["word"] in ["you'll", "find", "yourself", "in", "trouble"]]
    assert len(rep_tokens) == 5
    assert pytest.approx(rep_tokens[0]["start"], abs=0.05) == 2.0
    assert pytest.approx(rep_tokens[-1]["end"], abs=0.05) == 3.4


def test_user_arbitrary_phrase_override():
    """Test user providing arbitrary phrase overrides without prior lexicon definition."""
    processor = DialectWhisperProcessor()
    test_words = [
        {"word": "listen", "start": 0.0, "end": 0.4, "probability": 0.99},
        {"word": "crappaud", "start": 0.5, "end": 0.8, "probability": 0.95},
        {"word": "smoke", "start": 0.8, "end": 1.1, "probability": 0.98},
        {"word": "yuh", "start": 1.1, "end": 1.3, "probability": 0.98},
        {"word": "pipe", "start": 1.3, "end": 1.7, "probability": 0.99},
        {"word": "now", "start": 1.8, "end": 2.1, "probability": 0.99},
    ]

    custom_overrides = {
        "crappaud smoke yuh pipe": "yuh in real trouble"
    }

    updated = processor.apply_resolutions_to_words(
        words=test_words,
        custom_phrase_overrides=custom_overrides
    )

    result_text = " ".join(w["word"] for w in updated)
    assert "yuh in real trouble" in result_text
    rep_tokens = [w for w in updated if w["word"] in ["yuh", "in", "real", "trouble"]]
    assert len(rep_tokens) == 4
    # Must preserve span 0.5s to 1.7s
    assert pytest.approx(rep_tokens[0]["start"], abs=0.05) == 0.5
    assert pytest.approx(rep_tokens[-1]["end"], abs=0.05) == 1.7

