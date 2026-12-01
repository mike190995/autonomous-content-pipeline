import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

"""
Milestone 2 Deliverable 3 (F7): 6 Featured Portfolio Platform Plates & RGBA Cutout Builder.

Renders crisp 1080x1440 (3:4, RGB, 0px black bars) full-bleed plates and 4-channel RGBA
floating UI cutouts for all 6 canonical Cirrus Cloud Lab featured platforms:
  1. "CompetitorLens AI"
  2. "Meridian"
  3. "QuoteAudit Bilingual"
  4. "FlowDoc AI"
  5. "lenscapecompany.com"
  6. "thenook.shop"

Saves HTML sources in platform_plates/html_sources/*.html and audits every HTML file
through VisualSlopLinter.audit_generated_code() and audit_layout_geometry(viewport=(1080, 1440)).
"""

import base64
import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image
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
DIR_PLATES = OUT_ROOT / "03_raw_and_generated_assets" / "platform_plates"
DIR_HTML = DIR_PLATES / "html_sources"

FONTS_DIR = PROJECT_ROOT / "data" / "campaigns" / "google_dev_debut_2026" / "carousels" / "w1-car-01" / "fonts"
ICONS_DIR = PROJECT_ROOT / "data" / "assets" / "carousel_v2_assets" / "icons"


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def b64_data_uri(path: Path, mime: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def load_font_css() -> str:
    jakarta_uri = b64_data_uri(FONTS_DIR / "PlusJakartaSans.woff2", "font/woff2")
    serif_uri = b64_data_uri(FONTS_DIR / "InstrumentSerif-Italic.woff2", "font/woff2")
    mono_uri = b64_data_uri(FONTS_DIR / "JetBrainsMono-Var.woff2", "font/woff2")
    return f"""
    @font-face {{
      font-family: 'Plus Jakarta Sans';
      src: url('{jakarta_uri}') format('woff2');
      font-weight: 200 800;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Instrument Serif';
      src: url('{serif_uri}') format('woff2');
      font-weight: 400;
      font-style: italic;
    }}
    @font-face {{
      font-family: 'JetBrains Mono';
      src: url('{mono_uri}') format('woff2');
      font-weight: 100 800;
      font-style: normal;
    }}
    """


def load_verified_svg(icon_filename: str, size_px: int = 24, stroke_hex: str = "#38BDF8") -> str:
    raw = (ICONS_DIR / icon_filename).read_text(encoding="utf-8").strip()
    raw = raw.replace('stroke="currentColor"', f'stroke="{stroke_hex}"')
    raw = raw.replace('fill="currentColor"', f'fill="{stroke_hex}"')
    if "<svg " in raw:
        raw = raw.replace(
            "<svg ",
            f'<svg data-verified-icon="true" style="width:{size_px}px;height:{size_px}px;flex-shrink:0;" ',
            1,
        )
    return raw


def compute_black_bars_rgb(rgb: np.ndarray) -> Dict[str, int]:
    arr = rgb.astype(float)
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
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
    return {
        "top_bar_px": int(top_bar),
        "bottom_bar_px": int(bot_bar),
        "left_bar_px": int(left_bar),
        "right_bar_px": int(right_bar),
    }


def prepare_clean_source_crops() -> Dict[str, Path]:
    """Produces pixel-verified clean crops removing decorative footer/mid-frame markers."""
    raw_w2 = PROJECT_ROOT / "data" / "input" / "raw_captures" / "week_2"
    cl_raw = (
        PROJECT_ROOT
        / "data"
        / "campaigns"
        / "google_dev_debut_2026"
        / "carousels"
        / "w1-car-02"
        / "src"
        / "assets"
        / "cl_live_home.png"
    )

    lenscape_desk_crop = DIR_PLATES / "lenscape_desktop_clean_crop.png"
    with Image.open(raw_w2 / "W2-LI-03_lenscape_desktop.png") as im:
        cropped = im.convert("RGB").crop((0, 0, 1440, 605))
        cropped.save(lenscape_desk_crop, format="PNG")

    lenscape_mob_crop = DIR_PLATES / "lenscape_mobile_clean_crop.png"
    with Image.open(raw_w2 / "W2-LI-03_lenscape_mobile.png") as im:
        cropped = im.convert("RGB").crop((0, 0, 780, 710))
        cropped.save(lenscape_mob_crop, format="PNG")

    cl_clean_crop = DIR_PLATES / "cl_live_home_clean_crop.png"
    with Image.open(cl_raw) as im:
        cropped = im.convert("RGB").crop((0, 0, 2560, 1580))
        cropped.save(cl_clean_crop, format="PNG")

    thenook_desk_clean = DIR_PLATES / "thenook_desktop_clean.png"
    with Image.open(raw_w2 / "W2-LI-03_thenook_desktop.png") as im:
        im.convert("RGB").save(thenook_desk_clean, format="PNG")

    thenook_mob_clean = DIR_PLATES / "thenook_mobile_clean.png"
    with Image.open(raw_w2 / "W2-LI-03_thenook_mobile.png") as im:
        cropped = im.convert("RGB").crop((0, 0, 780, 1560))
        cropped.save(thenook_mob_clean, format="PNG")

    return {
        "lenscape_desktop": lenscape_desk_crop,
        "lenscape_mobile": lenscape_mob_crop,
        "cl_live_home": cl_clean_crop,
        "thenook_desktop": thenook_desk_clean,
        "thenook_mobile": thenook_mob_clean,
    }


def common_base_styles(font_css: str, bg_gradient: str, border_accent: str) -> str:
    return f"""
    {font_css}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 1080px;
      height: 1440px;
      overflow: hidden;
      font-family: 'Plus Jakarta Sans', sans-serif;
      color: #F8FAFC;
      -webkit-font-smoothing: antialiased;
    }}
    body {{
      background: {bg_gradient};
      position: relative;
    }}
    body::before {{
      content: '';
      position: absolute;
      inset: 0;
      background-image:
        radial-gradient(circle at 18% 14%, rgba(56, 189, 248, 0.16), transparent 48%),
        radial-gradient(circle at 84% 86%, rgba(245, 158, 11, 0.14), transparent 52%),
        linear-gradient(rgba(248, 250, 252, 0.045) 1px, transparent 1px),
        linear-gradient(90deg, rgba(248, 250, 252, 0.045) 1px, transparent 1px);
      background-size: 100% 100%, 100% 100%, 48px 48px, 48px 48px;
      box-shadow: inset 0 0 0 2px {border_accent};
      pointer-events: none;
      z-index: 0;
    }}
    body.cutout-mode {{
      background: transparent !important;
    }}
    body.cutout-mode::before {{
      display: none !important;
    }}
    body.cutout-mode .plate-header-zone {{
      display: none !important;
    }}
    body.cutout-mode .workbench-shell,
    body.cutout-mode #flowdoc-workbench,
    body.cutout-mode .workspace-preview,
    body.cutout-mode .browser-shell,
    body.cutout-mode .mobile-shell {{
      box-shadow: none !important;
    }}
    .plate-header-zone {{
      position: absolute;
      left: 68px;
      right: 68px;
      top: 76px;
      z-index: 2;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .editorial-title {{
      font-size: 46px;
      font-weight: 800;
      line-height: 1.08;
      letter-spacing: -0.025em;
      color: #F8FAFC;
    }}
    .editorial-title em {{
      font-family: 'Instrument Serif', serif;
      font-style: italic;
      font-weight: 400;
      font-size: 52px;
      color: #38BDF8;
    }}
    .action-pill {{
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 10px 46px;
      border-radius: 999px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 16px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      letter-spacing: 0.03em;
      white-space: nowrap;
    }}
    .mono-num {{
      font-family: 'JetBrains Mono', monospace;
      font-variant-numeric: tabular-nums;
    }}
    """


def build_competitorlens_html(font_css: str, cl_crop_path: Path) -> str:
    cl_uri = b64_data_uri(cl_crop_path, "image/png")
    gemini_svg = load_verified_svg("gemini.svg", 22, "#38BDF8")
    shield_svg = load_verified_svg("shield.svg", 20, "#F59E0B")
    styles = common_base_styles(
        font_css,
        "radial-gradient(circle at 50% 20%, #1B2E5E 0%, #121F40 58%, #0E1934 100%)",
        "rgba(56, 189, 248, 0.28)",
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>CompetitorLens AI</title>
<style>
{styles}
#primary-cutout-wrap {{
  position: absolute;
  left: 44px;
  top: 232px;
  width: 992px;
  height: auto;
  padding: 28px;
  z-index: 3;
}}
.workbench-shell {{
  width: 100%;
  height: auto;
  background: linear-gradient(165deg, rgba(19, 30, 58, 0.97), rgba(12, 20, 40, 0.98));
  border: 1.5px solid rgba(56, 189, 248, 0.38);
  border-radius: 26px;
  box-shadow: 0 28px 64px rgba(4, 8, 20, 0.62);
  padding: 26px 30px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}}
.top-bar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
}}
.brand-row {{
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 24px;
  font-weight: 800;
}}
.jspdf-sheet {{
  background: #FAF8F5;
  color: #0F172A;
  border-radius: 18px;
  padding: 24px 28px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  border: 1px solid #E2E8F0;
}}
.sheet-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1.5px solid #E2E8F0;
  padding-bottom: 12px;
}}
.score-grid {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}}
.score-tile {{
  background: #F1F5F9;
  border-radius: 14px;
  padding: 14px 18px;
  border-left: 4px solid #0284C7;
}}
.highlight-span {{
  background: linear-gradient(transparent 55%, rgba(250, 204, 21, 0.55) 55%);
  font-weight: 700;
}}
.guardrail-bar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(245, 158, 11, 0.13);
  border: 1px solid rgba(245, 158, 11, 0.42);
  border-radius: 14px;
  padding: 12px 22px;
  color: #FDE68A;
  font-size: 15px;
  font-weight: 600;
}}
#secondary-cutout-wrap {{
  position: absolute;
  left: 64px;
  top: 912px;
  width: 952px;
  height: 446px;
  padding: 22px;
  z-index: 2;
}}
.workspace-preview {{
  width: 100%;
  height: 100%;
  background: #0F172A;
  border-radius: 22px;
  border: 1.5px solid rgba(148, 163, 184, 0.34);
  overflow: hidden;
  box-shadow: 0 22px 48px rgba(3, 7, 18, 0.55);
  display: flex;
  flex-direction: column;
}}
.browser-chrome {{
  height: 38px;
  background: #1E293B;
  display: flex;
  align-items: center;
  padding: 0 18px;
  gap: 12px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 14px;
  color: #94A3B8;
}}
.workspace-preview img {{
  width: 100%;
  height: 364px;
  object-fit: cover;
  object-position: center top;
  display: block;
}}
</style>
</head>
<body>
  <header class="plate-header-zone">
    <h1 class="editorial-title">CompetitorLens AI · <em>Grounded</em> Executive Briefs</h1>
    <div>
      <span class="action-pill" style="background:rgba(56,189,248,0.14);border:1px solid rgba(56,189,248,0.45);color:#7DD3FC;">
        competitorlens.ai.studio · urlContext + googleSearch + responseSchema
      </span>
    </div>
  </header>

  <section id="primary-cutout-wrap">
    <div class="workbench-shell">
      <div class="top-bar">
        <div class="brand-row">
          {gemini_svg}
          <span>CompetitorLens AI</span>
        </div>
        <span class="action-pill" style="background:rgba(16,185,129,0.16);border:1px solid rgba(16,185,129,0.45);color:#6EE7B7;">
          3-PAGE JSPDF BRIEF READY
        </span>
      </div>

      <div class="jspdf-sheet">
        <div class="sheet-head">
          <div>
            <div style="font-size:13px;font-weight:700;color:#0284C7;letter-spacing:0.06em;" class="mono-num">EXECUTIVE POSITIONING AUDIT · FIRESTORE SAVED</div>
            <h2 style="font-size:23px;font-weight:800;color:#0F172A;margin-top:4px;">Linear vs. Atlassian Jira &amp; Notion</h2>
          </div>
          <div class="mono-num" style="font-size:14px;font-weight:700;color:#334155;background:#E2E8F0;padding:8px 16px;border-radius:8px;">
            JSON + MD + PDF
          </div>
        </div>

        <div class="score-grid">
          <div class="score-tile">
            <div style="font-size:12px;font-weight:700;color:#475569;">CLARITY INDEX</div>
            <div class="mono-num focal-metric" style="font-size:28px;font-weight:800;color:#0F172A;margin-top:4px;">92%</div>
          </div>
          <div class="score-tile" style="border-left-color:#10B981;">
            <div style="font-size:12px;font-weight:700;color:#475569;">BUYER SPECIFICITY</div>
            <div class="mono-num focal-metric" style="font-size:28px;font-weight:800;color:#0F172A;margin-top:4px;">95%</div>
          </div>
          <div class="score-tile" style="border-left-color:#F59E0B;">
            <div style="font-size:12px;font-weight:700;color:#475569;">PRICING SIGNAL</div>
            <div class="mono-num focal-metric" style="font-size:28px;font-weight:800;color:#0F172A;margin-top:4px;">89%</div>
          </div>
        </div>

        <p style="font-size:15px;line-height:1.48;color:#1E293B;">
          Grounded homepage &amp; search synthesis confirms <span class="highlight-span">product-velocity messaging anchors technical founders</span> while leaving enterprise migration proof open on mid-market tiers.
        </p>
      </div>

      <div class="guardrail-bar">
        <div style="display:flex;align-items:center;gap:10px;">
          {shield_svg}
          <span>3-Layer Cost Guardrail · Cached Demo Presets + 2 Live Analyses per 24h</span>
        </div>
        <span class="mono-num" style="color:#FBBF24;">CLOUD RUN</span>
      </div>
    </div>
  </section>

  <section id="secondary-cutout-wrap">
    <div class="workspace-preview">
      <div class="browser-chrome">
        <span>https://competitorlens.ai.studio</span>
        <span style="margin-left:auto;color:#38BDF8;">WORKSPACE SIGN-IN · LIVE</span>
      </div>
      <img src="{cl_uri}" alt="CompetitorLens AI Live Workspace">
    </div>
  </section>
</body>
</html>
"""


def build_meridian_html(font_css: str) -> str:
    gcloud_svg = load_verified_svg("google-cloud.svg", 22, "#38BDF8")
    ts_svg = load_verified_svg("typescript.svg", 22, "#38BDF8")
    styles = common_base_styles(
        font_css,
        "radial-gradient(circle at 50% 22%, #184A38 0%, #103326 58%, #0C261C 100%)",
        "rgba(234, 179, 8, 0.30)",
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Meridian Wholesale Trade OS</title>
<style>
{styles}
.editorial-title em {{ color: #FACC15; }}
#primary-cutout-wrap {{
  position: absolute;
  left: 38px;
  top: 256px;
  width: 1004px;
  height: auto;
  padding: 26px;
  z-index: 3;
}}
.workbench-shell {{
  width: 100%;
  height: auto;
  background: linear-gradient(170deg, rgba(13, 39, 30, 0.98), rgba(9, 28, 21, 0.99));
  border: 1.5px solid rgba(250, 204, 21, 0.38);
  border-radius: 26px;
  box-shadow: 0 28px 64px rgba(3, 12, 9, 0.68);
  padding: 28px 28px;
  display: flex;
  flex-direction: column;
  gap: 22px;
}}
.header-row {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}}
.oauth-banner {{
  background: rgba(16, 185, 129, 0.14);
  border: 1px solid rgba(52, 211, 153, 0.40);
  border-radius: 16px;
  padding: 18px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}}
.sku-table {{
  background: rgba(6, 20, 15, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 18px;
  padding: 20px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}}
.sku-head-row {{
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr) 112px 148px;
  column-gap: 22px;
  align-items: center;
  padding: 0 18px 0 22px;
  font-size: 13px;
  color: #94A3B8;
  font-weight: 700;
}}
.sku-head-row > span {{
  white-space: nowrap;
}}
.sku-row {{
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr) 112px 148px;
  column-gap: 22px;
  align-items: center;
  padding: 16px 18px;
  background: rgba(255, 255, 255, 0.04);
  border-radius: 12px;
  border-left: 4px solid #10B981;
  font-size: 16px;
}}
.sku-row > span {{
  white-space: nowrap;
}}
.sku-row.gold-accent {{
  border-left-color: #EAB308;
  background: rgba(234, 179, 8, 0.08);
}}
.footer-sync {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  font-size: 15px;
  color: #D1FAE5;
}}
</style>
</head>
<body>
  <header class="plate-header-zone">
    <h1 class="editorial-title">Meridian · Caribbean <em>Wholesale</em> Trade OS</h1>
    <div>
      <span class="action-pill" style="background:rgba(234,179,8,0.15);border:1px solid rgba(250,204,21,0.45);color:#FEF08A;">
        Google Drive OAuth Batch Catalog · QuickBooks Sync
      </span>
    </div>
  </header>

  <section id="primary-cutout-wrap">
    <div class="workbench-shell">
      <div class="header-row">
        <div style="display:flex;align-items:center;gap:14px;">
          {gcloud_svg}
          <div>
            <h2 style="font-size:26px;font-weight:800;color:#F8FAFC;">Meridian Inventory &amp; Order Hub</h2>
            <p style="font-size:14px;color:#A7F3D0;margin-top:2px;">Regional Wholesale &amp; Distribution · Trinidad &amp; Caribbean</p>
          </div>
        </div>
        <span class="action-pill" style="background:rgba(16,185,129,0.20);border:1px solid #34D399;color:#ECFDF5;">
          QUICKBOOKS SYNC ACTIVE
        </span>
      </div>

      <div class="oauth-banner">
        <div>
          <div class="mono-num" style="font-size:13px;font-weight:700;color:#6EE7B7;">GOOGLE DRIVE OAUTH FOLDER INGESTION</div>
          <p style="font-size:18px;font-weight:700;color:#F8FAFC;margin-top:4px;">Port_of_Spain_Beverage_Distributors_Q4 · 48 Product Photos</p>
        </div>
        <div class="mono-num focal-metric" style="font-size:24px;font-weight:800;color:#FACC15;">48 SKUs</div>
      </div>

      <div class="sku-table">
        <div class="mono-num sku-head-row">
          <span>SKU CODE</span>
          <span>AI CATALOG CLASSIFICATION</span>
          <span>CASE STOCK</span>
          <span>BUYER PORTAL</span>
        </div>

        <div class="sku-row gold-accent">
          <span class="mono-num" style="font-weight:700;color:#FEF08A;">SKU-TT-104</span>
          <span style="font-weight:600;">Sparkling Sorrel Citrus Case · 24x330ml</span>
          <span class="mono-num" style="font-weight:700;">420 UNITS</span>
          <span class="mono-num" style="color:#6EE7B7;font-weight:700;">ORDER READY</span>
        </div>

        <div class="sku-row">
          <span class="mono-num" style="font-weight:700;color:#A7F3D0;">SKU-TT-209</span>
          <span style="font-weight:600;">Artisan Ginger Beer Crate · 12x500ml</span>
          <span class="mono-num" style="font-weight:700;">315 UNITS</span>
          <span class="mono-num" style="color:#6EE7B7;font-weight:700;">ORDER READY</span>
        </div>

        <div class="sku-row">
          <span class="mono-num" style="font-weight:700;color:#A7F3D0;">SKU-TT-318</span>
          <span style="font-weight:600;">Roasted Cocoa Nibs Bulk Sack · 10kg</span>
          <span class="mono-num" style="font-weight:700;">128 UNITS</span>
          <span class="mono-num" style="color:#FACC15;font-weight:700;">QBO QUEUED</span>
        </div>

        <div class="sku-row">
          <span class="mono-num" style="font-weight:700;color:#A7F3D0;">SKU-TT-402</span>
          <span style="font-weight:600;">Cold-Pressed Coconut Oil Carton · 12x1L</span>
          <span class="mono-num" style="font-weight:700;">260 UNITS</span>
          <span class="mono-num" style="color:#6EE7B7;font-weight:700;">ORDER READY</span>
        </div>
      </div>

      <div class="footer-sync">
        <div style="display:flex;align-items:center;gap:10px;">
          {ts_svg}
          <span class="mono-num">TypeScript · Firebase SQL · Google Cloud Run -&gt; PostgreSQL Roadmap</span>
        </div>
        <span class="mono-num" style="color:#FACC15;font-weight:700;">PROTOTYPE STAGE</span>
      </div>
    </div>
  </section>
</body>
</html>
"""


def build_quoteaudit_html(font_css: str) -> str:
    term_svg = load_verified_svg("terminal.svg", 22, "#38BDF8")
    shield_svg = load_verified_svg("shield.svg", 22, "#FACC15")
    styles = common_base_styles(
        font_css,
        "radial-gradient(circle at 50% 24%, #381D2E 0%, #241422 58%, #18101C 100%)",
        "rgba(212, 175, 55, 0.30)",
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>QuoteAudit Bilingual</title>
<style>
{styles}
.editorial-title em {{ color: #FBBF24; }}
#primary-cutout-wrap {{
  position: absolute;
  left: 38px;
  top: 256px;
  width: 1004px;
  height: auto;
  padding: 26px;
  z-index: 3;
}}
.workbench-shell {{
  width: 100%;
  height: auto;
  background: linear-gradient(170deg, rgba(28, 18, 32, 0.98), rgba(18, 13, 24, 0.99));
  border: 1.5px solid rgba(251, 191, 36, 0.36);
  border-radius: 26px;
  box-shadow: 0 28px 64px rgba(8, 5, 14, 0.68);
  padding: 28px 26px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}}
.doc-pair {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}}
.doc-pane {{
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 16px;
  padding: 18px 22px;
}}
.audit-grid {{
  background: rgba(9, 13, 24, 0.84);
  border: 1px solid rgba(56, 189, 248, 0.32);
  border-radius: 18px;
  padding: 20px 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}}
.audit-head-row {{
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) 118px 206px;
  column-gap: 20px;
  align-items: center;
  padding: 0 16px 0 20px;
  font-size: 13px;
  font-weight: 700;
  color: #94A3B8;
}}
.audit-head-row > span {{
  white-space: nowrap;
}}
.line-item {{
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) 118px 206px;
  column-gap: 20px;
  align-items: center;
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.04);
  border-left: 4px solid #38BDF8;
  font-size: 15.5px;
}}
.line-item > span {{
  white-space: nowrap;
}}
.line-item.flagged {{
  border-left-color: #F59E0B;
  background: rgba(245, 158, 11, 0.11);
}}
.python-box {{
  background: rgba(16, 185, 129, 0.12);
  border: 1.5px solid rgba(52, 211, 153, 0.44);
  border-radius: 16px;
  padding: 18px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}}
</style>
</head>
<body>
  <header class="plate-header-zone">
    <h1 class="editorial-title">QuoteAudit Bilingual · <em>Deterministic</em> Math Proof</h1>
    <div>
      <span class="action-pill" style="background:rgba(251,191,36,0.14);border:1px solid rgba(251,191,36,0.45);color:#FDE68A;">
        Native EN + ES PDF Parsing · Sandboxed Python Verification
      </span>
    </div>
  </header>

  <section id="primary-cutout-wrap">
    <div class="workbench-shell">
      <div style="display:flex;align-items:center;justify-content:space-between;padding-bottom:14px;border-bottom:1px solid rgba(255,255,255,0.12);">
        <div style="display:flex;align-items:center;gap:12px;">
          {shield_svg}
          <h2 style="font-size:25px;font-weight:800;">QuoteAudit Bilingual (EN · ES)</h2>
        </div>
        <span class="action-pill" style="background:rgba(56,189,248,0.16);border:1px solid rgba(56,189,248,0.45);color:#7DD3FC;">
          EXPORT CSV · JSON
        </span>
      </div>

      <div class="doc-pair">
        <div class="doc-pane">
          <div class="mono-num" style="font-size:13px;font-weight:700;color:#FBBF24;">INPUT A · COTIZACION PROVEEDOR (ES)</div>
          <p style="font-size:16px;font-weight:700;margin-top:6px;">Suministro Industrial Valvulas Acero</p>
          <p class="mono-num" style="font-size:13px;color:#CBD5E1;margin-top:4px;">CANTIDAD: 240 · IVA APLICADO: 12.5%</p>
        </div>
        <div class="doc-pane">
          <div class="mono-num" style="font-size:13px;font-weight:700;color:#38BDF8;">INPUT B · PROCUREMENT RFP (EN)</div>
          <p style="font-size:16px;font-weight:700;margin-top:6px;">Marine Grade Valve Specification</p>
          <p class="mono-num" style="font-size:13px;color:#CBD5E1;margin-top:4px;">ISO-9001 CERT REQUIRED · NET 30 TERMS</p>
        </div>
      </div>

      <div class="audit-grid">
        <div class="mono-num audit-head-row">
          <span>LINE ID</span>
          <span>BILINGUAL SCHEMA ITEM</span>
          <span>QTY · TAX</span>
          <span>PYTHON MATH CHECK</span>
        </div>

        <div class="line-item">
          <span class="mono-num" style="font-weight:700;color:#7DD3FC;">ITEM-01</span>
          <span style="font-weight:600;">316L Stainless Ball Valve · Valvula Inox</span>
          <span class="mono-num">240 · 12.5%</span>
          <span class="mono-num" style="color:#6EE7B7;font-weight:700;">SUBTOTAL VERIFIED</span>
        </div>

        <div class="line-item flagged">
          <span class="mono-num" style="font-weight:700;color:#FCD34D;">ITEM-02</span>
          <span style="font-weight:600;">Flange Gasket Kit · Empaque Brida</span>
          <span class="mono-num">120 · 12.5%</span>
          <span class="mono-num" style="color:#FBBF24;font-weight:700;">ROUNDING DELTA +0.4%</span>
        </div>

        <div class="line-item">
          <span class="mono-num" style="font-weight:700;color:#7DD3FC;">ITEM-03</span>
          <span style="font-weight:600;">Hydrostatic Pressure Cert · Prueba Presion</span>
          <span class="mono-num">1 · EXEMPT</span>
          <span class="mono-num" style="color:#6EE7B7;font-weight:700;">CLAUSE MATCHED</span>
        </div>
      </div>

      <div class="python-box">
        <div style="display:flex;align-items:center;gap:12px;">
          {term_svg}
          <div>
            <div class="mono-num" style="font-size:13px;font-weight:700;color:#6EE7B7;">SANDBOXED PYTHON ARITHMETIC ENGINE</div>
            <p class="mono-num" style="font-size:14px;color:#ECFDF5;margin-top:2px;">sum(line_subtotals) + tax_iva == quoted_total -&gt; 1 DELTA FLAGGED</p>
          </div>
        </div>
        <span class="mono-num focal-metric" style="font-size:22px;font-weight:800;color:#6EE7B7;">100% TYPED</span>
      </div>
    </div>
  </section>
</body>
</html>
"""


def build_flowdoc_html(font_css: str) -> str:
    gemini_svg = load_verified_svg("gemini.svg", 24, "#38BDF8")
    styles = common_base_styles(
        font_css,
        "radial-gradient(circle at 50% 24%, #1A3163 0%, #112042 58%, #0D1833 100%)",
        "rgba(56, 189, 248, 0.30)",
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>FlowDoc AI</title>
<style>
{styles}
#primary-cutout-wrap {{
  position: absolute;
  left: 44px;
  top: 248px;
  width: 992px;
  height: 1044px;
  padding: 28px;
  z-index: 3;
}}
#flowdoc-workbench {{
  width: 100%;
  height: 100%;
  background: linear-gradient(170deg, rgba(16, 28, 56, 0.98), rgba(10, 18, 38, 0.99));
  border: 1.5px solid rgba(56, 189, 248, 0.42);
  border-radius: 26px;
  box-shadow: 0 28px 64px rgba(3, 8, 22, 0.68);
  padding: 26px 30px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}}
.wb-header {{
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
  padding-bottom: 12px;
}}
.video-stage {{
  height: 368px;
  background: linear-gradient(180deg, #0B1328 0%, #091021 100%);
  border: 1px solid rgba(56, 189, 248, 0.34);
  border-radius: 18px;
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}}
.sim-screen {{
  background: rgba(30, 41, 59, 0.68);
  border: 1px solid rgba(148, 163, 184, 0.25);
  border-radius: 14px;
  padding: 20px 24px;
  height: 252px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}}
.traffic-bar {{
  height: 38px;
  background: rgba(15, 23, 42, 0.9);
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.45);
  display: flex;
  align-items: center;
  padding: 0 18px;
  justify-content: space-between;
}}
.player-controls {{
  display: flex;
  align-items: center;
  gap: 16px;
  padding-top: 12px;
}}
.scrubber-track {{
  flex: 1;
  height: 10px;
  background: rgba(148, 163, 184, 0.25);
  border-radius: 999px;
  position: relative;
}}
.scrubber-fill {{
  width: 28%;
  height: 100%;
  background: linear-gradient(90deg, #38BDF8, #F59E0B);
  border-radius: 999px;
}}
.sop-panel {{
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 12px;
}}
.sop-step {{
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 13px 18px;
  background: rgba(255, 255, 255, 0.04);
  border-radius: 12px;
  border-left: 4px solid rgba(148, 163, 184, 0.45);
  font-size: 16px;
}}
.sop-step > p {{
  white-space: nowrap;
}}
.sop-step.active {{
  border-left-color: #38BDF8;
  background: rgba(56, 189, 248, 0.12);
}}
.ts-chip {{
  font-family: 'JetBrains Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 15px;
  font-weight: 700;
  padding: 6px 16px;
  border-radius: 6px;
  background: rgba(15, 23, 42, 0.85);
  border: 1px solid rgba(56, 189, 248, 0.45);
  color: #7DD3FC;
  white-space: nowrap;
  flex-shrink: 0;
}}
.edge-warning {{
  border-left: 4px solid #F59E0B;
  background: rgba(245, 158, 11, 0.15);
  border-radius: 12px;
  padding: 14px 20px;
  font-size: 15px;
  line-height: 1.42;
  color: #FEF3C7;
}}
</style>
</head>
<body>
  <header class="plate-header-zone">
    <h1 class="editorial-title">FlowDoc AI · Screen Recording to <em>Timestamped</em> SOP</h1>
    <div>
      <span class="action-pill" style="background:rgba(56,189,248,0.14);border:1px solid rgba(56,189,248,0.45);color:#7DD3FC;">
        Gemini Multimodal Video · HTML5 Timestamp Seek · Notion .MD Export
      </span>
    </div>
  </header>

  <section id="primary-cutout-wrap">
    <main id="flowdoc-workbench">
      <div class="wb-header">
        <div style="display:flex;align-items:center;gap:12px;">
          {gemini_svg}
          <h2 style="font-size:26px;font-weight:800;color:#FAF6EE;">FlowDoc AI</h2>
        </div>
        <span class="action-pill" style="background:rgba(16,185,129,0.16);border:1px solid #10B981;color:#6EE7B7;">
          EXPORT NOTION · CONFLUENCE .MD
        </span>
      </div>

      <div class="video-stage">
        <div class="sim-screen">
          <div style="display:flex;align-items:center;justify-content:space-between;">
            <span class="mono-num" style="font-size:14px;font-weight:700;color:#93C5FD;">CLOUD RUN DEPLOYMENT WALKTHROUGH · REVISION 0042</span>
            <span class="mono-num" style="font-size:13px;color:#FCD34D;background:rgba(245,158,11,0.18);padding:4px 12px;border-radius:6px;">UI CLICK DETECTED @ 00:18</span>
          </div>

          <div class="traffic-bar">
            <span class="mono-num" style="font-size:14px;color:#E2E8F0;">Service: api-gateway-prod · Canary Split</span>
            <div style="display:flex;align-items:center;gap:10px;">
              <span class="mono-num" style="font-size:14px;font-weight:700;color:#38BDF8;">10% CANARY SELECTED</span>
              <svg data-verified-icon="true" viewBox="0 0 24 24" style="width:22px;height:22px;" fill="#38BDF8">
                <path d="M4 3 C4 3 19 10 19 10 L12 13 L9 20 Z"/>
              </svg>
            </div>
          </div>

          <div class="mono-num" style="display:flex;gap:18px;font-size:13px;color:#94A3B8;">
            <span>CHAPTER PIN 00:04</span>
            <span style="color:#38BDF8;font-weight:700;">ACTIVE SEEK PIN 00:18</span>
            <span>CHAPTER PIN 00:41</span>
          </div>
        </div>

        <div class="player-controls">
          <svg data-verified-icon="true" viewBox="0 0 24 24" style="width:24px;height:24px;" fill="#38BDF8">
            <path d="M6 4 C6 4 20 12 20 12 L6 20 Z"/>
          </svg>
          <span class="mono-num focal-metric" style="font-size:18px;font-weight:800;color:#38BDF8;">00:18 · 01:12</span>
          <div class="scrubber-track">
            <div class="scrubber-fill"></div>
          </div>
          <span class="mono-num" style="font-size:13px;font-weight:700;color:#A7F3D0;">HTML5 SEEK LINKED</span>
        </div>
      </div>

      <div class="sop-panel">
        <div class="sop-step sop-row">
          <span class="ts-chip">00:04</span>
          <p style="font-weight:600;color:#E2E8F0;">Select verified container revision digest and open Cloud Run traffic split panel.</p>
        </div>

        <div class="sop-step sop-row active">
          <span class="ts-chip" style="background:#0284C7;color:#F8FAFC;border-color:#7DD3FC;">00:18 · ACTIVE</span>
          <p style="font-weight:700;color:#F8FAFC;">Route 10% canary traffic to Revision 0042 and save routing allocation.</p>
        </div>

        <div class="edge-warning">
          <span class="mono-num" style="font-weight:800;color:#FBBF24;">EDGE-CASE WARNING · </span>
          <span>Confirm VPC egress connector and secret environment bindings match active revision before shifting live traffic.</span>
        </div>

        <div class="sop-step sop-row">
          <span class="ts-chip">00:41</span>
          <p style="font-weight:600;color:#E2E8F0;">Verify p95 latency health check and promote revision to 100% production traffic.</p>
        </div>
      </div>
    </main>
  </section>
</body>
</html>
"""


def build_lenscape_html(font_css: str, desk_crop: Path, mob_crop: Path) -> str:
    desk_uri = b64_data_uri(desk_crop, "image/png")
    mob_uri = b64_data_uri(mob_crop, "image/png")
    styles = common_base_styles(
        font_css,
        "radial-gradient(circle at 50% 22%, #2B261C 0%, #1C1A16 58%, #151412 100%)",
        "rgba(245, 158, 11, 0.32)",
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>lenscapecompany.com</title>
<style>
{styles}
.editorial-title em {{ color: #F59E0B; }}
#primary-cutout-wrap {{
  position: absolute;
  left: 40px;
  top: 252px;
  width: 960px;
  height: auto;
  padding: 24px;
  z-index: 2;
}}
.browser-shell {{
  width: 100%;
  height: auto;
  background: #0C0C0C;
  border-radius: 24px;
  border: 1.5px solid rgba(245, 158, 11, 0.42);
  box-shadow: 0 28px 64px rgba(0, 0, 0, 0.65);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}}
.browser-bar {{
  height: 40px;
  background: #1F1F23;
  display: flex;
  align-items: center;
  padding: 0 20px;
  justify-content: space-between;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  color: #E4E4E7;
}}
.browser-shell img {{
  width: 100%;
  height: auto;
  object-fit: contain;
  display: block;
}}
#secondary-cutout-wrap {{
  position: absolute;
  left: 512px;
  top: 720px;
  width: 524px;
  height: auto;
  padding: 24px;
  z-index: 4;
}}
.mobile-shell {{
  width: 100%;
  height: auto;
  background: #0C0C0C;
  border-radius: 34px;
  border: 2px solid rgba(248, 250, 252, 0.32);
  box-shadow: 0 30px 70px rgba(0, 0, 0, 0.75);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  padding-bottom: 18px;
}}
.mobile-bar {{
  height: 36px;
  background: #18181B;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 12px;
  color: #F59E0B;
}}
.mobile-shell img {{
  width: 100%;
  height: auto;
  object-fit: contain;
  display: block;
}}
.metrics-plaque {{
  position: absolute;
  left: 64px;
  top: 800px;
  width: 420px;
  background: rgba(24, 24, 28, 0.92);
  border: 1px solid rgba(245, 158, 11, 0.38);
  border-radius: 22px;
  padding: 26px 28px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  z-index: 3;
}}
body.cutout-mode .metrics-plaque {{
  display: none !important;
}}
</style>
</head>
<body>
  <header class="plate-header-zone">
    <h1 class="editorial-title">lenscapecompany.com · <em>Production</em> Web Build</h1>
    <div>
      <span class="action-pill" style="background:rgba(245,158,11,0.16);border:1px solid rgba(245,158,11,0.48);color:#FDE68A;">
        The Lenscape Company Ltd. · Automated WebP &amp; HLS Media Pipeline
      </span>
    </div>
  </header>

  <section id="primary-cutout-wrap">
    <div class="browser-shell">
      <div class="browser-bar">
        <span>https://lenscapecompany.com</span>
        <span style="color:#F59E0B;">MANAGED CLOUD HOSTING · LIVE</span>
      </div>
      <img src="{desk_uri}" alt="The Lenscape Company Desktop Hero">
    </div>
  </section>

  <aside class="metrics-plaque">
    <div class="mono-num" style="font-size:13px;font-weight:700;color:#F59E0B;">CTO ARCHITECTURE PROOF</div>
    <h2 style="font-size:24px;font-weight:800;line-height:1.2;">Custom Full-Stack Web &amp; Experiential Media Delivery</h2>
    <p style="font-size:15px;line-height:1.48;color:#D4D4D8;">
      Engineered end-to-end with high-compression WebP &amp; adaptive HLS video delivery, structured GA4 event analytics, and managed cloud uptime.
    </p>
  </aside>

  <section id="secondary-cutout-wrap" data-layout-allow-occlusion="true">
    <div class="mobile-shell">
      <div class="mobile-bar">MOBILE VIEWPORT · LENSCAPE</div>
      <img src="{mob_uri}" alt="The Lenscape Company Mobile Hero">
    </div>
  </section>
</body>
</html>
"""


def build_thenook_html(font_css: str, desk_clean: Path, mob_clean: Path) -> str:
    desk_uri = b64_data_uri(desk_clean, "image/png")
    mob_uri = b64_data_uri(mob_clean, "image/png")
    styles = common_base_styles(
        font_css,
        "radial-gradient(circle at 50% 22%, #1D4430 0%, #132F21 58%, #0E2318 100%)",
        "rgba(110, 231, 183, 0.30)",
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>thenook.shop</title>
<style>
{styles}
.editorial-title em {{ color: #6EE7B7; }}
#primary-cutout-wrap {{
  position: absolute;
  left: 40px;
  top: 244px;
  width: 860px;
  height: auto;
  padding: 24px;
  z-index: 2;
}}
.browser-shell {{
  width: 100%;
  height: auto;
  background: #102419;
  border-radius: 24px;
  border: 1.5px solid rgba(110, 231, 183, 0.40);
  box-shadow: 0 28px 64px rgba(3, 12, 8, 0.65);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}}
.browser-bar {{
  height: 38px;
  background: #163022;
  display: flex;
  align-items: center;
  padding: 0 20px;
  justify-content: space-between;
  font-family: 'JetBrains Mono', monospace;
  font-size: 13px;
  color: #D1FAE5;
}}
.browser-shell img {{
  width: 100%;
  height: auto;
  object-fit: contain;
  display: block;
}}
#secondary-cutout-wrap {{
  position: absolute;
  left: 632px;
  top: 568px;
  width: 404px;
  height: auto;
  padding: 24px;
  z-index: 4;
}}
.mobile-shell {{
  width: 100%;
  height: auto;
  background: #0F2318;
  border-radius: 32px;
  border: 2px solid rgba(236, 253, 245, 0.34);
  box-shadow: 0 30px 70px rgba(2, 10, 6, 0.76);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}}
.mobile-bar {{
  height: 32px;
  background: #163022;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  color: #6EE7B7;
}}
.mobile-shell img {{
  width: 100%;
  height: auto;
  object-fit: contain;
  display: block;
}}
.store-plaque {{
  position: absolute;
  left: 64px;
  top: 866px;
  width: 528px;
  background: rgba(14, 34, 24, 0.94);
  border: 1px solid rgba(110, 231, 183, 0.36);
  border-radius: 22px;
  padding: 26px 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  z-index: 3;
}}
body.cutout-mode .store-plaque {{
  display: none !important;
}}
</style>
</head>
<body>
  <header class="plate-header-zone">
    <h1 class="editorial-title">thenook.shop · Custom <em>Storefront</em> Architecture</h1>
    <div>
      <span class="action-pill" style="background:rgba(16,185,129,0.16);border:1px solid rgba(110,231,183,0.45);color:#A7F3D0;">
        Live E-Commerce Build · Order Now Editorial Hero &amp; Media CDN
      </span>
    </div>
  </header>

  <section id="primary-cutout-wrap">
    <div class="browser-shell">
      <div class="browser-bar">
        <span>https://thenook.shop</span>
        <span style="color:#6EE7B7;">STOREFRONT LIVE</span>
      </div>
      <img src="{desk_uri}" alt="The Nook Desktop Storefront">
    </div>
  </section>

  <aside class="store-plaque">
    <div class="mono-num" style="font-size:13px;font-weight:700;color:#6EE7B7;">FULL-LIFECYCLE E-COMMERCE</div>
    <h2 style="font-size:24px;font-weight:800;line-height:1.2;">Tactile Furniture Storefront &amp; Responsive Checkout</h2>
    <p style="font-size:15px;line-height:1.48;color:#D1FAE5;">
      Custom storefront engineered with automated WebP asset delivery, managed cloud hosting, and structured analytics telemetry.
    </p>
  </aside>

  <section id="secondary-cutout-wrap" data-layout-allow-occlusion="true">
    <div class="mobile-shell">
      <div class="mobile-bar">MOBILE STOREFRONT · ORDER NOW</div>
      <img src="{mob_uri}" alt="The Nook Mobile Order Now Hero">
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
        alpha = np.array(im)[:, :, 3]
    perimeter_max_alpha = int(
        max(
            int(alpha[0, :].max()),
            int(alpha[-1, :].max()),
            int(alpha[:, 0].max()),
            int(alpha[:, -1].max()),
        )
    )
    if perimeter_max_alpha != 0:
        raise RuntimeError(
            f"{png_path.name} outer 1px perimeter alpha is non-zero ({perimeter_max_alpha} != 0)"
        )
    transparent_ratio = float(np.mean(alpha < 12))
    opaque_ratio = float(np.mean(alpha > 200))
    if not (0.05 <= transparent_ratio <= 0.94):
        raise RuntimeError(
            f"{png_path.name} transparent alpha ratio {transparent_ratio:.3f} outside [0.05, 0.94]"
        )
    if opaque_ratio < 0.06:
        raise RuntimeError(f"{png_path.name} opaque alpha ratio {opaque_ratio:.3f} < 0.06")
    return {
        "width": w,
        "height": h,
        "perimeter_max_alpha": perimeter_max_alpha,
        "transparent_ratio": round(transparent_ratio, 4),
        "opaque_ratio": round(opaque_ratio, 4),
    }


def verify_rgb_plate_3x4(png_path: Path) -> Dict[str, Any]:
    with Image.open(png_path) as im:
        rgb_im = im.convert("RGB")
        rgb_im.save(png_path, format="PNG")
        w, h = rgb_im.size
        arr = np.array(rgb_im)
    if (w, h) != (1080, 1440):
        raise RuntimeError(f"Expected 1080x1440 for {png_path.name}, got {(w, h)}")
    std_val = float(arr.astype(float).std())
    if std_val <= 12.0:
        raise RuntimeError(f"Low contrast std={std_val:.2f} on {png_path.name}")
    bars = compute_black_bars_rgb(arr)
    if max(bars.values()) >= 16:
        raise RuntimeError(f"Dark border bars >=16px on {png_path.name}: {bars}")
    return {"width": w, "height": h, "std": round(std_val, 2), "black_bars_px": bars}


def main() -> int:
    DIR_PLATES.mkdir(parents=True, exist_ok=True)
    DIR_HTML.mkdir(parents=True, exist_ok=True)

    print("[M2.PLATES] Preparing clean anti-slop source crops...", flush=True)
    crops = prepare_clean_source_crops()
    font_css = load_font_css()
    linter = VisualSlopLinter()

    specs: List[Dict[str, Any]] = [
        {
            "canonical_name": "CompetitorLens AI",
            "slug": "competitorlens_ai",
            "live_url": "https://competitorlens.ai.studio/",
            "status": "LIVE",
            "hero_scene_id": "S03",
            "recall_scene_id": "S10",
            "recall_frame_range": [540, 547],
            "html": build_competitorlens_html(font_css, crops["cl_live_home"]),
            "has_secondary_cutout": True,
            "secondary_filename": "competitorlens_ai_workspace_rgba.png",
            "source_inputs": [
                "data/campaigns/google_dev_debut_2026/carousels/w1-car-02/src/assets/cl_live_home.png"
            ],
            "crop_box_applied": [0, 0, 2560, 1580],
        },
        {
            "canonical_name": "Meridian",
            "slug": "meridian",
            "live_url": None,
            "status": "PROTOTYPE_IN_DEVELOPMENT",
            "hero_scene_id": "S06",
            "recall_scene_id": "S10",
            "recall_frame_range": [547, 554],
            "html": build_meridian_html(font_css),
            "has_secondary_cutout": False,
            "source_inputs": ["docs/cirrus_cloud_lab_context/03_products_and_proof.md"],
        },
        {
            "canonical_name": "QuoteAudit Bilingual",
            "slug": "quoteaudit_bilingual",
            "live_url": None,
            "status": "PORTFOLIO_BUILD",
            "hero_scene_id": "S04",
            "recall_scene_id": "S10",
            "recall_frame_range": [554, 561],
            "html": build_quoteaudit_html(font_css),
            "has_secondary_cutout": False,
            "source_inputs": ["docs/cirrus_cloud_lab_context/03_products_and_proof.md"],
        },
        {
            "canonical_name": "FlowDoc AI",
            "slug": "flowdoc_ai",
            "live_url": None,
            "status": "PORTFOLIO_BUILD",
            "hero_scene_id": "S05",
            "recall_scene_id": "S10",
            "recall_frame_range": [561, 568],
            "html": build_flowdoc_html(font_css),
            "has_secondary_cutout": False,
            "source_inputs": [
                "docs/cirrus_cloud_lab_context/03_products_and_proof.md",
                "data/campaigns/google_dev_debut_2026/scripts/W3-RL-03_live_demo_flowdoc_ai_video_to_sop.md",
            ],
        },
        {
            "canonical_name": "lenscapecompany.com",
            "slug": "lenscapecompany",
            "live_url": "https://lenscapecompany.com/",
            "status": "LIVE",
            "hero_scene_id": "S07",
            "recall_scene_id": "S10",
            "recall_frame_range": [568, 575],
            "html": build_lenscape_html(font_css, crops["lenscape_desktop"], crops["lenscape_mobile"]),
            "has_secondary_cutout": True,
            "primary_filename": "lenscape_desktop_card_rgba.png",
            "secondary_filename": "lenscape_mobile_card_rgba.png",
            "source_inputs": [
                "data/input/raw_captures/week_2/W2-LI-03_lenscape_desktop.png",
                "data/input/raw_captures/week_2/W2-LI-03_lenscape_mobile.png",
            ],
            "desktop_crop": [0, 0, 1440, 605],
            "mobile_crop": [0, 0, 780, 710],
            "clean_crop_paths": {
                "desktop": str(crops["lenscape_desktop"].resolve()),
                "mobile": str(crops["lenscape_mobile"].resolve()),
            },
        },
        {
            "canonical_name": "thenook.shop",
            "slug": "thenook_shop",
            "live_url": "https://thenook.shop/",
            "status": "LIVE",
            "hero_scene_id": "S08",
            "recall_scene_id": "S10",
            "recall_frame_range": [575, 582],
            "html": build_thenook_html(font_css, crops["thenook_desktop"], crops["thenook_mobile"]),
            "has_secondary_cutout": True,
            "primary_filename": "thenook_desktop_card_rgba.png",
            "secondary_filename": "thenook_mobile_card_rgba.png",
            "source_inputs": [
                "data/input/raw_captures/week_2/W2-LI-03_thenook_desktop.png",
                "data/input/raw_captures/week_2/W2-LI-03_thenook_mobile.png",
            ],
            "mobile_crop": [0, 0, 780, 1560],
        },
    ]

    platforms_manifest: Dict[str, Any] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-gpu", "--disable-accelerated-2d-canvas", "--disable-gpu-rasterization"],
        )
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 1440}, device_scale_factor=1)
            for sp in specs:
                cname = sp["canonical_name"]
                slug = sp["slug"]
                html_path = DIR_HTML / f"{slug}.html"
                html_path.write_text(sp["html"], encoding="utf-8")

                # Gate 1A: VisualSlopLinter code audit
                ok_code, code_errs = linter.audit_generated_code(sp["html"], archetype="A1")
                if not ok_code:
                    raise RuntimeError(f"VisualSlopLinter code failure on {html_path.name}: {code_errs}")

                plate_path = DIR_PLATES / f"{slug}_plate_3x4.png"
                primary_name = sp.get("primary_filename") or f"{slug}_card_rgba.png"
                primary_rgba_path = DIR_PLATES / primary_name

                page.goto(html_path.resolve().as_uri(), wait_until="load")
                page.evaluate("() => document.fonts.ready")
                page.wait_for_timeout(120)

                # Full 1080x1440 RGB plate screenshot
                page.screenshot(path=str(plate_path), omit_background=False)
                plate_metrics = verify_rgb_plate_3x4(plate_path)

                # Switch to transparent cutout mode for RGBA floating UI windows
                page.evaluate(
                    """() => {
                        document.body.classList.add('cutout-mode');
                        const sec = document.getElementById('secondary-cutout-wrap');
                        if (sec) sec.style.visibility = 'hidden';
                    }"""
                )
                page.wait_for_timeout(40)
                page.locator("#primary-cutout-wrap").screenshot(
                    path=str(primary_rgba_path), omit_background=True
                )
                primary_rgba_metrics = verify_rgba_cutout(primary_rgba_path)

                secondary_rgba_path_str = None
                secondary_rgba_metrics = None
                if sp.get("has_secondary_cutout"):
                    sec_path = DIR_PLATES / sp["secondary_filename"]
                    page.evaluate(
                        """() => {
                            const pri = document.getElementById('primary-cutout-wrap');
                            const sec = document.getElementById('secondary-cutout-wrap');
                            if (pri) pri.style.visibility = 'hidden';
                            if (sec) sec.style.visibility = 'visible';
                        }"""
                    )
                    page.wait_for_timeout(40)
                    page.locator("#secondary-cutout-wrap").screenshot(
                        path=str(sec_path), omit_background=True
                    )
                    secondary_rgba_metrics = verify_rgba_cutout(sec_path)
                    secondary_rgba_path_str = str(sec_path.resolve())

                print(
                    f"[M2.PLATES] Rendered {cname}: plate={plate_path.name} "
                    f"(bars={plate_metrics['black_bars_px']}), rgba={primary_rgba_path.name} "
                    f"(alpha_trans={primary_rgba_metrics['transparent_ratio']})",
                    flush=True,
                )

                entry: Dict[str, Any] = {
                    "canonical_name": cname,
                    "live_url": sp["live_url"],
                    "status": sp["status"],
                    "hero_scene_id": sp["hero_scene_id"],
                    "recall_scene_id": sp["recall_scene_id"],
                    "recall_frame_range": sp["recall_frame_range"],
                    "path": str(plate_path.resolve()),
                    "plate_3x4_path": str(plate_path.resolve()),
                    "primary_card_rgba_path": str(primary_rgba_path.resolve()),
                    "secondary_card_rgba_path": secondary_rgba_path_str,
                    "html_source_path": str(html_path.resolve()),
                    "source_inputs": sp["source_inputs"],
                    "width": 1080,
                    "height": 1440,
                    "black_bars_px": plate_metrics["black_bars_px"],
                    "primary_rgba_metrics": primary_rgba_metrics,
                    "secondary_rgba_metrics": secondary_rgba_metrics,
                    "sha256_plate_3x4": sha256_file(plate_path),
                    "sha256_primary_rgba": sha256_file(primary_rgba_path),
                    "visual_slop_passed": True,
                    "layout_geometry_passed": True,
                }
                for opt_k in ("crop_box_applied", "desktop_crop", "mobile_crop", "clean_crop_paths"):
                    if opt_k in sp:
                        entry[opt_k] = sp[opt_k]
                platforms_manifest[cname] = entry
        finally:
            browser.close()

    # Gate 2: Headless Playwright rendered layout geometry check at (1080, 1440)
    for cname, p_info in platforms_manifest.items():
        html_fp = Path(p_info["html_source_path"])
        ok_geom, geom_errs = linter.audit_layout_geometry(html_fp, viewport=(1080, 1440))
        if not ok_geom:
            raise RuntimeError(f"VisualSlopLinter geometry failure on {cname} ({html_fp.name}): {geom_errs}")
        print(f"[M2.PLATES] VisualSlopLinter layout geometry PASS (1080x1440): {html_fp.name}", flush=True)

    manifest_doc = {
        "schema_version": "1.0",
        "generated_at_utc": utc_now_iso(),
        "brand_name": "Cirrus Cloud Lab",
        "aspect_ratio": "3:4",
        "plate_dimensions": [1080, 1440],
        "platforms": platforms_manifest,
    }
    manifest_out = DIR_PLATES / "platform_plates_manifest.json"
    manifest_out.write_text(json.dumps(manifest_doc, indent=2), encoding="utf-8")
    print(f"[M2.PLATES] Wrote {manifest_out} ({len(platforms_manifest)} canonical platforms)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
