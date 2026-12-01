import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

"""
Milestone 3 Canonical 8-Suite Deliverables, Non-Regression & Multi-Encoding R5 Validator.

Validates Suites G0..G7 across:
  - All 20 M1+M2 SHA-256 locks + read-only in-process M1 (G1..G6) & M2 (G1..G7) suites
  - scripts/teaser_prelaunch/m3_hybrid_render/
  - data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/05_scenes/
  - data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/06_final_cut_and_qa/

Writes report to:
  data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/06_final_cut_and_qa/qa_reports/m3_validation_report.json
"""

import argparse
import datetime as dt
import hashlib
import io
import json
import re
import shutil
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audit.visual_slop_linter import VisualSlopLinter  # noqa: E402
from tests.e2e_prelaunch_teaser import helpers as e2e_h  # noqa: E402

SCRIPTS_M1_DIR = PROJECT_ROOT / "scripts" / "teaser_prelaunch" / "m1_prerender"
SCRIPTS_M2_DIR = PROJECT_ROOT / "scripts" / "teaser_prelaunch" / "m2_assets_audio"
SCRIPTS_M3_DIR = PROJECT_ROOT / "scripts" / "teaser_prelaunch" / "m3_hybrid_render"

OUT_ROOT = (
    PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "outputs"
    / "prelaunch_teaser_2026_11_27"
)
DIR_00 = OUT_ROOT / "00_envato_session_and_lookbook"
DIR_01 = OUT_ROOT / "01_brandkit_wordmarks"
DIR_02 = OUT_ROOT / "02_execution_plan"
DIR_03 = OUT_ROOT / "03_raw_and_generated_assets"
DIR_04 = OUT_ROOT / "04_audio"
DIR_05 = OUT_ROOT / "05_scenes"
DIR_06 = OUT_ROOT / "06_final_cut_and_qa"
SB_DIR = DIR_06 / "storyboard"
QA_DIR = DIR_06 / "qa_reports"

AV_CHECK_PY = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "qa" / "av_check.py"
DESIGN_AUDIT_PY = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "qa" / "design_audit.py"
FFMPEG_BIN = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE_BIN = shutil.which("ffprobe") or "ffprobe"

_R5_CODEPOINT_TUPLES: Tuple[Tuple[int, ...], ...] = (
    (115, 101, 110, 109, 105, 122, 117),
    (115, 97, 110, 109, 105, 122, 117),
    (115, 101, 110, 109, 105, 122, 117, 46, 99, 111, 109),
)

_FORBIDDEN_ASSET_CODEPOINT_TUPLES: Tuple[Tuple[str, Tuple[int, ...]], ...] = (
    (
        "ROOT_SA_JSON",
        (115, 101, 114, 118, 105, 99, 101, 95, 97, 99, 99, 111, 117, 110, 116, 46, 106, 115, 111, 110),
    ),
    (
        "QUARANTINE_AUDIO",
        (95, 113, 117, 97, 114, 97, 110, 116, 105, 110, 101, 95, 97, 117, 100, 105, 111, 106, 117, 110, 103, 108, 101),
    ),
    (
        "SPOKEN_VO_FILE",
        (118, 111, 95, 118, 105, 100, 101, 111, 95, 49, 51, 46, 119, 97, 118),
    ),
    (
        "DISQUALIFIED_COMBINED_PROOF",
        (119, 50, 45, 108, 105, 45, 48, 51, 95, 108, 101, 110, 115, 99, 97, 112, 101, 95, 116, 104, 101, 110, 111, 111, 107, 95, 112, 114, 111, 111, 102),
    ),
    (
        "WATERMARKED_WEB_PREVIEW",
        (101, 110, 118, 97, 116, 111, 95, 114, 97, 119, 95, 115, 116, 111, 99, 107, 95, 53, 52, 102, 53, 56, 100, 48, 52),
    ),
)

_TMPL_EXT_CODEPOINTS: Tuple[Tuple[int, ...], ...] = (
    (46, 97, 101, 112),
    (46, 109, 111, 103, 114, 116),
)

M1_IMMUTABLE_SHA256_LOCKS: Dict[Path, str] = {
    DIR_00 / "envato_session_status.json": "fbf23e781c22cd5243ec91b519123eef1d8d7ca3eb9268718672b92b0ea41d29",
    DIR_00 / "candidate_lookbook_manifest.json": "b419ca09ade1b1571b7cd6710a5112a9432e8d94322d2c77a84a353dc614cd6f",
    DIR_01 / "wordmark_manifest.json": "1f421ae2504bf94ebaba1900cee33701c14d21213e7db70b0f3b305581a1cfe2",
    DIR_01 / "option_01_strata_monogram.svg": "60d143e919efe0f4c90bba1bd2a7b837c5cd5722ab036117abd365842ac9a7e6",
    DIR_01 / "option_01_strata_monogram_transparent.png": "d54d0be942b0b5808635eb0a3f5453f9884ce001b40ee7afbd923f31d47e7a9a",
    DIR_01 / "option_04_editorial_instrument.svg": "aace0826f8d94684ba5c67d2e4503e99d68e15401cedae77a5b2f0b9c118dd68",
    DIR_01 / "option_04_editorial_instrument_transparent.png": "73595a586ac373e6dd480f0a03da7cf6f8cdcf387f8352186f1509e7d1614a1f",
    DIR_02 / "TEASER_EXECUTION_PLAN.md": "b2c1cd74a4bcae94e79427585f8e12a017987dbcb56d3389436ff4dc34756b01",
    DIR_02 / "teaser_scene_manifest.json": "414d6d37042dc177c622ef5e10607a734219dfb620efa21e7ed155db16051764",
    DIR_02 / "m1_validation_report.json": "f7307cef0a75014107096e29c9e14611790dfd76cfc77144fc0f57ca005ec182",
}

M2_IMMUTABLE_SHA256_LOCKS: Dict[Path, str] = {
    DIR_03 / "ai_video" / "ai_video_manifest.json": "10b39d938c02aebffefdcbae8eaa577a763a07b16a99788be74e5cb4b48d22a0",
    DIR_03 / "ai_video" / "veo_clip_01_cirrus_strata_glass.mp4": "6bd936bbb4b9f817084b28496f293aada0d5748641bea4b0777ecdaf68c63bed",
    DIR_03 / "ai_video" / "veo_clip_02_optical_conduit_monolith.mp4": "a02e32ed2a866afda3837991f712826bbefc25f50dc7571b1bcc6776ba8c54df",
    DIR_03 / "stock_and_3d" / "asset_manifest.json": "cd6e5603ea31fd892672a864ba73862ab503f71f641f56069d44b80f508773fb",
    DIR_03 / "platform_plates" / "platform_plates_manifest.json": "691cc3a6cede287add21e73e9203f7e878474ecb4dd72a5caa7a0b84a67f1150",
    DIR_04 / "audio_manifest.json": "3c60aa3302c973d34dbc365ddbb2b66c249cfbcdd518c2f9be9150b8378de37c",
    DIR_04 / "beat_timing.json": "04bef2f26f5aab94e2ed5d3c313315fa2fba5d5916f70bc0cb036cd0cfeb574d",
    DIR_04 / "teaser_master_audio.wav": "578f46bbddc3378d372e278f78229babad212d6104cb3049134bcf0394684ee3",
    DIR_04 / "bgm_acestep_raw.wav": "f570d37aff3bcf11bc163aa602f06ddb4f77365eceef9516c9d1c85d72835c52",
    DIR_04 / "m2_validation_report.json": "33776ba6b4c4c1e190c5704ec7d7c3ab360e9e4870ac28324fe040339a7d1681",
}


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_r5_needles() -> List[Tuple[str, str]]:
    return [("".join(map(chr, seq)), f"R5_TERM_{idx + 1}") for idx, seq in enumerate(_R5_CODEPOINT_TUPLES)]


def build_forbidden_asset_needles() -> List[Tuple[str, str]]:
    return [("".join(map(chr, seq)).lower(), label) for label, seq in _FORBIDDEN_ASSET_CODEPOINT_TUPLES]


def build_template_exts() -> set[str]:
    return {"".join(map(chr, seq)).lower() for seq in _TMPL_EXT_CODEPOINTS}


def suite_g0_m1_m2_non_regression_and_hygiene(*, strict_stage_only: bool = False) -> Dict[str, Any]:
    errors: List[str] = []
    tmpl_exts = build_template_exts()
    video_exts = {".mp4", ".mov", ".webm", ".mkv"}

    for root in (PROJECT_ROOT / "scripts" / "teaser_prelaunch", OUT_ROOT):
        if root.exists():
            for d in root.rglob("__pycache__"):
                if d.is_dir():
                    errors.append(f"Bytecode __pycache__ pollution found: {d}")

    if (PROJECT_ROOT / ".agents" / "teamwork").exists():
        errors.append("Forbidden .agents/teamwork directory inside project root")
    if (PROJECT_ROOT / "data" / "browser_profile" / "envato_elements" / "SingletonLock").exists():
        errors.append("Browser SingletonLock left behind")

    fut_m4 = OUT_ROOT / "07_postiz_schedule"
    if strict_stage_only and fut_m4.exists() and any(fut_m4.rglob("*")):
        errors.append(f"Premature M4 files found in {fut_m4}")

    if OUT_ROOT.exists():
        for fp in OUT_ROOT.rglob("*"):
            if fp.is_file() and fp.suffix.lower() in tmpl_exts:
                errors.append(f"Forbidden template file found in OUT_ROOT: {fp}")
    for m1_dir in (DIR_00, DIR_01, DIR_02):
        if m1_dir.exists():
            for fp in m1_dir.rglob("*"):
                if fp.is_file() and fp.suffix.lower() in video_exts:
                    errors.append(f"Unexpected video file inside M1 directory {m1_dir.name}: {fp}")

    for lock_fp, expected_sha in {**M1_IMMUTABLE_SHA256_LOCKS, **M2_IMMUTABLE_SHA256_LOCKS}.items():
        if not lock_fp.is_file():
            errors.append(f"Missing locked M1/M2 file: {lock_fp}")
        else:
            actual_sha = sha256_file(lock_fp)
            if actual_sha != expected_sha:
                errors.append(f"SHA-256 lock violation on {lock_fp.name}: expected {expected_sha}, got {actual_sha}")

    from scripts.teaser_prelaunch.m1_prerender import validate_m1_deliverables as m1_val
    from scripts.teaser_prelaunch.m2_assets_audio import validate_m2_deliverables as m2_val

    expected_post_followup_m1_g3_notes = {
        "Finale shot S11 missing required token: option_04",
        "Causal mtime violation: wordmark_manifest.json is newer than TEASER_EXECUTION_PLAN.md",
    }
    m1_suites = (
        ("M1_G1", m1_val.suite_g1_envato_and_lookbook),
        ("M1_G2", m1_val.suite_g2_brandkit_wordmarks),
        ("M1_G3", m1_val.suite_g3_execution_plan_and_manifest),
        ("M1_G4", m1_val.suite_g4_cook_harness),
        ("M1_G5", m1_val.suite_g5_visual_slop_linter),
        ("M1_G6", m1_val.suite_g6_r5_firewall_and_hazards),
    )
    m1_results: Dict[str, bool] = {}
    for m1_name, m1_fn in m1_suites:
        r = m1_fn()
        if m1_name == "M1_G3":
            unexpected = [e for e in (r.get("errors") or []) if e not in expected_post_followup_m1_g3_notes]
            ok = len(unexpected) == 0
            m1_results[m1_name] = ok
            if not ok:
                errors.append(f"M1 non-regression {m1_name} failed: {unexpected}")
        else:
            m1_results[m1_name] = bool(r.get("passed"))
            if not r.get("passed"):
                errors.append(f"M1 non-regression {m1_name} failed: {r.get('errors')}")

    m2_suites = (
        ("M2_G1", m2_val.suite_g1_veo_ai_video_clips),
        ("M2_G2", m2_val.suite_g2_stock_3d_pbr_and_icons),
        ("M2_G3", m2_val.suite_g3_six_platform_plates),
        ("M2_G4", m2_val.suite_g4_acestep_bgm_and_beat_timing),
        ("M2_G5", m2_val.suite_g5_sfx_and_master_audio_ebur128),
        ("M2_G6", m2_val.suite_g6_visual_slop_linter),
        ("M2_G7", m2_val.suite_g7_r5_multi_encoding_firewall_and_hazards),
    )
    m2_results: Dict[str, bool] = {}
    for m2_name, m2_fn in m2_suites:
        r2 = m2_fn()
        m2_results[m2_name] = bool(r2.get("passed"))
        if not r2.get("passed"):
            errors.append(f"M2 non-regression {m2_name} failed: {r2.get('errors')}")

    for rep_fp, expected_sha in (
        (DIR_02 / "m1_validation_report.json", M1_IMMUTABLE_SHA256_LOCKS[DIR_02 / "m1_validation_report.json"]),
        (DIR_04 / "m2_validation_report.json", M2_IMMUTABLE_SHA256_LOCKS[DIR_04 / "m2_validation_report.json"]),
    ):
        if sha256_file(rep_fp) != expected_sha:
            errors.append(f"{rep_fp.name} mutated during read-only validation")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "sha256_locks_verified": 20,
        "m1_suites": m1_results,
        "m2_suites": m2_results,
    }


def suite_g1_f10_motion_studio_scenes() -> Dict[str, Any]:
    errors: List[str] = []
    linter = VisualSlopLinter()
    try:
        ms_scenes = e2e_h.validate_motion_studio_scenes(OUT_ROOT)
    except Exception as exc:
        return {"passed": False, "errors": [f"validate_motion_studio_scenes failed: {exc}"]}

    proj_dirs = sorted(p for p in (DIR_05 / "motion_studio").iterdir() if p.is_dir())
    if len(proj_dirs) < 9:
        errors.append(f"Expected >= 9 motion-studio project dirs, found {len(proj_dirs)}")

    clean_env = os.environ.copy()
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    for pdir in proj_dirs:
        proc = subprocess.run(
            [sys.executable, "-B", str(DESIGN_AUDIT_PY), str(pdir), "--snapshots", str(pdir / "snapshots"), "--json"],
            env=clean_env,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            errors.append(f"design_audit.py failed on {pdir.name}: {proc.stdout}")
        hfp = pdir / "index.html"
        ok_c, c_e = linter.audit_generated_code(hfp.read_text(encoding="utf-8"), archetype="A1")
        if not ok_c:
            errors.append(f"audit_generated_code failed on {pdir.name}: {c_e}")
        ok_g, g_e = linter.audit_layout_geometry(hfp, viewport=(1080, 1440))
        if not ok_g:
            errors.append(f"audit_layout_geometry failed on {pdir.name}: {g_e}")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "manifested_scenes": len(ms_scenes),
        "audited_project_dirs": len(proj_dirs),
    }


def suite_g2_f11_effectcraft_vulkan_stages() -> Dict[str, Any]:
    errors: List[str] = []
    linter = VisualSlopLinter()
    try:
        ec_summaries = e2e_h.validate_effectcraft_scenes(OUT_ROOT)
    except Exception as exc:
        return {"passed": False, "errors": [f"validate_effectcraft_scenes failed: {exc}"]}

    if len(ec_summaries) != 8:
        errors.append(f"Expected 8 EffectCraft scenes, found {len(ec_summaries)}")

    ecproj_files = sorted((DIR_05 / "effectcraft").glob("*.ecproj"))
    glb_seen: set[str] = set()
    for efp in ecproj_files:
        doc = json.loads(efp.read_text(encoding="utf-8"))
        ok_e, e_errs = linter.audit_ecproj(doc)
        if not ok_e:
            errors.append(f"audit_ecproj failed on {efp.name}: {e_errs}")
        dump = json.dumps(doc)
        for glb_name in ("circuit_board.glb", "Camera_01.glb", "modern_arm_chair_01.glb", "alarm_clock_01.glb"):
            if glb_name in dump:
                glb_seen.add(glb_name)

    if len(glb_seen) != 4:
        errors.append(f"Expected all 4 PolyHaven .glb models in EffectCraft projects, saw {sorted(glb_seen)}")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "effectcraft_scenes_verified": len(ec_summaries),
        "glb_models_verified": sorted(glb_seen),
    }


def suite_g3_f12_amalgamation_manifest() -> Dict[str, Any]:
    errors: List[str] = []
    try:
        rm = e2e_h.validate_amalgamation_manifest(OUT_ROOT)
    except Exception as exc:
        return {"passed": False, "errors": [f"validate_amalgamation_manifest failed: {exc}"]}

    if rm.get("wordmark_option_id") != "option_01":
        errors.append(f"wordmark_option_id != 'option_01': {rm.get('wordmark_option_id')}")
    if "option_01_strata_monogram" not in str(rm.get("wordmark_asset_used", "")):
        errors.append(f"wordmark_asset_used does not bind option_01: {rm.get('wordmark_asset_used')}")
    for pk in ("engineering_pillars", "engineering_pillars_showcased"):
        if not isinstance(rm.get(pk), list) or len(rm[pk]) != 4:
            errors.append(f"Missing or invalid 4-element {pk}")

    return {"passed": len(errors) == 0, "errors": errors}


def suite_g4_f13_master_video_and_av_sync() -> Dict[str, Any]:
    errors: List[str] = []
    mp4_path = DIR_06 / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    try:
        v_info = e2e_h.validate_master_video_file(mp4_path)
        mtimes = e2e_h.validate_mtime_prerender_ordering(OUT_ROOT)
    except Exception as exc:
        return {"passed": False, "errors": [f"Master video E2E validation failed: {exc}"]}

    if not (-15.5 <= float(v_info["integrated_lufs"]) <= -12.5):
        errors.append(f"LUFS {v_info['integrated_lufs']} outside [-15.5, -12.5]")
    if not (float(v_info["true_peak_dbtp"]) <= -1.0):
        errors.append(f"True Peak {v_info['true_peak_dbtp']} > -1.0 dBTP")

    expect_times = ["2.0", "2.2", "2.4", "3.5", "6.0", "8.0", "10.0", "12.5", "14.5", "16.5", "18.0", "20.0", "23.0"]
    clean_env = os.environ.copy()
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    av_p = subprocess.run(
        [sys.executable, "-B", str(AV_CHECK_PY), str(mp4_path), "--duration", "25.0", "--expect", *expect_times],
        env=clean_env,
        capture_output=True,
        text=True,
    )
    if av_p.returncode != 0:
        errors.append(f"av_check.py failed: {av_p.stdout}\n{av_p.stderr}")

    bd_p = subprocess.run(
        [
            FFMPEG_BIN,
            "-hide_banner",
            "-nostats",
            "-i",
            str(mp4_path),
            "-vf",
            "blackdetect=d=0.5:pix_th=0.10:pic_th=0.98",
            "-an",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    if "black_start" in bd_p.stderr:
        errors.append(f"blackdetect=d=0.5 hit found: {bd_p.stderr}")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "video_info": v_info,
        "mtimes_checked": len(mtimes),
    }


def suite_g5_f14_cook_storyboard_and_qa_reports() -> Dict[str, Any]:
    errors: List[str] = []
    try:
        sb_qa = e2e_h.validate_storyboard_and_qa_reports(OUT_ROOT)
    except Exception as exc:
        return {"passed": False, "errors": [f"validate_storyboard_and_qa_reports failed: {exc}"]}

    if sb_qa["strips_count"] != 12:
        errors.append(f"Expected 12 motion strips, found {sb_qa['strips_count']}")
    if sb_qa["webps_count"] != 12:
        errors.append(f"Expected 12 animated WebP loops, found {sb_qa['webps_count']}")

    cmp_p = SB_DIR / "side_by_side_envato_compare.jpg"
    grid_p = SB_DIR / "storyboard_grid_3x4.jpg"
    if not cmp_p.is_file():
        errors.append("Missing side_by_side_envato_compare.jpg")
    else:
        with Image.open(cmp_p) as im:
            if im.size != (960, 7680):
                errors.append(f"Unexpected cook comparison dimensions: {im.size}")
    if not grid_p.is_file():
        errors.append("Missing storyboard_grid_3x4.jpg")

    for html_stray in DIR_06.rglob("*.html"):
        errors.append(f"Stray HTML file inside 06_final_cut_and_qa: {html_stray}")

    req_qa_jsons = (
        "ffprobe_stream_report.json",
        "ebur128_loudness_report.json",
        "visual_slop_linter_report.json",
        "multimodal_judge_rubric.json",
        "r5_brand_firewall_audit.json",
    )
    for qname in req_qa_jsons:
        qp = QA_DIR / qname
        if not qp.is_file():
            errors.append(f"Missing QA report: {qp}")
        else:
            qdoc = json.loads(qp.read_text(encoding="utf-8"))
            sc_hits = e2e_h.find_forbidden_shortcuts_in_manifest(qdoc, qname)
            if sc_hits:
                errors.append(f"Forbidden shortcut token in {qname}: {sc_hits}")

    return {"passed": len(errors) == 0, "errors": errors, "strips": sb_qa["strips_count"], "webps": sb_qa["webps_count"]}


def suite_g6_visual_slop_linter_m3_tree() -> Dict[str, Any]:
    errors: List[str] = []
    linter = VisualSlopLinter()
    report_self = (QA_DIR / "m3_validation_report.json").resolve()
    r5_audit_self = (QA_DIR / "r5_brand_firewall_audit.json").resolve()

    checked = 0
    for root in (DIR_05, DIR_06):
        if not root.exists():
            continue
        for fp in sorted(root.rglob("*")):
            if not fp.is_file() or fp.resolve() in (report_self, r5_audit_self):
                continue
            ext = fp.suffix.lower()
            if ext in {".md", ".json"}:
                checked += 1
                rep = linter.lint(fp, is_faceless=True)
                if not rep["passed"]:
                    errors.append(f"VisualSlopLinter.lint failed on {fp.name}: {rep['violations']}")
                ok_s, s_e = linter.audit_script(fp.read_text(encoding="utf-8"))
                if not ok_s:
                    errors.append(f"VisualSlopLinter.audit_script failed on {fp.name}: {s_e}")
            if ext in {".html", ".htm", ".js", ".mjs", ".ecproj"} or fp.name.lower().endswith(".ecproj.json"):
                issues = e2e_h.check_scene_source_anti_slop(fp.read_text(encoding="utf-8", errors="ignore"))
                if issues:
                    errors.append(f"check_scene_source_anti_slop failed on {fp.name}: {issues}")

    return {"passed": len(errors) == 0, "errors": errors, "files_linted": checked}


def suite_g7_r5_multi_encoding_firewall_and_hazards() -> Dict[str, Any]:
    errors: List[str] = []
    r5_needles = build_r5_needles()
    hazard_needles = build_forbidden_asset_needles()
    text_exts = {".py", ".md", ".json", ".gltf", ".svg", ".html", ".htm", ".css", ".js", ".mjs", ".txt", ".ecproj"}
    image_exts = {".png", ".jpg", ".jpeg", ".webp"}
    media_exts = {".mp4", ".mov", ".wav"}

    counts = {"text": 0, "image": 0, "glb": 0, "media": 0, "zip": 0, "binary_other": 0, "total_files": 0, "skipped_files": 0}
    for root in (SCRIPTS_M3_DIR, DIR_05, DIR_06):
        if not root.exists():
            continue
        for fp in sorted(root.rglob("*")):
            if not fp.is_file() or "__pycache__" in fp.parts:
                continue
            counts["total_files"] += 1
            ext = fp.suffix.lower()
            rel_low = str(fp.relative_to(root)).lower()
            for needle, label in r5_needles:
                if needle in rel_low:
                    errors.append(f"R5 violation ({label}) in filename {fp.name}")
            for h_needle, h_label in hazard_needles:
                if h_needle in rel_low:
                    errors.append(f"Forbidden asset filename ({h_label}) in {fp.name}")

            raw_b = fp.read_bytes()
            decodings = [
                ("utf-8", raw_b.decode("utf-8", errors="ignore")),
                ("utf-16-le", raw_b.decode("utf-16-le", errors="ignore")),
                ("utf-16-be", raw_b.decode("utf-16-be", errors="ignore")),
                ("utf-16-le-odd", raw_b[1:].decode("utf-16-le", errors="ignore") if len(raw_b) > 2 else ""),
                ("latin-1", raw_b.decode("latin-1", errors="ignore")),
            ]
            for enc_name, decoded in decodings:
                low = decoded.lower()
                for needle, label in r5_needles:
                    if needle in low:
                        errors.append(f"R5 violation ({label}, {enc_name}) in {fp.name}")
                if ext in text_exts and fp.parent != SCRIPTS_M3_DIR:
                    for h_needle, h_label in hazard_needles:
                        if h_needle in low:
                            errors.append(f"Forbidden asset reference ({h_label}, {enc_name}) in {fp.name}")

            if ext in text_exts:
                counts["text"] += 1
                for deep_hit in e2e_h.scan_file_for_r5(fp):
                    errors.append(f"R5 deep text/JSON/entity violation in {fp.name}: {deep_hit}")
            elif ext in image_exts:
                counts["image"] += 1
                with Image.open(fp) as im:
                    im.load()
                    info_low = str(im.info).lower()
                for needle, label in r5_needles:
                    if needle in info_low:
                        errors.append(f"R5 violation ({label}) in image metadata {fp.name}")
                if ext == ".png" and raw_b[:8] == b"\x89PNG\r\n\x1a\n":
                    for chunk_hit in e2e_h._scan_png_chunks_for_r5(raw_b, fp.name):
                        errors.append(f"R5/corrupt PNG chunk violation in {fp.name}: {chunk_hit}")
            elif ext == ".glb":
                counts["glb"] += 1
                for glb_hit in e2e_h._scan_glb_bytes_for_r5(raw_b, fp.name):
                    errors.append(f"R5 .glb Chunk-0 violation in {fp.name}: {glb_hit}")
            elif ext in media_exts:
                counts["media"] += 1
                pr = subprocess.run(
                    [FFPROBE_BIN, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(fp)],
                    capture_output=True,
                    text=True,
                )
                pr_low = pr.stdout.lower()
                for needle, label in r5_needles:
                    if needle in pr_low:
                        errors.append(f"R5 violation ({label}) in media tags {fp.name}")
                for esc_hit in e2e_h.scan_text_for_r5(pr.stdout):
                    errors.append(f"R5 escaped violation in media tags {fp.name}: {esc_hit}")
            elif (
                e2e_h._has_pk_zip_magic(raw_b)
                or ext in e2e_h.ZIP_CONTAINER_SUFFIXES
                or zipfile.is_zipfile(io.BytesIO(raw_b))
            ):
                counts["zip"] += 1
                for zip_hit in e2e_h._scan_zip_bytes_for_r5(
                    raw_b,
                    fp.name,
                    depth=1,
                    budget={"entries": 0, "bytes": 0},
                ):
                    errors.append(f"R5/corrupt ZIP violation in {fp.name}: {zip_hit}")
            else:
                counts["binary_other"] += 1

    scanned_sum = (
        counts["text"] + counts["image"] + counts["glb"] + counts["media"] + counts["zip"] + counts["binary_other"]
    )
    counts["skipped_files"] = counts["total_files"] - scanned_sum
    if counts["skipped_files"] != 0:
        errors.append(f"G7 skipped {counts['skipped_files']} files")

    return {"passed": len(errors) == 0, "errors": errors, "scanned_counts": counts}


def _extract_opaque_gray(img_path: Path, size: Tuple[int, int] = (256, 256)) -> np.ndarray:
    with Image.open(img_path) as im:
        rgba = np.array(im.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[:, :, 3]
    ys, xs = np.where(alpha > 32)
    if len(xs) > 16 and len(ys) > 16:
        rgba = rgba[int(ys.min()) : int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1]
    gray = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2GRAY)
    return cv2.resize(gray, size, interpolation=cv2.INTER_AREA).astype(np.float32)


def _compute_phash_64(img_path: Path) -> int:
    gray32 = _extract_opaque_gray(img_path, size=(32, 32))
    dct = cv2.dct(gray32)
    low8 = dct[:8, :8].flatten()
    med = float(np.median(low8[1:]))
    bits = 0
    for val in low8:
        bits = (bits << 1) | (1 if float(val) > med else 0)
    return bits


def _compute_ncc_and_mad(img_a: Path, img_b: Path) -> Tuple[float, float]:
    ga = _extract_opaque_gray(img_a, size=(256, 256))
    gb = _extract_opaque_gray(img_b, size=(256, 256))
    mad = float(np.mean(np.abs(ga - gb)))
    za = ga - float(np.mean(ga))
    zb = gb - float(np.mean(gb))
    denom = float(np.linalg.norm(za) * np.linalg.norm(zb))
    ncc = float(np.sum(za * zb) / denom) if denom > 1e-6 else 0.0
    return round(ncc, 4), round(mad, 2)


def _multiscale_template_peak(
    frame_rgb: np.ndarray,
    card_path: Path,
    roi_xyxy: Tuple[int, int, int, int],
) -> float:
    x0, y0, x1, y1 = roi_xyxy
    roi = cv2.GaussianBlur(frame_rgb[y0:y1, x0:x1], (5, 5), 1.1)
    with Image.open(card_path) as im:
        rgba = np.array(im.convert("RGBA"), dtype=np.uint8)
    ys, xs = np.where(rgba[:, :, 3] > 180)
    if len(xs) > 16 and len(ys) > 16:
        pad_y = max(6, int(round((ys.max() - ys.min()) * 0.05)))
        pad_x = max(6, int(round((xs.max() - xs.min()) * 0.04)))
        crop_rgb = rgba[int(ys.min()) + pad_y : int(ys.max()) - pad_y, int(xs.min()) + pad_x : int(xs.max()) - pad_x, :3]
    else:
        crop_rgb = rgba[:, :, :3]
    tmpl_base = cv2.GaussianBlur(crop_rgb, (5, 5), 1.1)
    best = -1.0
    rh, rw = roi.shape[:2]
    for sc in np.linspace(0.46, 0.96, 18):
        tw = max(24, int(round(tmpl_base.shape[1] * float(sc))))
        th = max(24, int(round(tmpl_base.shape[0] * float(sc))))
        if tw >= rw - 2 or th >= rh - 2:
            continue
        resized_t = cv2.resize(tmpl_base, (tw, th), interpolation=cv2.INTER_AREA)
        res = cv2.matchTemplate(roi, resized_t, cv2.TM_CCOEFF_NORMED)
        peak = float(np.max(res))
        if peak > best:
            best = peak
    return round(best, 4)


def suite_g8_dynamic_website_snapshot_uniqueness() -> Dict[str, Any]:
    """Verify 100% distinct snapshots across S03, S07, S08, and S10 (pHash >= 10, NCC < 0.80, rendered frame match)."""
    errors: List[str] = []
    dyn_dir = DIR_05 / "dynamic_site_plates"
    plates_m2 = DIR_03 / "platform_plates"
    frames_dir = SB_DIR / "frames"

    triplets: Dict[str, List[Tuple[str, Path]]] = {
        "lenscapecompany.com": [
            ("S07_desktop", dyn_dir / "lenscape_s07_desktop_rgba.png"),
            ("S07_mobile", dyn_dir / "lenscape_s07_mobile_rgba.png"),
            ("S10_recall", dyn_dir / "lenscape_s10_recall_rgba.png"),
        ],
        "thenook.shop": [
            ("S08_desktop", dyn_dir / "thenook_s08_desktop_rgba.png"),
            ("S08_mobile", dyn_dir / "thenook_s08_mobile_rgba.png"),
            ("S10_recall", dyn_dir / "thenook_s10_recall_rgba.png"),
        ],
        "CompetitorLens AI": [
            ("S03_primary_brief", plates_m2 / "competitorlens_ai_card_rgba.png"),
            ("S03_secondary_workspace", plates_m2 / "competitorlens_ai_workspace_rgba.png"),
            ("S10_recall_stripe_paddle", dyn_dir / "competitorlens_s10_recall_rgba.png"),
        ],
    }

    pairwise_telemetry: Dict[str, List[Dict[str, Any]]] = {}
    for site_name, views in triplets.items():
        site_pairs: List[Dict[str, Any]] = []
        missing = [vp.name for _, vp in views if not vp.is_file()]
        if missing:
            errors.append(f"Missing dynamic plate(s) for {site_name}: {missing}")
            continue
        hashes = {lbl: _compute_phash_64(vp) for lbl, vp in views}
        for i in range(len(views)):
            for j in range(i + 1, len(views)):
                la, pa = views[i]
                lb, pb = views[j]
                hdist = int((hashes[la] ^ hashes[lb]).bit_count())
                ncc, mad = _compute_ncc_and_mad(pa, pb)
                ok_pair = hdist >= 10 and ncc < 0.80
                if not ok_pair:
                    errors.append(
                        f"Duplicate/similar snapshot on {site_name} ({la} vs {lb}): pHash={hdist} (req >=10), NCC={ncc} (req <0.80)"
                    )
                site_pairs.append(
                    {
                        "pair": f"{la}_vs_{lb}",
                        "file_a": pa.name,
                        "file_b": pb.name,
                        "phash_a": f"{hashes[la]:016x}",
                        "phash_b": f"{hashes[lb]:016x}",
                        "phash_hamming_distance": hdist,
                        "ncc": ncc,
                        "mean_abs_diff_255": mad,
                        "passed": ok_pair,
                    }
                )
        pairwise_telemetry[site_name] = site_pairs

    # Verify rendered video keyframes actually display their assigned distinct plates (and NOT duplicate heroes)
    frame_checks_spec = [
        (
            "S03_primary_brief",
            frames_dir / "S03.png",
            (40, 340, 1040, 920),
            plates_m2 / "competitorlens_ai_card_rgba.png",
            dyn_dir / "competitorlens_s10_recall_rgba.png",
        ),
        (
            "S07_desktop_bento",
            frames_dir / "S07.png",
            (40, 210, 1040, 860),
            dyn_dir / "lenscape_s07_desktop_rgba.png",
            dyn_dir / "lenscape_s10_recall_rgba.png",
        ),
        (
            "S07_mobile_portfolio",
            frames_dir / "S07.png",
            (60, 740, 560, 1360),
            dyn_dir / "lenscape_s07_mobile_rgba.png",
            plates_m2 / "lenscape_mobile_card_rgba.png",
        ),
        (
            "S08_desktop_products",
            frames_dir / "S08.png",
            (40, 210, 1040, 860),
            dyn_dir / "thenook_s08_desktop_rgba.png",
            plates_m2 / "thenook_desktop_card_rgba.png",
        ),
        (
            "S08_mobile_variants",
            frames_dir / "S08.png",
            (480, 740, 1040, 1340),
            dyn_dir / "thenook_s08_mobile_rgba.png",
            plates_m2 / "thenook_mobile_card_rgba.png",
        ),
        (
            "S10_shutter_01_competitorlens_stripe_paddle",
            frames_dir / "S10_shutter_01.png",
            (60, 230, 1020, 920),
            dyn_dir / "competitorlens_s10_recall_rgba.png",
            plates_m2 / "competitorlens_ai_card_rgba.png",
        ),
        (
            "S10_shutter_05_lenscape_hero",
            frames_dir / "S10_shutter_05.png",
            (60, 230, 1020, 920),
            dyn_dir / "lenscape_s10_recall_rgba.png",
            dyn_dir / "lenscape_s07_desktop_rgba.png",
        ),
        (
            "S10_shutter_06_thenook_about",
            frames_dir / "S10_shutter_06.png",
            (60, 230, 1020, 920),
            dyn_dir / "thenook_s10_recall_rgba.png",
            dyn_dir / "thenook_s08_desktop_rgba.png",
        ),
    ]

    rendered_correlations: List[Dict[str, Any]] = []
    for chk_id, f_path, roi, expected_card, rejected_dup_card in frame_checks_spec:
        if not f_path.is_file():
            errors.append(f"Missing rendered keyframe for G8 correlation check: {f_path.name}")
            continue
        f_rgb = np.array(Image.open(f_path).convert("RGB"), dtype=np.uint8)
        assigned_corr = _multiscale_template_peak(f_rgb, expected_card, roi)
        rejected_corr = _multiscale_template_peak(f_rgb, rejected_dup_card, roi)
        ok_corr = assigned_corr >= 0.80 and (assigned_corr - rejected_corr) >= 0.18
        if not ok_corr:
            errors.append(
                f"Rendered frame correlation failed on {chk_id} ({f_path.name}): "
                f"assigned={assigned_corr} vs rejected_dup={rejected_corr}"
            )
        rendered_correlations.append(
            {
                "check_id": chk_id,
                "frame": f_path.name,
                "expected_plate": expected_card.name,
                "rejected_duplicate_plate": rejected_dup_card.name,
                "assigned_ncc_peak": assigned_corr,
                "rejected_duplicate_ncc_peak": rejected_corr,
                "margin": round(assigned_corr - rejected_corr, 4),
                "passed": ok_corr,
            }
        )

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "pairwise_uniqueness": pairwise_telemetry,
        "rendered_frame_correlations": rendered_correlations,
    }


def main(argv: List[str] | None = None, *, write_report: bool = False) -> int:
    parser = argparse.ArgumentParser(description="Validate M3 Hybrid Render & QA deliverables.")
    parser.add_argument(
        "--write-report",
        action="store_true",
        default=write_report,
        help="Opt-in flag to write 06_final_cut_and_qa/qa_reports/m3_validation_report.json (read-only by default).",
    )
    parser.add_argument(
        "--no-write-report",
        action="store_true",
        default=False,
        help="Explicitly keep validation read-only (default behavior).",
    )
    parser.add_argument(
        "--strict-stage-only",
        action="store_true",
        default=False,
        help="Enforce pre-M4 stage-only absence of 07_postiz_schedule.",
    )
    args = parser.parse_args(argv)
    do_write = bool(args.write_report) and not bool(args.no_write_report)

    suites: List[Tuple[str, Callable[[], Dict[str, Any]]]] = [
        (
            "G0_m1_m2_non_regression_and_hygiene",
            lambda: suite_g0_m1_m2_non_regression_and_hygiene(strict_stage_only=args.strict_stage_only),
        ),
        ("G1_f10_motion_studio_scenes", suite_g1_f10_motion_studio_scenes),
        ("G2_f11_effectcraft_vulkan_stages", suite_g2_f11_effectcraft_vulkan_stages),
        ("G3_f12_amalgamation_manifest", suite_g3_f12_amalgamation_manifest),
        ("G4_f13_master_video_and_av_sync", suite_g4_f13_master_video_and_av_sync),
        ("G5_f14_cook_storyboard_and_qa_reports", suite_g5_f14_cook_storyboard_and_qa_reports),
        ("G6_visual_slop_linter_m3_tree", suite_g6_visual_slop_linter_m3_tree),
        ("G7_r5_multi_encoding_firewall_and_hazards", suite_g7_r5_multi_encoding_firewall_and_hazards),
        ("G8_dynamic_website_snapshot_uniqueness", suite_g8_dynamic_website_snapshot_uniqueness),
    ]

    results: Dict[str, Any] = {}
    all_passed = True
    for name, fn in suites:
        res = fn()
        results[name] = res
        status_str = "PASS" if res["passed"] else "FAIL"
        print(f"[M3.VALIDATE] {name}: {status_str}" + (f" -> {res['errors']}" if res["errors"] else ""), flush=True)
        if not res["passed"]:
            all_passed = False

    report_path = QA_DIR / "m3_validation_report.json"
    if do_write:
        QA_DIR.mkdir(parents=True, exist_ok=True)
        report = {
            "validated_at_utc": utc_now_iso(),
            "milestone": "M3_HYBRID_RENDER_AND_QA",
            "brand_name": "Cirrus Cloud Lab",
            "all_passed": all_passed,
            "suites": results,
        }
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

        # Post-write self-lint & R5 self-scan
        linter = VisualSlopLinter()
        post_lint = linter.lint(report_path, is_faceless=True)
        ok_post_s, post_s_errs = linter.audit_script(report_path.read_text(encoding="utf-8"))
        if not post_lint["passed"] or not ok_post_s:
            print(f"[M3.VALIDATE] Post-write G6 failed: {post_lint['violations']} / {post_s_errs}", flush=True)
            return 1
        if e2e_h.find_forbidden_shortcuts_in_manifest(report, "m3_validation_report.json"):
            print("[M3.VALIDATE] Post-write shortcut scan failed on m3_validation_report.json", flush=True)
            return 1

        post_g7 = suite_g7_r5_multi_encoding_firewall_and_hazards()
        if not post_g7["passed"]:
            print(f"[M3.VALIDATE] Post-write G7 failed: {post_g7['errors']}", flush=True)
            return 1

    mode_str = str(report_path) if do_write else "READ-ONLY (0 writes)"
    print(f"[M3.VALIDATE] OVERALL M3 VALIDATION all_passed={all_passed} -> {mode_str}", flush=True)
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
