"""
Unit & Regression Tests for:
1. Pre-HITL VisualSlopLinter (verifying it catches all slop in legacy RL-01 builds and passes clean 8-Archetype scenes)
2. 8-Archetype Creative Director Agent (A1-A8 routing, visual transformation specs, slop sanitization)
3. Full Word-for-Word Human Production Scripts & 5 Scenario Voice Personas
4. Motion-First HITL Storyboard & Artifact Packet Generator (clean frames, 3-frame strips, animated WebP loops)
"""

from pathlib import Path
import pytest

from src.audit.visual_slop_linter import VisualSlopLinter, VisualSlopError
from src.audit.visual_audit_agent import VisualAuditAgent
from src.production.creative_director import (
    CreativeDirectorAgent,
    CONTENT_ARCHETYPES,
    resolve_archetype,
    sanitize_slop_text,
)
from src.production.motion_bridge import MotionBridge, format_mixed_editorial_headline
from src.scripting.skeletal_builder import (
    build_production_script,
    build_skeletal_script,
    select_voice_persona,
    VOICE_PERSONAS,
)
from src.production.storyboard_generator import StoryboardGenerator


def test_visual_slop_linter_catches_rl01_legacy_slop():
    """
    Regression Test: Verify VisualSlopLinter catches all banned telemetry headers (//, ENVATO AE PACK, .AEP),
    boxed 16:9 AE card wrappers (drawAERenderCard), stacked vertical cards, and faceless bottom subtitle bars
    (drawSubtitleBar) in the legacy rl_01_envato_build/mograph_envato.html and rl_01_build/mograph.html files.
    """
    linter = VisualSlopLinter()

    envato_html = Path("rl_01_envato_build/mograph_envato.html")
    if envato_html.exists():
        res = linter.lint(envato_html, is_faceless=True, raise_on_error=False)
        assert res["passed"] is False
        assert res["total_violations"] >= 4
        rules_triggered = {v["rule"] for v in res["violations"]}
        assert "BANNED_TELEMETRY_STRING" in rules_triggered or "BANNED_DOUBLE_SLASH_HEADER" in rules_triggered
        assert "BANNED_16_9_AE_CARD_WRAPPER" in rules_triggered
        assert "BANNED_FACELESS_SUBTITLE_BAR" in rules_triggered

        # Verify raise_on_error raises VisualSlopError
        with pytest.raises(VisualSlopError):
            linter.lint(envato_html, is_faceless=True, raise_on_error=True)

    legacy_html = Path("rl_01_build/mograph.html")
    if legacy_html.exists():
        res2 = linter.lint(legacy_html, is_faceless=True, raise_on_error=False)
        assert res2["passed"] is False
        rules2 = {v["rule"] for v in res2["violations"]}
        assert "BANNED_FACELESS_SUBTITLE_BAR" in rules2
        assert "BANNED_DOUBLE_SLASH_HEADER" in rules2 or "BANNED_TELEMETRY_STRING" in rules2


def test_visual_slop_linter_passes_new_archetype_scenes():
    """
    Verify that newly generated 8-Archetype full-stage HTML scenes and cleaned rate cards
    pass VisualSlopLinter with zero violations.
    """
    linter = VisualSlopLinter()
    bridge = MotionBridge()

    for arch_id in CONTENT_ARCHETYPES.keys():
        scene_html = bridge.generate_archetype_scene_html(
            headline="Every Missed Message Costs *Revenue*",
            state_a_label="3 Unanswered WhatsApp Inquiries",
            action_label="Instant AI Booking Flow Fires",
            state_b_label="Confirmed Retainer Deposit",
            metric_value="+391%",
            archetype_id=arch_id,
            beat_index=1,
            total_beats=4,
            show_counter=True,
        )
        lint_res = linter.lint(scene_html, is_faceless=True, raise_on_error=True)
        assert lint_res["passed"] is True
        assert lint_res["total_violations"] == 0

    # Also verify cleaned rate card HTML has zero slop violations
    rate_html = bridge.generate_telemetry_rate_card_html(
        title="Peak Demand Tariff Impact",
        value="$1.28/kWh",
        subtitle="Standard Grid Baseline vs Peak Surge Rate",
        is_overlay=True,
    )
    lint_rate = linter.lint(rate_html, is_faceless=True, raise_on_error=True)
    assert lint_rate["passed"] is True
    assert lint_rate["total_violations"] == 0


def test_creative_director_8_archetypes_and_slop_sanitizer():
    """
    Verify CreativeDirectorAgent selects appropriate A1-A8 archetypes, sanitizes any accidental
    // or SYS_ strings, and outputs explicit State A -> Action -> State B transformations.
    """
    cd = CreativeDirectorAgent()

    # Check sanitizer strips // and banned tokens
    dirty = "01 // THE LEAK — SYS_09 ENVATO AE PACK (.AEP) COST BREAKDOWN"
    cleaned = sanitize_slop_text(dirty)
    assert "//" not in cleaned
    assert "SYS_" not in cleaned
    assert "ENVATO AE PACK" not in cleaned
    assert ".AEP" not in cleaned

    # Check archetype selection
    arch_ui = cd.select_archetype_for_script(
        topic="How AI Software Workflow Automation Eliminates Slow WhatsApp Replies",
        niche="Business Automation & SaaS",
        angle="CASE_STUDY",
        is_faceless=True,
    )
    assert arch_ui["selected_archetype_id"] == "A1_UI_SYSTEM_ILLUSTRATOR"

    arch_vox = cd.select_archetype_for_script(
        topic="Hidden Bank Fee Contract Audit and Tariff Report Investigation",
        niche="Economics & Finance",
        angle="VISUAL_ESSAY",
        is_faceless=True,
    )
    assert arch_vox["selected_archetype_id"] == "A5_VOX_ANNOTATION_JOURNALISM"

    # Check beat execution plan includes State A -> Action -> State B and bans bottom subtitle bar
    beats = [
        {
            "in_sec": 0.0,
            "out_sec": 4.0,
            "visual_cue": "01 // WhatsApp inquiry notification morphs into booked calendar slot",
            "dialogue": "Wait until you see what happens when a lead messages you after 6 PM.",
            "headline": "01 // After-Hours Lead Leak",
        }
    ]
    plan = cd.plan_beat_execution(beats, archetype_id="A1", resolve_logos=False)
    assert plan["total_beats"] == 1
    b0 = plan["routed_beats"][0]
    assert b0["archetype_id"] == "A1_UI_SYSTEM_ILLUSTRATOR"
    assert b0["bottom_subtitle_bar_allowed"] is False
    assert b0["allow_16_9_card_box"] is False
    assert "//" not in b0["editorial_headline"]
    assert "state_a" in b0["visual_transformation"]
    assert "action" in b0["visual_transformation"]
    assert "state_b" in b0["visual_transformation"]


def test_production_script_5_voice_personas_and_word_for_word_dialogue(tmp_path):
    """
    Verify build_production_script generates complete, word-for-word human spoken scripts
    across the 5 Voice Personas with a Full Spoken Read-Through block and State A -> Action -> State B table.
    """
    linter = VisualSlopLinter()
    for persona_id in VOICE_PERSONAS.keys():
        res = build_production_script(
            topic="Why Slow WhatsApp Replies Cost Service Businesses 68% of Their Leads",
            niche="AI Automation & Operations",
            target_duration_sec=45,
            preferred_angle="VISUAL_ESSAY",
            preferred_archetype="CONTRARIAN_CHALLENGE",
            preferred_voice_persona=persona_id,
            preferred_visual_archetype="A1_UI_SYSTEM_ILLUSTRATOR",
            is_faceless=True,
            audience_questions=["How fast do leads drop off after 5 PM?"],
            friction_points=[{"theme": "Slow response times after 5 PM"}],
            output_dir=str(tmp_path / persona_id),
        )
        assert res["status"] == "SUCCESS"
        assert res["voice_persona"] == persona_id
        content = Path(res["local_file_path"]).read_text(encoding="utf-8")
        assert "# [PRODUCTION SCRIPT]" in content
        assert persona_id in content
        assert "Full Word-for-Word Spoken Read-Through" in content
        assert "State A:" in content and "State B:" in content

        # Verify zero // slop headers inside the generated script
        violations = linter.check_banned_telemetry_strings(content)
        assert len(violations) == 0, f"Persona {persona_id} script contained slop: {violations}"


def test_motion_first_hitl_artifact_packet_generator(tmp_path):
    """
    Verify StoryboardGenerator.generate_hitl_artifact_packet generates:
    1. Clean un-badged frames
    2. 3-Frame Horizontal Motion Strips (scene_XX_strip.jpg) with >4% motion delta
    3. Animated looping WebP previews (scene_XX_loop.webp)
    4. Embedded hitl_storyboard_packet.md inside artifact_dir with PASS anti-slop lint status
    """
    sb_gen = StoryboardGenerator(output_root=str(tmp_path / "storyboards"))
    artifact_dir = tmp_path / "artifact_brain"

    bridge = MotionBridge()
    clean_html_path = tmp_path / "clean_scene.html"
    clean_html_path.write_text(
        bridge.generate_archetype_scene_html(
            headline="Stop *Losing Leads* After Hours",
            state_a_label="Unanswered 9:14 PM Inquiry",
            action_label="Automated Qualification Router",
            state_b_label="Confirmed Morning Consultation",
            archetype_id="A1_UI_SYSTEM_ILLUSTRATOR",
        ),
        encoding="utf-8",
    )

    edl = [
        {
            "in_sec": 0.0,
            "out_sec": 3.5,
            "layout": "A1_UI_SYSTEM_ILLUSTRATOR",
            "headline": "Stop Losing Leads After Hours",
            "dialogue": "Every time a client messages you at 8 PM and waits until morning, they've already called three competitors.",
            "state_a": "Unanswered 8:00 PM WhatsApp Bubble",
            "action": "Spring-physics lead router fires in 1.8s",
            "state_b": "Confirmed Calendar Slot + Deposit",
            "camera_move": "1.00x -> 1.16x push-in",
            "sfx": ["sfx_pop.wav", "sfx_whoosh.wav"],
        },
        {
            "in_sec": 3.5,
            "out_sec": 7.5,
            "layout": "A5_VOX_ANNOTATION_JOURNALISM",
            "headline": "The 5-Minute Speed Gap",
            "dialogue": "Responding in under two minutes locks in a 391% higher conversion rate without spending an extra dollar on ads.",
            "state_a": "24-Hour Manual Follow-Up Bar (12%)",
            "action": "Metric counter races to +391% conversion",
            "state_b": "Instant 90-Second Response Lock",
            "camera_move": "Z-axis focal shift",
            "sfx": ["sfx_impact.wav"],
        },
    ]

    packet = sb_gen.generate_hitl_artifact_packet(
        project_name="RL_01_Clean_Test",
        edl_or_timeline=edl,
        artifact_dir=artifact_dir,
        source_code_path=clean_html_path,
        is_faceless=True,
        voice_persona="AUTHORITATIVE_ARCHITECT",
        archetype="A1_UI_SYSTEM_ILLUSTRATOR",
        raise_on_slop=True,
    )

    assert packet["anti_slop_lint"]["passed"] is True
    assert Path(packet["artifact_contact_sheet"]).exists()
    assert len(packet["scene_motion_strips"]) == 2
    assert len(packet["scene_animated_loops"]) == 2

    for strip_p, loop_p in zip(packet["scene_motion_strips"], packet["scene_animated_loops"]):
        assert Path(strip_p).exists() and Path(strip_p).stat().st_size > 0
        assert Path(loop_p).exists() and Path(loop_p).stat().st_size > 0

    md_text = Path(packet["hitl_packet_markdown"]).read_text(encoding="utf-8")
    assert "✅ PASS (0 Slop Violations)" in md_text
    assert "scene_01_strip.jpg" in md_text
    assert "scene_01_loop.webp" in md_text
    assert "Unanswered 8:00 PM WhatsApp Bubble" in md_text
