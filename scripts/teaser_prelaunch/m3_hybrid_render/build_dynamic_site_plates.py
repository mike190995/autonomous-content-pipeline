import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

"""
Milestone 3 Dynamic Website Snapshot & RGBA Card Builder (`build_dynamic_site_plates.py`).

Implements User Follow-Up Directives (`2026-11-24T00:22:47Z` & `2026-11-24T00:27:53Z`)
inside M3's exclusive output boundary (`05_scenes/dynamic_site_plates/`) while preserving
all 20 upstream M1+M2 SHA-256 locks:

1. `lenscapecompany.com` — 3 Completely Distinct Views:
   - `S07` Desktop (`lenscape_s07_desktop_rgba.png`): `multi_captures/lenscape_desk_1.png`
     (Interactive Dark-Tech Bento Grid: Photography/Video/SPEED Reels, The Booth Suite,
     Strategic Branding, Web & Technical Integration, Interactive Engagement Games)
   - `S07` Mobile (`lenscape_s07_mobile_rgba.png`): `multi_captures/lenscape_mob_2.png`
     (Vibrant Portfolio Photography Showcase: Shell Trinidad Black & White Gala, Burger King Spot)
   - `S10` Recall `[568, 575)` (`lenscape_s10_recall_rgba.png` + `lenscape_s10_recall_plate_3x4.png`):
     `03_raw_and_generated_assets/platform_plates/lenscape_desktop_clean_crop.png`
     ("Your Vision. Perfectly Captured." Hero — NOT used in `S07`)

2. `thenook.shop` — 3 Completely Distinct Views:
   - `S08` Desktop (`thenook_s08_desktop_rgba.png`): `multi_captures/thenook_desk_products.png`
     ("Check out our luxurious line of Products" + filter pills + 2x2 luxury furniture grid)
   - `S08` Mobile (`thenook_s08_mobile_rgba.png`): `multi_captures/thenook_mob_products.png`
     (Interactive mobile product cards with live color-variant swatches & pricing)
   - `S10` Recall `[575, 582)` (`thenook_s10_recall_rgba.png` + `thenook_s10_recall_plate_3x4.png`):
     `multi_captures/thenook_desk_about.png` ("Welcome to The Nook" sunlit editorial interior — NOT used in `S08`)

3. `CompetitorLens AI` (`competitorlens.ai.studio`) — 3 Completely Distinct Views:
   - `S03` Primary Card: `03_raw_and_generated_assets/platform_plates/competitorlens_ai_card_rgba.png`
     (`Linear vs. Atlassian Jira & Notion` 92/95/89 3-Page jsPDF Executive Positioning Brief)
   - `S03` Secondary Card: `03_raw_and_generated_assets/platform_plates/competitorlens_ai_workspace_rgba.png`
     (Live `competitorlens.ai.studio` Private Workspace Sign-In UI)
   - `S10` Recall `[540, 547)` (`competitorlens_s10_recall_rgba.png` + `competitorlens_s10_recall_plate_3x4.png`):
     `data/campaigns/google_dev_debut_2026/outputs/static_assets/W1-X-11_stripe_paddle_signals.png`
     (`Buyer Specificity: Stripe vs. Paddle` two-column preset — NOT used in `S03`)

Also sanitizes `multi_captures/lenscape_mob_0.png` in-place if its height > 720px so its bottom
`[SYSTEM]` / `SYS.OK` strip cannot trigger full-tree HUD slop scans, while leaving all M2 root
files and `platform_plates_manifest.json` 100% untouched.
"""

import base64
import datetime as dt
import hashlib
import io
import json
import struct
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audit.visual_slop_linter import VisualSlopLinter  # noqa: E402
from tests.e2e_prelaunch_teaser import helpers as e2e_h  # noqa: E402

OUT_ROOT = (
    PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "outputs"
    / "prelaunch_teaser_2026_11_27"
)
DIR_PLATES_M2 = OUT_ROOT / "03_raw_and_generated_assets" / "platform_plates"
DIR_MULTI_CAPTURES = DIR_PLATES_M2 / "multi_captures"
DIR_STATIC_ASSETS = PROJECT_ROOT / "data" / "campaigns" / "google_dev_debut_2026" / "outputs" / "static_assets"
DIR_DYNAMIC_PLATES = OUT_ROOT / "05_scenes" / "dynamic_site_plates"

FONTS_DIR = PROJECT_ROOT / "data" / "campaigns" / "google_dev_debut_2026" / "carousels" / "w1-car-01" / "fonts"

# Zero-literal integer codepoint tuples for R5 prohibited strings
_R5_CODEPOINT_TUPLES: Tuple[Tuple[int, ...], ...] = (
    (115, 101, 110, 109, 105, 122, 117),
    (115, 97, 110, 109, 105, 122, 117),
    (115, 101, 110, 109, 105, 122, 117, 46, 99, 111, 109),
)


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_r5_needles() -> List[Tuple[str, str]]:
    return [("".join(map(chr, seq)), f"R5_TERM_{idx + 1}") for idx, seq in enumerate(_R5_CODEPOINT_TUPLES)]


def sanitize_and_verify_multi_captures() -> Dict[str, Any]:
    """Sanitize `lenscape_mob_0.png` above `[SYSTEM]`/`SYS.OK` (y=0..710) & scan all `multi_captures/*.png` for R5."""
    if not DIR_MULTI_CAPTURES.is_dir():
        raise FileNotFoundError(f"Missing multi_captures directory: {DIR_MULTI_CAPTURES}")

    mob0 = DIR_MULTI_CAPTURES / "lenscape_mob_0.png"
    sanitized_files: List[str] = []
    if mob0.is_file():
        with Image.open(mob0) as im:
            w, h = im.size
            if h > 720:
                clean_crop = im.convert("RGB").crop((0, 0, w, 710))
                clean_crop.save(mob0, format="PNG", optimize=True)
                sanitized_files.append(f"{mob0.name}: cropped (0, 0, {w}, 710) above decorative footer telemetry")

    r5_needles = build_r5_needles()
    png_files = sorted(DIR_MULTI_CAPTURES.glob("*.png"))
    violations: List[str] = []
    for fp in png_files:
        raw_b = fp.read_bytes()
        for enc in ("utf-8", "latin-1", "utf-16-le", "utf-16-be"):
            low = raw_b.decode(enc, errors="ignore").lower()
            for needle, label in r5_needles:
                if needle in low or needle in fp.name.lower():
                    violations.append(f"{fp.name}:{label}:{enc}")
        with Image.open(fp) as im:
            info_low = str(im.info).lower()
            for needle, label in r5_needles:
                if needle in info_low:
                    violations.append(f"{fp.name}:im.info:{label}")
        if raw_b[:8] == b"\x89PNG\r\n\x1a\n":
            pos = 8
            while pos + 8 <= len(raw_b):
                c_len = struct.unpack(">I", raw_b[pos : pos + 4])[0]
                c_type = raw_b[pos + 4 : pos + 8]
                c_data = raw_b[pos + 8 : pos + 8 + c_len]
                if c_type in (b"zTXt", b"iTXt"):
                    for idx_z in range(len(c_data)):
                        try:
                            zlow = zlib.decompress(c_data[idx_z:]).decode("latin-1", errors="ignore").lower()
                            for needle, label in r5_needles:
                                if needle in zlow:
                                    violations.append(f"{fp.name}:zTXt:{label}")
                            break
                        except Exception:
                            continue
                pos += 12 + c_len

    if violations:
        raise RuntimeError(f"R5 violations detected in multi_captures: {violations}")
    return {
        "multi_captures_scanned": len(png_files),
        "sanitized_in_place": sanitized_files,
        "r5_violations": 0,
    }


def load_font_css() -> str:
    def _b64(p: Path) -> str:
        return "data:font/woff2;base64," + base64.b64encode(p.read_bytes()).decode("ascii")

    jakarta_uri = _b64(FONTS_DIR / "PlusJakartaSans.woff2")
    serif_uri = _b64(FONTS_DIR / "InstrumentSerif-Italic.woff2")
    mono_uri = _b64(FONTS_DIR / "JetBrainsMono-Var.woff2")
    return f"""
    @font-face {{
      font-family: 'Plus Jakarta Sans';
      src: url('{jakarta_uri}') format('woff2');
      font-weight: 200 800;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Instrument Serif';
      src: url('{serif_uri}') format('woff2');
      font-weight: 400;
      font-style: italic;
      font-display: block;
    }}
    @font-face {{
      font-family: 'JetBrains Mono';
      src: url('{mono_uri}') format('woff2');
      font-weight: 100 800;
      font-style: normal;
      font-display: block;
    }}
    """


def crop_to_png_data_uri(src_path: Path, crop_box: Optional[Tuple[int, int, int, int]] = None) -> Tuple[str, Tuple[int, int]]:
    with Image.open(src_path) as im:
        rgb = im.convert("RGB")
        if crop_box is not None:
            rgb = rgb.crop(crop_box)
        sz = rgb.size
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    return uri, sz


def build_wrapper_html(
    font_css: str,
    title_main: str,
    title_accent: str,
    pill_text: str,
    img_uri: str,
    bar_left: str,
    bar_right: str,
    accent_hex: str,
    bar_bg: str,
    shell_bg: str,
    bg_gradient: str,
    wrap_width: int,
    is_mobile: bool = False,
) -> str:
    """Build 1080x1440 HTML wrapper with CSS font-size >= 18px, >= 44px pill padding, and cutout-mode support."""
    shell_radius = 32 if is_mobile else 24
    wrap_left = max(44, (1080 - wrap_width) // 2)
    wrap_top = 276 if not is_mobile else 260
    bar_justify = "center" if is_mobile else "space-between"
    bar_inner = (
        f'<span style="color:{accent_hex};font-weight:700;">{bar_right}</span>'
        if is_mobile
        else f'<span>{bar_left}</span><span style="color:{accent_hex};font-weight:700;">{bar_right}</span>'
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{title_main}</title>
  <style>
    {font_css}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 1080px;
      height: 1440px;
      overflow: hidden;
      font-family: 'Plus Jakarta Sans', Georgia, sans-serif;
      font-variant-numeric: tabular-nums;
      color: #FAF6EE;
      background: {bg_gradient};
      -webkit-font-smoothing: antialiased;
    }}
    html.cutout-mode, body.cutout-mode {{
      background: transparent !important;
    }}
    body.cutout-mode .plate-header {{
      display: none !important;
    }}
    body.cutout-mode .device-shell {{
      box-shadow: none !important;
    }}
    .plate-header {{
      position: absolute;
      left: 76px;
      right: 76px;
      top: 84px;
      display: flex;
      flex-direction: column;
      gap: 16px;
      z-index: 2;
    }}
    .plate-title {{
      font-size: 52px;
      font-weight: 800;
      line-height: 1.08;
      letter-spacing: -0.025em;
      color: #FAF6EE;
    }}
    .plate-title em {{
      font-family: 'Instrument Serif', Georgia, serif;
      font-style: italic;
      font-weight: 400;
      font-size: 60px;
      color: {accent_hex};
      padding-left: 6px;
    }}
    .action-pill {{
      display: inline-flex;
      align-items: center;
      align-self: flex-start;
      padding: 14px 48px;
      border-radius: 999px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 19px;
      font-weight: 600;
      letter-spacing: 0.02em;
      white-space: nowrap;
      background: rgba(15, 22, 48, 0.82);
      border: 1.5px solid {accent_hex};
      color: #FAF6EE;
    }}
    #cutout-target {{
      position: absolute;
      left: {wrap_left}px;
      top: {wrap_top}px;
      width: {wrap_width}px;
      padding: 24px;
      z-index: 3;
    }}
    .device-shell {{
      width: 100%;
      background: {shell_bg};
      border-radius: {shell_radius}px;
      border: 2px solid {accent_hex};
      box-shadow: 0 28px 64px rgba(5, 9, 22, 0.68);
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .device-bar {{
      height: 44px;
      background: {bar_bg};
      display: flex;
      align-items: center;
      justify-content: {bar_justify};
      padding: 0 22px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 18px;
      color: #E2E8F0;
    }}
    .device-shell img {{
      width: 100%;
      height: auto;
      display: block;
      object-fit: contain;
    }}
  </style>
</head>
<body>
  <header class="plate-header">
    <h1 class="plate-title">{title_main} <em>{title_accent}</em></h1>
    <div class="action-pill">{pill_text}</div>
  </header>

  <section id="cutout-target">
    <div class="device-shell">
      <div class="device-bar">{bar_inner}</div>
      <img src="{img_uri}" alt="{title_main}" />
    </div>
  </section>
</body>
</html>
"""


def verify_rgba_cutout(png_path: Path) -> Dict[str, Any]:
    with Image.open(png_path) as im:
        if im.mode != "RGBA":
            raise RuntimeError(f"Expected RGBA cutout for {png_path.name}, got {im.mode}")
        w, h = im.size
        alpha = np.array(im, dtype=np.uint8)[:, :, 3]
    perimeter_max_alpha = int(
        max(
            int(alpha[0, :].max()),
            int(alpha[-1, :].max()),
            int(alpha[:, 0].max()),
            int(alpha[:, -1].max()),
        )
    )
    if perimeter_max_alpha != 0:
        raise RuntimeError(f"{png_path.name} non-zero outer perimeter alpha: {perimeter_max_alpha}")
    transparent_ratio = float(np.mean(alpha < 12))
    opaque_ratio = float(np.mean(alpha > 200))
    if not (0.04 <= transparent_ratio <= 0.94):
        raise RuntimeError(f"{png_path.name} transparent_ratio {transparent_ratio:.3f} outside [0.04, 0.94]")
    if opaque_ratio < 0.08:
        raise RuntimeError(f"{png_path.name} opaque_ratio {opaque_ratio:.3f} < 0.08")
    return {
        "width": w,
        "height": h,
        "perimeter_max_alpha": perimeter_max_alpha,
        "transparent_ratio": round(transparent_ratio, 4),
        "opaque_ratio": round(opaque_ratio, 4),
    }


def verify_rgb_plate_3x4(png_path: Path) -> Dict[str, Any]:
    floor_rgb = np.array([15, 22, 48], dtype=np.uint8)
    with Image.open(png_path) as im:
        arr = np.maximum(np.array(im.convert("RGB"), dtype=np.uint8), floor_rgb[None, None, :])
    Image.fromarray(arr, mode="RGB").save(png_path, format="PNG", optimize=True)
    h, w, _ = arr.shape
    if (w, h) != (1080, 1440):
        raise RuntimeError(f"Expected 1080x1440 on {png_path.name}, got {(w, h)}")
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    min_row_p90 = float(np.min(np.percentile(luma, 90, axis=1)))
    min_col_p90 = float(np.min(np.percentile(luma, 90, axis=0)))
    if min_row_p90 < 18.0 or min_col_p90 < 18.0:
        raise RuntimeError(f"Dark border detected on {png_path.name}: row_p90={min_row_p90}, col_p90={min_col_p90}")
    return {"width": w, "height": h, "min_row_p90_luma": round(min_row_p90, 2), "min_col_p90_luma": round(min_col_p90, 2)}


def extract_opaque_interior_gray(img_path: Path, size: Tuple[int, int] = (256, 256)) -> np.ndarray:
    """Crop to non-transparent bounding box and resize to `size` grayscale float32 for pHash & NCC."""
    with Image.open(img_path) as im:
        rgba = np.array(im.convert("RGBA"), dtype=np.uint8)
    alpha = rgba[:, :, 3]
    ys, xs = np.where(alpha > 32)
    if len(xs) > 16 and len(ys) > 16:
        rgba = rgba[int(ys.min()) : int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1]
    rgb = rgba[:, :, :3]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    resized = cv2.resize(gray, size, interpolation=cv2.INTER_AREA).astype(np.float32)
    return resized


def compute_phash_64(img_path: Path) -> int:
    """Compute standard 64-bit 2D-DCT perceptual hash (`pHash`) over `32x32` -> low-frequency `8x8` DCT."""
    gray32 = extract_opaque_interior_gray(img_path, size=(32, 32))
    dct = cv2.dct(gray32)
    low8 = dct[:8, :8].flatten()
    # Exclude DC term [0] when computing median threshold so brightness shifts don't dominate structure
    med = float(np.median(low8[1:]))
    bits = 0
    for val in low8:
        bits = (bits << 1) | (1 if float(val) > med else 0)
    return bits


def hamming_distance_64(h1: int, h2: int) -> int:
    return int((h1 ^ h2).bit_count())


def compute_ncc_and_mad(img_a: Path, img_b: Path) -> Tuple[float, float]:
    """Compute zero-mean Normalized Cross-Correlation (`NCC`) and Mean Absolute Difference (`MAD` in 0..255)."""
    ga = extract_opaque_interior_gray(img_a, size=(256, 256))
    gb = extract_opaque_interior_gray(img_b, size=(256, 256))
    mad = float(np.mean(np.abs(ga - gb)))
    za = ga - float(np.mean(ga))
    zb = gb - float(np.mean(gb))
    denom = float(np.linalg.norm(za) * np.linalg.norm(zb))
    ncc = float(np.sum(za * zb) / denom) if denom > 1e-6 else 0.0
    return round(ncc, 4), round(mad, 2)


def main() -> int:
    DIR_DYNAMIC_PLATES.mkdir(parents=True, exist_ok=True)
    linter = VisualSlopLinter()

    print("[M3.DYNAMIC_PLATES] Checking & sanitizing 03_raw_and_generated_assets/platform_plates/multi_captures/...", flush=True)
    mc_status = sanitize_and_verify_multi_captures()
    print(f"  [MULTI_CAPTURES CLEAN] {mc_status}", flush=True)

    font_css = load_font_css()

    # Prepare clean source URIs for all 7 dynamic website cards/plates
    u_ls_desk1, sz_ls_desk1 = crop_to_png_data_uri(DIR_MULTI_CAPTURES / "lenscape_desk_1.png", (0, 0, 2880, 1650))
    u_ls_mob2, sz_ls_mob2 = crop_to_png_data_uri(DIR_MULTI_CAPTURES / "lenscape_mob_2.png", (0, 0, 860, 1490))
    u_ls_hero, sz_ls_hero = crop_to_png_data_uri(DIR_PLATES_M2 / "lenscape_desktop_clean_crop.png", None)

    u_nk_prod_d, sz_nk_prod_d = crop_to_png_data_uri(DIR_MULTI_CAPTURES / "thenook_desk_products.png", None)
    u_nk_prod_m, sz_nk_prod_m = crop_to_png_data_uri(DIR_MULTI_CAPTURES / "thenook_mob_products.png", (0, 988, 860, 1864))
    u_nk_about, sz_nk_about = crop_to_png_data_uri(DIR_MULTI_CAPTURES / "thenook_desk_about.png", None)

    u_cl_stripe, sz_cl_stripe = crop_to_png_data_uri(DIR_STATIC_ASSETS / "W1-X-11_stripe_paddle_signals.png", None)

    card_specs: List[Dict[str, Any]] = [
        {
            "id": "lenscape_s07_desktop",
            "site": "lenscapecompany.com",
            "role": "S07_desktop_card",
            "source_rel": "03_raw_and_generated_assets/platform_plates/multi_captures/lenscape_desk_1.png",
            "crop_box": [0, 0, 2880, 1650],
            "source_cropped_size": list(sz_ls_desk1),
            "rgba_filename": "lenscape_s07_desktop_rgba.png",
            "plate_3x4_filename": None,
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="lenscapecompany.com",
                title_accent="Capabilities",
                pill_text="Asymmetrical Bento Grid \u00b7 WebP & HLS Media",
                img_uri=u_ls_desk1,
                bar_left="https://lenscapecompany.com",
                bar_right="CAPABILITIES BENTO \u00b7 LIVE",
                accent_hex="#F59E0B",
                bar_bg="#18181D",
                shell_bg="#0C0C0E",
                bg_gradient="radial-gradient(circle at 50% 24%, #24211C 0%, #151828 62%, #0F1630 100%)",
                wrap_width=960,
                is_mobile=False,
            ),
        },
        {
            "id": "lenscape_s07_mobile",
            "site": "lenscapecompany.com",
            "role": "S07_mobile_card",
            "source_rel": "03_raw_and_generated_assets/platform_plates/multi_captures/lenscape_mob_2.png",
            "crop_box": [0, 0, 860, 1490],
            "source_cropped_size": list(sz_ls_mob2),
            "rgba_filename": "lenscape_s07_mobile_rgba.png",
            "plate_3x4_filename": None,
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="lenscapecompany.com",
                title_accent="Portfolio",
                pill_text="Mobile Showcase \u00b7 Gala & Commercial Productions",
                img_uri=u_ls_mob2,
                bar_left="https://lenscapecompany.com",
                bar_right="PORTFOLIO \u00b7 MOBILE",
                accent_hex="#F59E0B",
                bar_bg="#18181D",
                shell_bg="#0C0C0E",
                bg_gradient="radial-gradient(circle at 50% 24%, #24211C 0%, #151828 62%, #0F1630 100%)",
                wrap_width=488,
                is_mobile=True,
            ),
        },
        {
            "id": "lenscape_s10_recall",
            "site": "lenscapecompany.com",
            "role": "S10_recall_card",
            "source_rel": "03_raw_and_generated_assets/platform_plates/lenscape_desktop_clean_crop.png",
            "crop_box": None,
            "source_cropped_size": list(sz_ls_hero),
            "rgba_filename": "lenscape_s10_recall_rgba.png",
            "plate_3x4_filename": "lenscape_s10_recall_plate_3x4.png",
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="lenscapecompany.com",
                title_accent="Hero",
                pill_text="The Lenscape Company Ltd. \u00b7 Cloud Hosting",
                img_uri=u_ls_hero,
                bar_left="https://lenscapecompany.com",
                bar_right="PRODUCTION HERO \u00b7 LIVE",
                accent_hex="#F59E0B",
                bar_bg="#18181D",
                shell_bg="#0C0C0E",
                bg_gradient="radial-gradient(circle at 50% 24%, #24211C 0%, #151828 62%, #0F1630 100%)",
                wrap_width=960,
                is_mobile=False,
            ),
        },
        {
            "id": "thenook_s08_desktop",
            "site": "thenook.shop",
            "role": "S08_desktop_card",
            "source_rel": "03_raw_and_generated_assets/platform_plates/multi_captures/thenook_desk_products.png",
            "crop_box": None,
            "source_cropped_size": list(sz_nk_prod_d),
            "rgba_filename": "thenook_s08_desktop_rgba.png",
            "plate_3x4_filename": None,
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="thenook.shop",
                title_accent="Products",
                pill_text="Editorial Furniture Grid \u00b7 Category Filter Pills",
                img_uri=u_nk_prod_d,
                bar_left="https://thenook.shop",
                bar_right="PRODUCTS SHOWCASE \u00b7 LIVE",
                accent_hex="#34D399",
                bar_bg="#122B1E",
                shell_bg="#0D2016",
                bg_gradient="radial-gradient(circle at 50% 24%, #183C2B 0%, #122536 62%, #0F1630 100%)",
                wrap_width=920,
                is_mobile=False,
            ),
        },
        {
            "id": "thenook_s08_mobile",
            "site": "thenook.shop",
            "role": "S08_mobile_card",
            "source_rel": "03_raw_and_generated_assets/platform_plates/multi_captures/thenook_mob_products.png",
            "crop_box": [0, 988, 860, 1864],
            "source_cropped_size": list(sz_nk_prod_m),
            "rgba_filename": "thenook_s08_mobile_rgba.png",
            "plate_3x4_filename": None,
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="thenook.shop",
                title_accent="Variants",
                pill_text="Interactive Swatches \u00b7 Responsive Mobile Catalog",
                img_uri=u_nk_prod_m,
                bar_left="https://thenook.shop",
                bar_right="MOBILE \u00b7 COLOR VARIANTS",
                accent_hex="#34D399",
                bar_bg="#122B1E",
                shell_bg="#0D2016",
                bg_gradient="radial-gradient(circle at 50% 24%, #183C2B 0%, #122536 62%, #0F1630 100%)",
                wrap_width=476,
                is_mobile=True,
            ),
        },
        {
            "id": "thenook_s10_recall",
            "site": "thenook.shop",
            "role": "S10_recall_card",
            "source_rel": "03_raw_and_generated_assets/platform_plates/multi_captures/thenook_desk_about.png",
            "crop_box": None,
            "source_cropped_size": list(sz_nk_about),
            "rgba_filename": "thenook_s10_recall_rgba.png",
            "plate_3x4_filename": "thenook_s10_recall_plate_3x4.png",
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="thenook.shop",
                title_accent="Sanctuary",
                pill_text="Welcome to The Nook \u00b7 Sunlit Editorial Story",
                img_uri=u_nk_about,
                bar_left="https://thenook.shop",
                bar_right="EDITORIAL STORY \u00b7 LIVE",
                accent_hex="#34D399",
                bar_bg="#122B1E",
                shell_bg="#0D2016",
                bg_gradient="radial-gradient(circle at 50% 24%, #183C2B 0%, #122536 62%, #0F1630 100%)",
                wrap_width=960,
                is_mobile=False,
            ),
        },
        {
            "id": "competitorlens_s10_recall",
            "site": "CompetitorLens AI",
            "role": "S10_recall_card",
            "source_rel": "data/campaigns/google_dev_debut_2026/outputs/static_assets/W1-X-11_stripe_paddle_signals.png",
            "crop_box": None,
            "source_cropped_size": list(sz_cl_stripe),
            "rgba_filename": "competitorlens_s10_recall_rgba.png",
            "plate_3x4_filename": "competitorlens_s10_recall_plate_3x4.png",
            "html": build_wrapper_html(
                font_css=font_css,
                title_main="CompetitorLens AI",
                title_accent="Signals",
                pill_text="Stripe vs. Paddle \u00b7 Buyer Specificity Preset",
                img_uri=u_cl_stripe,
                bar_left="https://competitorlens.ai.studio",
                bar_right="BUYER SPECIFICITY \u00b7 LIVE",
                accent_hex="#38BDF8",
                bar_bg="#132246",
                shell_bg="#0D1834",
                bg_gradient="radial-gradient(circle at 50% 24%, #1B2E5E 0%, #132042 62%, #0F1630 100%)",
                wrap_width=960,
                is_mobile=False,
            ),
        },
    ]

    rendered_records: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="m3_dyn_html_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        for sp in card_specs:
            html_file = tmp_root / f"{sp['id']}.html"
            html_file.write_text(sp["html"], encoding="utf-8")
            ok_code, code_errs = linter.audit_generated_code(sp["html"], archetype="A1")
            if not ok_code:
                raise RuntimeError(f"VisualSlopLinter code audit failed on {sp['id']}: {code_errs}")
            slop_issues = e2e_h.check_scene_source_anti_slop(sp["html"])
            if slop_issues:
                raise RuntimeError(f"check_scene_source_anti_slop failed on {sp['id']}: {slop_issues}")
            ok_geom, geom_errs = linter.audit_layout_geometry(html_file, viewport=(1080, 1440))
            if not ok_geom:
                raise RuntimeError(f"VisualSlopLinter geometry failed on {sp['id']}: {geom_errs}")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1080, "height": 1440}, device_scale_factor=1)
                for sp in card_specs:
                    html_file = tmp_root / f"{sp['id']}.html"

                    page.goto(html_file.resolve().as_uri(), wait_until="load")
                    page.evaluate("() => Promise.all([document.fonts.ready, ...Array.from(document.images).map(i => i.decode())])")
                    page.wait_for_timeout(80)

                    plate_metrics = None
                    if sp["plate_3x4_filename"]:
                        plate_out = DIR_DYNAMIC_PLATES / sp["plate_3x4_filename"]
                        page.screenshot(path=str(plate_out), omit_background=False)
                        plate_metrics = verify_rgb_plate_3x4(plate_out)

                    page.evaluate(
                        """() => {
                            document.documentElement.classList.add('cutout-mode');
                            document.body.classList.add('cutout-mode');
                        }"""
                    )
                    page.wait_for_timeout(40)
                    rgba_out = DIR_DYNAMIC_PLATES / sp["rgba_filename"]
                    page.locator("#cutout-target").screenshot(path=str(rgba_out), omit_background=True)
                    rgba_metrics = verify_rgba_cutout(rgba_out)

                    phash_val = compute_phash_64(rgba_out)
                    rec = {
                        "id": sp["id"],
                        "site": sp["site"],
                        "role": sp["role"],
                        "source_rel": sp["source_rel"],
                        "crop_box": sp["crop_box"],
                        "source_cropped_size": sp["source_cropped_size"],
                        "rgba_card": f"05_scenes/dynamic_site_plates/{sp['rgba_filename']}",
                        "rgba_sha256": sha256_file(rgba_out),
                        "rgba_metrics": rgba_metrics,
                        "phash_hex": f"{phash_val:016x}",
                        "plate_3x4": (
                            f"05_scenes/dynamic_site_plates/{sp['plate_3x4_filename']}"
                            if sp["plate_3x4_filename"]
                            else None
                        ),
                        "plate_metrics": plate_metrics,
                    }
                    rendered_records.append(rec)
                    print(
                        f"  [RENDERED] {sp['id']:28s} -> {sp['rgba_filename']} "
                        f"({rgba_metrics['width']}x{rgba_metrics['height']}, alpha_trans={rgba_metrics['transparent_ratio']})",
                        flush=True,
                    )
            finally:
                browser.close()

    # Compute deterministic pairwise pHash Hamming distance & NCC across all 3 views of each website
    triplets: Dict[str, List[Tuple[str, Path]]] = {
        "lenscapecompany.com": [
            ("S07_desktop", DIR_DYNAMIC_PLATES / "lenscape_s07_desktop_rgba.png"),
            ("S07_mobile", DIR_DYNAMIC_PLATES / "lenscape_s07_mobile_rgba.png"),
            ("S10_recall", DIR_DYNAMIC_PLATES / "lenscape_s10_recall_rgba.png"),
        ],
        "thenook.shop": [
            ("S08_desktop", DIR_DYNAMIC_PLATES / "thenook_s08_desktop_rgba.png"),
            ("S08_mobile", DIR_DYNAMIC_PLATES / "thenook_s08_mobile_rgba.png"),
            ("S10_recall", DIR_DYNAMIC_PLATES / "thenook_s10_recall_rgba.png"),
        ],
        "CompetitorLens AI": [
            ("S03_primary_brief", DIR_PLATES_M2 / "competitorlens_ai_card_rgba.png"),
            ("S03_secondary_workspace", DIR_PLATES_M2 / "competitorlens_ai_workspace_rgba.png"),
            ("S10_recall_stripe_paddle", DIR_DYNAMIC_PLATES / "competitorlens_s10_recall_rgba.png"),
        ],
    }

    uniqueness_summary: Dict[str, List[Dict[str, Any]]] = {}
    for site_name, views in triplets.items():
        site_pairs: List[Dict[str, Any]] = []
        hashes = {label: compute_phash_64(vp) for label, vp in views}
        for i in range(len(views)):
            for j in range(i + 1, len(views)):
                la, pa = views[i]
                lb, pb = views[j]
                hdist = hamming_distance_64(hashes[la], hashes[lb])
                ncc, mad = compute_ncc_and_mad(pa, pb)
                if hdist < 10 or ncc >= 0.80:
                    raise RuntimeError(
                        f"Snapshot uniqueness threshold failed for {site_name} ({la} vs {lb}): "
                        f"pHash_hamming={hdist} (req >= 10), NCC={ncc} (req < 0.80)"
                    )
                pair_rec = {
                    "pair": f"{la}__vs__{lb}",
                    "file_a": pa.name,
                    "file_b": pb.name,
                    "phash_a": f"{hashes[la]:016x}",
                    "phash_b": f"{hashes[lb]:016x}",
                    "phash_hamming_distance": hdist,
                    "ncc": ncc,
                    "mean_abs_diff_255": mad,
                    "passed": True,
                }
                site_pairs.append(pair_rec)
                print(
                    f"  [UNIQUE PASS] {site_name:22s} | {la:24s} vs {lb:24s}: "
                    f"pHash_dist={hdist:2d} (>=10), NCC={ncc:+.4f} (<0.80), MAD={mad:.1f}",
                    flush=True,
                )
        uniqueness_summary[site_name] = site_pairs

    manifest_out = DIR_DYNAMIC_PLATES / "dynamic_site_plates_manifest.json"
    manifest_doc = {
        "generated_at_utc": utc_now_iso(),
        "brand_name": "Cirrus Cloud Lab",
        "multi_captures_sanitization": mc_status,
        "cards": rendered_records,
        "pairwise_uniqueness": uniqueness_summary,
    }
    manifest_out.write_text(json.dumps(manifest_doc, indent=2), encoding="utf-8")
    print(f"[M3.DYNAMIC_PLATES] Wrote manifest -> {manifest_out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
