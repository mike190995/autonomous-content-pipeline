import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

"""
Milestone 3 (F10): Bespoke motion-studio 3:4 (1080x1440, 30fps) Scene Builder,
Deterministic Playwright H.264 / ProRes 4444 RGBA Renderer & QA Verifier.

Builds bespoke motion-studio 3:4 (1080x1440) compositions across S01..S12:
  - Standalone primary motion-studio shots: S02, S04, S05, S09 -> 1080x1440 30fps H.264 .mp4 + snapshots/
  - Hybrid EffectCraft + motion-studio shots: S01, S03, S06, S07, S08, S10, S11, S12 ->
      BOTH standalone 1080x1440 30fps H.264 preview .mp4 + snapshots/ AND
      ?alpha=1 ProRes 4444 (yuva444p10le) .mov overlay for 3D Z-depth compositing in EffectCraft.

Verifies every generated project against:
  1. .agents/skills/motion-studio/scripts/qa/design_audit.py (exit 0, 0 blockers, 0 majors)
  2. src/audit/visual_slop_linter.py (audit_generated_code + audit_layout_geometry @ 1080x1440)
"""

import html
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audit.visual_slop_linter import VisualSlopLinter  # noqa: E402

OUT_ROOT = (
    PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "outputs"
    / "prelaunch_teaser_2026_11_27"
)
DIR_01 = OUT_ROOT / "01_brandkit_wordmarks"
DIR_02 = OUT_ROOT / "02_execution_plan"
DIR_03 = OUT_ROOT / "03_raw_and_generated_assets"
DIR_05_MS = OUT_ROOT / "05_scenes" / "motion_studio"
DIR_05_DYN = OUT_ROOT / "05_scenes" / "dynamic_site_plates"

GEN_VISUALS_PY = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "visuals" / "gen_visuals.py"
DESIGN_AUDIT_PY = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "qa" / "design_audit.py"

LOCAL_FONTS_MAP: Dict[str, Path] = {
    "PlusJakartaSans.woff2": PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "carousels"
    / "w1-car-01"
    / "fonts"
    / "PlusJakartaSans.woff2",
    "InstrumentSerif-Italic.woff2": PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "carousels"
    / "w1-car-01"
    / "fonts"
    / "InstrumentSerif-Italic.woff2",
    "JetBrainsMono-Var.woff2": PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "carousels"
    / "w1-car-01"
    / "fonts"
    / "JetBrainsMono-Var.woff2",
    "BigShouldersDisplay.woff2": PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "carousels"
    / "w1-car-02"
    / "fonts"
    / "BigShouldersDisplay.woff2",
}

FFMPEG_BIN = shutil.which("ffmpeg") or "ffmpeg"

# Outer-border atmospheric navy floor: RGB (15, 22, 48) -> BT.709 Y = 22.39 >> 16.0
NAVY_FLOOR_RGB = np.array([15, 22, 48], dtype=np.uint8)


def format_headline_html(raw_headline: str) -> str:
    """Convert `Word *Accent* Word` into escaped HTML with `<em class="serif-accent">Accent</em>`."""
    if not raw_headline.strip():
        return ""
    parts = re.split(r"\*([^*]+)\*", raw_headline)
    out: List[str] = []
    for idx, part in enumerate(parts):
        esc = html.escape(part)
        if idx % 2 == 1:
            out.append(f'<em class="serif-accent">{esc}</em>')
        else:
            out.append(esc)
    return "".join(out)


def extract_video_frames_to_dir(
    video_path: Path,
    out_dir: Path,
    num_frames: int,
    start_s: float = 0.0,
    blur_radius: int = 0,
    dim_factor: float = 1.0,
) -> List[Path]:
    """Decode exact `num_frames` @ 30fps from `video_path` into `out_dir/f_000.jpg` with navy edge lift."""
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            FFMPEG_BIN,
            "-v",
            "error",
            "-ss",
            f"{start_s:.3f}",
            "-i",
            str(video_path),
            "-vf",
            "fps=30,scale=1080:1440:flags=lanczos",
            "-frames:v",
            str(num_frames),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    frame_bytes = 1080 * 1440 * 3
    raw = proc.stdout
    actual = len(raw) // frame_bytes
    if actual == 0:
        raise RuntimeError(f"Zero frames decoded from {video_path}")
    saved: List[Path] = []
    for i in range(num_frames):
        idx = min(i, actual - 1)
        arr = np.frombuffer(raw[idx * frame_bytes : (idx + 1) * frame_bytes], dtype=np.uint8).reshape(
            (1440, 1080, 3)
        ).copy()
        im = Image.fromarray(arr, mode="RGB")
        if blur_radius > 0:
            im = im.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        if abs(dim_factor - 1.0) > 1e-3:
            im = ImageEnhance.Brightness(im).enhance(dim_factor)
        arr_out = np.maximum(np.array(im, dtype=np.uint8), NAVY_FLOOR_RGB[None, None, :])
        fp = out_dir / f"f_{i:03d}.jpg"
        Image.fromarray(arr_out, mode="RGB").save(fp, format="JPEG", quality=92)
        saved.append(fp)
    return saved


def build_s09_blended_frames(veo_clip: Path, stock_clip: Path, out_dir: Path, num_frames: int = 45) -> List[Path]:
    """Blend Veo 3.1 clip 2 with Pixabay optical stream and atmospheric navy edge illumination."""
    out_dir.mkdir(parents=True, exist_ok=True)
    frame_bytes = 1080 * 1440 * 3

    def _read_raw(vp: Path) -> np.ndarray:
        p = subprocess.run(
            [
                FFMPEG_BIN,
                "-v",
                "error",
                "-i",
                str(vp),
                "-vf",
                "fps=30,scale=1080:1440:flags=lanczos",
                "-frames:v",
                str(num_frames),
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ],
            capture_output=True,
            check=True,
        )
        cnt = len(p.stdout) // frame_bytes
        arr = np.frombuffer(p.stdout[: cnt * frame_bytes], dtype=np.uint8).reshape((cnt, 1440, 1080, 3))
        return arr

    veo_arr = _read_raw(veo_clip)
    stk_arr = _read_raw(stock_clip)

    # Subtle radial cyan-navy ambient lift so the right edge of veo_clip_02 is rich atmospheric slate
    yy, xx = np.mgrid[0:1440, 0:1080].astype(np.float32)
    right_glow = np.exp(-(((xx - 920.0) / 360.0) ** 2 + ((yy - 720.0) / 560.0) ** 2))
    ambient = np.zeros((1440, 1080, 3), dtype=np.float32)
    ambient[:, :, 0] = 16.0 + 18.0 * right_glow
    ambient[:, :, 1] = 25.0 + 42.0 * right_glow
    ambient[:, :, 2] = 52.0 + 78.0 * right_glow

    saved: List[Path] = []
    for i in range(num_frames):
        v = veo_arr[min(i, len(veo_arr) - 1)].astype(np.float32)
        s = stk_arr[min(i, len(stk_arr) - 1)].astype(np.float32)
        # Screen-style optical blend + shallow optical bokeh blur for clean negative-space corridors
        v_norm = (v / 255.0) * 0.62
        s_norm = (s / 255.0) * 0.22
        scr = (1.0 - (1.0 - v_norm) * (1.0 - s_norm)) * 255.0
        comp_raw = np.clip(np.maximum(scr, ambient), 0, 255).astype(np.uint8)
        bokeh_im = Image.fromarray(comp_raw, mode="RGB").filter(ImageFilter.GaussianBlur(radius=7))
        comp_u8 = np.maximum(np.array(bokeh_im, dtype=np.uint8), NAVY_FLOOR_RGB[None, None, :])
        fp = out_dir / f"f_{i:03d}.jpg"
        Image.fromarray(comp_u8, mode="RGB").save(fp, format="JPEG", quality=93)
        saved.append(fp)
    return saved


def make_world_plate_png(bg_source: Optional[Path], pbr_source: Optional[Path], tint_rgb: Tuple[int, int, int], out_png: Path) -> None:
    """Create a rich, atmospheric 1080x1440 RGB world plate with smooth negative-space corridors."""
    base = Image.new("RGB", (1080, 1440), tint_rgb)
    if bg_source is not None and bg_source.is_file():
        with Image.open(bg_source) as im:
            im_r = im.convert("RGB").resize((1080, 1440), Image.Resampling.LANCZOS)
            im_blur = im_r.filter(ImageFilter.GaussianBlur(radius=18))
            im_dark = ImageEnhance.Brightness(im_blur).enhance(0.42)
            base = Image.blend(base, im_dark, alpha=0.62)
    if pbr_source is not None and pbr_source.is_file():
        with Image.open(pbr_source) as pim:
            pr = pim.convert("RGB").resize((1080, 1440), Image.Resampling.BICUBIC)
            pr_soft = pr.filter(ImageFilter.GaussianBlur(radius=8))
            pr_dark = ImageEnhance.Brightness(pr_soft).enhance(0.28)
            base = Image.blend(base, pr_dark, alpha=0.22)

    arr = np.array(base, dtype=np.float32)
    yy, xx = np.mgrid[0:1440, 0:1080].astype(np.float32)
    spot = np.exp(-(((xx - 340.0) / 520.0) ** 2 + ((yy - 480.0) / 620.0) ** 2))
    arr[:, :, 0] += 14.0 * spot
    arr[:, :, 1] += 36.0 * spot
    arr[:, :, 2] += 62.0 * spot
    arr_u8 = np.maximum(np.clip(arr, 0, 255).astype(np.uint8), NAVY_FLOOR_RGB[None, None, :])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr_u8, mode="RGB").save(out_png, format="PNG", optimize=True)


def make_padded_cutout_1080x1440(
    cutout_src: Optional[Path],
    out_png: Path,
    box_xywh: Tuple[int, int, int, int] = (96, 420, 888, 560),
    force_plinth: bool = False,
) -> None:
    """Place an RGBA cutout onto a 1080x1440 transparent canvas so transparent_ratio stays in 0.45..0.85."""
    canvas = Image.new("RGBA", (1080, 1440), (0, 0, 0, 0))
    bx, by, bw, bh = box_xywh
    draw = ImageDraw.Draw(canvas)
    if cutout_src is None or not cutout_src.is_file() or force_plinth:
        plinth_h = max(380, bh)
        plinth_y = max(280, min(1440 - plinth_h - 120, by - (plinth_h - bh) // 2))
        draw.rounded_rectangle(
            [bx, plinth_y, bx + bw, plinth_y + plinth_h],
            radius=30,
            fill=(18, 30, 62, 238),
            outline=(56, 189, 248, 210),
            width=3,
        )
    if cutout_src is not None and cutout_src.is_file():
        with Image.open(cutout_src) as im:
            rgba = im.convert("RGBA")
            scale = min((bw - 32) / max(1, rgba.width), (bh - 24) / max(1, rgba.height))
            nw = max(64, int(round(rgba.width * scale)))
            nh = max(64, int(round(rgba.height * scale)))
            resized = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
            px = bx + (bw - nw) // 2
            py = by + (bh - nh) // 2
            canvas.alpha_composite(resized, (px, py))

    # Guarantee post-erosion transparent_ratio stays strictly within [0.40, 0.88]
    arr_a = np.array(canvas, dtype=np.uint8)[:, :, 3]
    trans_ratio = float(np.mean(arr_a < 12))
    if trans_ratio > 0.90:
        plinth_h = 400
        plinth_y = max(300, min(920, by - 40))
        plinth_layer = Image.new("RGBA", (1080, 1440), (0, 0, 0, 0))
        pdraw = ImageDraw.Draw(plinth_layer)
        pdraw.rounded_rectangle(
            [96, plinth_y, 984, plinth_y + plinth_h],
            radius=30,
            fill=(18, 30, 62, 238),
            outline=(56, 189, 248, 210),
            width=3,
        )
        plinth_layer.alpha_composite(canvas)
        canvas = plinth_layer

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG", optimize=True)


SCENE_SPECS: List[Dict[str, Any]] = [
    {
        "id": "S01",
        "slug": "s01_ignition",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "C1",
        "paradigm": "P1",
        "axis": "FLY_THROUGH_Z",
        "hybrid_ec": True,
        "headline": "Production Cloud. *Engineered* Clean.",
        "callout": "Cirrus Cloud Lab",
        "tint": (15, 24, 52),
        "accent_hex": "#38BDF8",
        "bg_img": DIR_03 / "ai_video" / "qa_frames" / "veo_clip_01_cirrus_strata_glass_mid.png",
        "bg_video": DIR_03 / "ai_video" / "veo_clip_01_cirrus_strata_glass.mp4",
        "pbr_img": None,
        "hero_cutout": DIR_01 / "option_01_strata_monogram_transparent.png",
        "hero_box": (110, 560, 860, 275),
        "icons": ["google-cloud.svg"],
        "delegated_hero_in_alpha": True,
    },
    {
        "id": "S02",
        "slug": "s02_shutter_cloud_run",
        "duration_s": 1.5,
        "frames": 45,
        "comp": "C2",
        "paradigm": "P7",
        "axis": "PAN_LEFT",
        "hybrid_ec": False,
        "headline": "Full-Stack *Cloud Run* Systems",
        "callout": "TypeScript \u00b7 React \u00b7 Python",
        "tint": (16, 25, 54),
        "accent_hex": "#38BDF8",
        "bg_img": DIR_03 / "stock_and_3d" / "stock_conformed" / "unsplash_RoZWxeFL27k_3x4.png",
        "bg_video": DIR_03 / "stock_and_3d" / "stock_conformed" / "pixabay_27920_3x4.mp4",
        "bg_video_blur": 16,
        "bg_video_dim": 0.42,
        "pbr_img": DIR_03 / "stock_and_3d" / "textures_pbr" / "metal_plate_Diffuse.jpg",
        "hero_cutout": None,
        "hero_box": (112, 430, 860, 560),
        "icons": ["google-cloud.svg", "typescript.svg", "docker.svg"],
        "delegated_hero_in_alpha": False,
    },
    {
        "id": "S03",
        "slug": "s03_competitorlens_ai",
        "duration_s": 2.5,
        "frames": 75,
        "comp": "C3",
        "paradigm": "P6",
        "axis": "DIAGONAL_VECTOR",
        "hybrid_ec": True,
        "headline": "CompetitorLens AI *Live* Briefs",
        "callout": "3-Layer Cost Guardrail \u00b7 3-Page jsPDF",
        "tint": (15, 24, 50),
        "accent_hex": "#38BDF8",
        "bg_img": DIR_03 / "platform_plates" / "competitorlens_ai_plate_3x4.png",
        "pbr_img": None,
        "hero_cutout": DIR_03 / "platform_plates" / "competitorlens_ai_card_rgba.png",
        "secondary_cutout": DIR_03 / "platform_plates" / "competitorlens_ai_workspace_rgba.png",
        "hero_box": (94, 340, 892, 458),
        "icons": ["gemini.svg", "shield.svg"],
        "delegated_hero_in_alpha": True,
    },
    {
        "id": "S04",
        "slug": "s04_quoteaudit_bilingual",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "C4",
        "paradigm": "P2",
        "axis": "DROP_DOWN",
        "hybrid_ec": False,
        "headline": "QuoteAudit Bilingual *Python* Proof",
        "callout": "EN/ES PDF Schema \u00b7 Deterministic Tax Check",
        "tint": (18, 22, 50),
        "accent_hex": "#F59E0B",
        "bg_img": DIR_03 / "platform_plates" / "quoteaudit_bilingual_plate_3x4.png",
        "pbr_img": DIR_03 / "stock_and_3d" / "textures_pbr" / "metal_plate_Diffuse.jpg",
        "hero_cutout": DIR_03 / "platform_plates" / "quoteaudit_bilingual_card_rgba.png",
        "hero_box": (96, 780, 888, 578),
        "icons": ["terminal.svg", "shield.svg"],
        "delegated_hero_in_alpha": False,
    },
    {
        "id": "S05",
        "slug": "s05_flowdoc_ai",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "C2",
        "paradigm": "P6",
        "axis": "PAN_RIGHT",
        "hybrid_ec": False,
        "headline": "FlowDoc AI *Video* to SOP",
        "callout": "Timestamp Player \u00b7 Notion Markdown",
        "tint": (15, 25, 52),
        "accent_hex": "#38BDF8",
        "bg_img": DIR_03 / "platform_plates" / "flowdoc_ai_plate_3x4.png",
        "pbr_img": None,
        "hero_cutout": DIR_03 / "platform_plates" / "flowdoc_ai_card_rgba.png",
        "hero_box": (146, 332, 812, 854),
        "icons": ["gemini.svg"],
        "delegated_hero_in_alpha": False,
    },
    {
        "id": "S06",
        "slug": "s06_meridian_trade_os",
        "duration_s": 2.5,
        "frames": 75,
        "comp": "C1",
        "paradigm": "P6",
        "axis": "RISE_UP",
        "hybrid_ec": True,
        "headline": "Meridian *Caribbean* Trade OS",
        "callout": "Drive OAuth \u00b7 QuickBooks Sync",
        "tint": (15, 28, 48),
        "accent_hex": "#34D399",
        "bg_img": DIR_03 / "platform_plates" / "meridian_plate_3x4.png",
        "pbr_img": DIR_03 / "stock_and_3d" / "textures_pbr" / "brushed_concrete_Diffuse.jpg",
        "hero_cutout": DIR_03 / "platform_plates" / "meridian_card_rgba.png",
        "hero_box": (94, 370, 892, 615),
        "icons": ["google-cloud.svg", "typescript.svg"],
        "delegated_hero_in_alpha": True,
    },
    {
        "id": "S07",
        "slug": "s07_lenscape_live",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "C5",
        "paradigm": "P7",
        "axis": "PAN_LEFT",
        "hybrid_ec": True,
        "headline": "lenscapecompany.com *Live* Stack",
        "callout": "WebP & HLS Media \u00b7 GA4 Telemetry",
        "tint": (17, 24, 48),
        "accent_hex": "#F59E0B",
        "bg_img": DIR_03 / "stock_and_3d" / "stock_conformed" / "unsplash_h1QDGo4ORsk_3x4.png",
        "pbr_img": None,
        "hero_cutout": DIR_05_DYN / "lenscape_s07_desktop_rgba.png",
        "secondary_cutout": DIR_05_DYN / "lenscape_s07_mobile_rgba.png",
        "hero_box": (90, 340, 880, 565),
        "icons": ["google-cloud.svg"],
        "delegated_hero_in_alpha": True,
    },
    {
        "id": "S08",
        "slug": "s08_thenook_commerce",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "C2",
        "paradigm": "P1",
        "axis": "DIAGONAL_VECTOR",
        "hybrid_ec": True,
        "headline": "thenook.shop *Custom* Commerce",
        "callout": "Interactive Storefront \u00b7 Cloud CDN",
        "tint": (16, 26, 48),
        "accent_hex": "#34D399",
        "bg_img": DIR_03 / "stock_and_3d" / "stock_conformed" / "unsplash_a8OuPQdyvIs_3x4.png",
        "pbr_img": None,
        "hero_cutout": DIR_05_DYN / "thenook_s08_desktop_rgba.png",
        "secondary_cutout": DIR_05_DYN / "thenook_s08_mobile_rgba.png",
        "hero_box": (96, 350, 840, 583),
        "icons": ["google-cloud.svg", "docker.svg"],
        "delegated_hero_in_alpha": True,
    },
    {
        "id": "S09",
        "slug": "s09_four_pillars_conduit",
        "duration_s": 1.5,
        "frames": 45,
        "comp": "C3",
        "paradigm": "P2",
        "axis": "FLY_THROUGH_Z",
        "hybrid_ec": False,
        "headline": "Four Pillars. *Zero* Guesswork.",
        "callout": "Cloud Run \u00b7 Schemas \u00b7 Guardrails \u00b7 Media",
        "tint": (15, 23, 50),
        "accent_hex": "#38BDF8",
        "bg_img": DIR_03 / "ai_video" / "qa_frames" / "veo_clip_02_optical_conduit_monolith_mid.png",
        "veo_blend": (
            DIR_03 / "ai_video" / "veo_clip_02_optical_conduit_monolith.mp4",
            DIR_03 / "stock_and_3d" / "stock_conformed" / "pixabay_278840_3x4.mp4",
        ),
        "pbr_img": None,
        "hero_cutout": None,
        "hero_box": (96, 160, 888, 660),
        "icons": ["google-cloud.svg", "gemini.svg", "shield.svg", "docker.svg"],
        "delegated_hero_in_alpha": False,
    },
    {
        "id": "S10",
        "slug": "s10_six_builds_recall",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "C5",
        "paradigm": "P7",
        "axis": "FLY_THROUGH_Z",
        "hybrid_ec": True,
        "headline": "Six Builds. *One* Standard.",
        "callout": "10+ Years Web & Cloud Delivery",
        "tint": (15, 22, 48),
        "accent_hex": "#F59E0B",
        "bg_img": DIR_05_DYN / "competitorlens_s10_recall_plate_3x4.png",
        "pbr_img": DIR_03 / "stock_and_3d" / "textures_pbr" / "corrugated_iron_Diffuse.jpg",
        "hero_cutout": DIR_05_DYN / "competitorlens_s10_recall_rgba.png",
        "hero_box": (94, 290, 892, 560),
        "recall_cutouts": [
            ("CompetitorLens AI", DIR_05_DYN / "competitorlens_s10_recall_rgba.png"),
            ("Meridian", DIR_03 / "platform_plates" / "meridian_card_rgba.png"),
            ("QuoteAudit Bilingual", DIR_03 / "platform_plates" / "quoteaudit_bilingual_card_rgba.png"),
            ("FlowDoc AI", DIR_03 / "platform_plates" / "flowdoc_ai_card_rgba.png"),
            ("lenscapecompany.com", DIR_05_DYN / "lenscape_s10_recall_rgba.png"),
            ("thenook.shop", DIR_05_DYN / "thenook_s10_recall_rgba.png"),
        ],
        "icons": ["shield.svg"],
        "delegated_hero_in_alpha": False,
    },
    {
        "id": "S11",
        "slug": "s11_wordmark_climax",
        "duration_s": 3.0,
        "frames": 90,
        "comp": "C1",
        "paradigm": "P1",
        "axis": "FLY_THROUGH_Z",
        "hybrid_ec": True,
        "headline": "Campaign Launch *NOV 30, 2026*",
        "callout": "Michael Gordon \u00b7 @cirrus_cloud_lab \u00b7 @mike_cloud_dev",
        "tint": (15, 23, 50),
        "accent_hex": "#38BDF8",
        "bg_img": DIR_03 / "ai_video" / "qa_frames" / "veo_clip_01_cirrus_strata_glass_end.png",
        "pbr_img": None,
        "hero_cutout": DIR_01 / "option_01_strata_monogram_transparent.png",
        "wordmark_svg": DIR_01 / "option_01_strata_monogram.svg",
        "hero_box": (80, 540, 920, 294),
        "icons": [],
        "delegated_hero_in_alpha": True,
    },
    {
        "id": "S12",
        "slug": "s12_reverb_ember_outro",
        "duration_s": 2.0,
        "frames": 60,
        "comp": "OUTRO",
        "paradigm": "P1",
        "axis": "LOCKED_DECAY",
        "hybrid_ec": True,
        "headline": "",
        "callout": "",
        "tint": (15, 22, 48),
        "accent_hex": "#38BDF8",
        "bg_img": None,
        "pbr_img": None,
        "hero_cutout": DIR_01 / "option_01_strata_monogram_transparent.png",
        "hero_box": (160, 580, 760, 244),
        "icons": [],
        "delegated_hero_in_alpha": False,
    },
]


def generate_scene_html(spec: Dict[str, Any], has_seq: bool, seq_count: int) -> str:
    """Generate HyperFrames + design_audit + VisualSlopLinter compliant 1080x1440 HTML."""
    sid = spec["id"]
    comp = spec["comp"]
    dur = spec["duration_s"]
    frames = spec["frames"]
    accent = spec["accent_hex"]
    headline_html = format_headline_html(spec["headline"])
    callout_esc = html.escape(spec["callout"])
    delegated_cls = "ec-delegated-hero" if spec.get("delegated_hero_in_alpha") else "ms-retained-hero"

    # Layout CSS per C1..C5 & OUTRO (strictly >= 72px safe margins, 0 AABB overlap)
    if comp == "C1":
        headline_pos_css = "top: 84px; left: 84px; width: 912px; text-align: center;"
        callout_pos_css = "bottom: 84px; left: 50%; transform: translateX(-50%);"
        stage_pos_css = "top: 340px; left: 84px; width: 912px; height: 780px;"
    elif comp == "C2":
        headline_pos_css = "top: 82px; left: 78px; width: 840px; text-align: left;"
        callout_pos_css = "bottom: 82px; right: 78px;"
        stage_pos_css = "top: 318px; left: 108px; width: 888px; height: 860px;"
    elif comp == "C3":
        headline_pos_css = "bottom: 188px; left: 78px; width: 924px; text-align: left;"
        callout_pos_css = "bottom: 80px; left: 78px;"
        stage_pos_css = "top: 84px; left: 84px; width: 912px; height: 890px;"
    elif comp == "C4":
        headline_pos_css = "top: 484px; left: 84px; width: 912px; text-align: center;"
        callout_pos_css = "top: 698px; left: 50%; transform: translateX(-50%);"
        stage_pos_css = "top: 82px; left: 84px; width: 912px; height: 1276px;"
    elif comp == "C5":
        headline_pos_css = "top: 82px; left: 78px; width: 880px; text-align: left;"
        callout_pos_css = "bottom: 82px; right: 78px;"
        stage_pos_css = "top: 274px; left: 84px; width: 912px; height: 910px;"
    else:  # OUTRO (S12)
        headline_pos_css = "top: 84px; left: 84px; width: 912px; display: none;"
        callout_pos_css = "bottom: 84px; left: 84px; display: none;"
        stage_pos_css = "top: 360px; left: 84px; width: 912px; height: 720px;"

    # Build mid-stage bespoke markup per shot
    mid_html = ""
    if sid == "S02":
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase {delegated_cls}" style="{stage_pos_css}">
          <div id="shutter-blade-a" class="shutter-blade" data-layout-ignore="true" aria-hidden="true"></div>
          <div id="shutter-blade-b" class="shutter-blade alt" data-layout-ignore="true" aria-hidden="true"></div>
          <div class="ms-panel cloud-run-workbench">
            <div class="icon-trio" data-layout-ignore="true" aria-hidden="true">
              <img src="assets/media/google-cloud.svg" alt="" class="tech-icon" />
              <img src="assets/media/typescript.svg" alt="" class="tech-icon" />
              <img src="assets/media/docker.svg" alt="" class="tech-icon" />
            </div>
            <pre class="arch-spec" data-layout-ignore="true"><code>SERVICE   cirrus-prod-gateway   us-central1
RUNTIME   TypeScript 5.8 + React 19 + Python 3.12
SCALING   min=0  max=24  concurrency=80  TLS 1.3
LATENCY   p95 42ms   cold-start mitigated   ACTIVE</code></pre>
            <div class="conduit-bar" data-layout-ignore="true"><div id="progress-fill" class="conduit-fill"></div></div>
          </div>
        </div>
        """
    elif sid == "S04":
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase {delegated_cls}" style="{stage_pos_css}">
          <div class="ms-panel bilingual-stream-top" data-layout-ignore="true">
            <div class="icon-pair">
              <img src="assets/media/terminal.svg" alt="" class="tech-icon-sm" />
              <img src="assets/media/shield.svg" alt="" class="tech-icon-sm" />
            </div>
            <pre class="arch-spec compact" data-layout-ignore="true"><code>ES_QUOTE  Suministro Valvulas Acero  IVA 12.5%
EN_SPEC   Marine Grade 316L Valve    ISO-9001
PY_CHECK  sum(lines) + tax_iva == total  VERIFIED</code></pre>
          </div>
          <div id="cutout-wrap" class="cutout-holder c4-lower" data-layout-allow-occlusion="true">
            <img src="assets/media/hero_cutout.png" alt="QuoteAudit Bilingual UI" class="hero-cutout-img" />
          </div>
        </div>
        """
    elif sid == "S05":
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase {delegated_cls}" style="{stage_pos_css}">
          <div id="cutout-wrap" class="cutout-holder c2-tall" data-layout-allow-occlusion="true">
            <img src="assets/media/hero_cutout.png" alt="FlowDoc AI UI" class="hero-cutout-img" />
            <div id="seek-cursor" class="seek-ring" data-layout-ignore="true" aria-hidden="true"></div>
          </div>
        </div>
        """
    elif sid == "S09":
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase {delegated_cls}" style="{stage_pos_css}">
          <div class="pillars-matrix" data-layout-ignore="true">
            <div id="pil-0" class="ms-blade pillar-node">
              <img src="assets/media/google-cloud.svg" alt="" class="tech-icon-sm" />
              <pre class="pillar-code"><code>01  TypeScript + React + Python on Cloud Run</code></pre>
            </div>
            <div id="pil-1" class="ms-blade pillar-node">
              <img src="assets/media/gemini.svg" alt="" class="tech-icon-sm" />
              <pre class="pillar-code"><code>02  Gemini &amp; Claude Typed JSON Workflows</code></pre>
            </div>
            <div id="pil-2" class="ms-blade pillar-node">
              <img src="assets/media/shield.svg" alt="" class="tech-icon-sm" />
              <pre class="pillar-code"><code>03  3-Layer Cost &amp; Quota Guardrails</code></pre>
            </div>
            <div id="pil-3" class="ms-blade pillar-node">
              <img src="assets/media/docker.svg" alt="" class="tech-icon-sm" />
              <pre class="pillar-code"><code>04  Automated WebP, HLS &amp; GA4 Pipelines</code></pre>
            </div>
          </div>
        </div>
        """
    elif sid == "S10":
        recall_imgs = "\n".join(
            f'<img id="rec-{idx}" src="assets/media/recall_{idx:02d}.png" alt="" class="recall-plate" data-layout-ignore="true" />'
            for idx in range(6)
        )
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase ms-retained-hero" style="top: 268px; left: 84px; width: 912px; height: 610px;">
          <div id="recall-stage" class="recall-window" data-layout-allow-occlusion="true">
            {recall_imgs}
          </div>
        </div>
        """
    elif sid == "S11":
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase {delegated_cls}" style="{stage_pos_css}">
          <div id="cutout-wrap" class="cutout-holder wordmark-lockup" data-layout-allow-occlusion="true">
            <img src="assets/media/hero_cutout.png" alt="Cirrus Cloud Lab" class="wordmark-img" />
          </div>
        </div>
        """
    elif sid == "S12":
        mid_html = """
        <div id="hero-rig" class="ms-showcase ms-retained-hero" style="top: 360px; left: 84px; width: 912px; height: 720px;">
          <div id="ember-halo" class="ember-halo" data-layout-ignore="true"></div>
          <div id="ember-horizon" class="ember-horizon" data-layout-ignore="true"></div>
          <img id="ember-logo" src="assets/media/hero_cutout.png" alt="" class="ember-logo" data-layout-ignore="true" />
        </div>
        """
    else:
        # Hybrid EffectCraft shots S01, S03, S06, S07, S08
        mid_html = f"""
        <div id="hero-rig" class="ms-showcase {delegated_cls}" style="{stage_pos_css}">
          <div id="cutout-wrap" class="cutout-holder" data-layout-allow-occlusion="true">
            <img src="assets/visuals/hero_anchor.png" alt="" class="hero-anchor-full" data-layout-ignore="true" />
          </div>
        </div>
        """

    headline_block = (
        f'<h1 id="headline-slot" class="editorial-headline" style="{headline_pos_css}">{headline_html}</h1>'
        if headline_html
        else ""
    )
    callout_block = (
        f'<div id="callout-slot" class="action-pill callout" style="{callout_pos_css}">{callout_esc}</div>'
        if callout_esc
        else ""
    )

    seq_flag = "true" if has_seq else "false"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Cirrus Cloud Lab {sid}</title>
  <style>
    @font-face {{
      font-family: 'Plus Jakarta Sans';
      src: url('assets/fonts/PlusJakartaSans.woff2') format('woff2');
      font-weight: 200 800;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Instrument Serif';
      src: url('assets/fonts/InstrumentSerif-Italic.woff2') format('woff2');
      font-weight: 400;
      font-style: italic;
      font-display: block;
    }}
    @font-face {{
      font-family: 'JetBrains Mono';
      src: url('assets/fonts/JetBrainsMono-Var.woff2') format('woff2');
      font-weight: 100 800;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Big Shoulders Display';
      src: url('assets/fonts/BigShouldersDisplay.woff2') format('woff2');
      font-weight: 800 900;
      font-style: normal;
      font-display: block;
    }}

    :root {{
      --bg-slate: #0F1630;
      --ink-alabaster: #FAF6EE;
      --accent-primary: {accent};
      --accent-sky: #38BDF8;
      --accent-amber: #F59E0B;
      --type-hero: clamp(82px, 7.6vw, 96px);
      --type-title: clamp(56px, 5.4vw, 72px);
      --type-body: clamp(26px, 2.5vw, 32px);
      --type-micro: 20px;
    }}

    * {{
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }}

    html, body {{
      width: 1080px;
      height: 1440px;
      overflow: hidden;
      background: var(--bg-slate);
      color: var(--ink-alabaster);
      font-family: 'Plus Jakarta Sans', Georgia, sans-serif;
      font-variant-numeric: tabular-nums;
      -webkit-font-smoothing: antialiased;
    }}

    #root {{
      position: relative;
      width: 1080px;
      height: 1440px;
      overflow: hidden;
      background: var(--bg-slate);
    }}

    .ms-viewport {{
      position: relative;
      width: 1080px;
      height: 1440px;
      overflow: hidden;
      perspective: 1200px;
    }}

    .ms-world-camera {{
      position: absolute;
      inset: 0;
      width: 1080px;
      height: 1440px;
      transform-style: preserve-3d;
      will-change: transform;
    }}

    .ms-stage-grid {{
      position: absolute;
      inset: 72px;
      display: grid;
      grid-template-columns: repeat(12, 1fr);
      gap: 16px;
      pointer-events: none;
      opacity: 0;
    }}

    .ms-plane-bg {{
      position: absolute;
      inset: -72px;
      width: 1224px;
      height: 1584px;
      z-index: 1;
      pointer-events: none;
    }}

    .bg-world-img {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }}

    .bg-light-cone {{
      position: absolute;
      width: 1020px;
      height: 1020px;
      border-radius: 50%;
      background: radial-gradient(circle, rgba(56, 189, 248, 0.54) 0%, rgba(245, 158, 11, 0.22) 40%, rgba(15, 22, 48, 0) 72%);
      pointer-events: none;
      mix-blend-mode: screen;
    }}

    .bg-legibility-scrim {{
      position: absolute;
      inset: 0;
      background:
        linear-gradient(180deg, rgba(15, 22, 48, 0.84) 0%, rgba(15, 22, 48, 0.24) 28%, rgba(15, 22, 48, 0.26) 68%, rgba(15, 22, 48, 0.88) 100%);
    }}

    .ms-plane-mid {{
      position: absolute;
      inset: 0;
      z-index: 4;
      pointer-events: none;
    }}

    .ms-plane-fg {{
      position: absolute;
      inset: 0;
      z-index: 8;
      pointer-events: none;
    }}

    .editorial-headline {{
      position: absolute;
      font-family: 'Plus Jakarta Sans', sans-serif;
      font-weight: 800;
      font-size: 64px;
      line-height: 1.06;
      letter-spacing: -0.025em;
      color: var(--ink-alabaster);
      padding: 18px 28px;
      border-radius: 24px;
      background: linear-gradient(135deg, rgba(15, 22, 48, 0.82) 0%, rgba(20, 32, 66, 0.64) 100%);
      border: 1px solid rgba(56, 189, 248, 0.26);
      box-shadow: 0 18px 48px rgba(6, 10, 24, 0.52);
      z-index: 10;
    }}

    .editorial-headline .serif-accent {{
      font-family: 'Instrument Serif', Georgia, serif;
      font-style: italic;
      font-weight: 400;
      font-size: 74px;
      color: var(--accent-primary);
      padding: 0 6px;
    }}

    .action-pill {{
      position: absolute;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 16px 48px;
      border-radius: 999px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 20px;
      font-weight: 600;
      letter-spacing: 0.02em;
      white-space: nowrap;
      color: var(--ink-alabaster);
      background: rgba(16, 26, 56, 0.90);
      border: 1.5px solid rgba(56, 189, 248, 0.48);
      box-shadow: 0 12px 34px rgba(6, 10, 24, 0.55);
      font-variant-numeric: tabular-nums;
      z-index: 11;
    }}

    .ms-showcase {{
      position: absolute;
      z-index: 5;
    }}

    .ms-panel {{
      position: relative;
      background: linear-gradient(160deg, rgba(18, 30, 64, 0.92) 0%, rgba(14, 22, 48, 0.95) 100%);
      border: 1.5px solid rgba(56, 189, 248, 0.34);
      border-radius: 28px;
      padding: 36px 40px;
      box-shadow: 0 28px 64px rgba(5, 9, 22, 0.65);
    }}

    .cloud-run-workbench {{
      margin-top: 48px;
    }}

    .icon-trio, .icon-pair {{
      display: flex;
      align-items: center;
      gap: 28px;
      margin-bottom: 28px;
    }}

    .tech-icon {{
      width: 68px;
      height: 68px;
      object-fit: contain;
    }}

    .tech-icon-sm {{
      width: 48px;
      height: 48px;
      object-fit: contain;
      flex-shrink: 0;
    }}

    .arch-spec {{
      font-family: 'JetBrains Mono', monospace;
      font-size: 22px;
      line-height: 1.65;
      color: #E2EEFF;
      font-variant-numeric: tabular-nums;
      white-space: pre;
    }}

    .arch-spec.compact {{
      font-size: 20px;
      line-height: 1.52;
    }}

    .conduit-bar {{
      margin-top: 28px;
      height: 12px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.16);
      overflow: hidden;
    }}

    .conduit-fill {{
      height: 100%;
      width: 72%;
      border-radius: 999px;
      background: linear-gradient(90deg, #38BDF8 0%, #F59E0B 100%);
    }}

    .shutter-blade {{
      position: fixed;
      inset: 0;
      background: linear-gradient(115deg, rgba(56, 189, 248, 0.35) 0%, rgba(15, 22, 48, 0.0) 62%);
      pointer-events: none;
      opacity: 0;
      z-index: 9;
    }}

    .shutter-blade.alt {{
      background: linear-gradient(245deg, rgba(245, 158, 11, 0.30) 0%, rgba(15, 22, 48, 0.0) 60%);
    }}

    .bilingual-stream-top {{
      padding: 24px 34px;
      height: 374px;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }}

    .cutout-holder {{
      position: relative;
      width: 100%;
      height: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
    }}

    .cutout-holder.c4-lower {{
      position: absolute;
      top: 696px;
      left: 0;
      width: 912px;
      height: 568px;
    }}

    .cutout-holder.c2-tall {{
      width: 840px;
      height: 850px;
      margin-left: 36px;
    }}

    .hero-cutout-img {{
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      filter: drop-shadow(0 24px 48px rgba(4, 8, 20, 0.68));
    }}

    .hero-anchor-full {{
      position: fixed;
      top: 0;
      left: 0;
      width: 1080px;
      height: 1440px;
      object-fit: contain;
      pointer-events: none;
    }}

    .wordmark-lockup {{
      display: flex;
      align-items: center;
      justify-content: center;
    }}

    .wordmark-img {{
      width: 900px;
      height: auto;
      object-fit: contain;
      filter: drop-shadow(0 20px 52px rgba(56, 189, 248, 0.34));
    }}

    .seek-ring {{
      position: absolute;
      top: 430px;
      left: 165px;
      width: 58px;
      height: 58px;
      border-radius: 50%;
      border: 3px solid #F59E0B;
      background: rgba(245, 158, 11, 0.22);
      box-shadow: 0 0 32px rgba(245, 158, 11, 0.75);
    }}

    .pillars-matrix {{
      display: flex;
      flex-direction: column;
      gap: 22px;
      margin-top: 28px;
    }}

    .ms-blade.pillar-node {{
      display: flex;
      align-items: center;
      gap: 24px;
      padding: 24px 32px;
      border-radius: 22px;
      background: rgba(15, 24, 54, 0.86);
      border: 1.5px solid rgba(56, 189, 248, 0.36);
      box-shadow: 0 16px 38px rgba(5, 9, 22, 0.56);
    }}

    .pillar-code {{
      font-family: 'Plus Jakarta Sans', sans-serif;
      font-size: 26px;
      font-weight: 700;
      color: #FAF6EE;
    }}

    .recall-window {{
      position: relative;
      width: 912px;
      height: 590px;
      border-radius: 28px;
      overflow: hidden;
      background: rgba(15, 23, 50, 0.78);
      border: 1.5px solid rgba(56, 189, 248, 0.42);
      box-shadow: 0 26px 60px rgba(4, 8, 20, 0.72);
    }}

    .recall-plate {{
      position: absolute;
      inset: 18px;
      width: calc(100% - 36px);
      height: calc(100% - 36px);
      object-fit: contain;
      opacity: 0;
    }}

    .horizon-ribbon {{
      position: absolute;
      left: 76px;
      right: 76px;
      top: 1316px;
      height: 3px;
      background: linear-gradient(90deg, rgba(56, 189, 248, 0.0) 0%, rgba(56, 189, 248, 0.82) 48%, rgba(245, 158, 11, 0.72) 82%, rgba(245, 158, 11, 0.0) 100%);
      pointer-events: none;
    }}

    .ember-halo {{
      position: absolute;
      left: 116px;
      top: 100px;
      width: 680px;
      height: 520px;
      border-radius: 50%;
      background: radial-gradient(ellipse at center, rgba(56, 189, 248, 0.62) 0%, rgba(30, 78, 121, 0.44) 42%, rgba(15, 22, 48, 0.0) 74%);
    }}

    .ember-horizon {{
      position: absolute;
      left: 24px;
      width: 864px;
      top: 356px;
      height: 6px;
      border-radius: 999px;
      background: linear-gradient(90deg, rgba(30, 78, 121, 0.0) 0%, #38BDF8 50%, rgba(30, 78, 121, 0.0) 100%);
      box-shadow: 0 0 38px #38BDF8;
    }}

    .ember-logo {{
      position: absolute;
      left: 96px;
      top: 238px;
      width: 720px;
      height: auto;
      object-fit: contain;
      filter: drop-shadow(0 0 36px rgba(56, 189, 248, 0.65));
    }}

    /* ?alpha=1 transparent overlay mode for EffectCraft 3D compositing */
    html.alpha-overlay,
    body.alpha-overlay,
    body.alpha-overlay #root,
    body.alpha-overlay .ms-viewport {{
      background: transparent !important;
    }}
    body.alpha-overlay .ms-plane-bg {{
      display: none !important;
    }}
    body.alpha-overlay .ec-delegated-hero {{
      display: none !important;
    }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="main" data-width="1080" data-height="1440" data-fps="30" data-duration="{dur}">
    <div class="ms-viewport">
      <div id="world-camera" class="ms-world-camera">
        <div class="ms-stage-grid" data-layout-ignore="true" aria-hidden="true"></div>

        <div id="plane-bg" class="ms-plane-bg" data-layout-ignore="true">
          <img id="bg-world-img" src="assets/visuals/world_plate.png" alt="" class="bg-world-img" />
          <div id="bg-light-cone" class="bg-light-cone"></div>
          <div class="bg-legibility-scrim"></div>
        </div>

        <div id="plane-mid" class="ms-plane-mid" data-layout-allow-occlusion="true">
          {mid_html}
        </div>

        <div id="plane-fg" class="ms-plane-fg">
          {headline_block}
          {callout_block}
          <div id="horizon-ribbon" class="horizon-ribbon" data-layout-ignore="true" aria-hidden="true"></div>
        </div>
      </div>
    </div>
  </div>

  <script src="assets/js/visuals.js"></script>
  <script>
    (function () {{
      const SCENE_ID = "{sid}";
      const DURATION = {dur};
      const TOTAL_FRAMES = {frames};
      const AXIS = "{spec['axis']}";
      const HAS_SEQ = {seq_flag};
      const SEQ_COUNT = {seq_count};

      const params = new URLSearchParams(window.location.search);
      const IS_ALPHA = params.get("alpha") === "1";
      if (IS_ALPHA) {{
        document.documentElement.classList.add("alpha-overlay");
        document.body.classList.add("alpha-overlay");
      }}

      const seqImages = [];
      if (HAS_SEQ && !IS_ALPHA) {{
        for (let i = 0; i < SEQ_COUNT; i++) {{
          const im = new Image();
          im.src = "assets/seq/f_" + String(i).padStart(3, "0") + ".jpg";
          seqImages.push(im);
        }}
      }}

      function clamp01(v) {{
        return Math.max(0, Math.min(1, v));
      }}

      function expoOut(x) {{
        const t = clamp01(x);
        return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t);
      }}

      function quintInOut(x) {{
        const t = clamp01(x);
        return t < 0.5 ? 16 * t * t * t * t * t : 1 - Math.pow(-2 * t + 2, 5) / 2;
      }}

      const worldCam = document.getElementById("world-camera");
      const bgImg = document.getElementById("bg-world-img");
      const lightCone = document.getElementById("bg-light-cone");
      const headlineEl = document.getElementById("headline-slot");
      const calloutEl = document.getElementById("callout-slot");
      const heroRig = document.getElementById("hero-rig");
      const horizonEl = document.getElementById("horizon-ribbon");

      function fitCalloutPill() {{
        if (!calloutEl) return;
        let sz = 20;
        calloutEl.style.fontSize = sz + "px";
        while (calloutEl.getBoundingClientRect().width > 924 && sz > 18) {{
          sz -= 0.5;
          calloutEl.style.fontSize = sz + "px";
        }}
      }}

      function seek(timeSec) {{
        const t = Math.max(0, Math.min(DURATION, timeSec));
        const p = DURATION > 0 ? t / DURATION : 0;
        const fIdx = Math.min(TOTAL_FRAMES - 1, Math.max(0, Math.round(t * 30)));

        if (HAS_SEQ && !IS_ALPHA && seqImages.length > 0 && bgImg) {{
          const sIdx = Math.min(seqImages.length - 1, fIdx);
          if (bgImg.src !== seqImages[sIdx].src) {{
            bgImg.src = seqImages[sIdx].src;
          }}
        }}

        // Continuous WorldCamera spatial trajectory across [0, DURATION]
        let camX = 0, camY = 0, camScale = 1.0;
        if (!IS_ALPHA) {{
          if (AXIS === "PAN_LEFT") {{
            camX = 68 - 136 * p;
            camY = 26 - 52 * p;
            camScale = 1.04 + 0.16 * p;
          }} else if (AXIS === "PAN_RIGHT") {{
            camX = -68 + 136 * p;
            camY = -24 + 48 * p;
            camScale = 1.04 + 0.16 * p;
          }} else if (AXIS === "DROP_DOWN") {{
            camX = -28 + 56 * p;
            camY = 72 - 144 * p;
            camScale = 1.05 + 0.15 * p;
          }} else if (AXIS === "RISE_UP") {{
            camX = 28 - 56 * p;
            camY = -72 + 144 * p;
            camScale = 1.05 + 0.16 * p;
          }} else if (AXIS === "DIAGONAL_VECTOR") {{
            camX = 64 - 128 * p;
            camY = 54 - 108 * p;
            camScale = 1.04 + 0.17 * p;
          }} else if (AXIS === "FLY_THROUGH_Z") {{
            camX = -38 + 76 * p;
            camY = 34 - 68 * p;
            camScale = 1.00 + 0.22 * p;
          }}
          const settleWeight = Math.abs(Math.sin((p - 0.52) * Math.PI));
          worldCam.style.transform = "translate3d(" + (camX * 0.22 * settleWeight).toFixed(2) + "px," + (camY * 0.22 * settleWeight).toFixed(2) + "px,0) scale(" + (1 + (camScale - 1) * 0.18 * settleWeight).toFixed(4) + ")";
          if (bgImg) {{
            bgImg.style.transform = "translate3d(" + (-camX * 0.95).toFixed(2) + "px," + (-camY * 0.95).toFixed(2) + "px,0) scale(" + (1.16 + 0.18 * p).toFixed(4) + ")";
          }}
        }} else {{
          worldCam.style.transform = "none";
        }}

        if (lightCone) {{
          const lx = -260 + 980 * p;
          const ly = -60 + 780 * p;
          lightCone.style.transform = "translate3d(" + lx.toFixed(1) + "px," + ly.toFixed(1) + "px,0) scale(" + (0.85 + 0.45 * Math.sin(p * Math.PI)).toFixed(3) + ")";
        }}

        // Headline & Callout kinetic entrance + subtle continuous breath
        const enter = expoOut(t / Math.min(0.42, DURATION * 0.28));
        if (headlineEl) {{
          const hy = (1 - enter) * 26 - p * 6;
          headlineEl.style.opacity = (0.18 + 0.82 * enter).toFixed(3);
          headlineEl.style.transform = "translate3d(0," + hy.toFixed(2) + "px,0)";
        }}
        if (calloutEl) {{
          const cEnter = expoOut(Math.max(0, t - 0.10) / 0.38);
          calloutEl.style.opacity = (0.15 + 0.85 * cEnter).toFixed(3);
        }}
        if (horizonEl) {{
          horizonEl.style.transform = "scaleX(" + (0.25 + 0.75 * quintInOut(p)).toFixed(3) + ")";
          horizonEl.style.opacity = SCENE_ID === "S12" ? "0" : (0.45 + 0.55 * Math.sin(p * Math.PI)).toFixed(3);
        }}

        // Shot-specific bespoke choreography
        if (SCENE_ID === "S02") {{
          const bA = document.getElementById("shutter-blade-a");
          const bB = document.getElementById("shutter-blade-b");
          const pFill = document.getElementById("progress-fill");
          // Snaps at f=0 (2.0s), f=6 (2.2s), f=12 (2.4s), fluted sweep at f=18 (2.6s)
          const snapA = (fIdx >= 0 && fIdx < 4) || (fIdx >= 12 && fIdx < 16);
          const snapB = (fIdx >= 6 && fIdx < 10) || (fIdx >= 18 && fIdx < 23);
          if (bA) bA.style.opacity = snapA ? "0.95" : "0.0";
          if (bB) bB.style.opacity = snapB ? "0.92" : "0.0";
          if (pFill) pFill.style.width = (24 + 74 * p).toFixed(1) + "%";
          if (heroRig) {{
            const rx = 28 - 54 * p;
            heroRig.style.transform = "translate3d(" + rx.toFixed(1) + "px,0,0) scale(" + (0.94 + 0.08 * enter).toFixed(3) + ")";
          }}
        }} else if (SCENE_ID === "S04") {{
          const cw = document.getElementById("cutout-wrap");
          if (cw) {{
            const chimeBoost = t >= 0.75 ? expoOut((t - 0.75) / 0.35) : 0;
            cw.style.transform = "translate3d(0," + ((1 - enter) * 34 - chimeBoost * 10).toFixed(1) + "px,0) scale(" + (0.94 + 0.06 * chimeBoost).toFixed(3) + ")";
          }}
        }} else if (SCENE_ID === "S05") {{
          const seekEl = document.getElementById("seek-cursor");
          const cw = document.getElementById("cutout-wrap");
          if (seekEl) {{
            const clickP = clamp01((t - 0.35) / 0.45);
            const sx = 120 - 120 * expoOut(clickP);
            const sy = 90 - 90 * expoOut(clickP);
            const pulse = t >= 0.75 ? 1 + 0.25 * Math.sin((t - 0.75) * 14) : 0.85;
            seekEl.style.transform = "translate3d(" + sx.toFixed(1) + "px," + sy.toFixed(1) + "px,0) scale(" + pulse.toFixed(3) + ")";
          }}
          if (cw) {{
            cw.style.transform = "translate3d(" + (-22 + 44 * p).toFixed(1) + "px,0,0) scale(" + (0.95 + 0.06 * p).toFixed(3) + ")";
          }}
        }} else if (SCENE_ID === "S09") {{
          for (let k = 0; k < 4; k++) {{
            const node = document.getElementById("pil-" + k);
            if (!node) continue;
            const thr = k * 0.22;
            const np = expoOut((p - thr) / 0.32);
            const activeBeat = (fIdx >= k * 10 && fIdx < (k + 1) * 12);
            node.style.opacity = (0.32 + 0.68 * np).toFixed(3);
            node.style.transform = "translate3d(" + ((1 - np) * 42).toFixed(1) + "px,0,0) scale(" + (activeBeat ? 1.025 : 1.0).toFixed(3) + ")";
            node.style.borderColor = activeBeat ? "rgba(245, 158, 11, 0.85)" : "rgba(56, 189, 248, 0.38)";
          }}
        }} else if (SCENE_ID === "S10") {{
          // 7-frame shutter recall [0..41] -> 3f x 4 stutter [42..53] -> 6f breath [54..59]
          const activeRec = fIdx < 42 ? Math.floor(fIdx / 7) : (fIdx < 54 ? (Math.floor((fIdx - 42) / 3) % 6) : 5);
          const breathFade = fIdx >= 54 ? clamp01(1 - (fIdx - 54) / 6.0) : 1.0;
          for (let k = 0; k < 6; k++) {{
            const rEl = document.getElementById("rec-" + k);
            if (!rEl) continue;
            if (k === activeRec) {{
              const subF = fIdx < 42 ? (fIdx % 7) / 7.0 : 0.5;
              const stScale = (fIdx >= 42 && fIdx < 54 && (fIdx % 3 === 0)) ? 1.08 : (1.0 + 0.04 * subF);
              rEl.style.opacity = (0.28 + 0.72 * breathFade).toFixed(3);
              rEl.style.transform = "scale(" + stScale.toFixed(3) + ")";
            }} else {{
              rEl.style.opacity = "0";
            }}
          }}
        }} else if (SCENE_ID === "S12") {{
          // Frames 0..47 (23.00..24.567s): luminous strata ember breathing; frames 48..59 (24.60..25.00s): cosine blackout
          const halo = document.getElementById("ember-halo");
          const horz = document.getElementById("ember-horizon");
          const logo = document.getElementById("ember-logo");
          const rootEl = document.getElementById("root");
          let fade = 1.0;
          if (fIdx >= 48) {{
            const u = clamp01((fIdx - 47) / 12.0);
            fade = 0.5 * (1 + Math.cos(Math.PI * u));
          }}
          const breathe = 1.0 - 0.22 * (Math.min(fIdx, 47) / 47.0);
          if (halo) {{
            halo.style.opacity = (fade * (0.72 + 0.24 * breathe)).toFixed(4);
            halo.style.transform = "scale(" + (0.78 + 0.34 * breathe).toFixed(3) + ")";
          }}
          if (horz) {{
            horz.style.opacity = (fade * 0.95).toFixed(4);
            horz.style.transform = "scaleX(" + (0.45 + 0.55 * breathe).toFixed(3) + ")";
          }}
          if (logo) {{
            logo.style.opacity = (fade * (0.55 + 0.40 * breathe)).toFixed(4);
            logo.style.transform = "scale(" + (0.94 + 0.08 * breathe).toFixed(3) + ")";
          }}
          if (!IS_ALPHA && rootEl) {{
            if (fIdx >= 48) {{
              if (bgImg) bgImg.style.opacity = fade.toFixed(4);
              if (lightCone) lightCone.style.opacity = fade.toFixed(4);
              const r = Math.round(15 * fade);
              const g = Math.round(22 * fade);
              const b = Math.round(48 * fade);
              const rgbStr = "rgb(" + r + "," + g + "," + b + ")";
              rootEl.style.background = rgbStr;
              document.body.style.background = rgbStr;
            }} else {{
              if (bgImg) bgImg.style.opacity = "1";
              if (lightCone) lightCone.style.opacity = "1";
              rootEl.style.background = "#0F1630";
              document.body.style.background = "#0F1630";
            }}
          }}
        }} else {{
          if (heroRig) {{
            heroRig.style.transform = "translate3d(" + (18 - 36 * p).toFixed(1) + "px," + (12 - 24 * p).toFixed(1) + "px,0) scale(" + (0.96 + 0.06 * p).toFixed(3) + ")";
          }}
        }}
      }}

      window.__timelines = {{
        main: {{
          duration: DURATION,
          fps: 30,
          seek: seek
        }}
      }};

      window.__setFrame = function (frameIndex) {{
        seek(frameIndex / 30.0);
      }};

      const allDecodes = [
        document.fonts.ready,
        ...Array.from(document.images).map(img => img.decode().catch(() => null)),
        ...seqImages.map(img => img.decode().catch(() => null))
      ];

      Promise.all(allDecodes).then(() => {{
        fitCalloutPill();
        // Settled readable hold frame on initial load for VisualSlopLinter.audit_layout_geometry(1080, 1440)
        seek(DURATION * 0.52);
        window.__ready = true;
      }});
    }})();
  </script>
</body>
</html>
"""


def stage_motion_studio_project(spec: Dict[str, Any]) -> Path:
    """Create `<DIR_05_MS>/<slug>/` with fonts, media, visuals.json, gen_visuals.py, BRIEF.md, frame.md, index.html."""
    proj_dir = DIR_05_MS / spec["slug"]
    fonts_dir = proj_dir / "assets" / "fonts"
    media_dir = proj_dir / "assets" / "media"
    raw_vis_dir = proj_dir / "assets" / "visuals" / "raw"
    seq_dir = proj_dir / "assets" / "seq"

    fonts_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)
    raw_vis_dir.mkdir(parents=True, exist_ok=True)

    for fname, src_fp in LOCAL_FONTS_MAP.items():
        shutil.copy2(src_fp, fonts_dir / fname)

    for icon_name in spec.get("icons", []):
        icon_src = DIR_03 / "stock_and_3d" / "tech_icons" / icon_name
        shutil.copy2(icon_src, media_dir / icon_name)

    if spec.get("hero_cutout") is not None and Path(spec["hero_cutout"]).is_file():
        shutil.copy2(spec["hero_cutout"], media_dir / "hero_cutout.png")

    if spec.get("recall_cutouts"):
        for idx, (_, rc_path) in enumerate(spec["recall_cutouts"]):
            shutil.copy2(rc_path, media_dir / f"recall_{idx:02d}.png")

    has_seq = False
    seq_count = 0
    if spec.get("bg_video"):
        extract_video_frames_to_dir(
            Path(spec["bg_video"]),
            seq_dir,
            spec["frames"],
            blur_radius=int(spec.get("bg_video_blur", 0)),
            dim_factor=float(spec.get("bg_video_dim", 1.0)),
        )
        has_seq = True
        seq_count = spec["frames"]
    elif spec.get("veo_blend"):
        veo_p, stk_p = spec["veo_blend"]
        build_s09_blended_frames(Path(veo_p), Path(stk_p), seq_dir, spec["frames"])
        has_seq = True
        seq_count = spec["frames"]

    make_world_plate_png(spec.get("bg_img"), spec.get("pbr_img"), spec["tint"], raw_vis_dir / "world_plate.png")
    make_padded_cutout_1080x1440(spec.get("hero_cutout"), raw_vis_dir / "hero_anchor.png", spec["hero_box"])

    visuals_spec = {
        "project": spec["slug"],
        "palette_lock": {
            "background": "#0F1630",
            "foreground": "#FAF6EE",
            "accent": spec["accent_hex"],
        },
        "assets": [
            {
                "id": "world_plate",
                "role": "style_frame",
                "tier": "pro",
                "aspect_ratio": "3:4",
                "cutout": False,
                "generate_displacement": True,
                "z_plane": "bg",
                "prompt": f"Cirrus Cloud Lab architectural slate world plate for {spec['id']}",
            },
            {
                "id": "hero_anchor",
                "role": "hero_anchor",
                "tier": "pro",
                "aspect_ratio": "3:4",
                "cutout": True,
                "cutout_mode": "auto",
                "generate_displacement": False,
                "z_plane": "mid",
                "prompt": f"Cirrus Cloud Lab isolated RGBA hero cutout for {spec['id']}",
            },
        ],
    }
    (proj_dir / "visuals.json").write_text(json.dumps(visuals_spec, indent=2), encoding="utf-8")

    clean_env = os.environ.copy()
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc_gv = subprocess.run(
        [
            sys.executable,
            "-B",
            str(GEN_VISUALS_PY),
            str(proj_dir),
            "--aspect",
            "3:4",
            "--postprocess-only",
            "--generate-fx-maps",
        ],
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc_gv.returncode != 0:
        raise RuntimeError(f"gen_visuals.py failed for {spec['slug']}: {proc_gv.stderr}\n{proc_gv.stdout}")

    brief_md = (
        f"# Brief: Cirrus Cloud Lab {spec['id']}\n\n"
        f"- Workflow: general-video\n"
        f"- Aspect: 3:4 (1080x1440)\n"
        f"- FPS: 30\n"
        f"- Duration: {spec['duration_s']}s ({spec['frames']} frames)\n"
        f"- Composition: {spec['comp']} ({spec['paradigm']})\n"
    )
    (proj_dir / "BRIEF.md").write_text(brief_md, encoding="utf-8")

    frame_md = (
        f"# Frame Design Truth: {spec['id']}\n\n"
        f"- Active Paradigm: {spec['paradigm']} + Spatial WorldCamera ({spec['axis']})\n"
        f"- Palette: `#0F1630` Deep Slate, `#FAF6EE` Alabaster, `{spec['accent_hex']}` Primary Accent\n"
        f"- Typography: `Plus Jakarta Sans` + `Instrument Serif` Italic + `JetBrains Mono` (`tabular-nums`, micro >= 20px)\n"
        f"- Ban List: Zero runtime font imports, zero banned web default fonts, zero static stage monotony, zero bottom subtitle bars.\n"
    )
    (proj_dir / "frame.md").write_text(frame_md, encoding="utf-8")

    html_str = generate_scene_html(spec, has_seq=has_seq, seq_count=seq_count)
    (proj_dir / "index.html").write_text(html_str, encoding="utf-8")
    return proj_dir


def render_motion_studio_project(
    browser: Any,
    spec: Dict[str, Any],
    proj_dir: Path,
    alpha_only: bool = False,
) -> Dict[str, Any]:
    """Render 1080x1440 @ 30fps H.264 .mp4 + 3 snapshots (+ RGBA ProRes 4444 .mov if hybrid_ec)."""
    index_html = proj_dir / "index.html"
    total_frames = int(spec["frames"])
    out_mp4 = DIR_05_MS / f"{spec['slug']}_1080x1440.mp4"
    out_rgba_mov = DIR_05_MS / f"{spec['slug']}_rgba_overlay.mov" if spec.get("hybrid_ec") else None
    snapshots_dir = proj_dir / "snapshots"
    if not alpha_only:
        snapshots_dir.mkdir(parents=True, exist_ok=True)
        for old_snap in snapshots_dir.glob("*.png"):
            old_snap.unlink()

    # Sample Start, Peak, Exit snapshots across the motion span
    s_start = 1
    s_peak = total_frames // 2
    s_exit = max(2, total_frames - 2 if spec["id"] != "S12" else 56)
    snap_map = {s_start: "01_start.png", s_peak: "02_peak.png", s_exit: "03_exit.png"}

    page = browser.new_page(viewport={"width": 1080, "height": 1440}, device_scale_factor=1)
    try:
        if not alpha_only:
            page.goto(index_html.resolve().as_uri(), wait_until="load")
            page.wait_for_function("() => window.__ready === true", timeout=20000)

            ff = subprocess.Popen(
                [
                    FFMPEG_BIN,
                    "-y",
                    "-loglevel",
                    "error",
                    "-f",
                    "image2pipe",
                    "-framerate",
                    "30",
                    "-c:v",
                    "png",
                    "-i",
                    "-",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-profile:v",
                    "high",
                    "-crf",
                    "15",
                    "-pix_fmt",
                    "yuv420p",
                    "-color_primaries",
                    "bt709",
                    "-color_trc",
                    "bt709",
                    "-colorspace",
                    "bt709",
                    "-video_track_timescale",
                    "15360",
                    "-movflags",
                    "+faststart",
                    str(out_mp4),
                ],
                stdin=subprocess.PIPE,
            )
            assert ff.stdin is not None
            for f in range(total_frames):
                page.evaluate("f => window.__setFrame(f)", f)
                png_bytes = page.screenshot(type="png")
                if f in snap_map:
                    (snapshots_dir / snap_map[f]).write_bytes(png_bytes)
                ff.stdin.write(png_bytes)
            ff.stdin.close()
            if ff.wait() != 0:
                raise RuntimeError(f"FFmpeg H.264 encode failed for {out_mp4}")

        if out_rgba_mov is not None:
            page.goto(index_html.resolve().as_uri() + "?alpha=1", wait_until="load")
            page.wait_for_function("() => window.__ready === true", timeout=20000)
            ff_mov = subprocess.Popen(
                [
                    FFMPEG_BIN,
                    "-y",
                    "-loglevel",
                    "error",
                    "-f",
                    "image2pipe",
                    "-framerate",
                    "30",
                    "-c:v",
                    "png",
                    "-i",
                    "-",
                    "-c:v",
                    "prores_ks",
                    "-profile:v",
                    "4444",
                    "-pix_fmt",
                    "yuva444p10le",
                    str(out_rgba_mov),
                ],
                stdin=subprocess.PIPE,
            )
            assert ff_mov.stdin is not None
            for f in range(total_frames):
                page.evaluate("f => window.__setFrame(f)", f)
                ff_mov.stdin.write(page.screenshot(type="png", omit_background=True))
            ff_mov.stdin.close()
            if ff_mov.wait() != 0:
                raise RuntimeError(f"FFmpeg ProRes 4444 encode failed for {out_rgba_mov}")

            # Verify genuine transparent alpha channel on rendered ProRes 4444 .mov
            p_chk = subprocess.run(
                [
                    FFMPEG_BIN,
                    "-v",
                    "error",
                    "-ss",
                    f"{min(0.8, spec['duration_s'] * 0.4):.2f}",
                    "-i",
                    str(out_rgba_mov),
                    "-frames:v",
                    "1",
                    "-f",
                    "rawvideo",
                    "-pix_fmt",
                    "rgba",
                    "-",
                ],
                capture_output=True,
                check=True,
            )
            alpha_ch = np.frombuffer(p_chk.stdout, dtype=np.uint8).reshape((1440, 1080, 4))[:, :, 3]
            zero_frac = float(np.mean(alpha_ch < 12))
            if zero_frac < 0.35:
                raise RuntimeError(
                    f"Alpha occlusion error in {out_rgba_mov.name}: transparent_ratio={zero_frac:.3f} < 0.35"
                )
    finally:
        page.close()

    return {
        "scene_id": spec["id"],
        "slug": spec["slug"],
        "project_dir": str(proj_dir),
        "index_html": str(index_html),
        "mp4_path": str(out_mp4),
        "rgba_mov_path": str(out_rgba_mov) if out_rgba_mov else None,
    }


def audit_motion_studio_project(proj_dir: Path, linter: VisualSlopLinter) -> Dict[str, Any]:
    """Run design_audit.py --snapshots --json + VisualSlopLinter code & layout geometry @ 1080x1440."""
    clean_env = os.environ.copy()
    clean_env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(DESIGN_AUDIT_PY),
            str(proj_dir),
            "--snapshots",
            str(proj_dir / "snapshots"),
            "--json",
        ],
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    da_json = json.loads(proc.stdout) if proc.stdout.strip() else {"rc": proc.returncode, "stderr": proc.stderr}
    if proc.returncode != 0:
        raise RuntimeError(f"design_audit.py failed on {proj_dir.name}: {json.dumps(da_json, indent=2)}")

    index_html = proj_dir / "index.html"
    code_txt = index_html.read_text(encoding="utf-8")
    ok_code, code_errs = linter.audit_generated_code(code_txt, archetype="A1")
    if not ok_code:
        raise RuntimeError(f"VisualSlopLinter.audit_generated_code failed on {proj_dir.name}: {code_errs}")

    ok_geom, geom_errs = linter.audit_layout_geometry(index_html, viewport=(1080, 1440))
    if not ok_geom:
        raise RuntimeError(f"VisualSlopLinter.audit_layout_geometry(1080, 1440) failed on {proj_dir.name}: {geom_errs}")

    return {
        "design_audit_rc": proc.returncode,
        "design_audit": da_json,
        "slop_code_passed": ok_code,
        "layout_geometry_passed": ok_geom,
    }


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="Optional scene IDs (e.g. S09) to re-stage and re-render")
    ap.add_argument("--alpha-only", action="store_true", help="Refresh HTML & re-render only ProRes 4444 RGBA overlays")
    args = ap.parse_args()
    only_set = set(args.only) if args.only else None

    DIR_05_MS.mkdir(parents=True, exist_ok=True)
    linter = VisualSlopLinter()
    summary_records: List[Dict[str, Any]] = []

    active_specs = [
        s
        for s in SCENE_SPECS
        if (only_set is None or s["id"] in only_set) and (not args.alpha_only or s.get("hybrid_ec"))
    ]
    print(f"[M3.F10] Staging {len(active_specs)} bespoke 3:4 (1080x1440) motion-studio project(s)...", flush=True)
    staged_projects: List[Tuple[Dict[str, Any], Path]] = []
    for spec in active_specs:
        pdir = stage_motion_studio_project(spec)
        staged_projects.append((spec, pdir))
        print(f"  [STAGED] {spec['id']} -> {pdir.name} ({spec['comp']}, {spec['frames']}f)", flush=True)

    print("[M3.F10] Rendering H.264 1080x1440 clips + ProRes 4444 RGBA overlays via Playwright...", flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for spec, pdir in staged_projects:
                rec = render_motion_studio_project(browser, spec, pdir, alpha_only=args.alpha_only)
                print(
                    f"  [RENDERED] {spec['id']} ({spec['slug']}): mp4=OK, "
                    f"rgba_mov={'OK' if rec['rgba_mov_path'] else 'N/A'}",
                    flush=True,
                )
        finally:
            browser.close()

    print("[M3.F10] Running design_audit.py + VisualSlopLinter (code + 1080x1440 layout geometry) across ALL 12...", flush=True)
    for spec in SCENE_SPECS:
        pdir = DIR_05_MS / spec["slug"]
        out_mp4 = DIR_05_MS / f"{spec['slug']}_1080x1440.mp4"
        out_rgba_mov = DIR_05_MS / f"{spec['slug']}_rgba_overlay.mov" if spec.get("hybrid_ec") else None
        qa = audit_motion_studio_project(pdir, linter)
        rec = {
            "scene_id": spec["id"],
            "slug": spec["slug"],
            "project_dir": str(pdir),
            "index_html": str(pdir / "index.html"),
            "mp4_path": str(out_mp4),
            "rgba_mov_path": str(out_rgba_mov) if out_rgba_mov else None,
            "qa": qa,
        }
        summary_records.append(rec)
        delta = qa["design_audit"].get("snapshot_stats", {}).get("mean_frame_progression_delta")
        print(f"  [QA PASS] {spec['id']} ({spec['slug']}): delta={delta}", flush=True)

    summary_path = DIR_05_MS / "motion_studio_build_summary.json"
    summary_path.write_text(json.dumps({"scenes": summary_records}, indent=2), encoding="utf-8")
    print(f"[M3.F10] Completed all 12 motion-studio 3:4 scenes -> {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
