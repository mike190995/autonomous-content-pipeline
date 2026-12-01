"""Tier 3: Pairwise Cross-Feature Combinatorial Interaction Tests (>= 18 tests).

Verifies cross-artifact consistency across M1->M2->M3->M4 deliverables and live/mock Postiz.
Zero-Literal R5 Hygiene: 0 literal occurrences of R5 prohibited strings in source.
"""

from __future__ import annotations

import json

import pytest

from .conftest import E2EEnvironment
from .helpers import (
    REQUIRED_CANONICAL_PLATFORMS,
    check_scene_source_anti_slop,
    extract_asset_path_str,
    extract_beat_timestamps,
    extract_rubric_score,
    extract_scene_span,
    find_forbidden_shortcuts_in_manifest,
    has_ignored_walk_part,
    load_json_file,
    measure_ebur128,
    normalize_manifest_post_entry,
    normalize_platform_name,
    parse_ecproj_summary,
    probe_media_json,
    resolve_manifest_path,
    scan_file_for_r5,
    scan_text_for_r5,
    validate_audio_master_and_sfx,
    validate_audio_score_and_beat_grid,
    validate_candidate_lookbook,
    validate_envato_session,
    validate_execution_plan,
    validate_master_video_file,
    validate_mtime_prerender_ordering,
    validate_platform_plates_manifest,
    validate_platform_post_dto,
    validate_storyboard_and_qa_reports,
    validate_wordmark_suite,
)

pytestmark = pytest.mark.tier3


def test_pair_01_f01_f02_envato_session_and_candidate_lookbook_consistency(
    e2e_env: E2EEnvironment,
) -> None:
    session_data = validate_envato_session(e2e_env.output_root)
    lookbook_data = validate_candidate_lookbook(e2e_env.output_root)
    assert session_data["relogin_required"] == (not session_data["session_active"])
    assert lookbook_data["aep_or_mogrt_used_in_cut"] is False
    assert len(session_data["reference_benchmarks"]) >= 3 and len(lookbook_data["candidates"]) >= 1


def test_pair_02_f01_f13_envato_session_check_mtime_precedes_master_mp4(
    e2e_env: E2EEnvironment,
) -> None:
    mtimes = validate_mtime_prerender_ordering(e2e_env.output_root)
    assert mtimes["envato_session_status"] < mtimes["final_mp4"]


def test_pair_03_f03_f13_wordmark_manifest_mtime_precedes_master_mp4(
    e2e_env: E2EEnvironment,
) -> None:
    mtimes = validate_mtime_prerender_ordering(e2e_env.output_root)
    assert mtimes["wordmark_manifest"] < mtimes["final_mp4"]


def test_pair_04_f04_f13_execution_plan_mtime_and_duration_match_master_mp4(
    e2e_env: E2EEnvironment,
) -> None:
    mtimes = validate_mtime_prerender_ordering(e2e_env.output_root)
    assert mtimes["execution_plan_md"] < mtimes["final_mp4"]
    assert mtimes["teaser_scene_manifest"] < mtimes["final_mp4"]

    plan = validate_execution_plan(e2e_env.output_root)
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    video_info = validate_master_video_file(mp4)
    assert int(plan["width"]) == video_info["width"] == 1080
    assert int(plan["height"]) == video_info["height"] == 1440
    assert abs(float(plan["target_duration_s"]) - video_info["duration_s"]) <= 0.25


def test_pair_05_f03_f12_selected_wordmark_matches_scene_render_wordmark_used(
    e2e_env: E2EEnvironment,
) -> None:
    wm_manifest_p = e2e_env.output_root / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    wm_manifest = validate_wordmark_suite(e2e_env.output_root)
    sel_id = wm_manifest["selected_option_id"]
    sel_opt = [o for o in wm_manifest["options"] if o["id"] == sel_id][0]
    allowed_selected_files = {
        resolve_manifest_path(sel_opt["svg_path"], wm_manifest_p, e2e_env.output_root),
        resolve_manifest_path(sel_opt["png_path"], wm_manifest_p, e2e_env.output_root),
        resolve_manifest_path(sel_opt["transparent_png_path"], wm_manifest_p, e2e_env.output_root),
        resolve_manifest_path(wm_manifest["selected_svg_path"], wm_manifest_p, e2e_env.output_root),
        resolve_manifest_path(wm_manifest["selected_transparent_png_path"], wm_manifest_p, e2e_env.output_root),
    }

    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    used_wm = resolve_manifest_path(rm["wordmark_asset_used"], rm_p, e2e_env.output_root)
    assert used_wm in allowed_selected_files


def test_pair_06_f04_f08_scene_cut_transitions_align_with_beat_grid_duration(
    e2e_env: E2EEnvironment,
) -> None:
    plan = validate_execution_plan(e2e_env.output_root)
    am, bt = validate_audio_score_and_beat_grid(e2e_env.output_root)
    assert abs(float(plan["target_duration_s"]) - float(am["duration_s"])) <= 0.25

    beats = extract_beat_timestamps(bt)
    beat_period = 60.0 / float(bt["bpm"])
    spans = [extract_scene_span(s) for s in plan["scenes"]]
    internal_cuts = [st for st, _ in spans[1:] if beats[0] <= st <= beats[-1]]
    assert len(internal_cuts) >= 1, "Expected >=1 internal scene cut within beat grid span"
    for st in internal_cuts:
        nearest_dist = min(abs(st - b) for b in beats)
        assert nearest_dist <= max(0.35, beat_period), (
            f"Scene cut at {st}s is >1 beat period from beat grid (nearest={nearest_dist:.3f}s)"
        )


def test_pair_07_f04_f09_scene_timeline_and_sfx_cues_synchronized(
    e2e_env: E2EEnvironment,
) -> None:
    plan = validate_execution_plan(e2e_env.output_root)
    wav_metrics = validate_audio_master_and_sfx(e2e_env.output_root)
    am = load_json_file(e2e_env.output_root / "04_audio" / "audio_manifest.json")
    assert plan["voiceover_enabled"] is False and am["voiceover_present"] is False
    assert abs(float(plan["target_duration_s"]) - wav_metrics["duration_s"]) <= 0.25


def test_pair_08_f05_f12_ai_video_manifest_clips_match_scene_render_ai_clips_used(
    e2e_env: E2EEnvironment,
) -> None:
    ai_mp = e2e_env.output_root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    ai_m = load_json_file(ai_mp)
    declared_ai = {
        resolve_manifest_path(c["path"], ai_mp, e2e_env.output_root) for c in ai_m["clips"]
    }

    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    used_ai = {
        resolve_manifest_path(extract_asset_path_str(x), rm_p, e2e_env.output_root)
        for x in rm["ai_video_clips_used"]
    }
    assert used_ai.issubset(declared_ai) and len(used_ai) >= 1


def test_pair_09_f06_f11_3d_glb_models_integrated_into_effectcraft_stages(
    e2e_env: E2EEnvironment,
) -> None:
    s3d_mp = e2e_env.output_root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    s3d_m = load_json_file(s3d_mp)
    glb_names = {
        resolve_manifest_path(extract_asset_path_str(x), s3d_mp, e2e_env.output_root).name
        for x in s3d_m["models_3d"]
    }
    assert len(glb_names) >= 1

    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    ec_summaries = []
    for entry in rm["effectcraft_scenes"]:
        ec_raw = entry.get("ecproj_path") or entry.get("project_path") or entry.get("source_path")
        ec_summaries.append(parse_ecproj_summary(resolve_manifest_path(ec_raw, rm_p, e2e_env.output_root)))
    assert all(s["has_3d_or_camera"] for s in ec_summaries)


def test_pair_10_f06_f12_stock_and_raw_assets_match_clean_inventory(
    e2e_env: E2EEnvironment,
) -> None:
    s3d_mp = e2e_env.output_root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    s3d_m = load_json_file(s3d_mp)
    inventory = set()
    for cat in ("models_3d", "stock_assets", "textures_pbr", "tech_icons", "envato_raw_assets"):
        for item in s3d_m[cat]:
            inventory.add(resolve_manifest_path(extract_asset_path_str(item), s3d_mp, e2e_env.output_root))

    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    used = {
        resolve_manifest_path(extract_asset_path_str(x), rm_p, e2e_env.output_root)
        for x in rm["stock_and_3d_used"]
    }
    assert all(p.is_file() for p in used)
    assert len(used & inventory) >= 1


def test_pair_11_f07_f04_f12_all_six_platforms_consistent_across_plates_plan_and_render(
    e2e_env: E2EEnvironment,
) -> None:
    plates = validate_platform_plates_manifest(e2e_env.output_root)
    plan = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    rm = load_json_file(e2e_env.output_root / "05_scenes" / "scene_render_manifest.json")

    plan_plats = {normalize_platform_name(str(p)) for p in plan["featured_platforms"]} - {None}
    render_plats = {normalize_platform_name(str(p)) for p in rm["platforms_showcased"]} - {None}
    assert set(plates.keys()) == plan_plats == render_plats == REQUIRED_CANONICAL_PLATFORMS


def test_pair_12_f10_f11_f13_hybrid_scene_renders_match_master_3x4_dimensions(
    e2e_env: E2EEnvironment,
) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    master_vs = [s for s in probe_media_json(mp4)["streams"] if s["codec_type"] == "video"][0]

    for group in ("motion_studio_scenes", "effectcraft_scenes"):
        for entry in rm[group]:
            clip = resolve_manifest_path(extract_asset_path_str(entry), rm_p, e2e_env.output_root)
            vs = [s for s in probe_media_json(clip)["streams"] if s["codec_type"] == "video"][0]
            assert int(vs["width"]) == int(master_vs["width"]) == 1080
            assert int(vs["height"]) == int(master_vs["height"]) == 1440


def test_pair_13_f09_f13_master_wav_and_master_mp4_audio_duration_and_loudness_parity(
    e2e_env: E2EEnvironment,
) -> None:
    wav_p = e2e_env.output_root / "04_audio" / "teaser_master_audio.wav"
    mp4_p = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"

    wav_dur = float(probe_media_json(wav_p)["format"]["duration"])
    mp4_dur = float(probe_media_json(mp4_p)["format"]["duration"])
    assert abs(wav_dur - mp4_dur) <= 0.25

    wav_l = measure_ebur128(wav_p)
    mp4_l = measure_ebur128(mp4_p)
    assert abs(wav_l["integrated_lufs"] - mp4_l["integrated_lufs"]) <= 2.0
    assert wav_l["true_peak_dbtp"] < 0.0 and mp4_l["true_peak_dbtp"] < 0.0


def test_pair_14_f10_f14_scene_anti_slop_consistent_with_visual_slop_linter_report(
    e2e_env: E2EEnvironment,
) -> None:
    scenes_dir = e2e_env.output_root / "05_scenes"
    for p in scenes_dir.rglob("*"):
        if not p.is_file() or has_ignored_walk_part(p, scenes_dir):
            continue
        if (
            p.suffix.lower() in {".html", ".htm", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".ecproj"}
            or p.name.lower().endswith(".ecproj.json")
        ):
            assert check_scene_source_anti_slop(p.read_text(encoding="utf-8", errors="ignore")) == []
    rep = load_json_file(
        e2e_env.output_root / "06_final_cut_and_qa" / "qa_reports" / "visual_slop_linter_report.json"
    )
    assert rep["passed"] is True and rep["violations"] == []


def test_pair_15_f04_f14_storyboard_packet_and_judge_rubric_reflect_3x4_spec(
    e2e_env: E2EEnvironment,
) -> None:
    plan = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    qa = validate_storyboard_and_qa_reports(e2e_env.output_root)
    assert plan["aspect_ratio"] == "3:4"
    assert qa["strips_count"] >= 1 and qa["webps_count"] >= 1
    assert extract_rubric_score(qa["rubric"]["typographic_and_platform_clarity_3x4"]) >= 4.0


def test_pair_16_f13_f16_master_mp4_matches_postiz_uploaded_media_stream_spec(
    e2e_env: E2EEnvironment,
) -> None:
    mp4_p = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    local_dur = float(probe_media_json(mp4_p)["format"]["duration"])

    sched = load_json_file(e2e_env.output_root / "07_postiz_schedule" / "postiz_schedule_manifest.json")
    up_probe = e2e_env.postiz.probe_upload_url(sched["uploaded_media"]["path"])
    assert up_probe.width == 1080 and up_probe.height == 1440
    assert abs(local_dur - up_probe.duration_s) <= 0.25


def test_pair_17_f15_f16_schedule_manifest_copy_matches_live_postiz_get_posts(
    e2e_env: E2EEnvironment,
) -> None:
    sched = load_json_file(e2e_env.output_root / "07_postiz_schedule" / "postiz_schedule_manifest.json")
    m_by_ch = {
        normalize_manifest_post_entry(p)["channel"]: normalize_manifest_post_entry(p)
        for p in sched["posts"]
    }
    api_posts = e2e_env.postiz.get_posts("2026-11-27T00:00:00.000Z", "2026-11-27T23:59:59.999Z")["posts"]
    a_by_ch = {
        p["integration"]["providerIdentifier"]: p
        for p in api_posts
        if p["state"] == "QUEUE" and str(p["publishDate"]).startswith("2026-11-27T")
    }
    for ch in ("youtube", "x", "linkedin"):
        assert m_by_ch[ch]["content"].strip() == a_by_ch[ch]["content"].strip()
        assert m_by_ch[ch]["publish_date"][:16] == a_by_ch[ch]["publishDate"][:16]


def test_pair_18_f03_f17_wordmarks_and_selected_lockup_pass_r5_brand_firewall(
    e2e_env: E2EEnvironment,
) -> None:
    wm_dir = e2e_env.output_root / "01_brandkit_wordmarks"
    hits = []
    for p in sorted(wm_dir.rglob("*")):
        if p.is_file():
            hits.extend(scan_file_for_r5(p))
    assert hits == []


def test_pair_19_f15_f16_f17_postiz_scheduled_copy_and_settings_pass_r5_and_voice_profile(
    e2e_env: E2EEnvironment,
) -> None:
    api_posts = e2e_env.postiz.get_posts("2026-11-27T00:00:00.000Z", "2026-11-27T23:59:59.999Z")["posts"]
    assert len(api_posts) >= 3, f"Expected >= 3 scheduled posts on 2026-11-27, got {len(api_posts)}"
    for p in api_posts:
        ch = p["integration"]["providerIdentifier"]
        assert validate_platform_post_dto(ch, p["content"], p["settings"], e2e_env.voice_profile) == []
        assert scan_text_for_r5(json.dumps(p)) == []


def test_pair_20_f02_f04_f06_f12_end_to_end_zero_envato_template_invariant(
    e2e_env: E2EEnvironment,
) -> None:
    lb = load_json_file(
        e2e_env.output_root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    )
    plan = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    rm = load_json_file(e2e_env.output_root / "05_scenes" / "scene_render_manifest.json")
    assert lb["aep_or_mogrt_used_in_cut"] is False
    assert plan["envato_templates_used"] is False
    assert rm["forbidden_templates_used"] == []
    assert find_forbidden_shortcuts_in_manifest(lb, "candidate_lookbook_manifest.json") == []
    assert find_forbidden_shortcuts_in_manifest(plan, "teaser_scene_manifest.json") == []
    assert find_forbidden_shortcuts_in_manifest(rm, "scene_render_manifest.json") == []
    bad_files = [
        p
        for p in e2e_env.output_root.rglob("*")
        if p.is_file()
        and not has_ignored_walk_part(p, e2e_env.output_root)
        and p.suffix.lower() in {".aep", ".mogrt"}
    ]
    assert bad_files == []
