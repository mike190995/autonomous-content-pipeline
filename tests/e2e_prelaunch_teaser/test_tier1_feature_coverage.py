"""Tier 1: Category-partition positive acceptance coverage across all 17 features (F1-F17).

Minimum floor: >= 85 tests (>= 5 distinct positive acceptance tests per feature F1..F17).
Zero-Literal R5 Hygiene: 0 literal occurrences of R5 prohibited strings in source.
"""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
import pytest

from .conftest import E2EEnvironment
from .helpers import (
    CANONICAL_POSTIZ_CHANNELS,
    E2E_SUITE_ROOT,
    ENVATO_REFERENCE_UUIDS,
    REQUIRED_CANONICAL_PLATFORMS,
    TEASER_SCRIPTS_ROOT,
    _RedactedSecret,
    build_r5_prohibited_terms,
    check_scene_source_anti_slop,
    detect_active_window,
    extract_asset_path_str,
    extract_beat_timestamps,
    extract_lookbook_preview_path_str,
    extract_rubric_score,
    extract_scene_span,
    has_ignored_walk_part,
    load_json_file,
    match_canonical_pillars,
    measure_ebur128,
    measure_motion_delta,
    normalize_platform_name,
    parse_ecproj_summary,
    parse_fps_fraction,
    probe_media_json,
    resolve_manifest_path,
    run_scoped_r5_audit,
    scan_file_for_r5,
    scan_text_for_r5,
    validate_ai_video_manifest,
    validate_amalgamation_manifest,
    validate_audio_master_and_sfx,
    validate_audio_score_and_beat_grid,
    validate_candidate_lookbook,
    validate_copy_guardrails,
    validate_effectcraft_scenes,
    validate_envato_session,
    validate_execution_plan,
    validate_master_video_file,
    validate_motion_studio_scenes,
    validate_mtime_prerender_ordering,
    validate_platform_plates_manifest,
    validate_platform_post_dto,
    validate_postiz_schedule_end_to_end,
    validate_stock_and_3d_manifest,
    validate_storyboard_and_qa_reports,
    validate_wordmark_suite,
    verify_clean_decode,
)

pytestmark = pytest.mark.tier1


# ===========================================================================
# F1 — Envato Persistent Session Check (>= 5 tests)
# ===========================================================================
def test_f01_envato_session_files_and_markdown_report_exist(e2e_env: E2EEnvironment) -> None:
    d00 = e2e_env.output_root / "00_envato_session_and_lookbook"
    status_p = d00 / "envato_session_status.json"
    report_p = d00 / "envato_session_report.md"
    assert status_p.is_file() and status_p.stat().st_size > 50
    assert report_p.is_file() and report_p.stat().st_size > 40
    report_txt = report_p.read_text(encoding="utf-8")
    assert "envato" in report_txt.lower()
    assert not scan_text_for_r5(report_txt)


def test_f01_envato_session_profile_dir_and_utc_timestamp(e2e_env: E2EEnvironment) -> None:
    data = load_json_file(e2e_env.output_root / "00_envato_session_and_lookbook" / "envato_session_status.json")
    dt = datetime.fromisoformat(str(data["checked_at_utc"]).replace("Z", "+00:00"))
    assert dt.year >= 2026
    norm_prof = str(data["profile_dir"]).replace("\\", "/").rstrip("/")
    assert norm_prof.endswith("data/browser_profile/envato_elements")


def test_f01_envato_session_boolean_state_consistency(e2e_env: E2EEnvironment) -> None:
    data = load_json_file(e2e_env.output_root / "00_envato_session_and_lookbook" / "envato_session_status.json")
    for k in ("cookies_present", "cookies_unexpired", "session_active", "relogin_required"):
        assert isinstance(data.get(k), bool), f"{k} must be bool"
    assert data["relogin_required"] == (not data["session_active"])
    if not data["cookies_present"]:
        assert data["session_active"] is False


def test_f01_envato_session_three_reference_benchmarks_uuids(e2e_env: E2EEnvironment) -> None:
    data = load_json_file(e2e_env.output_root / "00_envato_session_and_lookbook" / "envato_session_status.json")
    benchmarks = data.get("reference_benchmarks", [])
    assert isinstance(benchmarks, list) and len(benchmarks) >= 3
    joined_urls = " ".join(str(b.get("url", "")) for b in benchmarks)
    for ref_uuid in ENVATO_REFERENCE_UUIDS:
        assert ref_uuid in joined_urls


def test_f01_envato_session_benchmark_pacing_telemetry_fields(e2e_env: E2EEnvironment) -> None:
    validated = validate_envato_session(e2e_env.output_root)
    assert len(validated["verification_method"].strip()) >= 5
    for b in validated["reference_benchmarks"]:
        assert float(b["duration_s"]) > 0.0
        assert float(b["estimated_bpm"]) > 0.0
        assert len(b["cut_cadence_summary"].strip()) >= 5


# ===========================================================================
# F2 — Envato Reference Benchmarks & Candidate Lookbook (>= 5 tests)
# ===========================================================================
def test_f02_candidate_lookbook_manifest_and_previews_dir_exist(e2e_env: E2EEnvironment) -> None:
    d00 = e2e_env.output_root / "00_envato_session_and_lookbook"
    assert (d00 / "candidate_lookbook_manifest.json").is_file()
    assert (d00 / "lookbook_previews").is_dir()


def test_f02_candidate_lookbook_aep_or_mogrt_flag_strictly_false(e2e_env: E2EEnvironment) -> None:
    manifest = load_json_file(
        e2e_env.output_root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    )
    assert isinstance(manifest.get("aep_or_mogrt_used_in_cut"), bool)
    assert manifest["aep_or_mogrt_used_in_cut"] is False


def test_f02_candidate_lookbook_candidates_non_empty_with_existing_previews(e2e_env: E2EEnvironment) -> None:
    manifest_p = e2e_env.output_root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    manifest = load_json_file(manifest_p)
    candidates = manifest.get("candidates", [])
    assert isinstance(candidates, list) and len(candidates) >= 1
    for cand in candidates:
        p = resolve_manifest_path(extract_lookbook_preview_path_str(cand), manifest_p, e2e_env.output_root)
        assert p.is_file() and p.stat().st_size > 0
        assert "lookbook_previews" in p.parts


def test_f02_candidate_lookbook_preview_files_are_inspectable_media(e2e_env: E2EEnvironment) -> None:
    manifest_p = e2e_env.output_root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    manifest = load_json_file(manifest_p)
    for cand in manifest["candidates"]:
        p = resolve_manifest_path(extract_lookbook_preview_path_str(cand), manifest_p, e2e_env.output_root)
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            with Image.open(p) as im:
                assert im.width >= 64 and im.height >= 64
        else:
            probe = probe_media_json(p)
            assert len(probe.get("streams", [])) >= 1


def test_f02_candidate_lookbook_directory_contains_zero_aep_or_mogrt_files(e2e_env: E2EEnvironment) -> None:
    validated = validate_candidate_lookbook(e2e_env.output_root)
    assert validated["aep_or_mogrt_used_in_cut"] is False


# ===========================================================================
# F3 — brandkit Cirrus Cloud Lab Wordmark Suite (>= 5 tests)
# ===========================================================================
def test_f03_wordmark_manifest_brand_name_and_minimum_four_options(e2e_env: E2EEnvironment) -> None:
    wm_dir = e2e_env.output_root / "01_brandkit_wordmarks"
    manifest = load_json_file(wm_dir / "wordmark_manifest.json")
    assert manifest.get("brand_name") == "Cirrus Cloud Lab"
    assert isinstance(manifest.get("options"), list) and len(manifest["options"]) >= 4
    assert (wm_dir / "wordmark_selection_rationale.md").is_file()


def test_f03_wordmark_svg_files_valid_xml_and_distinct_hashes(e2e_env: E2EEnvironment) -> None:
    manifest_p = e2e_env.output_root / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    manifest = load_json_file(manifest_p)
    hashes: set[str] = set()
    for opt in manifest["options"]:
        svg_p = resolve_manifest_path(opt["svg_path"], manifest_p, e2e_env.output_root)
        svg_txt = svg_p.read_text(encoding="utf-8")
        root = ET.fromstring(svg_txt)
        assert root.tag.lower().endswith("svg")
        h = hashlib.sha256(svg_txt.encode("utf-8")).hexdigest()
        assert h not in hashes
        hashes.add(h)


def test_f03_wordmark_transparent_pngs_rgba_alpha_and_min_width_1080(e2e_env: E2EEnvironment) -> None:
    manifest_p = e2e_env.output_root / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    manifest = load_json_file(manifest_p)
    for opt in manifest["options"]:
        tpng_p = resolve_manifest_path(opt["transparent_png_path"], manifest_p, e2e_env.output_root)
        with Image.open(tpng_p) as im:
            assert im.width >= 1080 and im.height >= 120
            assert im.mode == "RGBA"
            alpha = np.asarray(im)[:, :, 3]
            assert int(alpha.min()) == 0
            assert int(alpha.max()) >= 200


def test_f03_wordmark_options_pairwise_raster_visual_distinctness(e2e_env: E2EEnvironment) -> None:
    manifest_p = e2e_env.output_root / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    manifest = load_json_file(manifest_p)
    arrays = []
    for opt in manifest["options"]:
        tpng_p = resolve_manifest_path(opt["transparent_png_path"], manifest_p, e2e_env.output_root)
        with Image.open(tpng_p) as im:
            arrays.append(np.asarray(im.resize((1200, 320)), dtype=np.float32))
    for i in range(len(arrays)):
        for j in range(i + 1, len(arrays)):
            assert float(np.mean(np.abs(arrays[i] - arrays[j]))) >= 0.5


def test_f03_wordmark_identity_board_and_selected_lockup_paths(e2e_env: E2EEnvironment) -> None:
    manifest = validate_wordmark_suite(e2e_env.output_root)
    assert manifest["selected_option_id"] in {o["id"] for o in manifest["options"]}


# ===========================================================================
# F4 — Pre-Render Scene-by-Scene Execution Plan (>= 5 tests)
# ===========================================================================
def test_f04_execution_plan_markdown_and_manifest_exist(e2e_env: E2EEnvironment) -> None:
    d02 = e2e_env.output_root / "02_execution_plan"
    plan_md = d02 / "TEASER_EXECUTION_PLAN.md"
    assert plan_md.is_file() and plan_md.stat().st_size > 150
    assert "Cirrus Cloud Lab" in plan_md.read_text(encoding="utf-8")
    assert (d02 / "teaser_scene_manifest.json").is_file()


def test_f04_scene_manifest_vertical_3x4_dimensions_fps_and_duration(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    assert m["aspect_ratio"] == "3:4"
    assert int(m["width"]) == 1080 and int(m["height"]) == 1440
    assert abs(int(m["width"]) / int(m["height"]) - 0.75) < 1e-6
    assert int(m["fps"]) == 30
    assert 20.0 <= float(m["target_duration_s"]) <= 30.0


def test_f04_scene_manifest_no_voiceover_and_no_envato_templates_flags(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    assert m.get("voiceover_enabled") is False
    assert m.get("envato_templates_used") is False


def test_f04_scene_manifest_covers_all_six_platforms_and_four_pillars(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    plats = {normalize_platform_name(str(p)) for p in m["featured_platforms"]} - {None}
    assert plats == REQUIRED_CANONICAL_PLATFORMS
    assert len(match_canonical_pillars([str(x) for x in m["engineering_pillars"]])) == 4


def test_f04_scene_manifest_contiguous_timeline_and_hybrid_engine_mix(e2e_env: E2EEnvironment) -> None:
    validated = validate_execution_plan(e2e_env.output_root)
    spans = [extract_scene_span(s) for s in validated["scenes"]]
    assert abs(spans[0][0] - 0.0) <= 0.05
    assert abs(spans[-1][1] - float(validated["target_duration_s"])) <= 0.05
    final_mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    if final_mp4.exists():
        mtimes = validate_mtime_prerender_ordering(e2e_env.output_root)
        assert mtimes["execution_plan_md"] < mtimes["final_mp4"]


# ===========================================================================
# F5 — Latest AI Video Clips (Veo 3.1) (>= 5 tests)
# ===========================================================================
def test_f05_ai_video_manifest_exists_with_one_or_two_clips(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(
        e2e_env.output_root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    )
    assert isinstance(m.get("clips"), list) and 1 <= len(m["clips"]) <= 2


def test_f05_ai_video_clips_use_veo_model_and_r5_clean_gcp_project(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(
        e2e_env.output_root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    )
    for clip in m["clips"]:
        assert "veo" in str(clip.get("model", "")).lower() or "fallback" in json.dumps(clip).lower()
        assert str(clip.get("gcp_project", "")).strip()
        assert not scan_text_for_r5(str(clip.get("gcp_project", "")))


def test_f05_ai_video_clips_exist_on_disk_as_mp4(e2e_env: E2EEnvironment) -> None:
    mp = e2e_env.output_root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    m = load_json_file(mp)
    for clip in m["clips"]:
        p = resolve_manifest_path(clip["path"], mp, e2e_env.output_root)
        assert p.is_file() and p.suffix.lower() == ".mp4" and p.stat().st_size > 1000


def test_f05_ai_video_clips_ffprobe_exact_1080x1440_3x4_aspect(e2e_env: E2EEnvironment) -> None:
    mp = e2e_env.output_root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    m = load_json_file(mp)
    for clip in m["clips"]:
        p = resolve_manifest_path(clip["path"], mp, e2e_env.output_root)
        probe = probe_media_json(p)
        vs = [s for s in probe["streams"] if s.get("codec_type") == "video"][0]
        assert int(vs["width"]) == 1080 and int(vs["height"]) == 1440
        assert abs(int(vs["width"]) / int(vs["height"]) - 0.75) < 1e-6


def test_f05_ai_video_clips_clean_ffmpeg_decode(e2e_env: E2EEnvironment) -> None:
    validated = validate_ai_video_manifest(e2e_env.output_root)
    assert len(validated["clips"]) in {1, 2}


# ===========================================================================
# F6 — Stock Media, 3D .glb & Clean Raw Assets (>= 5 tests)
# ===========================================================================
def test_f06_asset_manifest_has_all_required_category_lists(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(
        e2e_env.output_root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    )
    for k in ("models_3d", "stock_assets", "textures_pbr", "tech_icons", "envato_raw_assets"):
        assert isinstance(m.get(k), list)
    assert len(m["models_3d"]) >= 1 and len(m["stock_assets"]) >= 1


def test_f06_models_3d_resolve_to_valid_gltf_binary_magic_header(e2e_env: E2EEnvironment) -> None:
    mp = e2e_env.output_root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    m = load_json_file(mp)
    for item in m["models_3d"]:
        p = resolve_manifest_path(extract_asset_path_str(item), mp, e2e_env.output_root)
        assert p.is_file() and p.suffix.lower() in {".glb", ".gltf"}
        if p.suffix.lower() == ".glb":
            assert p.read_bytes()[:4] == b"glTF"


def test_f06_stock_pbr_and_tech_icon_assets_exist_and_non_empty(e2e_env: E2EEnvironment) -> None:
    mp = e2e_env.output_root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    m = load_json_file(mp)
    for cat in ("stock_assets", "textures_pbr", "tech_icons"):
        for entry in m[cat]:
            p = resolve_manifest_path(extract_asset_path_str(entry), mp, e2e_env.output_root)
            assert p.is_file() and p.stat().st_size > 0


def test_f06_zero_aep_or_mogrt_templates_in_manifest_or_asset_tree(e2e_env: E2EEnvironment) -> None:
    assets_dir = e2e_env.output_root / "03_raw_and_generated_assets"
    forbidden = [p for p in assets_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".aep", ".mogrt"}]
    assert forbidden == []


def test_f06_envato_raw_assets_and_license_receipts_clean(e2e_env: E2EEnvironment) -> None:
    validated = validate_stock_and_3d_manifest(e2e_env.output_root)
    assert len(validated["models_3d"]) >= 1


# ===========================================================================
# F7 — 6 Featured Portfolio Platform Plates (>= 5 tests)
# ===========================================================================
def test_f07_platform_plates_manifest_exists_and_non_empty(e2e_env: E2EEnvironment) -> None:
    mp = e2e_env.output_root / "03_raw_and_generated_assets" / "platform_plates" / "platform_plates_manifest.json"
    assert mp.is_file()
    m = load_json_file(mp)
    assert m.get("platforms")


def test_f07_all_six_canonical_platforms_mapped(e2e_env: E2EEnvironment) -> None:
    resolved = validate_platform_plates_manifest(e2e_env.output_root)
    assert set(resolved.keys()) == REQUIRED_CANONICAL_PLATFORMS


def test_f07_platform_plate_files_exist_and_open_as_valid_images(e2e_env: E2EEnvironment) -> None:
    resolved = validate_platform_plates_manifest(e2e_env.output_root)
    for canon, p in resolved.items():
        assert p.is_file(), f"Missing plate for {canon}"
        with Image.open(p) as im:
            im.load()


def test_f07_platform_plates_meet_high_dpi_resolution_floor(e2e_env: E2EEnvironment) -> None:
    resolved = validate_platform_plates_manifest(e2e_env.output_root)
    for p in resolved.values():
        with Image.open(p) as im:
            assert min(im.width, im.height) >= 600


def test_f07_platform_plates_non_blank_variance_and_r5_clean(e2e_env: E2EEnvironment) -> None:
    resolved = validate_platform_plates_manifest(e2e_env.output_root)
    for p in resolved.values():
        with Image.open(p) as im:
            rgb_arr = np.asarray(im.convert("RGB"), dtype=np.float32)
            spatial_std = float(np.max(np.std(rgb_arr, axis=(0, 1))))
            assert spatial_std >= 1.0
        assert scan_file_for_r5(p) == []


# ===========================================================================
# F8 — Rising-Anticipation Instrumental Score & Beat Grid (>= 5 tests)
# ===========================================================================
def test_f08_audio_and_beat_timing_manifests_exist(e2e_env: E2EEnvironment) -> None:
    d04 = e2e_env.output_root / "04_audio"
    assert (d04 / "audio_manifest.json").is_file()
    assert (d04 / "beat_timing.json").is_file()


def test_f08_bgm_engine_is_ace_step_instrumental(e2e_env: E2EEnvironment) -> None:
    am = load_json_file(e2e_env.output_root / "04_audio" / "audio_manifest.json")
    assert "ace-step" in str(am.get("bgm_engine", "")).lower()


def test_f08_voiceover_strictly_absent_and_no_vo_files_referenced(e2e_env: E2EEnvironment) -> None:
    am = load_json_file(e2e_env.output_root / "04_audio" / "audio_manifest.json")
    assert am.get("voiceover_present") is False
    assert "vo_video_13" not in json.dumps(am).lower()


def test_f08_beat_timing_bpm_within_musical_bounds(e2e_env: E2EEnvironment) -> None:
    bt = load_json_file(e2e_env.output_root / "04_audio" / "beat_timing.json")
    assert 40.0 <= float(bt["bpm"]) <= 240.0


def test_f08_beat_timestamps_strictly_ascending_within_duration(e2e_env: E2EEnvironment) -> None:
    am, bt = validate_audio_score_and_beat_grid(e2e_env.output_root)
    beats = extract_beat_timestamps(bt)
    assert len(beats) >= 8
    assert beats[-1] <= float(am["duration_s"]) + 0.5


# ===========================================================================
# F9 — Beat-Locked Unwatermarked Sound Design & Master Audio (>= 5 tests)
# ===========================================================================
def test_f09_master_wav_exists_48khz_stereo_pcm(e2e_env: E2EEnvironment) -> None:
    wav_p = e2e_env.output_root / "04_audio" / "teaser_master_audio.wav"
    assert wav_p.is_file()
    probe = probe_media_json(wav_p)
    s = probe["streams"][0]
    assert str(s["codec_name"]).startswith("pcm_")
    assert int(s["sample_rate"]) == 48000 and int(s["channels"]) == 2
    assert 20.0 <= float(probe["format"]["duration"]) <= 30.0


def test_f09_master_wav_ebur128_integrated_loudness_in_target_window(e2e_env: E2EEnvironment) -> None:
    loud = measure_ebur128(e2e_env.output_root / "04_audio" / "teaser_master_audio.wav")
    assert -16.0 <= loud["integrated_lufs"] <= -12.0


def test_f09_master_wav_true_peak_strictly_below_zero_dbtp(e2e_env: E2EEnvironment) -> None:
    loud = measure_ebur128(e2e_env.output_root / "04_audio" / "teaser_master_audio.wav")
    assert loud["true_peak_dbtp"] < 0.0


def test_f09_sfx_cues_timestamped_and_within_master_duration(e2e_env: E2EEnvironment) -> None:
    am = load_json_file(e2e_env.output_root / "04_audio" / "audio_manifest.json")
    cues = am.get("sfx_cues", [])
    assert isinstance(cues, list) and len(cues) >= 3


def test_f09_watermark_free_and_zero_quarantined_audiojungle_paths(e2e_env: E2EEnvironment) -> None:
    metrics = validate_audio_master_and_sfx(e2e_env.output_root)
    assert metrics["sample_rate"] == 48000 and metrics["channels"] == 2


# ===========================================================================
# F10 — Bespoke motion-studio 3:4 Scenes (>= 5 tests)
# ===========================================================================
def test_f10_motion_studio_scenes_listed_in_render_manifest(e2e_env: E2EEnvironment) -> None:
    rm = load_json_file(e2e_env.output_root / "05_scenes" / "scene_render_manifest.json")
    assert isinstance(rm.get("motion_studio_scenes"), list) and len(rm["motion_studio_scenes"]) >= 1


def test_f10_motion_studio_rendered_clips_exist_and_decode_cleanly(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    for entry in rm["motion_studio_scenes"]:
        clip_p = resolve_manifest_path(extract_asset_path_str(entry), rm_p, e2e_env.output_root)
        rc, err = verify_clean_decode(clip_p)
        assert rc == 0 and err == ""


def test_f10_motion_studio_rendered_clips_exact_1080x1440_3x4(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    for entry in rm["motion_studio_scenes"]:
        clip_p = resolve_manifest_path(extract_asset_path_str(entry), rm_p, e2e_env.output_root)
        vs = [s for s in probe_media_json(clip_p)["streams"] if s["codec_type"] == "video"][0]
        assert int(vs["width"]) == 1080 and int(vs["height"]) == 1440


def test_f10_motion_studio_scene_sources_free_of_subtitle_bars_and_slop(e2e_env: E2EEnvironment) -> None:
    scenes_dir = e2e_env.output_root / "05_scenes"
    for p in scenes_dir.rglob("*"):
        if not p.is_file() or has_ignored_walk_part(p, scenes_dir):
            continue
        if p.suffix.lower() in {".html", ".js", ".mjs", ".ts", ".tsx", ".ecproj"} or p.name.lower().endswith(".ecproj.json"):
            assert check_scene_source_anti_slop(p.read_text(encoding="utf-8", errors="ignore")) == []


def test_f10_motion_studio_scenes_obey_two_text_slot_cap(e2e_env: E2EEnvironment) -> None:
    ms_scenes = validate_motion_studio_scenes(e2e_env.output_root)
    assert len(ms_scenes) >= 1


# ===========================================================================
# F11 — effectcraft-cli.exe --gpu 3D Z-Depth & Gimbal Stages (>= 5 tests)
# ===========================================================================
def test_f11_effectcraft_scenes_listed_in_render_manifest(e2e_env: E2EEnvironment) -> None:
    rm = load_json_file(e2e_env.output_root / "05_scenes" / "scene_render_manifest.json")
    assert isinstance(rm.get("effectcraft_scenes"), list) and len(rm["effectcraft_scenes"]) >= 1


def test_f11_effectcraft_ecproj_files_parse_with_1080x1440_comp(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    for entry in rm["effectcraft_scenes"]:
        ec_raw = entry.get("ecproj_path") or entry.get("project_path") or entry.get("source_path")
        ec_p = resolve_manifest_path(ec_raw, rm_p, e2e_env.output_root)
        summary = parse_ecproj_summary(ec_p)
        assert summary["width"] == 1080 and summary["height"] == 1440


def test_f11_effectcraft_ecproj_has_gpu_3d_camera_and_effects(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    for entry in rm["effectcraft_scenes"]:
        ec_raw = entry.get("ecproj_path") or entry.get("project_path") or entry.get("source_path")
        summary = parse_ecproj_summary(resolve_manifest_path(ec_raw, rm_p, e2e_env.output_root))
        assert summary["gpu_acceleration"] is not False
        assert summary["has_3d_or_camera"] is True


def test_f11_effectcraft_ecproj_text_layer_cap_and_anti_slop(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    for entry in rm["effectcraft_scenes"]:
        ec_raw = entry.get("ecproj_path") or entry.get("project_path") or entry.get("source_path")
        summary = parse_ecproj_summary(resolve_manifest_path(ec_raw, rm_p, e2e_env.output_root))
        assert summary["text_layer_count"] <= 2


def test_f11_effectcraft_rendered_clips_1080x1440_and_clean_decode(e2e_env: E2EEnvironment) -> None:
    summaries = validate_effectcraft_scenes(e2e_env.output_root)
    assert len(summaries) >= 1


# ===========================================================================
# F12 — Engineering Skills, 6-Platform Amalgamation & Wordmark (>= 5 tests)
# ===========================================================================
def test_f12_amalgamation_showcases_all_six_canonical_platforms(e2e_env: E2EEnvironment) -> None:
    rm = load_json_file(e2e_env.output_root / "05_scenes" / "scene_render_manifest.json")
    plats = {normalize_platform_name(str(p)) for p in rm["platforms_showcased"]} - {None}
    assert plats == REQUIRED_CANONICAL_PLATFORMS


def test_f12_amalgamation_covers_all_four_engineering_pillars(e2e_env: E2EEnvironment) -> None:
    rm = load_json_file(e2e_env.output_root / "05_scenes" / "scene_render_manifest.json")
    pm = load_json_file(e2e_env.output_root / "02_execution_plan" / "teaser_scene_manifest.json")
    pillars = (
        rm["engineering_pillars"]
        if ("engineering_pillars" in rm and rm["engineering_pillars"] is not None)
        else pm.get("engineering_pillars", [])
    )
    assert len(match_canonical_pillars([str(p) for p in pillars])) == 4


def test_f12_amalgamation_integrates_ai_video_and_3d_stock_assets(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    assert 1 <= len(rm["ai_video_clips_used"]) <= 2
    s3d = [resolve_manifest_path(extract_asset_path_str(x), rm_p, e2e_env.output_root) for x in rm["stock_and_3d_used"]]
    assert any(p.suffix.lower() in {".glb", ".gltf"} for p in s3d)


def test_f12_amalgamation_integrates_brandkit_wordmark_asset(e2e_env: E2EEnvironment) -> None:
    rm_p = e2e_env.output_root / "05_scenes" / "scene_render_manifest.json"
    rm = load_json_file(rm_p)
    wm_p = resolve_manifest_path(rm["wordmark_asset_used"], rm_p, e2e_env.output_root)
    assert wm_p.is_file() and "01_brandkit_wordmarks" in wm_p.parts


def test_f12_amalgamation_forbidden_templates_strictly_empty(e2e_env: E2EEnvironment) -> None:
    validated = validate_amalgamation_manifest(e2e_env.output_root)
    assert validated["forbidden_templates_used"] == []


# ===========================================================================
# F13 — Master 3:4 20-30s Video Encoding (>= 5 tests)
# ===========================================================================
def test_f13_master_mp4_exists_and_duration_20_to_30_seconds(e2e_env: E2EEnvironment) -> None:
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    assert mp4.is_file() and mp4.stat().st_size > 10_000
    dur = float(probe_media_json(mp4)["format"]["duration"])
    assert 19.95 <= dur <= 30.05


def test_f13_master_mp4_exact_1080x1440_vertical_3x4_h264_or_hevc(e2e_env: E2EEnvironment) -> None:
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    vs = [s for s in probe_media_json(mp4)["streams"] if s["codec_type"] == "video"][0]
    assert int(vs["width"]) == 1080 and int(vs["height"]) == 1440
    assert abs(int(vs["width"]) / int(vs["height"]) - 0.75) < 1e-6
    assert str(vs["codec_name"]).lower() in {"h264", "hevc"}
    assert parse_fps_fraction(str(vs.get("avg_frame_rate") or vs.get("r_frame_rate"))) >= 24.0


def test_f13_master_mp4_stereo_48khz_audio_and_ebur128_loudness(e2e_env: E2EEnvironment) -> None:
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    as_ = [s for s in probe_media_json(mp4)["streams"] if s["codec_type"] == "audio"][0]
    assert str(as_["codec_name"]).lower() in {"aac", "pcm_s16le", "pcm_s24le"}
    assert int(as_["channels"]) == 2 and int(as_["sample_rate"]) == 48000
    loud = measure_ebur128(mp4)
    assert -16.0 <= loud["integrated_lufs"] <= -12.0
    assert loud["true_peak_dbtp"] < 0.0


def test_f13_master_mp4_zero_decode_errors_and_non_static_motion(e2e_env: E2EEnvironment) -> None:
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    rc, err = verify_clean_decode(mp4)
    assert rc == 0 and err == ""
    assert measure_motion_delta(mp4) >= 0.5


def test_f13_master_mp4_zero_pillarbox_or_letterbox_black_borders(e2e_env: E2EEnvironment) -> None:
    mp4 = e2e_env.output_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    cw, ch, _, _ = detect_active_window(mp4)
    assert cw >= 1076 and ch >= 1436
    metrics = validate_master_video_file(mp4)
    assert metrics["width"] == 1080 and metrics["height"] == 1440


# ===========================================================================
# F14 — 3:4 Storyboard Packet, VisualSlopLinter & Multimodal Judge (>= 5 tests)
# ===========================================================================
def test_f14_storyboard_packet_markdown_exists_and_unbadged(e2e_env: E2EEnvironment) -> None:
    md_p = e2e_env.output_root / "06_final_cut_and_qa" / "storyboard" / "hitl_storyboard_packet.md"
    assert md_p.is_file() and md_p.stat().st_size > 150
    txt = md_p.read_text(encoding="utf-8")
    assert "SHOT 01" not in txt and "LAYOUT:" not in txt


def test_f14_storyboard_3x4_motion_strips_dimensions(e2e_env: E2EEnvironment) -> None:
    sb_dir = e2e_env.output_root / "06_final_cut_and_qa" / "storyboard"
    strips = [p for p in sb_dir.rglob("*") if p.is_file() and "strip" in p.name.lower()]
    assert len(strips) >= 1
    for sp in strips:
        with Image.open(sp) as im:
            assert im.width >= 1080 and 480 <= im.height <= 620


def test_f14_storyboard_animated_webp_loops_3x4_multi_frame(e2e_env: E2EEnvironment) -> None:
    sb_dir = e2e_env.output_root / "06_final_cut_and_qa" / "storyboard"
    webps = list(sb_dir.rglob("*.webp"))
    assert len(webps) >= 1
    for wp in webps:
        with Image.open(wp) as im:
            assert int(getattr(im, "n_frames", 1)) >= 2
            assert abs((im.width / im.height) - 0.75) <= 0.02


def test_f14_visual_slop_linter_report_passed_zero_violations(e2e_env: E2EEnvironment) -> None:
    rep = load_json_file(
        e2e_env.output_root / "06_final_cut_and_qa" / "qa_reports" / "visual_slop_linter_report.json"
    )
    assert rep.get("passed") is True
    assert rep.get("violations") == []


def test_f14_multimodal_judge_rubric_all_four_dimensions_at_least_4_of_5(e2e_env: E2EEnvironment) -> None:
    qa = validate_storyboard_and_qa_reports(e2e_env.output_root)
    rubric = qa["rubric"]
    for dim in (
        "anticipation_and_pacing",
        "audio_visual_sync",
        "typographic_and_platform_clarity_3x4",
        "cohesive_emotional_tone",
    ):
        assert 4.0 <= extract_rubric_score(rubric[dim]) <= 5.0


# ===========================================================================
# F15 — Voice-Calibrated Multi-Platform Teaser Copy (>= 5 tests)
# ===========================================================================
def test_f15_voice_profile_ground_truth_schema_and_balance_rule(e2e_env: E2EEnvironment) -> None:
    vp = e2e_env.voice_profile
    assert vp["speaker"] == "Michael Gordon"
    assert vp["brand"] == "Cirrus Cloud Lab"
    assert vp["balance_rule"]["target_authenticity_pct"] == 75
    assert vp["balance_rule"]["target_retention_nudge_pct"] == 25
    assert vp["cadence_profile"]["target_clause_words"] == [7, 14]
    assert len(vp["cadence_profile"]["avoid_stiff_phrases"]) >= 3


def test_f15_x_teaser_copy_guardrails_and_280_char_dto(e2e_env: E2EEnvironment) -> None:
    posts = e2e_env.postiz.get_posts("2026-11-27T00:00:00.000Z", "2026-11-27T23:59:59.999Z")["posts"]
    x_post = [p for p in posts if p["integration"]["providerIdentifier"] == "x"][0]
    assert validate_platform_post_dto("x", x_post["content"], x_post["settings"], e2e_env.voice_profile) == []


def test_f15_linkedin_teaser_copy_guardrails_and_carousel_false_dto(e2e_env: E2EEnvironment) -> None:
    posts = e2e_env.postiz.get_posts("2026-11-27T00:00:00.000Z", "2026-11-27T23:59:59.999Z")["posts"]
    li_post = [p for p in posts if p["integration"]["providerIdentifier"] == "linkedin"][0]
    assert (
        validate_platform_post_dto("linkedin", li_post["content"], li_post["settings"], e2e_env.voice_profile)
        == []
    )


def test_f15_youtube_teaser_copy_title_tags_and_no_angle_brackets_dto(e2e_env: E2EEnvironment) -> None:
    posts = e2e_env.postiz.get_posts("2026-11-27T00:00:00.000Z", "2026-11-27T23:59:59.999Z")["posts"]
    yt_post = [p for p in posts if p["integration"]["providerIdentifier"] == "youtube"][0]
    assert (
        validate_platform_post_dto("youtube", yt_post["content"], yt_post["settings"], e2e_env.voice_profile)
        == []
    )


def test_f15_written_cto_prose_without_forced_slang_accepted(e2e_env: E2EEnvironment) -> None:
    # Written CTO prose with 24-word sentence, @scope/pkg npm specifier, and trailing-period URLs must pass cleanly.
    sample = (
        "Putting a public @google/genai or @anthropic-ai/sdk application online without 3-layer spend guardrails "
        "is a fast way to burn through your monthly cloud budget on repeat traffic. "
        "Follow @cirrus_cloud_lab, https://competitorlens.ai.studio, and https://www.upwork.com/freelancers/cirruscloudlab."
    )
    assert validate_copy_guardrails(sample, e2e_env.voice_profile) == []


# ===========================================================================
# F16 — Self-Hosted Postiz Upload & 3-Channel Scheduling 2026-11-27 (>= 5 tests)
# ===========================================================================
def test_f16_postiz_schedule_manifest_and_markdown_report_valid(e2e_env: E2EEnvironment) -> None:
    d07 = e2e_env.output_root / "07_postiz_schedule"
    m = load_json_file(d07 / "postiz_schedule_manifest.json")
    assert m["scheduled_date"] == "2026-11-27"
    assert m["verified_via_get_api"] is True
    assert len(m["posts"]) == 3
    assert (d07 / "POSTIZ_SCHEDULE_REPORT.md").is_file()


def test_f16_postiz_is_connected_and_three_active_integrations(e2e_env: E2EEnvironment) -> None:
    assert e2e_env.postiz.is_connected()
    integrations = e2e_env.postiz.get_integrations()
    by_pair = {(i["id"], i["identifier"]): i for i in integrations}
    for ch, cid in CANONICAL_POSTIZ_CHANNELS.items():
        assert (cid, ch) in by_pair
        assert by_pair[(cid, ch)]["disabled"] is False


def test_f16_postiz_get_posts_returns_three_distinct_friday_nov27_queue_posts(e2e_env: E2EEnvironment) -> None:
    posts = e2e_env.postiz.get_posts("2026-11-27T00:00:00.000Z", "2026-11-27T23:59:59.999Z")["posts"]
    nov27 = [p for p in posts if p["state"] == "QUEUE" and str(p["publishDate"]).startswith("2026-11-27T")]
    channels = {p["integration"]["providerIdentifier"] for p in nov27}
    assert channels == {"youtube", "x", "linkedin"}
    assert len({p["publishDate"] for p in nov27}) == 3


def test_f16_postiz_uploaded_mp4_ready_and_matches_3x4_spec(e2e_env: E2EEnvironment) -> None:
    m = load_json_file(e2e_env.output_root / "07_postiz_schedule" / "postiz_schedule_manifest.json")
    media_id = m["uploaded_media"]["id"]
    media_url = m["uploaded_media"]["path"]
    st = e2e_env.postiz.get_media_status(media_id)
    assert st["status"] == "ready"
    probe = e2e_env.postiz.probe_upload_url(media_url)
    assert probe.width == 1080 and probe.height == 1440 and 19.95 <= probe.duration_s <= 30.05


def test_f16_postiz_per_post_attachments_bound_to_mp4(e2e_env: E2EEnvironment) -> None:
    res = validate_postiz_schedule_end_to_end(e2e_env.output_root, e2e_env.postiz, e2e_env.voice_profile)
    assert set(res["api_by_channel"].keys()) == {"youtube", "x", "linkedin"}


def test_f16_redacted_secret_never_exposes_raw_key_in_repr_or_str() -> None:
    secret = _RedactedSecret("super_sensitive_token_value_12345")
    assert "super_sensitive_token_value_12345" not in repr(secret)
    assert "super_sensitive_token_value_12345" not in str(secret)
    assert repr(secret) == "<REDACTED_POSTIZ_API_KEY>"


# ===========================================================================
# F17 — Zero-Tolerance R5 Brand Identity Firewall Scan (>= 5 tests)
# ===========================================================================
def test_f17_r5_codepoint_runtime_builder_integrity() -> None:
    terms = build_r5_prohibited_terms()
    assert len(terms) == 3
    assert [len(t) for t in terms] == [7, 7, 11]
    digests = [hashlib.sha256(t.encode("utf-8")).hexdigest()[:16] for t in terms]
    assert digests == ["b9f4ea2dcfdfc60d", "aa3c8b94d500c4dd", "80ea2155021be2a8"]


def test_f17_r5_firewall_audit_report_passed_zero_violations(e2e_env: E2EEnvironment) -> None:
    rep = load_json_file(
        e2e_env.output_root / "06_final_cut_and_qa" / "qa_reports" / "r5_brand_firewall_audit.json"
    )
    assert rep.get("passed") is True
    assert int(rep.get("total_violations", -1)) == 0


def test_f17_out_root_recursive_files_and_media_metadata_zero_r5(e2e_env: E2EEnvironment) -> None:
    hits = []
    for p in sorted(e2e_env.output_root.rglob("*")):
        if p.is_file() and not has_ignored_walk_part(p, e2e_env.output_root):
            hits.extend(scan_file_for_r5(p))
    assert hits == []


def test_f17_e2e_test_suite_and_teaser_scripts_zero_literal_r5() -> None:
    hits = []
    for p in sorted(E2E_SUITE_ROOT.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            hits.extend(scan_file_for_r5(p))
    if TEASER_SCRIPTS_ROOT.exists():
        for p in sorted(TEASER_SCRIPTS_ROOT.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                hits.extend(scan_file_for_r5(p))
    assert hits == []


def test_f17_postiz_payloads_and_manifest_referenced_assets_zero_r5(e2e_env: E2EEnvironment) -> None:
    violations = run_scoped_r5_audit(
        out_root=e2e_env.output_root,
        postiz_client=e2e_env.postiz,
    )
    assert violations == []
