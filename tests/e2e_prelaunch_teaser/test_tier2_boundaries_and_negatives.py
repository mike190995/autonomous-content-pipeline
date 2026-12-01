"""Tier 2: Boundary Value Analysis & Negative Fault-Injection Tests across F1-F17.

Minimum floor: >= 85 tests (>= 5 boundary/negative fault-injection tests per feature F1..F17).
Executes with 0 skips in BOTH --self-test and live M5 mode using isolated sandbox clones.
Zero-Literal R5 Hygiene: 0 literal occurrences of R5 prohibited strings in source.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Callable
import urllib.error
import urllib.request

from PIL import Image, PngImagePlugin
import pytest

from .conftest import E2EEnvironment
from .helpers import (
    FFMPEG_BIN,
    build_r5_prohibited_terms,
    check_scene_source_anti_slop,
    count_unmanifested_scene_text_slots,
    parse_ecproj_summary,
    run_scoped_r5_audit,
    scan_file_for_r5,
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
    validate_platform_post_dto,
    validate_postiz_schedule_end_to_end,
    validate_stock_and_3d_manifest,
    validate_storyboard_and_qa_reports,
    validate_wordmark_suite,
)
from .self_test_factory import MockPostizServer

pytestmark = pytest.mark.tier2


# ===========================================================================
# F1 — Envato Persistent Session Check Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f01_neg_relogin_required_contradicts_session_active(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    sp = root / "00_envato_session_and_lookbook" / "envato_session_status.json"
    data = json.loads(sp.read_text(encoding="utf-8"))
    data["session_active"] = True
    data["relogin_required"] = True
    sp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="relogin_required"):
        validate_envato_session(root)


def test_f01_neg_session_active_when_cookies_missing(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    sp = root / "00_envato_session_and_lookbook" / "envato_session_status.json"
    data = json.loads(sp.read_text(encoding="utf-8"))
    data["cookies_present"] = False
    data["session_active"] = True
    data["relogin_required"] = False
    sp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="cookies_present"):
        validate_envato_session(root)


def test_f01_neg_fewer_than_three_envato_reference_benchmarks(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    sp = root / "00_envato_session_and_lookbook" / "envato_session_status.json"
    data = json.loads(sp.read_text(encoding="utf-8"))
    data["reference_benchmarks"] = data["reference_benchmarks"][:2]
    sp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="reference_benchmarks"):
        validate_envato_session(root)


def test_f01_neg_missing_envato_reference_uuid(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    sp = root / "00_envato_session_and_lookbook" / "envato_session_status.json"
    data = json.loads(sp.read_text(encoding="utf-8"))
    data["reference_benchmarks"][2]["url"] = "https://app.envato.com/search/video-templates/00000000"
    sp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="UUID"):
        validate_envato_session(root)


def test_f01_boundary_relogin_required_true_accepted_and_bad_profile_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    sp = root / "00_envato_session_and_lookbook" / "envato_session_status.json"
    data = json.loads(sp.read_text(encoding="utf-8"))
    # Valid boundary: expired session cleanly reported as relogin_required=True
    data["cookies_unexpired"] = False
    data["session_active"] = False
    data["relogin_required"] = True
    sp.write_text(json.dumps(data), encoding="utf-8")
    assert validate_envato_session(root)["relogin_required"] is True

    # Invalid profile_dir must fail
    data["profile_dir"] = "data/browser_profile/wrong_profile"
    sp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="profile_dir"):
        validate_envato_session(root)


# ===========================================================================
# F2 — Envato Candidate Lookbook Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f02_neg_aep_or_mogrt_used_in_cut_true(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    mp = root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["aep_or_mogrt_used_in_cut"] = True
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="aep_or_mogrt_used_in_cut"):
        validate_candidate_lookbook(root)


def test_f02_neg_empty_candidates_list(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    mp = root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["candidates"] = []
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="non-empty"):
        validate_candidate_lookbook(root)


def test_f02_neg_missing_candidate_preview_file_on_disk(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    (root / "00_envato_session_and_lookbook" / "lookbook_previews" / "cand_01_particles.png").unlink()
    with pytest.raises(AssertionError, match="missing or empty"):
        validate_candidate_lookbook(root)


def test_f02_neg_zero_byte_candidate_preview_file(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    (root / "00_envato_session_and_lookbook" / "lookbook_previews" / "cand_01_particles.png").write_bytes(b"")
    with pytest.raises(AssertionError, match="missing or empty"):
        validate_candidate_lookbook(root)


def test_f02_neg_stray_mogrt_template_inside_lookbook_dir(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    (root / "00_envato_session_and_lookbook" / "lookbook_previews" / "bad_template.mogrt").write_bytes(b"MOGRT")
    with pytest.raises(AssertionError, match="Forbidden .aep/.mogrt"):
        validate_candidate_lookbook(root)


def test_f02_neg_nested_aep_template_or_audio_preview_url_in_lookbook_metadata(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["00_envato_session_and_lookbook"])
    mp = root / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["candidates"][0]["downloaded_template_path"] = "data/assets/envato_elements/cyber_teaser.aep"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden_template"):
        validate_candidate_lookbook(root)

    m["candidates"][0].pop("downloaded_template_path")
    m["candidates"][1]["preview_audio_url"] = "https://api.envato.com/v1/market/audio-previews/9911.mp3"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden_audio_preview"):
        validate_candidate_lookbook(root)


# ===========================================================================
# F3 — brandkit Wordmark Suite Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f03_neg_fewer_than_four_wordmark_options(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks"])
    mp = root / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["options"] = m["options"][:3]
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match=">= 4"):
        validate_wordmark_suite(root)


def test_f03_neg_wordmark_png_width_below_1080px(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks"])
    narrow = Image.new("RGBA", (1079, 300), (0, 0, 0, 0))
    narrow.putpixel((100, 100), (255, 255, 255, 255))
    narrow.save(root / "01_brandkit_wordmarks" / "option_02_transparent.png")
    with pytest.raises(AssertionError, match="minimum width 1080"):
        validate_wordmark_suite(root)


def test_f03_neg_wordmark_transparent_png_opaque_no_alpha(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks"])
    opaque = Image.new("RGBA", (1200, 320), (12, 18, 34, 255))
    opaque.save(root / "01_brandkit_wordmarks" / "option_03_transparent.png")
    with pytest.raises(AssertionError, match="alpha=0"):
        validate_wordmark_suite(root)


def test_f03_neg_duplicate_identical_wordmark_svg_or_raster(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks"])
    wm = root / "01_brandkit_wordmarks"
    shutil.copy2(wm / "option_01.svg", wm / "option_04.svg")
    with pytest.raises(AssertionError, match="Duplicate identical SVG"):
        validate_wordmark_suite(root)


def test_f03_neg_malformed_svg_xml_or_invalid_selected_option_id(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks"])
    mp = root / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["selected_option_id"] = "option_99"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="selected_option_id"):
        validate_wordmark_suite(root)


def test_f03_neg_duplicate_wordmark_plate_png_or_mismatched_selected_path(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks"])
    wm = root / "01_brandkit_wordmarks"
    shutil.copy2(wm / "option_01_plate.png", wm / "option_02_plate.png")
    with pytest.raises(AssertionError, match="Duplicate identical wordmark PNG"):
        validate_wordmark_suite(root)

    root2 = clone_baseline(["01_brandkit_wordmarks"])
    mp2 = root2 / "01_brandkit_wordmarks" / "wordmark_manifest.json"
    m2 = json.loads(mp2.read_text(encoding="utf-8"))
    m2["selected_option_id"] = "option_01"
    m2["selected_transparent_png_path"] = "option_03_transparent.png"
    mp2.write_text(json.dumps(m2), encoding="utf-8")
    with pytest.raises(AssertionError, match="selected_transparent_png_path"):
        validate_wordmark_suite(root2)


# ===========================================================================
# F4 — Pre-Render Execution Plan Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f04_neg_wrong_aspect_ratio_9x16_in_scene_manifest(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["02_execution_plan"])
    mp = root / "02_execution_plan" / "teaser_scene_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["aspect_ratio"] = "9:16"
    m["height"] = 1920
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="3:4"):
        validate_execution_plan(root)


def test_f04_neg_voiceover_enabled_or_envato_templates_used_true(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["02_execution_plan"])
    mp = root / "02_execution_plan" / "teaser_scene_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["voiceover_enabled"] = True
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="voiceover_enabled"):
        validate_execution_plan(root)


def test_f04_neg_scene_timeline_gap_or_overlap_exceeding_50ms(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["02_execution_plan"])
    mp = root / "02_execution_plan" / "teaser_scene_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["scenes"][1]["start_s"] = 4.6  # 0.6s gap after 4.0s
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="Timeline gap/overlap"):
        validate_execution_plan(root)


def test_f04_neg_missing_featured_platform_or_engineering_pillar(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["02_execution_plan"])
    mp = root / "02_execution_plan" / "teaser_scene_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["featured_platforms"] = m["featured_platforms"][:5]
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="Missing featured platforms"):
        validate_execution_plan(root)


def test_f04_neg_reverse_mtime_execution_plan_newer_than_final_mp4(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(
        [
            "00_envato_session_and_lookbook",
            "01_brandkit_wordmarks",
            "02_execution_plan",
            "06_final_cut_and_qa",
        ]
    )
    mp4 = root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    plan_md = root / "02_execution_plan" / "TEASER_EXECUTION_PLAN.md"
    late_ts = mp4.stat().st_mtime + 120.0
    os.utime(plan_md, (late_ts, late_ts))
    with pytest.raises(AssertionError, match="Pre-render gate ordering violated"):
        validate_mtime_prerender_ordering(root)


def test_f04_neg_wordmark_svg_or_lookbook_manifest_newer_than_final_mp4(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(
        [
            "00_envato_session_and_lookbook",
            "01_brandkit_wordmarks",
            "02_execution_plan",
            "06_final_cut_and_qa",
        ]
    )
    mp4 = root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    late_ts = mp4.stat().st_mtime + 95.0
    os.utime(root / "01_brandkit_wordmarks" / "option_02.svg", (late_ts, late_ts))
    with pytest.raises(AssertionError, match="Pre-render gate ordering violated"):
        validate_mtime_prerender_ordering(root)

    root2 = clone_baseline(
        [
            "00_envato_session_and_lookbook",
            "01_brandkit_wordmarks",
            "02_execution_plan",
            "06_final_cut_and_qa",
        ]
    )
    mp4_2 = root2 / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    os.utime(
        root2 / "00_envato_session_and_lookbook" / "candidate_lookbook_manifest.json",
        (mp4_2.stat().st_mtime + 95.0, mp4_2.stat().st_mtime + 95.0),
    )
    with pytest.raises(AssertionError, match="Pre-render gate ordering violated"):
        validate_mtime_prerender_ordering(root2)


def test_f04_neg_voiceover_or_mogrt_shortcut_nested_in_scene_manifest(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["02_execution_plan"])
    mp = root / "02_execution_plan" / "teaser_scene_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["scenes"][1]["voice_track"] = "assets/audio/voiceovers/narrator_intro.wav"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden_voiceover"):
        validate_execution_plan(root)

    m["scenes"][1].pop("voice_track")
    m["scenes"][2]["template_source"] = "templates/glitch_opener.mogrt"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden_template"):
        validate_execution_plan(root)


def test_f04_neg_scene_headline_with_ai_cliche_pricing_or_watermark_brand_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["02_execution_plan"])
    mp = root / "02_execution_plan" / "teaser_scene_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["scenes"][0]["headline"] = "Unleash This Game-Changer at $99/hr — PULSE MEDIA"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="copy/watermark guardrails"):
        validate_execution_plan(root)


# ===========================================================================
# F5 — AI Video Clips (Veo 3.1) Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f05_neg_zero_ai_video_clips(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    mp.write_text(json.dumps({"clips": []}), encoding="utf-8")
    with pytest.raises(AssertionError, match="1 or 2 AI video clips"):
        validate_ai_video_manifest(root)


def test_f05_neg_three_ai_video_clips_exceeds_max_two(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["clips"].append(dict(m["clips"][0], clip_id="veo_clip_03"))
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="1 or 2 AI video clips"):
        validate_ai_video_manifest(root)


def test_f05_neg_ai_video_clip_wrong_aspect_9x16_mp4(
    clone_baseline: Callable[[list[str] | None], Path],
    negative_media: dict[str, Path],
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    shutil.copy2(
        negative_media["aspect_9x16_mp4"],
        root / "03_raw_and_generated_assets" / "ai_video" / "veo_clip_01.mp4",
    )
    with pytest.raises(AssertionError, match="1080x1440"):
        validate_ai_video_manifest(root)


def test_f05_neg_ai_video_clip_corrupt_mp4(
    clone_baseline: Callable[[list[str] | None], Path],
    negative_media: dict[str, Path],
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    shutil.copy2(
        negative_media["corrupt_mp4"],
        root / "03_raw_and_generated_assets" / "ai_video" / "veo_clip_01.mp4",
    )
    with pytest.raises(AssertionError, match="decode error"):
        validate_ai_video_manifest(root)


def test_f05_neg_ai_video_gcp_project_r5_violation(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "ai_video" / "ai_video_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    t1 = build_r5_prohibited_terms()[0].lower()
    m["clips"][0]["gcp_project"] = f"{t1}-prod-123"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="violates R5"):
        validate_ai_video_manifest(root)


# ===========================================================================
# F6 — Stock Media, 3D .glb & Raw Assets Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f06_neg_empty_models_3d_or_stock_assets(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["models_3d"] = []
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="models_3d must be non-empty"):
        validate_stock_and_3d_manifest(root)


def test_f06_neg_corrupt_glb_invalid_magic_header(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    glb = root / "03_raw_and_generated_assets" / "stock_and_3d" / "cloud_rack_module.glb"
    glb.write_bytes(b"NOT_GLTF_BINARY_HEADER_DATA")
    with pytest.raises(AssertionError, match="magic header"):
        validate_stock_and_3d_manifest(root)


def test_f06_neg_aep_or_mogrt_template_in_asset_manifest(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    s3d = root / "03_raw_and_generated_assets" / "stock_and_3d"
    (s3d / "opener.aep").write_bytes(b"AEP")
    mp = s3d / "asset_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["envato_raw_assets"].append("opener.aep")
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="\\.aep/\\.mogrt"):
        validate_stock_and_3d_manifest(root)


def test_f06_neg_quarantined_audiojungle_asset_in_manifest(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["envato_raw_assets"].append("data/assets/_quarantine_audiojungle/preview_riser.mp3")
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="AudioJungle"):
        validate_stock_and_3d_manifest(root)


def test_f06_neg_contaminated_sibling_license_receipt_r5(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    rec = (
        root
        / "03_raw_and_generated_assets"
        / "stock_and_3d"
        / "envato_clean_sfx"
        / "license_receipt.json"
    )
    t1 = build_r5_prohibited_terms()[0]
    rec.write_text(json.dumps({"project_license_name": f"{t1}_Content_OS"}), encoding="utf-8")
    with pytest.raises(AssertionError, match="license_receipt.json"):
        validate_stock_and_3d_manifest(root)


def test_f06_neg_nested_aep_in_asset_manifest_metadata_dict(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "stock_and_3d" / "asset_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["stock_assets"] = [{"path": "datacenter_corridor_stock.png", "bundled_ae_project": "pack/promo_01.aep"}]
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden_template"):
        validate_stock_and_3d_manifest(root)


# ===========================================================================
# F7 — 6 Featured Platform Plates Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f07_neg_only_five_of_six_platforms_present(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "platform_plates" / "platform_plates_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["platforms"].pop("Meridian", None)
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="Meridian"):
        validate_platform_plates_manifest(root)


def test_f07_neg_unknown_unmapped_platform_name(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "platform_plates" / "platform_plates_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["platforms"]["UnrelatedRandomSaaS"] = "plate_01.png"
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(AssertionError, match="Unrecognized portfolio platform"):
        validate_platform_plates_manifest(root)


def test_f07_neg_low_resolution_thumbnail_plate_below_600px(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    tiny = Image.new("RGB", (400, 520), (20, 40, 80))
    tiny.putpixel((10, 10), (255, 255, 255))
    tiny.save(root / "03_raw_and_generated_assets" / "platform_plates" / "plate_01.png")
    with pytest.raises(AssertionError, match="too low-res"):
        validate_platform_plates_manifest(root)


def test_f07_neg_blank_solid_color_placeholder_plate(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    blank = Image.new("RGB", (1080, 1440), (15, 23, 42))
    blank.save(root / "03_raw_and_generated_assets" / "platform_plates" / "plate_02.png")
    with pytest.raises(AssertionError, match="blank/solid"):
        validate_platform_plates_manifest(root)


def test_f07_boundary_platform_alias_urls_and_list_schema_accepted(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["03_raw_and_generated_assets"])
    mp = root / "03_raw_and_generated_assets" / "platform_plates" / "platform_plates_manifest.json"
    alias_entries = [
        {"name": "https://competitorlens.ai.studio/", "path": "plate_01.png"},
        {"name": "Meridian", "path": "plate_02.png"},
        {"name": "QuoteAudit Bilingual (EN/ES)", "path": "plate_03.png"},
        {"name": "FlowDoc AI", "path": "plate_04.png"},
        {"name": "https://lenscapecompany.com/", "path": "plate_05.png"},
        {"name": "https://thenook.shop/", "path": "plate_06.png"},
    ]
    mp.write_text(json.dumps({"platforms": alias_entries}), encoding="utf-8")
    resolved = validate_platform_plates_manifest(root)
    assert len(resolved) == 6


# ===========================================================================
# F8 — Instrumental Score & Beat Grid Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f08_neg_voiceover_present_true_in_audio_manifest(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    ap = root / "04_audio" / "audio_manifest.json"
    am = json.loads(ap.read_text(encoding="utf-8"))
    am["voiceover_present"] = True
    ap.write_text(json.dumps(am), encoding="utf-8")
    with pytest.raises(AssertionError, match="voiceover_present"):
        validate_audio_score_and_beat_grid(root)


def test_f08_neg_vo_video_13_referenced_in_audio_manifest(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    ap = root / "04_audio" / "audio_manifest.json"
    am = json.loads(ap.read_text(encoding="utf-8"))
    am["notes"] = "unused assets/audio/voiceovers/vo_video_13.wav"
    ap.write_text(json.dumps(am), encoding="utf-8")
    with pytest.raises(AssertionError, match="Forbidden voiceover"):
        validate_audio_score_and_beat_grid(root)


def test_f08_neg_unsorted_or_duplicate_beat_timestamps(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    bp = root / "04_audio" / "beat_timing.json"
    bt = json.loads(bp.read_text(encoding="utf-8"))
    bt["beats"] = [0.0, 0.5, 1.5, 1.2, 2.0, 2.5, 3.0, 3.5, 4.0]
    bp.write_text(json.dumps(bt), encoding="utf-8")
    with pytest.raises(AssertionError, match="strictly ascending"):
        validate_audio_score_and_beat_grid(root)


def test_f08_neg_too_few_beat_timestamps_or_zero_bpm(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    bp = root / "04_audio" / "beat_timing.json"
    bp.write_text(json.dumps({"bpm": 0.0, "beats": [0.0, 1.0]}), encoding="utf-8")
    with pytest.raises(AssertionError, match="Invalid BPM"):
        validate_audio_score_and_beat_grid(root)


def test_f08_neg_wrong_non_ace_step_bgm_engine(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    ap = root / "04_audio" / "audio_manifest.json"
    am = json.loads(ap.read_text(encoding="utf-8"))
    am["bgm_engine"] = "GenericRoyaltyLoop"
    ap.write_text(json.dumps(am), encoding="utf-8")
    with pytest.raises(AssertionError, match="ACE-Step"):
        validate_audio_score_and_beat_grid(root)


# ===========================================================================
# F9 — Sound Design & Master WAV Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f09_neg_overloud_clipped_master_wav_rejected(
    negative_media: dict[str, Path],
) -> None:
    with pytest.raises(AssertionError, match="outside \\[-16.0, -12.0\\]"):
        validate_master_wav_file(negative_media["loud_clipped_wav"])


def test_f09_neg_underloud_quiet_master_wav_rejected(
    negative_media: dict[str, Path],
) -> None:
    with pytest.raises(AssertionError, match="outside \\[-16.0, -12.0\\]"):
        validate_master_wav_file(negative_media["quiet_underloud_wav"])


def test_f09_neg_mono_22khz_master_wav_rejected(
    negative_media: dict[str, Path],
) -> None:
    with pytest.raises(AssertionError, match="48000 Hz"):
        validate_master_wav_file(negative_media["mono_22k_wav"])


def test_f09_neg_watermark_free_false_or_audiojungle_cue(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    ap = root / "04_audio" / "audio_manifest.json"
    am = json.loads(ap.read_text(encoding="utf-8"))
    am["sfx_cues"].append({"cue_id": "bad", "time_s": 5.0, "source": "_quarantine_audiojungle/wm.mp3"})
    ap.write_text(json.dumps(am), encoding="utf-8")
    with pytest.raises(AssertionError, match="AudioJungle"):
        validate_audio_master_and_sfx(root)


def test_f09_neg_sfx_cue_timestamp_past_audio_duration(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["04_audio"])
    ap = root / "04_audio" / "audio_manifest.json"
    am = json.loads(ap.read_text(encoding="utf-8"))
    am["sfx_cues"][0]["time_s"] = 42.0
    ap.write_text(json.dumps(am), encoding="utf-8")
    with pytest.raises(AssertionError, match="timestamp out of bounds"):
        validate_audio_master_and_sfx(root)


# ===========================================================================
# F10 — Bespoke motion-studio 3:4 Scenes Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f10_neg_empty_motion_studio_scenes_list(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["motion_studio_scenes"] = []
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="motion_studio_scenes must be a non-empty"):
        validate_motion_studio_scenes(root)


def test_f10_neg_motion_studio_scene_with_draw_subtitle_bar_slop(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    html_p = root / "05_scenes" / "motion_studio_01.html"
    html_p.write_text("<script>function render(){ drawSubtitleBar(ctx, 'hello'); }</script>", encoding="utf-8")
    with pytest.raises(AssertionError, match="drawSubtitleBar"):
        validate_motion_studio_scenes(root)


def test_f10_neg_motion_studio_scene_with_double_slash_telemetry_header(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    html_p = root / "05_scenes" / "motion_studio_02.html"
    html_p.write_text('<script>const header = "BEAT_01 // TELEMETRY";</script>', encoding="utf-8")
    with pytest.raises(AssertionError, match="telemetry_double_slash_header"):
        validate_motion_studio_scenes(root)


def test_f10_neg_motion_studio_scene_exceeding_two_text_slots(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["motion_studio_scenes"][0]["text_slots"] = ["Slot 1", "Slot 2", "Slot 3"]
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="<=2 text slots"):
        validate_motion_studio_scenes(root)


def test_f10_neg_motion_studio_clip_9x16_wrong_aspect(
    clone_baseline: Callable[[list[str] | None], Path],
    negative_media: dict[str, Path],
) -> None:
    root = clone_baseline(["05_scenes"])
    shutil.copy2(negative_media["aspect_9x16_mp4"], root / "05_scenes" / "ms_scene_01.mp4")
    with pytest.raises(AssertionError, match="1080x1440"):
        validate_motion_studio_scenes(root)


def test_f10_boundary_directory_project_path_with_comments_and_node_modules_accepted(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    d05 = root / "05_scenes"
    proj_dir = d05 / "ms_proj_01"
    (proj_dir / "node_modules" / "vendor_pkg").mkdir(parents=True, exist_ok=True)
    # Vendor JS in node_modules must be ignored by rglob & directory walkers
    (proj_dir / "node_modules" / "vendor_pkg" / "index.js").write_text(
        'function drawSubtitleBar() { return "ENVATO AE PACK .aep"; }\n', encoding="utf-8"
    )
    (proj_dir / "index.html").write_text(
        "<!doctype html><html><body>"
        "<!-- Compliance comment: zero .aep or .mogrt templates, no drawSubtitleBar -->"
        "<h1>Cloud Run Systems</h1><p>3-Layer Spend Guardrails</p>"
        "<script>\n// Clean 3:4 scene: zero .aep/.mogrt, no drawSubtitleBar\nconst fps = 30;\n</script>"
        "</body></html>\n",
        encoding="utf-8",
    )
    rp = d05 / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["motion_studio_scenes"][0] = {
        "scene_id": "S03",
        "project_path": "ms_proj_01",
        "clip_path": "ms_scene_01.mp4",
    }
    rp.write_text(json.dumps(rm), encoding="utf-8")
    validated = validate_motion_studio_scenes(root)
    assert len(validated) >= 2


def test_f10_neg_html_dom_double_slash_corner_counter_cards_and_unmanifested_slots(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    dom_slop_issues = check_scene_source_anti_slop(
        "<!doctype html><html><body><h1>CATEGORY // SUBTITLE</h1><p>01/08</p></body></html>"
    )
    assert any("telemetry_double_slash_header" in i for i in dom_slop_issues)
    assert any("scene_counter_marker" in i for i in dom_slop_issues)

    title_case_ds = check_scene_source_anti_slop('ctx.fillText("BEAT 01 // Cloud Run", 80, 120);')
    assert any("telemetry_double_slash_header" in i for i in title_case_ds)

    card_stack_issues = check_scene_source_anti_slop(
        "<html><body><div class='card'>A</div><div class='card'>B</div><div class='card'>C</div></body></html>"
    )
    assert any("stacked_dom_cards" in i for i in card_stack_issues)

    root = clone_baseline(["05_scenes"])
    d05 = root / "05_scenes"
    (d05 / "motion_studio_01.html").write_text(
        "<!doctype html><html><body>"
        "<h1>Slot One</h1><h2>Slot Two</h2><p>Slot Three</p><div class='badge'>Slot Four</div>"
        "</body></html>",
        encoding="utf-8",
    )
    rp = d05 / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["motion_studio_scenes"][0].pop("text_slots", None)
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="<=2 text slots"):
        validate_motion_studio_scenes(root)


def test_f10_boundary_and_neg_html5_void_tags_and_a1_ui_mockup_spans(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    html5_overloaded = (
        '<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="a.css"></head>'
        '<body><h1>1</h1><h2>2</h2><p>3</p><div class="badge">4</div></body></html>'
    )
    assert count_unmanifested_scene_text_slots(html5_overloaded) == 4

    root_bad = clone_baseline(["05_scenes"])
    d05_bad = root_bad / "05_scenes"
    (d05_bad / "motion_studio_01.html").write_text(html5_overloaded, encoding="utf-8")
    rp_bad = d05_bad / "scene_render_manifest.json"
    rm_bad = json.loads(rp_bad.read_text(encoding="utf-8"))
    rm_bad["motion_studio_scenes"][0].pop("text_slots", None)
    rp_bad.write_text(json.dumps(rm_bad), encoding="utf-8")
    with pytest.raises(AssertionError, match="<=2 text slots"):
        validate_motion_studio_scenes(root_bad)

    html5_a1_clean = (
        '<!doctype html><html><head><meta charset="utf-8" /></head>'
        '<body><img data-layout-ignore src="a.png"><h1>Head<br>2</h1>'
        '<div class="callout">Sub</div>'
        '<div class="ui"><span>urlContext</span><span>200 OK</span><span>14ms</span></div></body></html>'
    )
    assert count_unmanifested_scene_text_slots(html5_a1_clean) == 2

    multi_scene_html = (
        "<!doctype html><html><head><meta charset='utf-8'></head><body>"
        "<section class='scene'><h1>Beat One</h1><div class='callout'>Sub One</div></section>"
        "<section class='scene'><h1>Beat Two</h1><div class='callout'>Sub Two</div></section>"
        "</body></html>"
    )
    assert count_unmanifested_scene_text_slots(multi_scene_html) == 2

    root_ok = clone_baseline(["05_scenes"])
    d05_ok = root_ok / "05_scenes"
    (d05_ok / "motion_studio_01.html").write_text(html5_a1_clean, encoding="utf-8")
    rp_ok = d05_ok / "scene_render_manifest.json"
    rm_ok = json.loads(rp_ok.read_text(encoding="utf-8"))
    rm_ok["motion_studio_scenes"][0].pop("text_slots", None)
    rp_ok.write_text(json.dumps(rm_ok), encoding="utf-8")
    validated_ok = validate_motion_studio_scenes(root_ok)
    assert len(validated_ok) >= 1


def test_f10_f11_boundary_html_title_and_ecproj_comp_name_scene_01_accepted_vs_visible_badge_rejected(
    tmp_path: Path,
) -> None:
    clean_html_title = (
        "<!doctype html><html><head><title>Cirrus Cloud Lab — Scene 01</title></head>"
        "<body><h1>Clean</h1></body></html>"
    )
    assert check_scene_source_anti_slop(clean_html_title) == []

    clean_tsx_fn = (
        "export function Scene01() {\n"
        "  // SCENE 01/08 internal dev note\n"
        "  return <div id=\"scene01\"><h1>Clean</h1></div>;\n"
        "}\n"
    )
    assert check_scene_source_anti_slop(clean_tsx_fn) == []

    clean_ecproj = tmp_path / "scene_01_ignition.ecproj.json"
    clean_ecproj.write_text(
        json.dumps(
            {
                "version": "1.3",
                "composition": {"name": "Scene 01 Ignition", "width": 1080, "height": 1440, "fps": 30},
                "cli_commands": [
                    {"command": "layer.newCamera", "params": {"name": "SCENE 01 CAM"}},
                    {"command": "layer.newText", "params": {"name": "SCENE 01 HEADLINE", "text": "Cloud Run Guardrails"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    assert check_scene_source_anti_slop(clean_ecproj.read_text(encoding="utf-8")) == []
    ec_summary = parse_ecproj_summary(clean_ecproj)
    assert ec_summary["width"] == 1080 and ec_summary["height"] == 1440 and ec_summary["has_3d_or_camera"] is True

    vis_h1_hits = check_scene_source_anti_slop("<!doctype html><html><body><h1>SCENE 01</h1></body></html>")
    assert any("scene_counter_marker" in h for h in vis_h1_hits)

    vis_slash_hits = check_scene_source_anti_slop("<!doctype html><html><body><span>01/08</span></body></html>")
    assert any("scene_counter_marker" in h for h in vis_slash_hits)

    bad_ecproj = tmp_path / "bad_visible_scene_badge.ecproj.json"
    bad_ecproj.write_text(
        json.dumps(
            {
                "version": "1.3",
                "composition": {"name": "Scene 01 Ignition", "width": 1080, "height": 1440, "fps": 30},
                "cli_commands": [
                    {"command": "layer.newCamera", "params": {"name": "Cam"}},
                    {"command": "layer.newText", "params": {"name": "CornerBadge", "text": "SCENE 01"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    assert any("scene_counter_marker" in h for h in check_scene_source_anti_slop(bad_ecproj.read_text(encoding="utf-8")))
    with pytest.raises(AssertionError, match="scene_counter_marker"):
        parse_ecproj_summary(bad_ecproj)


# ===========================================================================
# F11 — EffectCraft 3D Z-Depth Stages Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f11_neg_empty_effectcraft_scenes_list(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["effectcraft_scenes"] = []
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="effectcraft_scenes must be a non-empty"):
        validate_effectcraft_scenes(root)


def test_f11_neg_ecproj_wrong_comp_dimensions_1920x1080(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    ecp = root / "05_scenes" / "ec_stage_01.ecproj"
    data = json.loads(ecp.read_text(encoding="utf-8"))
    data["items"]["1"]["kind"]["width"] = 1920
    data["items"]["1"]["kind"]["height"] = 1080
    ecp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="1080x1440"):
        validate_effectcraft_scenes(root)


def test_f11_neg_ecproj_gpu_acceleration_disabled(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    ecp = root / "05_scenes" / "ec_stage_01.ecproj"
    data = json.loads(ecp.read_text(encoding="utf-8"))
    data["settings"]["gpu_acceleration"] = False
    ecp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="gpu_acceleration"):
        validate_effectcraft_scenes(root)


def test_f11_neg_ecproj_exceeding_two_text_layers_or_slop_token(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    ecp = root / "05_scenes" / "ec_stage_01.ecproj"
    data = json.loads(ecp.read_text(encoding="utf-8"))
    data["items"]["1"]["kind"]["layers"].extend(
        [{"type": "Text", "text": "Extra 2"}, {"type": "Text", "text": "Extra 3"}]
    )
    ecp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AssertionError, match="<=2 text layers"):
        validate_effectcraft_scenes(root)


def test_f11_neg_ecproj_lacking_3d_camera_and_model_rig(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["05_scenes"])
    ecp = root / "05_scenes" / "ec_stage_02.ecproj.json"
    ecp.write_text(
        json.dumps(
            {
                "version": "1.3",
                "composition": {"name": "FlatComp", "width": 1080, "height": 1440, "fps": 30},
                "layers": [{"type": "solid", "color": "#111827"}],
                "cli_commands": [],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="3D/camera rig"):
        validate_effectcraft_scenes(root)


def test_f11_boundary_and_neg_real_ecproj_activecomp_threed_switch_and_flat_2d(
    clone_baseline: Callable[[list[str] | None], Path],
    tmp_path: Path,
) -> None:
    # 1. Valid multi-comp native .ecproj where precomp item "1" precedes activeComp: 2 (1080x1440)
    multi_comp = tmp_path / "multi_comp_active2.ecproj"
    multi_comp.write_text(
        json.dumps(
            {
                "savedBy": "0.21.0",
                "activeComp": 2,
                "schema": 2,
                "settings": {"linearize": False, "gpu_acceleration": True},
                "items": {
                    "1": {"kind": {"type": "Comp", "width": 512, "height": 512, "layers": []}},
                    "2": {
                        "kind": {
                            "type": "Comp",
                            "width": 1080,
                            "height": 1440,
                            "layers": [
                                {"source": {"type": "Camera"}, "switches": {"three_d": False}},
                                {"source": {"type": "Text"}, "switches": {"three_d": True}},
                            ],
                        }
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    s_multi = parse_ecproj_summary(multi_comp)
    assert s_multi["width"] == 1080 and s_multi["height"] == 1440
    assert s_multi["has_3d_or_camera"] is True and s_multi["text_layer_count"] == 1

    # 2. Valid wrapper .ecproj.json using layer.setSwitch threeD + nonzero Z transform/position
    wrapper_3d = tmp_path / "wrapper_switch_threed.ecproj.json"
    wrapper_3d.write_text(
        json.dumps(
            {
                "version": "1.3",
                "composition": {"name": "Stage3D", "width": 1080, "height": 1440, "fps": 30},
                "cli_commands": [
                    {"command": "layer.setSwitch", "params": {"layers": ["Hero"], "switch": "threeD", "value": True}},
                    {"command": "prop.set", "params": {"layer": "Hero", "path": "transform/position", "value": [540, 720, -240]}},
                    {"command": "layer.newText", "params": {"text": "Cirrus Cloud Lab"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    s_wrap = parse_ecproj_summary(wrapper_3d)
    assert s_wrap["has_3d_or_camera"] is True and s_wrap["text_layer_count"] == 1

    # 3. Flat 2D native .ecproj containing 'z' words (linearize/bezier/horizontal) MUST report has_3d_or_camera=False
    flat_native = tmp_path / "flat_2d_native.ecproj"
    flat_native.write_text(
        json.dumps(
            {
                "savedBy": "0.21.0",
                "activeComp": 1,
                "schema": 2,
                "settings": {"linearize": False, "gpu_acceleration": True},
                "items": {
                    "1": {
                        "kind": {
                            "type": "Comp",
                            "width": 1080,
                            "height": 1440,
                            "layers": [
                                {
                                    "name": "bezier_horizontal_size",
                                    "source": {"type": "Solid"},
                                    "switches": {"three_d": False},
                                }
                            ],
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    assert parse_ecproj_summary(flat_native)["has_3d_or_camera"] is False

    # 4. >2 source.type=="Text" in native .ecproj or >2 layer.newText in .ecproj.json rejected
    root = clone_baseline(["05_scenes"])
    ec2 = root / "05_scenes" / "ec_stage_02.ecproj.json"
    ec2.write_text(
        json.dumps(
            {
                "version": "1.3",
                "composition": {"name": "TooManyTexts", "width": 1080, "height": 1440, "fps": 30},
                "cli_commands": [
                    {"command": "layer.newCamera", "params": {"name": "Cam"}},
                    {"command": "layer.newText", "params": {"text": "One"}},
                    {"command": "layer.newText", "params": {"text": "Two"}},
                    {"command": "layer.newText", "params": {"text": "Three"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="<=2 text layers"):
        validate_effectcraft_scenes(root)


# ===========================================================================
# F12 — Portfolio & Skills Amalgamation Boundaries & Negatives (5 tests)
# ===========================================================================
def test_f12_neg_forbidden_templates_used_non_empty_mogrt(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "02_execution_plan", "03_raw_and_generated_assets", "05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["forbidden_templates_used"] = ["promo_template.mogrt"]
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="forbidden_templates_used"):
        validate_amalgamation_manifest(root)


def test_f12_neg_platforms_showcased_missing_thenook_shop(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "02_execution_plan", "03_raw_and_generated_assets", "05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["platforms_showcased"] = [p for p in rm["platforms_showcased"] if "nook" not in p.lower()]
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="thenook.shop"):
        validate_amalgamation_manifest(root)


def test_f12_neg_engineering_pillars_missing_cost_guardrails(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "02_execution_plan", "03_raw_and_generated_assets", "05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["engineering_pillars"] = [p for p in rm["engineering_pillars"] if "guardrail" not in p.lower()]
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="engineering pillars"):
        validate_amalgamation_manifest(root)


def test_f12_neg_wordmark_asset_used_outside_brandkit_folder(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "02_execution_plan", "03_raw_and_generated_assets", "05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["wordmark_asset_used"] = "03_raw_and_generated_assets/stock_and_3d/datacenter_corridor_stock.png"
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="01_brandkit_wordmarks"):
        validate_amalgamation_manifest(root)


def test_f12_neg_stock_and_3d_used_missing_glb_3d_asset(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "02_execution_plan", "03_raw_and_generated_assets", "05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["stock_and_3d_used"] = [
        "03_raw_and_generated_assets/stock_and_3d/datacenter_corridor_stock.png",
        "03_raw_and_generated_assets/stock_and_3d/anodized_slate_roughness.png",
    ]
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="\\.glb/\\.gltf"):
        validate_amalgamation_manifest(root)


def test_f12_neg_empty_engineering_pillars_array_or_unguarded_cost_word_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "02_execution_plan", "03_raw_and_generated_assets", "05_scenes"])
    rp = root / "05_scenes" / "scene_render_manifest.json"
    rm = json.loads(rp.read_text(encoding="utf-8"))
    rm["engineering_pillars"] = []
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match=">= 4 canonical engineering pillars"):
        validate_amalgamation_manifest(root)

    rm["engineering_pillars"] = [
        "Full-Stack TypeScript, React, and Python on Google Cloud Run",
        "Gemini and Claude Structured Workflows",
        "Low cost web hosting notes",
        "Automated Media and Analytics Pipelines",
    ]
    rp.write_text(json.dumps(rm), encoding="utf-8")
    with pytest.raises(AssertionError, match="Missing canonical engineering pillars"):
        validate_amalgamation_manifest(root)


# ===========================================================================
# F13 — Master 3:4 Video Encoding Boundaries & Negatives (8 tests)
# ===========================================================================
def test_f13_neg_duration_below_20s_short_19s_mp4(negative_media: dict[str, Path]) -> None:
    with pytest.raises(AssertionError, match="outside \\[20.0, 30.0\\]s"):
        validate_master_video_file(negative_media["short_19s_mp4"])


def test_f13_neg_duration_above_30s_long_31s_mp4(negative_media: dict[str, Path]) -> None:
    with pytest.raises(AssertionError, match="outside \\[20.0, 30.0\\]s"):
        validate_master_video_file(negative_media["long_31s_mp4"])


def test_f13_boundary_exact_20s_and_30s_mp4_accepted(negative_media: dict[str, Path]) -> None:
    m20 = validate_master_video_file(negative_media["exact_20s_mp4"])
    m30 = validate_master_video_file(negative_media["exact_30s_mp4"])
    assert 19.95 <= m20["duration_s"] <= 20.2
    assert 29.9 <= m30["duration_s"] <= 30.05


def test_f13_neg_aspect_ratio_9x16_1080x1920_mp4(negative_media: dict[str, Path]) -> None:
    with pytest.raises(AssertionError, match="1080x1440"):
        validate_master_video_file(negative_media["aspect_9x16_mp4"])


def test_f13_neg_pillarbox_black_bars_detected_in_yuv420p(negative_media: dict[str, Path]) -> None:
    with pytest.raises(AssertionError, match="pillarbox/letterbox"):
        validate_master_video_file(negative_media["pillarbox_mp4"])


def test_f13_neg_letterbox_black_bars_detected_in_yuv420p(negative_media: dict[str, Path]) -> None:
    with pytest.raises(AssertionError, match="pillarbox/letterbox"):
        validate_master_video_file(negative_media["letterbox_mp4"])


def test_f13_neg_multiscene_letterbox_black_bars_detected(negative_media: dict[str, Path]) -> None:
    with pytest.raises(AssertionError, match="pillarbox/letterbox"):
        validate_master_video_file(negative_media["multiscene_letterbox_mp4"])


def test_f13_boundary_dark_navy_0b1021_fullbleed_not_flagged_as_black_bars(
    negative_media: dict[str, Path],
) -> None:
    res = validate_master_video_file(negative_media["dark_fullbleed_mp4"])
    assert res["crop"][0] >= 1076 and res["crop"][1] >= 1436


def test_f13_neg_static_frozen_frames_and_corrupt_mp4_rejected(
    negative_media: dict[str, Path],
) -> None:
    with pytest.raises(AssertionError, match="Static frozen"):
        validate_master_video_file(negative_media["static_mp4"])
    with pytest.raises(AssertionError, match="decode error"):
        validate_master_video_file(negative_media["corrupt_mp4"])


# ===========================================================================
# F14 — Storyboard Packet, Slop Linter & Judge Rubric Negatives (5 tests)
# ===========================================================================
def test_f14_neg_legacy_9x16_storyboard_strip_720px_height_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["06_final_cut_and_qa"])
    bad_strip = Image.new("RGB", (1128, 720), (20, 30, 50))
    bad_strip.save(root / "06_final_cut_and_qa" / "storyboard" / "scene_01_strip.jpg")
    with pytest.raises(AssertionError, match="480..620px"):
        validate_storyboard_and_qa_reports(root)


def test_f14_neg_static_single_frame_webp_or_9x16_webp_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["06_final_cut_and_qa"])
    static_webp = Image.new("RGB", (360, 480), (20, 40, 80))
    static_webp.save(root / "06_final_cut_and_qa" / "storyboard" / "scene_01_loop.webp", format="WEBP")
    with pytest.raises(AssertionError, match="static"):
        validate_storyboard_and_qa_reports(root)


def test_f14_neg_stamped_shot_badge_in_storyboard_packet_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["06_final_cut_and_qa"])
    md = root / "06_final_cut_and_qa" / "storyboard" / "hitl_storyboard_packet.md"
    md.write_text("# Storyboard\nSHOT 01 | LAYOUT: A1_SLOP_BADGE\n" + ("x" * 180), encoding="utf-8")
    with pytest.raises(AssertionError, match="stamped badge"):
        validate_storyboard_and_qa_reports(root)


def test_f14_neg_visual_slop_linter_report_failed_or_non_empty_violations(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["06_final_cut_and_qa"])
    sp = root / "06_final_cut_and_qa" / "qa_reports" / "visual_slop_linter_report.json"
    sp.write_text(json.dumps({"passed": False, "violations": ["pill_overflow"]}), encoding="utf-8")
    with pytest.raises(AssertionError, match="passed != True"):
        validate_storyboard_and_qa_reports(root)


def test_f14_neg_multimodal_judge_rubric_dimension_below_4_of_5(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["06_final_cut_and_qa"])
    rp = root / "06_final_cut_and_qa" / "qa_reports" / "multimodal_judge_rubric.json"
    rub = json.loads(rp.read_text(encoding="utf-8"))
    rub["audio_visual_sync"] = 3.9
    rp.write_text(json.dumps(rub), encoding="utf-8")
    with pytest.raises(AssertionError, match="outside \\[4.0, 5.0\\]"):
        validate_storyboard_and_qa_reports(root)


# ===========================================================================
# F15 — Voice-Calibrated Multi-Platform Copy Boundaries & Negatives (6 tests)
# ===========================================================================
def test_f15_neg_ai_cliche_words_rejected(e2e_env: E2EEnvironment) -> None:
    for bad in (
        "Let's dive in to how Cirrus Cloud Lab builds Cloud Run apps.",
        "This structured Gemini pipeline is a total game-changer for teams.",
        "We delve into cloud architecture in today's fast-paced world.",
    ):
        errs = validate_copy_guardrails(bad, e2e_env.voice_profile)
        assert any("H-VC-1" in e for e in errs), f"Missed AI cliche in: {bad}"


def test_f15_neg_voice_profile_stiff_phrases_rejected(e2e_env: E2EEnvironment) -> None:
    for stiff in e2e_env.voice_profile["cadence_profile"]["avoid_stiff_phrases"]:
        errs = validate_copy_guardrails(f"Engineering tip: {stiff}.", e2e_env.voice_profile)
        assert any("H-VC-2" in e for e in errs)


def test_f15_neg_pricing_hourly_rates_and_fabricated_roi_pct_rejected(e2e_env: E2EEnvironment) -> None:
    assert any("H-VC-3" in e for e in validate_copy_guardrails("Book cloud consulting at $150/hr.", e2e_env.voice_profile))
    assert any("H-VC-3" in e for e in validate_copy_guardrails("Starting at 2500 USD flat.", e2e_env.voice_profile))
    assert any("H-VC-4" in e for e in validate_copy_guardrails("Our guardrails cut API bills by 63%.", e2e_env.voice_profile))


def test_f15_neg_competitor_bashing_and_disallowed_handles_urls_rejected(e2e_env: E2EEnvironment) -> None:
    assert any(
        "H-VC-5_6" in e
        for e in validate_copy_guardrails("Unlike fragile chat wrappers built by other freelancers.", e2e_env.voice_profile)
    )
    assert any(
        "H-VC-7_disallowed_handle" in e
        for e in validate_copy_guardrails("Built with @some_other_studio.", e2e_env.voice_profile)
    )
    assert any(
        "H-VC-7_disallowed_url" in e
        for e in validate_copy_guardrails("Visit https://random-unrelated-domain.io/demo", e2e_env.voice_profile)
    )


def test_f15_boundary_x_280_exact_accepted_and_281_or_article_rejected(e2e_env: E2EEnvironment) -> None:
    exact_280 = "C" * 280
    assert (
        validate_platform_post_dto(
            "x", exact_280, {"__type": "x", "post_type": "post", "who_can_reply_post": "everyone"}, e2e_env.voice_profile
        )
        == []
    )
    over_281 = "C" * 281
    errs_len = validate_platform_post_dto("x", over_281, {"__type": "x", "post_type": "post"}, e2e_env.voice_profile)
    assert any("x_length_out_of_bounds" in e for e in errs_len)

    errs_art = validate_platform_post_dto("x", "Cirrus Cloud Lab Nov 30.", {"__type": "x", "post_type": "article"}, e2e_env.voice_profile)
    assert any("invalid_post_type" in e for e in errs_art)


def test_f15_neg_linkedin_carousel_true_and_youtube_angle_brackets_or_tag_overflow_rejected(
    e2e_env: E2EEnvironment,
) -> None:
    li_errs = validate_platform_post_dto(
        "linkedin",
        "Cirrus Cloud Lab launches Nov 30.",
        {"__type": "linkedin", "post_as_images_carousel": True},
        e2e_env.voice_profile,
    )
    assert any("carousel_must_be_false" in e for e in li_errs)

    yt_bracket_errs = validate_platform_post_dto(
        "youtube",
        "Watch <Cirrus Cloud Lab> launch Nov 30.",
        {"__type": "youtube", "title": "Cirrus <Launch>", "type": "public"},
        e2e_env.voice_profile,
    )
    assert any("angle_brackets" in e for e in yt_bracket_errs)

    huge_tags = [{"value": f"tag{i}", "label": f"cloud architecture tag number {i:02d}"} for i in range(20)]
    yt_tag_errs = validate_platform_post_dto(
        "youtube",
        "Cirrus Cloud Lab launches Nov 30.",
        {"__type": "youtube", "title": "Cirrus Cloud Lab Teaser", "type": "public", "tags": huge_tags},
        e2e_env.voice_profile,
    )
    assert any("tags_exceed_500" in e for e in yt_tag_errs)


def test_f15_boundary_trailing_punctuation_urls_and_scoped_npm_packages_accepted(
    e2e_env: E2EEnvironment,
) -> None:
    prose = (
        "Inside @google/genai and @anthropic-ai/sdk on Cloud Run, we enforce 3-layer spend caps. "
        "Explore https://competitorlens.ai.studio, https://lenscapecompany.com; "
        "https://thenook.shop! Scope via https://www.upwork.com/freelancers/cirruscloudlab?utm_content=2026%20teaser."
    )
    assert validate_copy_guardrails(prose, e2e_env.voice_profile) == []


def test_f15_neg_inflected_ai_cliches_and_bare_per_hr_pricing_rejected(
    e2e_env: E2EEnvironment,
) -> None:
    for inflected in (
        "This architecture delves into Cloud Run scaling.",
        "Structured schemas are game-changers for reliability.",
        "We unleashed a supercharged pipeline that revolutionizes deployments.",
        "Digital tapestries and paradigm shifts.",
    ):
        errs = validate_copy_guardrails(inflected, e2e_env.voice_profile)
        assert any("H-VC-1" in e for e in errs), f"Missed inflected cliche: {inflected}"

    price_errs = validate_copy_guardrails("Flat milestones only, never billed /hr.", e2e_env.voice_profile)
    assert any("H-VC-3" in e for e in price_errs)


def test_f15_neg_whitespace_padded_x_285_chars_and_youtube_105_char_title_rejected(
    e2e_env: E2EEnvironment,
) -> None:
    padded_x = "\n\n" + ("C" * 280) + "\n\n\n"
    x_errs = validate_platform_post_dto("x", padded_x, {"__type": "x", "post_type": "post"}, e2e_env.voice_profile)
    assert any("x_length_out_of_bounds:285" in e for e in x_errs)

    padded_yt_title = "   " + ("T" * 100) + "  "
    yt_errs = validate_platform_post_dto(
        "youtube",
        "Cirrus Cloud Lab launches Nov 30.",
        {"__type": "youtube", "title": padded_yt_title, "type": "public"},
        e2e_env.voice_profile,
    )
    assert any("invalid_title_length" in e for e in yt_errs)


# ===========================================================================
# F16 — Postiz Read-Only Guard & Scheduling Negatives (5 tests)
# ===========================================================================
def test_f16_neg_postiz_client_blocks_mutating_http_methods(e2e_env: E2EEnvironment) -> None:
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        with pytest.raises(PermissionError, match="forbids mutating HTTP method"):
            e2e_env.postiz.request_raw(method, "/api/public/v1/posts")


def test_f16_neg_postiz_bearer_prefix_or_bad_key_returns_401_in_mock(
    fault_baseline_root: Path,
) -> None:
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        req = urllib.request.Request(
            f"{srv.base_url}/api/public/v1/integrations",
            headers={"Authorization": f"Bearer {srv.store.api_key}"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=5)
        assert exc_info.value.code == 401
    finally:
        srv.stop()


def test_f16_neg_identical_timestamps_across_three_channels_rejected(
    clone_baseline: Callable[[list[str] | None], Path],
    fault_baseline_root: Path,
    e2e_env: E2EEnvironment,
    tmp_path: Path,
) -> None:
    root = clone_baseline(["07_postiz_schedule"])
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        mp = root / "07_postiz_schedule" / "postiz_schedule_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["uploaded_media"]["path"] = f"{srv.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
        for p in m["posts"]:
            p["publish_date"] = "2026-11-27T15:00:00.000Z"
        mp.write_text(json.dumps(m), encoding="utf-8")
        client = srv.make_client(temp_download_dir=tmp_path)
        with pytest.raises(AssertionError, match="distinct platform-tailored timestamps"):
            validate_postiz_schedule_end_to_end(root, client, e2e_env.voice_profile)
    finally:
        srv.stop()


def test_f16_neg_wrong_schedule_date_or_non_queue_state_rejected(
    clone_baseline: Callable[[list[str] | None], Path],
    fault_baseline_root: Path,
    e2e_env: E2EEnvironment,
    tmp_path: Path,
) -> None:
    root = clone_baseline(["07_postiz_schedule"])
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        mp = root / "07_postiz_schedule" / "postiz_schedule_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["posts"][0]["publish_date"] = "2026-11-28T13:00:00.000Z"
        mp.write_text(json.dumps(m), encoding="utf-8")
        client = srv.make_client(temp_download_dir=tmp_path)
        with pytest.raises(AssertionError, match="2026-11-27"):
            validate_postiz_schedule_end_to_end(root, client, e2e_env.voice_profile)
    finally:
        srv.stop()


def test_f16_neg_missing_channel_or_missing_post_attachment_rejected(
    clone_baseline: Callable[[list[str] | None], Path],
    fault_baseline_root: Path,
    e2e_env: E2EEnvironment,
    tmp_path: Path,
) -> None:
    root = clone_baseline(["07_postiz_schedule"])
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        mp = root / "07_postiz_schedule" / "postiz_schedule_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["uploaded_media"]["path"] = f"{srv.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
        mp.write_text(json.dumps(m), encoding="utf-8")
        # Clear media attachment on X post in store
        srv.store.attachments_by_post_id["cmteaser20261127x00000002"] = []
        client = srv.make_client(temp_download_dir=tmp_path)
        with pytest.raises(AssertionError, match="missing attached .mp4"):
            validate_postiz_schedule_end_to_end(root, client, e2e_env.voice_profile)
    finally:
        srv.stop()


def test_f16_neg_postiz_get_media_page_zero_rejected_and_page_one_succeeds(
    fault_baseline_root: Path,
    tmp_path: Path,
) -> None:
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        client = srv.make_client(temp_download_dir=tmp_path)
        with pytest.raises((urllib.error.HTTPError, ValueError)) as exc_info:
            client.get_media(0)
        if isinstance(exc_info.value, urllib.error.HTTPError):
            assert exc_info.value.code == 400
        page1 = client.get_media(1)
        assert int(page1.get("pages", 0)) >= 1 and len(page1.get("results", [])) >= 1
    finally:
        srv.stop()


def test_f16_neg_wrong_mp4_attachment_duplicate_posts_and_manifest_api_drift_rejected(
    clone_baseline: Callable[[list[str] | None], Path],
    fault_baseline_root: Path,
    e2e_env: E2EEnvironment,
    tmp_path: Path,
) -> None:
    root = clone_baseline(["07_postiz_schedule"])
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        mp = root / "07_postiz_schedule" / "postiz_schedule_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["uploaded_media"]["path"] = f"{srv.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
        mp.write_text(json.dumps(m), encoding="utf-8")
        client = srv.make_client(temp_download_dir=tmp_path)

        # (a) Wrong MP4 attached in Post.image
        orig_att = list(srv.store.attachments_by_post_id["cmteaser20261127x00000002"])
        srv.store.attachments_by_post_id["cmteaser20261127x00000002"] = [
            {"id": "wrong-old-uuid", "path": f"{srv.base_url}/uploads/2026/11/20/wrong_9x16_old.mp4"}
        ]
        with pytest.raises(AssertionError, match="attached media"):
            validate_postiz_schedule_end_to_end(root, client, e2e_env.voice_profile)
        srv.store.attachments_by_post_id["cmteaser20261127x00000002"] = orig_att

        # (b) Duplicate QUEUE post on 2026-11-27 (4 posts instead of 3)
        dup_post = dict(srv.store.db_posts[1], id="cmteaser20261127xdup00099")
        srv.store.db_posts.insert(3, dup_post)
        with pytest.raises(AssertionError, match="exactly 3 QUEUE posts"):
            validate_postiz_schedule_end_to_end(root, client, e2e_env.voice_profile)
        srv.store.db_posts.pop(3)

        # (c) Manifest vs live API content drift
        orig_content = srv.store.db_posts[0]["content"]
        srv.store.db_posts[0]["content"] = "Different live Postiz copy for Cirrus Cloud Lab Nov 30."
        with pytest.raises(AssertionError, match="content drift"):
            validate_postiz_schedule_end_to_end(root, client, e2e_env.voice_profile)
        srv.store.db_posts[0]["content"] = orig_content
    finally:
        srv.stop()


def test_f16_neg_s06_campaign_queue_regression_19_roots_49_total_or_draft_error_rejected(
    fault_baseline_root: Path,
    tmp_path: Path,
) -> None:
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        client = srv.make_client(temp_download_dir=tmp_path)
        assert validate_campaign_queue_non_regression(client)["counts"]["total_queued_rows"] == 50

        # Drop 1 child reply -> 49 total rows (<50) must fail
        popped_child = srv.store.db_posts.pop()
        with pytest.raises(AssertionError, match=">=50 total QUEUE rows"):
            validate_campaign_queue_non_regression(client)
        srv.store.db_posts.append(popped_child)

        # Drop 1 root campaign post -> 19 root rows (<20) must fail
        popped_root = srv.store.db_posts.pop(3)
        with pytest.raises(AssertionError, match=">=20 root QUEUE posts"):
            validate_campaign_queue_non_regression(client)
        srv.store.db_posts.insert(3, popped_root)

        # Mutate 1 campaign root post to ERROR -> must fail
        srv.store.db_posts[3]["state"] = "ERROR"
        with pytest.raises(AssertionError, match="DRAFT/ERROR"):
            validate_campaign_queue_non_regression(client)
    finally:
        srv.stop()


# ===========================================================================
# F17 — R5 Brand Identity Firewall Runtime Fault Injections (6 tests)
# ===========================================================================
def test_f17_neg_runtime_token_1_mixed_case_detected_and_redacted() -> None:
    t1 = build_r5_prohibited_terms()[0]
    mixed = t1[:3].upper() + t1[3:].lower()
    hits = scan_text_for_r5(f"Legacy studio ref: {mixed}")
    assert len(hits) == 1
    assert "R5_TOKEN_1" in hits[0]
    assert t1.lower() not in hits[0].lower()


def test_f17_neg_runtime_token_2_typo_variant_detected_in_svg_wordmark(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["01_brandkit_wordmarks", "06_final_cut_and_qa"])
    t2 = build_r5_prohibited_terms()[1]
    svg_p = root / "01_brandkit_wordmarks" / "option_04.svg"
    svg_p.write_text(svg_p.read_text(encoding="utf-8") + f"<!-- {t2} -->", encoding="utf-8")
    violations = run_scoped_r5_audit(out_root=root, postiz_client=None, scripts_root=None, e2e_root=None)
    assert any("R5_TOKEN_2" in v for v in violations)


def test_f17_neg_runtime_token_3_domain_detected_in_png_metadata_chunk(tmp_path: Path) -> None:
    t3 = build_r5_prohibited_terms()[2]
    im = Image.new("RGB", (128, 128), (10, 20, 30))
    meta = PngImagePlugin.PngInfo()
    meta.add_text("AuthorWebsite", f"https://{t3}/portfolio")
    tainted_png = tmp_path / "tainted_meta.png"
    im.save(tainted_png, format="PNG", pnginfo=meta)
    hits = scan_file_for_r5(tainted_png)
    assert any("R5_TOKEN_3" in h for h in hits)


def test_f17_neg_runtime_token_detected_in_mp4_binary_metadata(
    negative_media: dict[str, Path], tmp_path: Path
) -> None:
    t1 = build_r5_prohibited_terms()[0]
    tainted_mp4 = tmp_path / "tainted_tag.mp4"
    subprocess.run(
        [
            FFMPEG_BIN,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(negative_media["exact_20s_mp4"]),
            "-c",
            "copy",
            "-metadata",
            f"comment=Produced_by_{t1}",
            str(tainted_mp4),
        ],
        check=True,
        timeout=20,
    )
    hits = scan_file_for_r5(tainted_mp4)
    assert any("R5_TOKEN_1" in h for h in hits)


def test_f17_neg_runtime_token_detected_in_postiz_payload_and_copy_validator(
    clone_baseline: Callable[[list[str] | None], Path],
    fault_baseline_root: Path,
    e2e_env: E2EEnvironment,
    tmp_path: Path,
) -> None:
    t3 = build_r5_prohibited_terms()[2]
    errs = validate_copy_guardrails(f"See archive at {t3}", e2e_env.voice_profile)
    assert any("r5_violation" in e for e in errs)

    root = clone_baseline(["06_final_cut_and_qa"])
    mp4 = fault_baseline_root / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    srv = MockPostizServer(mp4)
    srv.start()
    try:
        srv.store.db_posts[0]["content"] += f" ({t3})"
        client = srv.make_client(temp_download_dir=tmp_path)
        violations = run_scoped_r5_audit(out_root=root, postiz_client=client, scripts_root=None, e2e_root=None)
        assert any("postiz:posts_2026_11_27" in v and "R5_TOKEN_3" in v for v in violations)
    finally:
        srv.stop()


def test_f17_neg_firewall_audit_report_nonzero_violations_or_missing_rejected(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    root = clone_baseline(["06_final_cut_and_qa"])
    rep = root / "06_final_cut_and_qa" / "qa_reports" / "r5_brand_firewall_audit.json"
    rep.write_text(json.dumps({"passed": False, "total_violations": 2}), encoding="utf-8")
    violations = run_scoped_r5_audit(out_root=root, postiz_client=None, scripts_root=None, e2e_root=None)
    assert any("r5_brand_firewall_audit.json" in v for v in violations)


def test_f17_neg_r5_redaction_zero_literal_leak_in_filename_url_handle_and_title(
    clone_baseline: Callable[[list[str] | None], Path],
    e2e_env: E2EEnvironment,
) -> None:
    terms = build_r5_prohibited_terms()
    t1, t3 = terms[0], terms[2]

    root = clone_baseline(["06_final_cut_and_qa"])
    bad_file = root / f"legacy_{t1}_512.png"
    Image.new("RGB", (64, 64), (10, 20, 30)).save(bad_file, format="PNG")
    file_hits = scan_file_for_r5(bad_file)
    audit_hits = run_scoped_r5_audit(out_root=root, postiz_client=None, scripts_root=None, e2e_root=None)
    assert len(file_hits) >= 1 and len(audit_hits) >= 1

    copy_errs = validate_copy_guardrails(
        f"Check https://{t3}/work and @{t1} today.", e2e_env.voice_profile
    )
    dto_errs = validate_platform_post_dto(
        "youtube",
        "Cirrus Cloud Lab teaser.",
        {"__type": "youtube", "title": f"{t1} " + ("X" * 100), "type": "public"},
        e2e_env.voice_profile,
    )
    assert len(copy_errs) >= 2 and len(dto_errs) >= 1

    combined_out = "\n".join(file_hits + audit_hits + copy_errs + dto_errs).lower()
    for prohibited in terms:
        assert prohibited.lower() not in combined_out


def test_f17_neg_utf16le_bom_text_file_detected_by_r5_scanner(
    clone_baseline: Callable[[list[str] | None], Path]
) -> None:
    t1 = build_r5_prohibited_terms()[0]
    root = clone_baseline(["06_final_cut_and_qa"])
    utf16_log = root / "powershell_unicode_log.txt"
    utf16_log.write_bytes(f"Generated for {t1} studio\r\n".encode("utf-16"))

    direct_hits = scan_file_for_r5(utf16_log)
    scoped_hits = run_scoped_r5_audit(out_root=root, postiz_client=None, scripts_root=None, e2e_root=None)
    assert any("R5_TOKEN_1" in h for h in direct_hits)
    assert any("R5_TOKEN_1" in h for h in scoped_hits)
    assert t1.lower() not in "\n".join(direct_hits + scoped_hits).lower()
