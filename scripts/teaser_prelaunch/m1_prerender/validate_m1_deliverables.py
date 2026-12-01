"""
Milestone 1 Component 4: Comprehensive 7-Suite M1 Deliverables & Zero-Literal R5 Validator.

Validates Suites G0..G6 across:
  - scripts/teaser_prelaunch/m1_prerender/
  - data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/00_envato_session_and_lookbook/
  - data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/01_brandkit_wordmarks/
  - data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/02_execution_plan/

Writes validation report to:
  data/campaigns/google_dev_debut_2026/outputs/prelaunch_teaser_2026_11_27/02_execution_plan/m1_validation_report.json
"""

from __future__ import annotations

import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

import argparse
import datetime as dt
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audit.visual_slop_linter import VisualSlopLinter  # noqa: E402
from src.production.asset_evaluator import AssetEvaluator  # noqa: E402
from tests.e2e_prelaunch_teaser import helpers as e2e_h  # noqa: E402

SCRIPTS_DIR = PROJECT_ROOT / "scripts" / "teaser_prelaunch" / "m1_prerender"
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

# Zero-literal runtime construction of R5 prohibited lowercase brand substrings
_R5_CODEPOINT_TUPLES: Tuple[Tuple[int, ...], ...] = (
    (115, 101, 110, 109, 105, 122, 117),
    (115, 97, 110, 109, 105, 122, 117),
    (115, 101, 110, 109, 105, 122, 117, 46, 99, 111, 109),
)

# Runtime-constructed forbidden legacy workspace path tokens (prevents self-matching in source scans)
_FORBIDDEN_ASSET_CODEPOINTS: Tuple[Tuple[str, Tuple[int, ...]], ...] = (
    ("ROOT_SA_JSON", tuple(ord(c) for c in ("service" + "_account" + ".json"))),
    ("QUARANTINE_AUDIO", tuple(ord(c) for c in ("_quarantine" + "_audiojungle"))),
    ("SPOKEN_VO_FILE", tuple(ord(c) for c in ("vo_video" + "_13.wav"))),
)


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_r5_needles() -> List[Tuple[str, str]]:
    return [("".join(map(chr, seq)), f"R5_TERM_{idx + 1}") for idx, seq in enumerate(_R5_CODEPOINT_TUPLES)]


def build_forbidden_asset_needles() -> List[Tuple[str, str]]:
    return [("".join(map(chr, seq)).lower(), label) for label, seq in _FORBIDDEN_ASSET_CODEPOINTS]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def suite_g0_prerender_hygiene(*, strict_stage_only: bool = False) -> Dict[str, Any]:
    errors: List[str] = []
    final_mp4 = OUT_ROOT / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    if strict_stage_only and final_mp4.exists():
        errors.append(f"Premature final teaser video exists in M1: {final_mp4}")

    video_exts = {".mp4", ".mov", ".webm", ".mkv"}
    tmpl_exts = {"." + "aep", "." + "mogrt"}

    for root in (SCRIPTS_DIR, DIR_00, DIR_01, DIR_02):
        if root.exists():
            for d in root.rglob("__pycache__"):
                if d.is_dir():
                    errors.append(f"Bytecode __pycache__ pollution found: {d}")

    if OUT_ROOT.exists():
        for p in OUT_ROOT.rglob("*"):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext in tmpl_exts:
                errors.append(f"Forbidden template file found in M1 output tree: {p}")
            in_m1_dirs = any(d.resolve() in p.resolve().parents for d in (DIR_00, DIR_01, DIR_02))
            if ext in video_exts and (strict_stage_only or in_m1_dirs):
                errors.append(f"Premature rendered video file found in M1 output tree: {p}")

    if not strict_stage_only and final_mp4.is_file():
        try:
            e2e_h.validate_mtime_prerender_ordering(OUT_ROOT)
        except Exception as exc:
            errors.append(f"M1 < final_mp4 causal mtime ordering failed: {exc}")

    singleton_lock = PROJECT_ROOT / "data" / "browser_profile" / "envato_elements" / "SingletonLock"
    if singleton_lock.exists():
        errors.append(f"Browser profile SingletonLock was left behind: {singleton_lock}")

    workspace_teamwork = PROJECT_ROOT / ".agents" / "teamwork"
    if workspace_teamwork.exists():
        errors.append(f"Forbidden .agents/teamwork directory created inside project root: {workspace_teamwork}")

    return {"passed": len(errors) == 0, "errors": errors}


def suite_g1_envato_and_lookbook() -> Dict[str, Any]:
    errors: List[str] = []
    status_path = DIR_00 / "envato_session_status.json"
    report_path = DIR_00 / "envato_session_report.md"
    pacing_path = DIR_00 / "envato_reference_pacing_analysis.json"
    lookbook_path = DIR_00 / "candidate_lookbook_manifest.json"

    for req in (status_path, report_path, pacing_path, lookbook_path):
        if not req.is_file():
            errors.append(f"Missing required M1.C1 artifact: {req}")
    if errors:
        return {"passed": False, "errors": errors}

    status = json.loads(status_path.read_text(encoding="utf-8"))
    if not isinstance(status.get("checked_at_utc"), str) or not status["checked_at_utc"].endswith("Z"):
        errors.append("checked_at_utc must be an ISO-8601 UTC string ending in Z")
    if status.get("profile_dir") != "data/browser_profile/envato_elements":
        errors.append(f"Unexpected profile_dir: {status.get('profile_dir')}")

    for bkey in ("cookies_present", "cookies_unexpired", "session_active", "relogin_required"):
        if not isinstance(status.get(bkey), bool):
            errors.append(f"Key {bkey} must be bool")
    if isinstance(status.get("session_active"), bool) and isinstance(status.get("relogin_required"), bool):
        if status["relogin_required"] != (not status["session_active"]):
            errors.append("relogin_required must strictly equal (not session_active)")

    if not isinstance(status.get("verification_method"), str) or len(status["verification_method"]) < 10:
        errors.append("verification_method must be a descriptive non-empty string")

    # Verify 1-to-1 agreement between cookie_telemetry and live read-only SQLite Cookies DB (?mode=ro, metadata only)
    cookies_db = PROJECT_ROOT / "data" / "browser_profile" / "envato_elements" / "Default" / "Network" / "Cookies"
    target_cookie_names = (
        "_elements_session_4",
        "elements.session.5",
        "cf_clearance",
        "envatoid",
        "envatosession",
    )
    if not cookies_db.is_file():
        errors.append(f"Missing Chrome SQLite Cookies DB: {cookies_db}")
    else:
        chrome_epoch_offset = 11644473600
        placeholders = ",".join("?" for _ in target_cookie_names)
        sql = (
            f"SELECT host_key, name, expires_utc, is_persistent, is_secure, is_httponly "
            f"FROM cookies WHERE name IN ({placeholders}) ORDER BY name, host_key"
        )
        uri = cookies_db.resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        try:
            db_rows = conn.execute(sql, target_cookie_names).fetchall()
        finally:
            conn.close()

        expected_cookies = []
        for host_key, name, expires_utc, is_persistent, is_secure, is_httponly in db_rows:
            exp_int = int(expires_utc or 0)
            unix_exp = (exp_int / 1_000_000.0) - chrome_epoch_offset if exp_int > 0 else 0.0
            exp_iso = (
                dt.datetime.fromtimestamp(unix_exp, tz=dt.timezone.utc)
                .replace(microsecond=0)
                .isoformat()
                .replace("+00:00", "Z")
                if unix_exp > 0
                else "session_only"
            )
            expected_cookies.append(
                (
                    str(host_key),
                    str(name),
                    exp_iso,
                    bool(is_persistent),
                    bool(is_secure),
                    bool(is_httponly),
                )
            )
        reported_cookies = [
            (
                str(c.get("host_key")),
                str(c.get("name")),
                str(c.get("expires_utc_iso")),
                bool(c.get("is_persistent")),
                bool(c.get("is_secure")),
                bool(c.get("is_httponly")),
            )
            for c in status.get("cookie_telemetry", [])
        ]
        if reported_cookies != expected_cookies:
            errors.append(
                f"cookie_telemetry out of sync with live SQLite Cookies DB: "
                f"reported={reported_cookies} vs live_db={expected_cookies}"
            )
        if (PROJECT_ROOT / "data" / "browser_profile" / "envato_elements" / "SingletonLock").exists():
            errors.append("SingletonLock present after read-only SQLite cookie verification")

    benchmarks = status.get("reference_benchmarks")
    expected_uuids = {
        "073bc732-efbe-410d-a67a-da30d96a8b89",
        "d2c0d129-bb23-44da-8c6d-1e1626c939e4",
        "09b6a1df-fe11-4517-a1de-d9febf6ceb70",
    }
    if not isinstance(benchmarks, list) or len(benchmarks) != 3:
        errors.append("reference_benchmarks must be a list of 3 items")
    else:
        seen_uuids = set()
        for b in benchmarks:
            url = str(b.get("url", ""))
            for u in expected_uuids:
                if u in url:
                    seen_uuids.add(u)
            if not b.get("title"):
                errors.append(f"Missing title in benchmark: {b}")
            if float(b.get("duration_s", 0)) <= 0:
                errors.append(f"Invalid duration_s in benchmark: {b}")
            if float(b.get("estimated_bpm", 0)) <= 0:
                errors.append(f"Invalid estimated_bpm in benchmark: {b}")
            if not str(b.get("cut_cadence_summary", "")).strip():
                errors.append(f"Missing cut_cadence_summary in benchmark: {b}")
        if seen_uuids != expected_uuids:
            errors.append(f"Missing expected reference UUIDs: {expected_uuids - seen_uuids}")

    if report_path.stat().st_size < 400:
        errors.append("envato_session_report.md is shorter than 400 bytes")

    pacing = json.loads(pacing_path.read_text(encoding="utf-8"))
    if len(pacing.get("references", [])) != 3:
        errors.append("envato_reference_pacing_analysis.json must contain 3 reference entries")

    lookbook = json.loads(lookbook_path.read_text(encoding="utf-8"))
    if lookbook.get("aep_or_mogrt_used_in_cut") is not False:
        errors.append("candidate_lookbook_manifest.json must set aep_or_mogrt_used_in_cut to false")
    candidates = lookbook.get("candidates", [])
    if not isinstance(candidates, list) or len(candidates) < 10:
        errors.append(f"Expected >= 10 Stage A raw candidates, found {len(candidates)}")
    evaluator = AssetEvaluator()
    campaign_ctx = "Cirrus Cloud Lab pre-launch hybrid cloud AI engineering teaser video"
    required_eval_fields = (
        "tags",
        "resolution",
        "duration_sec",
        "fps",
        "aesthetic_attributes",
        "script_context",
        "target_pacing_wpm",
    )
    for c in candidates:
        cid = c.get("id", "unknown")
        if float(c.get("combined_score", 0.0)) < 0.78 or c.get("is_approved") is not True:
            errors.append(f"Candidate failed AssetEvaluator threshold: {cid}")
        for req_field in required_eval_fields:
            if req_field not in c:
                errors.append(f"Candidate {cid} missing self-contained AssetEvaluator field: {req_field}")
        if all(req_field in c for req_field in required_eval_fields):
            ev_own = evaluator.evaluate_asset(
                c,
                script_context=str(c["script_context"]),
                target_pacing_wpm=int(c["target_pacing_wpm"]),
            )
            if (
                ev_own.get("is_approved") is not True
                or float(ev_own.get("combined_score", 0.0)) < 0.78
                or float(ev_own.get("combined_score", 0.0)) != float(c.get("combined_score", -1.0))
            ):
                errors.append(f"Candidate {cid} failed deterministic self-rescoring: {ev_own} vs {c.get('combined_score')}")
            ev_camp = evaluator.evaluate_asset(c, script_context=campaign_ctx)
            if (
                ev_camp.get("is_approved") is not True
                or float(ev_camp.get("dimension_scores", {}).get("semantic_fit", 0.0)) < 0.80
                or float(ev_camp.get("combined_score", 0.0)) < 0.78
            ):
                errors.append(f"Candidate {cid} failed campaign-context AssetEvaluator check: {ev_camp}")

        if c.get("stage_a_preview_only") is True:
            if c.get("watermark_free") is not False or c.get("preview_watermark_free") is not False:
                errors.append(f"Stage A preview item {cid} must set watermark_free=False and preview_watermark_free=False")
            if c.get("watermark_free_once_licensed") is not True:
                errors.append(f"Stage A preview item {cid} must set watermark_free_once_licensed=True")
            if not str(c.get("watermark_note", "")).strip():
                errors.append(f"Stage A preview item {cid} missing explanatory watermark_note")
        else:
            if c.get("watermark_free") is not True or c.get("preview_watermark_free") is not True:
                errors.append(f"Verified local/CC0 candidate {cid} must set watermark_free=True and preview_watermark_free=True")

        pfile = Path(c.get("preview_path", ""))
        if not pfile.is_file() or pfile.stat().st_size <= 1024:
            errors.append(f"Candidate preview image missing or empty: {pfile}")
        if DIR_00.resolve() not in pfile.resolve().parents:
            errors.append(f"Candidate preview outside 00_envato_session_and_lookbook: {pfile}")

    return {"passed": len(errors) == 0, "errors": errors, "candidate_count": len(candidates)}


def suite_g2_brandkit_wordmarks() -> Dict[str, Any]:
    errors: List[str] = []
    manifest_path = DIR_01 / "wordmark_manifest.json"
    rationale_path = DIR_01 / "wordmark_selection_rationale.md"
    board_path = DIR_01 / "brandkit_identity_board.png"
    composite_path = DIR_01 / "brandkit_studio_composite_board.png"
    sheet_path = DIR_01 / "wordmark_options_contact_sheet.png"

    for req in (manifest_path, rationale_path, board_path, composite_path, sheet_path):
        if not req.is_file():
            errors.append(f"Missing required M1.C2 artifact: {req}")
    if errors:
        return {"passed": False, "errors": errors}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("brand_name") != "Cirrus Cloud Lab":
        errors.append(f"Unexpected brand_name: {manifest.get('brand_name')}")

    options = manifest.get("options", [])
    if not isinstance(options, list) or len(options) < 4:
        errors.append(f"Expected >= 4 wordmark options, got {len(options)}")
        return {"passed": False, "errors": errors}

    ids = [o.get("id") for o in options]
    names = [o.get("name") for o in options]
    methods = [o.get("concept_method") for o in options]
    if len(set(ids)) != len(options) or len(set(names)) != len(options) or len(set(methods)) != len(options):
        errors.append("Wordmark option ids, names, and concept_methods must all be distinct")

    svg_hashes = set()
    trans_hashes = set()
    linter = VisualSlopLinter()

    for opt in options:
        oid = opt.get("id", "unknown")
        svg_p = Path(opt.get("svg_path", ""))
        png_p = Path(opt.get("png_path", ""))
        trans_p = Path(opt.get("transparent_png_path", ""))
        for label, fp in (("svg_path", svg_p), ("png_path", png_p), ("transparent_png_path", trans_p)):
            if not fp.is_file():
                errors.append(f"{oid} missing {label}: {fp}")
        if not (svg_p.is_file() and png_p.is_file() and trans_p.is_file()):
            continue

        svg_hashes.add(sha256_file(svg_p))
        trans_hashes.add(sha256_file(trans_p))
        if sha256_file(png_p) == sha256_file(trans_p):
            errors.append(f"{oid} png_path and transparent_png_path have identical SHA-256")

        svg_text = svg_p.read_text(encoding="utf-8")
        try:
            root = ET.fromstring(svg_text)
            if not root.tag.endswith("svg") or "viewBox" not in root.attrib:
                errors.append(f"{oid} SVG root missing viewBox")
            paths = [el for el in root.iter() if el.tag.endswith("path")]
            bezier_paths = [
                el for el in paths
                if len(el.attrib.get("d", "")) >= 30 and re.search(r"[CcSsQqTtAa]", el.attrib.get("d", ""))
            ]
            if not bezier_paths:
                errors.append(f"{oid} SVG lacks crafted Bezier/arc <path> geometry")
        except Exception as exc:
            errors.append(f"{oid} SVG XML parse error: {exc}")

        ok_slop, slop_errs = linter.audit_generated_code(svg_text, archetype="A1")
        if not ok_slop:
            errors.append(f"{oid} SVG failed VisualSlopLinter: {slop_errs}")

        with Image.open(trans_p) as tim:
            if tim.mode != "RGBA" or tim.width < 1600 or tim.height < 300:
                errors.append(f"{oid} transparent PNG invalid mode/size: {tim.mode} {tim.size}")
            else:
                alpha = np.array(tim)[:, :, 3]
                bg_ratio = float(np.mean(alpha < 12))
                fg_ratio = float(np.mean(alpha > 200))
                if not (0.25 <= bg_ratio <= 0.97):
                    errors.append(f"{oid} transparent PNG alpha background ratio out of bounds: {bg_ratio:.3f}")
                if not (0.02 <= fg_ratio <= 0.65):
                    errors.append(f"{oid} transparent PNG alpha foreground ratio out of bounds: {fg_ratio:.3f}")

        with Image.open(png_p) as pim:
            if pim.width < 1600 or pim.height < 600:
                errors.append(f"{oid} presentation plate too small: {pim.size}")
            if float(np.std(np.array(pim.convert("RGB")))) <= 8.0:
                errors.append(f"{oid} presentation plate appears blank/flat")

    if len(svg_hashes) != len(options):
        errors.append("Wordmark SVGs are not all distinct by SHA-256")
    if len(trans_hashes) != len(options):
        errors.append("Wordmark transparent PNGs are not all distinct by SHA-256")

    sel_id = manifest.get("selected_option_id")
    matched = [o for o in options if o.get("id") == sel_id]
    if not matched:
        errors.append(f"selected_option_id {sel_id} not found in options")
    else:
        if manifest.get("selected_svg_path") != matched[0]["svg_path"]:
            errors.append("selected_svg_path does not match selected option svg_path")
        if manifest.get("selected_transparent_png_path") != matched[0]["transparent_png_path"]:
            errors.append("selected_transparent_png_path does not match selected option transparent_png_path")

    with Image.open(board_path) as bim:
        if bim.width < 2000 or bim.height < 1500:
            errors.append(f"brandkit_identity_board.png smaller than 2000x1500: {bim.size}")
        if float(np.std(np.array(bim.convert("RGB")))) <= 12.0:
            errors.append("brandkit_identity_board.png pixel std too low")

    if rationale_path.stat().st_size < 500:
        errors.append("wordmark_selection_rationale.md shorter than 500 bytes")

    return {"passed": len(errors) == 0, "errors": errors, "selected_option_id": sel_id}


def suite_g3_execution_plan_and_manifest(*, strict_stage_only: bool = False) -> Dict[str, Any]:
    errors: List[str] = []
    plan_path = DIR_02 / "TEASER_EXECUTION_PLAN.md"
    manifest_path = DIR_02 / "teaser_scene_manifest.json"
    if not plan_path.is_file() or plan_path.stat().st_size < 2500:
        errors.append("TEASER_EXECUTION_PLAN.md missing or < 2500 bytes")
    if not manifest_path.is_file():
        errors.append("teaser_scene_manifest.json missing")
        return {"passed": False, "errors": errors}

    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    if m.get("aspect_ratio") != "3:4" or m.get("width") != 1080 or m.get("height") != 1440:
        errors.append(f"Invalid 3:4 geometry in manifest: {m.get('aspect_ratio')} {m.get('width')}x{m.get('height')}")
    elif round(m["width"] / m["height"], 4) != 0.75:
        errors.append("width / height != 0.75")

    if m.get("fps") != 30:
        errors.append(f"Expected fps == 30, got {m.get('fps')}")
    dur = float(m.get("target_duration_s", 0.0))
    if not (20.0 < dur < 30.0):
        errors.append(f"target_duration_s {dur} not strictly between 20.0 and 30.0")
    if m.get("total_frames") != int(round(dur * 30)):
        errors.append("total_frames != target_duration_s * 30")
    if m.get("voiceover_enabled") is not False:
        errors.append("voiceover_enabled must be false")
    if m.get("envato_templates_used") is not False:
        errors.append("envato_templates_used must be false")

    expected_platforms = [
        "CompetitorLens AI",
        "Meridian",
        "QuoteAudit Bilingual",
        "FlowDoc AI",
        "lenscapecompany.com",
        "thenook.shop",
    ]
    if m.get("featured_platforms") != expected_platforms:
        errors.append(f"featured_platforms mismatch: {m.get('featured_platforms')}")
    pillars = m.get("engineering_pillars", [])
    if not isinstance(pillars, list) or len(pillars) != 4:
        errors.append(f"Expected 4 engineering_pillars, got {len(pillars)}")

    scenes = m.get("scenes", [])
    if not isinstance(scenes, list) or len(scenes) != 12:
        errors.append(f"Expected 12 shots (S01..S12), got {len(scenes)}")
        return {"passed": False, "errors": errors}

    if scenes[0].get("start_frame") != 0 or abs(float(scenes[0].get("start_s", -1))) > 1e-6:
        errors.append("First shot must start at frame 0 / 0.0s")
    if scenes[-1].get("end_frame") != 750 or abs(float(scenes[-1].get("end_s", -1)) - 25.0) > 1e-6:
        errors.append("Final shot must end at frame 750 / 25.0s")

    ec_count = 0
    ms_count = 0
    veo_count = 0
    has_glb = False
    has_stock_or_pbr = False
    covered_platforms = set()
    covered_pillars = set()
    comp_codes: List[str] = []

    for idx, s in enumerate(scenes):
        if idx > 0:
            prev = scenes[idx - 1]
            if prev.get("end_frame") != s.get("start_frame"):
                errors.append(f"Frame gap/overlap between {prev.get('id')} and {s.get('id')}")
            if abs(float(prev.get("end_s", 0)) - float(s.get("start_s", 0))) > 1e-6:
                errors.append(f"Time gap/overlap between {prev.get('id')} and {s.get('id')}")
        if s.get("duration_frames") != (s.get("end_frame", 0) - s.get("start_frame", 0)):
            errors.append(f"duration_frames mismatch on {s.get('id')}")

        engs = s.get("engines_used", [])
        if "effectcraft" in engs:
            ec_count += 1
        if "motion-studio" in engs:
            ms_count += 1
        if "veo" in engs:
            veo_count += 1

        ap_str = json.dumps(s.get("assets_planned", {}))
        if ".glb" in ap_str:
            has_glb = True
        if "pixabay_" in ap_str or "unsplash_" in ap_str or "Diffuse.jpg" in ap_str:
            has_stock_or_pbr = True

        for pf in s.get("platforms_featured", []):
            covered_platforms.add(pf)
        for pl in s.get("pillars_featured", []):
            covered_pillars.add(pl)

        cc = str(s.get("composition_code", ""))
        if cc in {"C1", "C2", "C3", "C4", "C5"}:
            if comp_codes and comp_codes[-1] == cc:
                errors.append(f"Adjacent duplicate composition_code {cc} at {s.get('id')}")
            comp_codes.append(cc)

        vis = s.get("visuals", {})
        non_empty_slots = [k for k, v in vis.items() if isinstance(v, str) and v.strip()]
        if len(non_empty_slots) > 2:
            errors.append(f"Shot {s.get('id')} exceeds 2 visible text slots: {non_empty_slots}")
        for k, v in vis.items():
            if isinstance(v, str) and "\u2014" in v:
                errors.append(f"Em-dash found in on-screen text slot {s.get('id')}.{k}")

    if ec_count < 3:
        errors.append(f"Expected >= 3 effectcraft shots, got {ec_count}")
    if ms_count < 4:
        errors.append(f"Expected >= 4 motion-studio shots, got {ms_count}")
    if not (1 <= veo_count <= 2):
        errors.append(f"Expected 1..2 veo shots, got {veo_count}")
    if not has_glb or not has_stock_or_pbr:
        errors.append("Manifest must include both CC0 PolyHaven .glb and stock/PBR assets")
    if covered_platforms != set(expected_platforms):
        errors.append(f"Missing featured platforms in scenes: {set(expected_platforms) - covered_platforms}")
    if covered_pillars != set(pillars):
        errors.append(f"Missing engineering pillars in scenes: {set(pillars) - covered_pillars}")
    if len(set(comp_codes)) < 4:
        errors.append(f"Expected >= 4 distinct C1..C5 compositions, got {set(comp_codes)}")

    s11_str = json.dumps(scenes[10])
    req_s11_tokens = ["NOV 30, 2026", "@cirrus_cloud_lab", "@mike_cloud_dev", "Michael Gordon"]
    if strict_stage_only:
        req_s11_tokens.append("option_04")
    for tok in req_s11_tokens:
        if tok not in s11_str:
            errors.append(f"Finale shot S11 missing required token: {tok}")
    if not strict_stage_only and ("option_01" not in s11_str and "option_04" not in s11_str):
        errors.append("Finale shot S11 missing required wordmark option token (option_01/option_04)")

    s12_str = json.dumps(scenes[11]).lower()
    if "reverb" not in s12_str:
        errors.append("Outro shot S12 missing stereo reverb tail specification")

    # Verify causal mtime ordering: 00_* & 01_* baseline must precede 02_execution_plan (with official option_01 rebinding < final_mp4)
    status_p = DIR_00 / "envato_session_status.json"
    wm_p = DIR_01 / "wordmark_manifest.json"
    final_mp4_p = OUT_ROOT / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    if status_p.is_file() and status_p.stat().st_mtime > plan_path.stat().st_mtime:
        errors.append("Causal mtime violation: envato_session_status.json is newer than TEASER_EXECUTION_PLAN.md")
    if strict_stage_only:
        if wm_p.is_file() and wm_p.stat().st_mtime > plan_path.stat().st_mtime:
            errors.append("Causal mtime violation: wordmark_manifest.json is newer than TEASER_EXECUTION_PLAN.md")
    elif final_mp4_p.is_file() and wm_p.is_file():
        if wm_p.stat().st_mtime >= final_mp4_p.stat().st_mtime:
            errors.append("Causal mtime violation: wordmark_manifest.json is not older than final_mp4")

    return {"passed": len(errors) == 0, "errors": errors, "scene_count": len(scenes)}


def suite_g4_cook_harness() -> Dict[str, Any]:
    errors: List[str] = []
    cook_dir = DIR_02 / "cook"
    brief_p = cook_dir / "BRIEF.md"
    shots_p = cook_dir / "SHOTS.md"
    rounds_p = cook_dir / "ROUNDS.md"
    refs_dir = cook_dir / "refs"

    for fp in (brief_p, shots_p, rounds_p):
        if not fp.is_file():
            errors.append(f"Missing cook specification file: {fp}")
    if errors:
        return {"passed": False, "errors": errors}

    brief_txt = brief_p.read_text(encoding="utf-8")
    for header in (
        "Target:",
        "Stack:",
        "References:",
        "Bar:",
        "Calibration offset:",
        "Rules:",
        "Time:",
        "Hardware:",
        "Deliverable:",
        "Permissions:",
        "1080x1440",
        "3:4",
        "anticipation_and_pacing",
        "audio_visual_sync",
        "typographic_and_platform_clarity_3x4",
        "cohesive_emotional_tone",
    ):
        if header not in brief_txt:
            errors.append(f"cook/BRIEF.md missing required token: {header}")

    shots_txt = shots_p.read_text(encoding="utf-8")
    if "| Shot | Ref | Shows | Camera | Take from it | Watch for |" not in shots_txt:
        errors.append("cook/SHOTS.md missing canonical table header")
    for idx in range(1, 13):
        sid = f"S{idx:02d}"
        if sid not in shots_txt:
            errors.append(f"cook/SHOTS.md missing shot row {sid}")
    if "side-by-side.mjs" not in shots_txt or "--aspect 3:4" not in shots_txt:
        errors.append("cook/SHOTS.md missing side-by-side.mjs --aspect 3:4 command")

    expected_cook_prefix = (
        r"data\campaigns\google_dev_debut_2026\outputs\prelaunch_teaser_2026_11_27\02_execution_plan\cook"
    )
    ps_blocks = re.findall(r"```powershell\s*([\s\S]*?)```", shots_txt)
    if not ps_blocks:
        errors.append("cook/SHOTS.md missing ```powershell CLI block")
    else:
        ps_cmd = ps_blocks[0]
        if "New-Item -ItemType Directory -Force" not in ps_cmd:
            errors.append("cook/SHOTS.md CLI missing New-Item -ItemType Directory -Force")
        quoted_paths = [
            q for q in re.findall(r'"([^"]+)"', ps_cmd) if "side-by-side.mjs" not in q
        ]
        if len(quoted_paths) < 26:
            errors.append(f"cook/SHOTS.md CLI expected >= 26 workspace-root paths, found {len(quoted_paths)}")
        for qp in quoted_paths:
            if not qp.startswith(expected_cook_prefix + "\\"):
                errors.append(f"cook/SHOTS.md CLI path does not use workspace-root prefix: {qp}")
            elif "\\refs\\R" in qp:
                resolved_ref = PROJECT_ROOT / Path(qp)
                if not resolved_ref.is_file():
                    errors.append(f"cook/SHOTS.md workspace-root ref path does not exist: {qp}")

    ref_black_bars_px: Dict[str, Dict[str, int]] = {}
    for r_idx in range(1, 7):
        rp = refs_dir / f"R{r_idx:02d}.png"
        if not rp.is_file():
            errors.append(f"Missing cook reference still: {rp}")
        else:
            with Image.open(rp) as im:
                if im.size != (1080, 1440):
                    errors.append(f"{rp.name} expected 1080x1440 3:4 size, got {im.size}")
                rgb = np.array(im.convert("RGB"), dtype=float)
            luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
            rm, rs, rp90 = luma.mean(axis=1), luma.std(axis=1), np.percentile(luma, 90, axis=1)
            cm, cs, cp90 = luma.mean(axis=0), luma.std(axis=0), np.percentile(luma, 90, axis=0)

            def _is_dark_matte(mean_v: float, std_v: float, p90_v: float) -> bool:
                return (mean_v < 16.0 and std_v < 4.0) or (p90_v < 16.0)

            top_bar = next((r for r in range(len(rm)) if not _is_dark_matte(rm[r], rs[r], rp90[r])), len(rm))
            bot_bar = next(
                (len(rm) - 1 - r for r in range(len(rm) - 1, -1, -1) if not _is_dark_matte(rm[r], rs[r], rp90[r])),
                len(rm),
            )
            left_bar = next((c for c in range(len(cm)) if not _is_dark_matte(cm[c], cs[c], cp90[c])), len(cm))
            right_bar = next(
                (len(cm) - 1 - c for c in range(len(cm) - 1, -1, -1) if not _is_dark_matte(cm[c], cs[c], cp90[c])),
                len(cm),
            )
            ref_black_bars_px[rp.name] = {
                "top_bar_px": int(top_bar),
                "bottom_bar_px": int(bot_bar),
                "left_bar_px": int(left_bar),
                "right_bar_px": int(right_bar),
            }
            if top_bar >= 16 or bot_bar >= 16 or left_bar >= 16 or right_bar >= 16:
                errors.append(
                    f"{rp.name} fails zero-black-bar check (<16px required): {ref_black_bars_px[rp.name]}"
                )

    return {"passed": len(errors) == 0, "errors": errors, "ref_black_bars_px": ref_black_bars_px}


def suite_g5_visual_slop_linter() -> Dict[str, Any]:
    errors: List[str] = []
    linter = VisualSlopLinter()
    report_self = (DIR_02 / "m1_validation_report.json").resolve()

    prose_and_json_targets: List[Path] = []
    for root in (DIR_00, DIR_01, DIR_02):
        if root.exists():
            for fp in sorted(root.rglob("*")):
                if fp.is_file() and fp.suffix.lower() in {".md", ".json"} and fp.resolve() != report_self:
                    prose_and_json_targets.append(fp)

    if len(prose_and_json_targets) < 11:
        errors.append(f"Expected >= 11 .md/.json files across 00_*, 01_*, 02_*, found {len(prose_and_json_targets)}")

    for fp in prose_and_json_targets:
        rep = linter.lint(fp, is_faceless=True)
        if not rep["passed"]:
            errors.append(f"VisualSlopLinter.lint failed on {fp.name}: {rep['violations']}")
        txt = fp.read_text(encoding="utf-8")
        ok, s_errs = linter.audit_script(txt)
        if not ok:
            errors.append(f"VisualSlopLinter.audit_script failed on {fp.name}: {s_errs}")

    manifest_path = DIR_02 / "teaser_scene_manifest.json"
    if manifest_path.is_file():
        scenes = json.loads(manifest_path.read_text(encoding="utf-8")).get("scenes", [])
        ok_beats, b_errs = linter.audit_script(json.dumps({"beats": scenes}))
        if not ok_beats:
            errors.append(f"VisualSlopLinter beat slot check failed: {b_errs}")

    for svg_p in sorted(DIR_01.glob("*.svg")):
        ok_svg, svg_errs = linter.audit_generated_code(svg_p.read_text(encoding="utf-8"), archetype="A1")
        if not ok_svg:
            errors.append(f"VisualSlopLinter SVG check failed on {svg_p.name}: {svg_errs}")

    return {"passed": len(errors) == 0, "errors": errors, "files_linted": len(prose_and_json_targets)}


def suite_g6_r5_firewall_and_hazards() -> Dict[str, Any]:
    errors: List[str] = []
    r5_needles = build_r5_needles()
    hazard_needles = build_forbidden_asset_needles()

    scan_roots = [SCRIPTS_DIR, DIR_00, DIR_01, DIR_02]
    text_exts = {".py", ".md", ".json", ".svg", ".html", ".css", ".js", ".mjs", ".txt", ".yaml", ".yml"}
    image_exts = {".png", ".jpg", ".jpeg", ".webp"}

    files_scanned = 0
    for root in scan_roots:
        if not root.exists():
            continue
        for fp in root.rglob("*"):
            if not fp.is_file() or "__pycache__" in fp.parts:
                continue
            ext = fp.suffix.lower()
            if ext in text_exts:
                files_scanned += 1
                low = fp.read_text(encoding="utf-8", errors="replace").lower()
                for needle, safe_label in r5_needles:
                    if needle in low:
                        errors.append(f"R5 firewall violation ({safe_label}) in text file: {fp.name}")
                for h_needle, h_label in hazard_needles:
                    if h_needle in low:
                        errors.append(f"Forbidden workspace hazard reference ({h_label}) in {fp.name}")
            elif ext in image_exts:
                files_scanned += 1
                with Image.open(fp) as im:
                    im.load()
                    info_low = str(im.info).lower()
                raw_low = fp.read_bytes().decode("latin-1", errors="ignore").lower()
                for needle, safe_label in r5_needles:
                    if needle in info_low or needle in raw_low:
                        errors.append(f"R5 firewall violation ({safe_label}) in image metadata/bytes: {fp.name}")
            else:
                files_scanned += 1
            for deep_hit in e2e_h.scan_file_for_r5(fp):
                errors.append(f"Deep R5/container violation in {fp.name}: {deep_hit}")

    return {"passed": len(errors) == 0, "errors": errors, "files_scanned": files_scanned}


def main(argv: List[str] | None = None, *, write_report: bool = False) -> int:
    parser = argparse.ArgumentParser(description="Validate M1 Pre-Render Gate deliverables.")
    parser.add_argument(
        "--write-report",
        action="store_true",
        default=write_report,
        help="Opt-in flag to write 02_execution_plan/m1_validation_report.json (read-only by default).",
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
        help="Enforce pre-M2/M3 stage-only absence of downstream directories and pre-followup option_04 binding.",
    )
    args = parser.parse_args(argv)
    do_write = bool(args.write_report) and not bool(args.no_write_report)

    suites: List[Tuple[str, Callable[[], Dict[str, Any]]]] = [
        ("G0_prerender_hygiene", lambda: suite_g0_prerender_hygiene(strict_stage_only=args.strict_stage_only)),
        ("G1_envato_session_and_lookbook", suite_g1_envato_and_lookbook),
        ("G2_brandkit_wordmarks", suite_g2_brandkit_wordmarks),
        (
            "G3_execution_plan_and_manifest",
            lambda: suite_g3_execution_plan_and_manifest(strict_stage_only=args.strict_stage_only),
        ),
        ("G4_cook_harness", suite_g4_cook_harness),
        ("G5_visual_slop_linter", suite_g5_visual_slop_linter),
        ("G6_r5_firewall_and_hazards", suite_g6_r5_firewall_and_hazards),
    ]

    results: Dict[str, Any] = {}
    all_passed = True
    for name, fn in suites:
        res = fn()
        results[name] = res
        status_str = "PASS" if res["passed"] else "FAIL"
        print(f"[M1.VALIDATE] {name}: {status_str}" + (f" -> {res['errors']}" if res["errors"] else ""))
        if not res["passed"]:
            all_passed = False

    report_path = DIR_02 / "m1_validation_report.json"
    if do_write:
        DIR_02.mkdir(parents=True, exist_ok=True)
        report = {
            "validated_at_utc": utc_now_iso(),
            "milestone": "M1_PRE_RENDER_GATE",
            "brand_name": "Cirrus Cloud Lab",
            "all_passed": all_passed,
            "suites": results,
        }
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

        # Re-verify G5 (VisualSlopLinter) and G6 (R5 firewall) against m1_validation_report.json post-write!
        linter = VisualSlopLinter()
        post_lint = linter.lint(report_path, is_faceless=True)
        ok_post_script, post_script_errs = linter.audit_script(report_path.read_text(encoding="utf-8"))
        if not post_lint["passed"] or not ok_post_script:
            print(
                f"[M1.VALIDATE] Post-report G5 VisualSlopLinter check failed: "
                f"{post_lint['violations']} / {post_script_errs}"
            )
            return 1

        post_g6 = suite_g6_r5_firewall_and_hazards()
        if not post_g6["passed"]:
            print(f"[M1.VALIDATE] Post-report G6 check failed: {post_g6['errors']}")
            return 1

    mode_str = str(report_path) if do_write else "READ-ONLY (0 writes)"
    print(f"[M1.VALIDATE] OVERALL M1 VALIDATION all_passed={all_passed} -> {mode_str}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
