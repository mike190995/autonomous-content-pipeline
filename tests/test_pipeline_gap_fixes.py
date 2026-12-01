"""
Comprehensive Verification Suite for Content Pipeline Gap Remediations (v2.5).

Covers all 6 remediated pipeline gaps:
  1. Style Deconstructor & Canonical Style Spec v2 JSONs (`docs/styles/` + `CreativeDirector.load_style_spec`)
  2. Stage 1 Materiality Preprocessor (`CutoutPreprocessor` alpha + `#F4EFE6` cardstock rim + MD5 cache)
  3. Trini Whisper Biasing & `-80ms` Audio-Locked Beat Choreography (`DialectWhisperProcessor` + `_beats.json`)
  4. Multi-Gate `VisualSlopLinter` v2.5 (`audit_script`, `audit_generated_code`, `audit_ecproj`, Playwright `audit_layout_geometry`)
  5. 2.5D `EffectCraftBridge` (including headless `effectcraft-cli.exe` render) & Style-Bound `AudioGenerationBridge`
  6. Phase 3 Tier 3A / Tier 3B Routing & Faceless Karaoke Subtitle Suppression
"""

import json
import wave
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from src.audit.visual_slop_linter import VisualSlopError, VisualSlopLinter
from src.production.audio_generation_bridge import AudioGenerationBridge
from src.production.creative_director import CreativeDirector, CreativeDirectorAgent
from src.production.dialect_whisper_processor import (
    TRINI_BIAS_PROMPT,
    DialectWhisperProcessor,
    TriniWhisperProcessor,
)
from src.production.effectcraft_bridge import EffectCraftBridge
from src.production.materiality_preprocessor import CutoutPreprocessor
from src.production.multi_source_asset_router import MultiSourceAssetRouter
from src.production.timeline_builder import MediaTimelineBuilder
from src.scripting.skeletal_builder import build_production_script


# ---------------------------------------------------------------------------
# 1. Style Spec v2 Library & System Prompt Injection
# ---------------------------------------------------------------------------
def test_canonical_style_specs_and_prompt_binding():
    director = CreativeDirector()
    styles = director.list_available_styles()
    expected = {
        "breaking_breach_ui",
        "paper_cutout_2_5d",
        "split_authority_walkthrough",
        "live_action_showdown",
        "vox_investigative",
        "kurzgesagt_ecosystem",
        "magnates_docu_parallax",
        "dan_koe_whiteboard",
    }
    assert expected.issubset(set(styles))

    spec_a2 = director.load_style_spec("paper_cutout_2_5d")
    assert spec_a2["archetype"] == "A2"
    assert spec_a2["palette"]["background_hex"].startswith("#")
    assert spec_a2["motion_grammar"].get("frame_step_fps") == 12

    prompt = director.build_system_prompt_with_style("A2", spec_a2)
    assert spec_a2["palette"]["background_hex"] in prompt
    assert "Maximum 2 visible text elements" in prompt
    assert "STRICTLY BANNED" in prompt


# ---------------------------------------------------------------------------
# 2. Stage 1 Materiality Preprocessor (Alpha Cutout + #F4EFE6 Rim + Cache)
# ---------------------------------------------------------------------------
def test_cutout_preprocessor_die_cut_border_and_cache(tmp_path: Path):
    raw_img_path = tmp_path / "studio_subject.png"
    img = Image.new("RGB", (320, 320), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse((90, 90, 230, 230), fill=(25, 65, 190))
    img.save(raw_img_path)

    pre = CutoutPreprocessor(cache_dir=str(tmp_path / "cutouts_cache"))
    out_1 = Path(pre.process_asset(raw_img_path, role="HERO_CUTOUT", archetype="A2", add_paper_border=True, border_px=10))
    assert out_1.exists()

    processed = Image.open(out_1)
    assert processed.mode == "RGBA"
    arr = np.asarray(processed)
    # Outer corners must be completely transparent
    assert arr[2, 2, 3] == 0
    # Center of subject must be opaque
    cx, cy = processed.width // 2, processed.height // 2
    assert arr[cy, cx, 3] == 255
    # Verify warm cardstock #F4EFE6 (244, 239, 230) rim pixels exist around the silhouette
    rim_mask = (
        (np.abs(arr[:, :, 0].astype(int) - 244) <= 6)
        & (np.abs(arr[:, :, 1].astype(int) - 239) <= 6)
        & (np.abs(arr[:, :, 2].astype(int) - 230) <= 6)
        & (arr[:, :, 3] > 200)
    )
    assert int(np.sum(rim_mask)) > 150

    # Second call must hit MD5 cache deterministically
    mtime_1 = out_1.stat().st_mtime_ns
    out_2 = Path(pre.process_asset(raw_img_path, role="HERO_CUTOUT", archetype="A2", add_paper_border=True, border_px=10))
    assert out_2 == out_1
    assert out_2.stat().st_mtime_ns == mtime_1

    # Archival window treatment for A5
    archival = Path(pre.process_asset(raw_img_path, role="ARCHIVAL_WINDOW", archetype="A5"))
    assert archival.exists()
    assert Image.open(archival).mode == "RGBA"


# ---------------------------------------------------------------------------
# 3. Trini Whisper Biasing & Audio-Locked Beat Blueprints
# ---------------------------------------------------------------------------
def test_trini_whisper_bias_and_minus_80ms_trigger(tmp_path: Path):
    assert TriniWhisperProcessor is DialectWhisperProcessor
    assert "T&TEC" in TRINI_BIAS_PROMPT
    assert "Port of Spain" in TRINI_BIAS_PROMPT

    proc = TriniWhisperProcessor()
    cleaned = proc._apply_dialect_post_processing("T and TEC raise de current bill in Trinidad.")
    assert "T&TEC" in cleaned

    mock_words = [
        {"word": "Nobody", "start": 0.10, "end": 0.45},
        {"word": "checks", "start": 0.46, "end": 0.82},
        {"word": "the", "start": 0.83, "end": 0.98},
        {"word": "inverter", "start": 1.50, "end": 2.05},
    ]
    trigger = proc.get_visual_trigger_timestamp(mock_words, stress_word="inverter", visual_lead_ms=80)
    assert trigger == pytest.approx(1.42, abs=0.005)

    # Verify Phase 2 script builder emits companion `_beats.json` passing Gate 0 audit
    script_res = build_production_script(
        topic="Why Solar Inverters Fail in Salt Air",
        niche="Renewable Energy (Caribbean Perspective)",
        target_duration_sec=30,
        preferred_visual_archetype="A2_TACTILE_METAPHOR_CANVAS",
        output_dir=str(tmp_path),
    )
    beats_json = Path(script_res["beats_json_path"])
    assert beats_json.exists()
    beats_payload = json.loads(beats_json.read_text(encoding="utf-8"))
    beats_list = beats_payload if isinstance(beats_payload, list) else beats_payload["beats"]
    assert len(beats_list) >= 3
    for beat in beats_list:
        assert beat.get("vocal_stress_word")
        assert beat["visuals"]["karaoke_subtitle_bar"] is False

    linter = VisualSlopLinter()
    passed, errors = linter.audit_script(beats_json.read_text(encoding="utf-8"))
    assert passed, f"Generated _beats.json failed slop audit: {errors}"


# ---------------------------------------------------------------------------
# 4. VisualSlopLinter v2.5 Multi-Gate Audit (Script, Code, ECProj, Playwright)
# ---------------------------------------------------------------------------
def test_visual_slop_linter_v25_all_gates(tmp_path: Path):
    linter = VisualSlopLinter()

    # Gate 0: Script Audit
    ok_script, errs = linter.audit_script("Look at your T&TEC bill closely. Notice that standby line item?")
    assert ok_script and not errs

    bad_script, bad_errs = linter.audit_script("SCENE 01 // HOOK: In today's fast-paced world, let's dive in!")
    assert not bad_script
    assert any("BANNED_AI_CLICHE" in e for e in bad_errs)
    assert any("BANNED_SCENE_COUNTER" in e or "BANNED_DOUBLE_SLASH_HEADER" in e for e in bad_errs)

    # Gate 1A: Generated Code Audit (JS comments safe; stick-figure SVG + DOM card stack + faceless bar caught)
    clean_js = """
    // Standard JS single-line comment must NOT trigger double-slash header error
    const title = "The Hidden Grid Bottleneck";
    function renderStage() { return `<div class="stage-node"><h1>${title}</h1></div>`; }
    """
    ok_code, code_errs = linter.audit_generated_code(clean_js, archetype="A1")
    assert ok_code, f"False positive on JS comment: {code_errs}"

    slop_html = """
    <div class="card">One</div>
    <div class="card">Two</div>
    <div class="card">Three</div>
    <div class="karaoke-bar">Bottom subtitles</div>
    <svg width="200" height="200">
      <circle cx="100" cy="40" r="20" />
      <rect x="80" y="65" width="40" height="70" />
      <ellipse cx="100" cy="160" rx="30" ry="12" />
    </svg>
    """
    ok_slop, slop_errs = linter.audit_generated_code(slop_html, archetype="A1")
    assert not ok_slop
    assert any("BANNED_DOM_CARD_STACK" in e for e in slop_errs)
    assert any("BANNED_FACELESS_SUBTITLE_BAR" in e for e in slop_errs)
    assert any("BANNED_RAW_SVG_STICK_FIGURE" in e for e in slop_errs)

    # Gate 1B: EffectCraft .ecproj Audit
    bad_ecproj = {
        "composition": {
            "layers": [
                {"type": "text", "name": "t1", "textData": {"content": "METRIC // 01"}},
                {"type": "text", "name": "t2", "textData": {"content": "Sub"}},
                {"type": "text", "name": "t3", "textData": {"content": "Extra Stuffing"}},
                {"type": "shape", "name": "Card Rectangle 1", "kind": "rounded"},
                {"type": "shape", "name": "Card Rectangle 2", "kind": "rounded"},
                {"type": "shape", "name": "Card Rectangle 3", "kind": "rounded"},
            ]
        }
    }
    ok_ec, ec_errs = linter.audit_ecproj(bad_ecproj, max_text_layers=2)
    assert not ok_ec
    assert any("ECPROJ_DOUBLE_SLASH" in e for e in ec_errs)
    assert any("ECPROJ_TEXT_OVERLOAD" in e for e in ec_errs)
    assert any("ECPROJ_STACKED_RECT_SHAPES" in e for e in ec_errs)

    # Gate 2: Headless Playwright Rendered Layout Geometry Gate
    clean_stage_html = tmp_path / "clean_stage.html"
    clean_stage_html.write_text(
        """<!DOCTYPE html>
        <html><body style="margin:0;width:1080px;height:1920px;background:#0D1117;color:#fff;position:relative;overflow:hidden;">
          <h1 style="position:absolute;left:90px;top:160px;width:900px;margin:0;font-size:64px;">Clean Stage Headline</h1>
          <div class="stage-node" style="position:absolute;left:140px;top:520px;width:800px;height:600px;background:#161B22;">
            <p style="margin:40px;font-size:36px;">Nested child inside stage-node (must not self-collide)</p>
          </div>
        </body></html>""",
        encoding="utf-8",
    )
    geo_ok, geo_errs = linter.audit_layout_geometry(clean_stage_html)
    assert geo_ok, f"Clean stage HTML failed geometry audit: {geo_errs}"

    broken_stage_html = tmp_path / "broken_stage.html"
    broken_stage_html.write_text(
        """<!DOCTYPE html>
        <html><body style="margin:0;width:1080px;height:1920px;position:relative;">
          <h1 style="position:absolute;left:100px;top:200px;width:700px;height:140px;margin:0;">Headline Alpha</h1>
          <h2 style="position:absolute;left:120px;top:230px;width:700px;height:140px;margin:0;">Colliding Headline Beta</h2>
          <div class="action-pill" style="position:absolute;left:920px;top:500px;width:320px;height:80px;">Clipped Right</div>
        </body></html>""",
        encoding="utf-8",
    )
    bad_geo_ok, bad_geo_errs = linter.audit_layout_geometry(broken_stage_html)
    assert not bad_geo_ok
    assert any("AABB_COLLISION" in e for e in bad_geo_errs)
    assert any("VIEWPORT_CLIP" in e for e in bad_geo_errs)


# ---------------------------------------------------------------------------
# 5. EffectCraft 2.5D Bridge & Style-Bound AudioGenerationBridge
# ---------------------------------------------------------------------------
def test_effectcraft_bridge_and_audio_generation_bridge(tmp_path: Path):
    director = CreativeDirector()
    spec_a2 = director.load_style_spec("paper_cutout_2_5d")

    ec_bridge = EffectCraftBridge(workspace_root=str(tmp_path))
    beat = {
        "beat_id": "beat_01_iniesta",
        "duration_sec": 4.0,
        "visual_trigger_time": 0.92,
        "visuals": {
            "editorial_headline": "Vision Before The Pass",
            "data_callout": "0.18s Scan",
        },
    }
    ecproj = ec_bridge.build_2_5d_composition(beat, spec_a2, assets={})
    assert ecproj["stepped_12fps"] is True
    ok_ec, ec_errs = VisualSlopLinter().audit_ecproj(ecproj)
    assert ok_ec, f"Generated 2.5D ecproj failed slop audit: {ec_errs}"

    # Execute render (runs real portable effectcraft-cli.exe if installed on machine!)
    render_res = ec_bridge.render_project("beat_01_iniesta", ecproj, execute_cli=True, preview_time_sec=0.92)
    assert Path(render_res["manifest_json_path"]).exists()
    if ec_bridge.cli_available:
        assert render_res["ecproj_path"] is not None and Path(render_res["ecproj_path"]).exists()
        assert render_res["preview_png_path"] is not None and Path(render_res["preview_png_path"]).exists()

    # AudioGenerationBridge: banned_audio scrubbing + 48kHz stereo WAV generation
    audio_bridge = AudioGenerationBridge(workspace_root=str(tmp_path))
    noisy_beat = {
        "archetype": "A2",
        "motion_grammar": {"transformation": "cardstock pop with cyberpunk synth and laser zap"},
    }
    prompts = audio_bridge.compose_audio_prompt(noisy_beat, spec_a2)
    assert "cyberpunk synth" not in prompts["sfx_prompt"].lower()
    assert "laser zap" not in prompts["sfx_prompt"].lower()

    sfx_wav = audio_bridge.generate_sfx("cardstock_reveal", spec_a2, beat_duration=0.8, archetype="A2")
    bgm_wav = audio_bridge.generate_music_stem("warm_pizzicato", spec_a2, duration_sec=2.0, archetype="A2")
    assert sfx_wav.exists() and bgm_wav.exists()

    with wave.open(str(sfx_wav), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 2
        assert wf.getnframes() > 10000


# ---------------------------------------------------------------------------
# 6. End-to-End Phase 3 Routing & Faceless Karaoke Subtitle Suppression
# ---------------------------------------------------------------------------
def test_phase3_tier_routing_and_faceless_subtitle_suppression(tmp_path: Path):
    director = CreativeDirectorAgent(workspace_root=str(tmp_path))
    # Point styles_dir to canonical repo docs/styles
    director.styles_dir = Path("docs/styles").resolve()

    beats_file = tmp_path / "sample_beats.json"
    beats_payload = {
        "archetype": "A2",
        "beats": [
            {
                "beat_id": "beat_01",
                "archetype": "A2",
                "duration_sec": 3.8,
                "vocal_stress_word": "shadow",
                "spoken_line": "Every physical cutout casts a real contact shadow.",
                "visuals": {
                    "editorial_headline": "Tactile Depth Over Flat Cards",
                    "data_callout": "12 FPS Step",
                    "karaoke_subtitle_bar": False,
                },
                "motion_grammar": {
                    "transition_in": "spring_pop",
                    "camera_rig": "z_dolly_in",
                    "transformation": "Cutout rises from paper stage",
                },
            },
            {
                "beat_id": "beat_02",
                "archetype": "A1",
                "duration_sec": 4.2,
                "vocal_stress_word": "latency",
                "spoken_line": "Watch latency drop to twelve milliseconds.",
                "visuals": {
                    "editorial_headline": "Zero Wrapper Latency",
                    "data_callout": "12 ms",
                    "karaoke_subtitle_bar": False,
                },
            },
        ],
    }
    beats_file.write_text(json.dumps(beats_payload, indent=2), encoding="utf-8")

    words = [
        {"word": "real", "start": 0.60, "end": 0.85},
        {"word": "shadow.", "start": 1.20, "end": 1.65},
        {"word": "Watch", "start": 3.90, "end": 4.10},
        {"word": "latency", "start": 4.50, "end": 4.95},
    ]

    routed_manifest = director.execute_phase3_routing(
        beats_file,
        style_name="paper_cutout_2_5d",
        word_timestamps=words,
        execute_renders=False,
    )
    assert routed_manifest["status"] == "PHASE3_ROUTED"
    assert routed_manifest["routed_beats"][0]["tier"] == "TIER_3A_EFFECTCRAFT_2_5D"
    assert routed_manifest["routed_beats"][0]["visual_trigger_time"] == pytest.approx(1.12, abs=0.005)
    assert routed_manifest["routed_beats"][1]["tier"] == "TIER_3B_CODE_STAGE"
    assert routed_manifest["routed_beats"][1]["visual_trigger_time"] == pytest.approx(4.42, abs=0.005)

    # Gate 0 must block a slop-polluted beats file immediately
    slop_beats_file = tmp_path / "slop_beats.json"
    slop_beats_file.write_text(
        json.dumps({"archetype": "A1", "beats": [{"spoken_line": "In today's fast-paced world, let's dive in!"}]}),
        encoding="utf-8",
    )
    with pytest.raises(VisualSlopError):
        director.execute_phase3_routing(slop_beats_file)

    # Verify MediaTimelineBuilder omits bottom KineticCaptionsVertical track on faceless archetypes
    tb = MediaTimelineBuilder(output_dir=str(tmp_path / "timelines"), exports_dir=str(tmp_path / "exports"))
    faceless_timeline = tb.build_timeline(
        {
            "topic": "Paper Cutout Economics",
            "niche": "Design Systems",
            "archetype": "A2",
            "target_duration_sec": 24.0,
            "audio_locked_beats": [
                {"beat_id": "b1", "duration_sec": 4.2, "visual_trigger_time": 0.85},
                {"beat_id": "b2", "duration_sec": 5.1, "visual_trigger_time": 4.95},
            ],
        }
    )
    track_components = [t.get("component") for t in faceless_timeline["multitrack_composition"]]
    assert "KineticCaptionsVertical" not in track_components
    assert faceless_timeline["remotion_specification"]["karaoke_subtitle_bar_enabled"] is False
    assert faceless_timeline["multitrack_composition"][1]["start_sec"] == pytest.approx(4.2, abs=0.01)
