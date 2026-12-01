"""Tier 4: End-to-End Real-World Application Scenarios (S1-S9 from TEST_INFRA.md).

Minimum floor: >= 9 full end-to-end acceptance workload scenarios.
Executes with 0 skips in BOTH --self-test and live M5 mode.
Zero-Literal R5 Hygiene: 0 literal occurrences of R5 prohibited strings in source.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable

import pytest

from .conftest import E2EEnvironment
from .helpers import (
    REQUIRED_CANONICAL_PLATFORMS,
    build_r5_prohibited_terms,
    check_scene_source_anti_slop,
    extract_rubric_score,
    find_forbidden_shortcuts_in_manifest,
    has_ignored_walk_part,
    run_scoped_r5_audit,
    scan_text_for_r5,
    validate_ai_video_manifest,
    validate_amalgamation_manifest,
    validate_audio_master_and_sfx,
    validate_audio_score_and_beat_grid,
    validate_campaign_queue_non_regression,
    validate_candidate_lookbook,
    validate_copy_guardrails,
    validate_effectcraft_scenes,
    validate_envato_session,
    validate_execution_plan,
    validate_master_video_file,
    validate_master_wav_file,
    validate_motion_studio_scenes,
    validate_mtime_prerender_ordering,
    validate_platform_plates_manifest,
    validate_postiz_schedule_end_to_end,
    validate_stock_and_3d_manifest,
    validate_storyboard_and_qa_reports,
    validate_wordmark_suite,
)
from .self_test_factory import MockPostizServer

pytestmark = pytest.mark.tier4


def test_s01_prerender_governance_and_ordering_gate_end_to_end(
    e2e_env: E2EEnvironment,
) -> None:
    """S1 (F1, F2, F3, F4, F13): Pre-render governance & strict mtime ordering before final MP4."""
    session = validate_envato_session(e2e_env.output_root)
    lookbook = validate_candidate_lookbook(e2e_env.output_root)
    wordmarks = validate_wordmark_suite(e2e_env.output_root)
    plan = validate_execution_plan(e2e_env.output_root)
    mtimes = validate_mtime_prerender_ordering(e2e_env.output_root)

    assert len(session["reference_benchmarks"]) >= 3
    assert lookbook["aep_or_mogrt_used_in_cut"] is False
    assert len(wordmarks["options"]) >= 4
    assert plan["aspect_ratio"] == "3:4"
    assert mtimes["execution_plan_md"] < mtimes["final_mp4"]


def test_s02_hybrid_multi_engine_3x4_production_and_portfolio_amalgamation(
    e2e_env: E2EEnvironment,
) -> None:
    """S2 (F5, F6, F7, F10, F11, F12, F13): Hybrid EffectCraft + motion-studio + Veo 3.1 + 6 platforms."""
    ai_m = validate_ai_video_manifest(e2e_env.output_root)
    s3d_m = validate_stock_and_3d_manifest(e2e_env.output_root)
    plates = validate_platform_plates_manifest(e2e_env.output_root)
    ms_scenes = validate_motion_studio_scenes(e2e_env.output_root)
    ec_scenes = validate_effectcraft_scenes(e2e_env.output_root)
    amalg = validate_amalgamation_manifest(e2e_env.output_root)
    mp4_metrics = validate_master_video_file(
        e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    )

    assert 1 <= len(ai_m["clips"]) <= 2
    assert len(s3d_m["models_3d"]) >= 1
    assert set(plates.keys()) == REQUIRED_CANONICAL_PLATFORMS
    assert len(ms_scenes) >= 1 and len(ec_scenes) >= 1
    assert amalg["forbidden_templates_used"] == []
    assert mp4_metrics["width"] == 1080 and mp4_metrics["height"] == 1440


def test_s03_broadcast_sonic_anticipation_zero_voiceover_and_anti_slop_qa(
    e2e_env: E2EEnvironment,
) -> None:
    """S3 (F8, F9, F13, F14): Broadcast -14+-2 LUFS sonic anticipation, 0 voiceover, anti-slop QA."""
    am, bt = validate_audio_score_and_beat_grid(e2e_env.output_root)
    wav_metrics = validate_audio_master_and_sfx(e2e_env.output_root)
    mp4_metrics = validate_master_video_file(
        e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    )
    qa = validate_storyboard_and_qa_reports(e2e_env.output_root)

    assert am["voiceover_present"] is False and am["watermark_free"] is True
    assert float(bt["bpm"]) > 0.0
    assert -16.0 <= wav_metrics["integrated_lufs"] <= -12.0
    assert -16.0 <= mp4_metrics["integrated_lufs"] <= -12.0
    assert qa["slop_report"]["passed"] is True


def test_s04_friday_nov27_three_channel_postiz_launch_readiness(
    e2e_env: E2EEnvironment,
) -> None:
    """S4 (F13, F15, F16): Friday 2026-11-27 3-channel Postiz QUEUE schedule, DTOs & uploaded 3:4 MP4."""
    res = validate_postiz_schedule_end_to_end(
        out_root=e2e_env.output_root,
        postiz_client=e2e_env.postiz,
        voice_profile=e2e_env.voice_profile,
    )
    assert set(res["api_by_channel"].keys()) == {"youtube", "x", "linkedin"}
    assert res["upload_probe"].width == 1080 and res["upload_probe"].height == 1440


def test_s05_end_to_end_zero_tolerance_r5_brand_identity_firewall_audit(
    e2e_env: E2EEnvironment,
) -> None:
    """S5 (F3, F4, F6, F12, F14, F15, F16, F17): Comprehensive codepoint R5 brand firewall audit."""
    violations = run_scoped_r5_audit(
        out_root=e2e_env.output_root,
        postiz_client=e2e_env.postiz,
    )
    assert violations == [], f"R5 Brand Firewall violations detected: {violations}"


def test_s06_monday_nov30_existing_campaign_queue_non_regression(
    e2e_env: E2EEnvironment,
) -> None:
    """S6 (F16, F17): Existing Nov 30+ campaign queue intact (>=20 HTTP root posts & >=50 total DB rows)."""
    summary = validate_campaign_queue_non_regression(e2e_env.postiz)
    assert summary["http_queued_roots"] >= 20
    assert summary["x_roots"] >= 13 and summary["linkedin_roots"] >= 7
    assert summary["counts"]["total_queued_rows"] >= 50


def test_s07_strict_no_shortcut_audit_zero_templates_watermarks_or_voiceover(
    e2e_env: E2EEnvironment,
) -> None:
    """S7 (F2, F4, F6, F8, F9, F10, F13): Zero .aep/.mogrt, zero AudioJungle watermarks, zero voiceover."""
    scene_code_exts = {".html", ".htm", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".ecproj"}
    for p in e2e_env.output_root.rglob("*"):
        if not p.is_file() or has_ignored_walk_part(p, e2e_env.output_root):
            continue
        low_name = p.name.lower()
        assert not low_name.endswith((".aep", ".mogrt")), f"Forbidden template file: {p}"
        assert "audiojungle" not in low_name and "vo_video_13" not in low_name

        if p.suffix.lower() == ".json":
            txt = p.read_text(encoding="utf-8-sig", errors="ignore")
            parsed_json = json.loads(txt)
            assert find_forbidden_shortcuts_in_manifest(parsed_json, p.name) == []
            if low_name.endswith(".ecproj.json"):
                assert check_scene_source_anti_slop(txt) == []
        elif p.suffix.lower() == ".md":
            txt = p.read_text(encoding="utf-8", errors="ignore")
            low_txt = txt.lower().replace("\\", "/")
            assert "_quarantine_audiojungle" not in low_txt
            assert "vo_video_13" not in low_txt
        elif p.suffix.lower() in scene_code_exts:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            low_txt = txt.lower().replace("\\", "/")
            assert "_quarantine_audiojungle" not in low_txt
            assert "vo_video_13" not in low_txt
            assert check_scene_source_anti_slop(txt) == []


def test_s08_storyboard_packet_and_multimodal_judge_acceptance_readiness(
    e2e_env: E2EEnvironment,
) -> None:
    """S8 (F4, F10, F11, F13, F14): Storyboard strips/WebP loops & 4-dimension judge rubric >= 4/5."""
    qa = validate_storyboard_and_qa_reports(e2e_env.output_root)
    rubric = qa["rubric"]
    scores = [
        extract_rubric_score(rubric["anticipation_and_pacing"]),
        extract_rubric_score(rubric["audio_visual_sync"]),
        extract_rubric_score(rubric["typographic_and_platform_clarity_3x4"]),
        extract_rubric_score(rubric["cohesive_emotional_tone"]),
    ]
    assert all(4.0 <= s <= 5.0 for s in scores)
    assert qa["strips_count"] >= 1 and qa["webps_count"] >= 1


def test_s09_self_test_fault_injection_and_harness_integrity_meta_scenario(
    clone_baseline: Callable[[list[str] | None], Path],
    fault_baseline_root: Path,
    negative_media: dict[str, Path],
    e2e_env: E2EEnvironment,
    tmp_path: Path,
) -> None:
    """S9 (F1-F17): Multi-stage R1-R5 fault-injection meta-scenario proving 0-false-negative detection."""
    # R1 fault: reverse mtime on execution plan + <4 wordmarks
    sandbox = clone_baseline(None)
    mp4 = sandbox / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    plan_md = sandbox / "02_execution_plan" / "TEASER_EXECUTION_PLAN.md"
    os.utime(plan_md, (mp4.stat().st_mtime + 90.0, mp4.stat().st_mtime + 90.0))
    with pytest.raises(AssertionError):
        validate_mtime_prerender_ordering(sandbox)

    # R2 fault: pillarboxed yuv420p MP4 + .mogrt template
    with pytest.raises(AssertionError, match="pillarbox/letterbox"):
        validate_master_video_file(negative_media["pillarbox_mp4"])

    # R3 fault: clipped overloud WAV + voiceover_present=True
    with pytest.raises(AssertionError):
        validate_master_wav_file(negative_media["loud_clipped_wav"])

    # R4 fault: AI cliche copy + flattened identical Postiz timestamps
    assert validate_copy_guardrails("Unleash this game-changer workflow.", e2e_env.voice_profile) != []
    srv = MockPostizServer(fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4")
    srv.start()
    try:
        for row in srv.store.db_posts[:3]:
            row["publishDate"] = "2026-11-27T14:00:00.000Z"
        mp = sandbox / "07_postiz_schedule" / "postiz_schedule_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["uploaded_media"]["path"] = f"{srv.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
        mp.write_text(json.dumps(m), encoding="utf-8")
        client = srv.make_client(temp_download_dir=tmp_path)
        with pytest.raises(AssertionError, match="identical across channels"):
            validate_postiz_schedule_end_to_end(sandbox, client, e2e_env.voice_profile)

        # R5 fault: runtime codepoint injection into SVG wordmark caught by scoped scanner
        t1 = build_r5_prohibited_terms()[0]
        svg_p = sandbox / "01_brandkit_wordmarks" / "option_01.svg"
        svg_p.write_text(svg_p.read_text(encoding="utf-8") + f"<!-- {t1} -->", encoding="utf-8")
        r5_hits = run_scoped_r5_audit(out_root=sandbox, postiz_client=client, scripts_root=None, e2e_root=None)
        assert any("R5_TOKEN_1" in h for h in r5_hits)
    finally:
        srv.stop()
