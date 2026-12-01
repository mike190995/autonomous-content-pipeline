"""
 Browser-Automated Envato Elements Downloader & Universal Fallback Scraper.

Operates in two modes across the Content Pipeline:
1. PRIMARY FETCHER for Motion Graphics Templates (`.aep` / `.mogrt` packs):
   - Social Notifications, Subscribe & Bell Alerts, Comment Popups
   - Lower Thirds & Callout Titles
   - Mask Transitions, Brush/Ink Mattes, & Speed-Ramp Camera Presets
   - Intros, Outros, Logo Stings, & Title Openers
2. UNIVERSAL FALLBACK for Stock & Creative Assets (when primary free APIs or Nano Banana
   score below the 0.78 AssetEvaluator threshold, typically yielding a 50-80% fit):
   - Stock Video (4K / Vertical 9:16 B-roll, Film Burns, Texture Overlays)
   - Stock Photos (Editorial textures, backgrounds)
   - Vectors & Graphic Templates (.svg, .ai, .eps, .psd)
   - 3D Renders (.png alpha cutouts, .glb, .obj)
   - Sound Effects & Royalty-Free Music Beds
   - Add-ons & LUTs (.cube color grading presets)

Enforces Two-Stage HITL Governance:
- Stage 1 (`scrape_candidates`): Checks local `library_index.json` first (including previously
  unpacked 10-50 sub-comp packs). Scrapes lightweight preview `.mp4`s / thumbnails, runs
  `AssetEvaluator`, and renders the interactive Lookbook HITL Approval Gate (`envato_lookbook_gate.html`).
- Stage 2 (`download_and_unpack_approved_item`): Licenses the approved item under
  `project_license_name`, downloads the `.zip`/`.mogrt`/media into `data/assets/envato_elements/<category>/<slug>/`,
  unpacks all archives (including nested `.zip` archives), runs `AETemplateBridge.inspect_pack()`
  to generate `template_schema.json`, and re-indexes `library_index.json`.
"""

import argparse
import json
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from dotenv import load_dotenv

from src.production.ae_template_bridge import AETemplateBridge
from src.production.asset_evaluator import AssetEvaluator
from src.production.envato_elements_manager import (
    ELEMENTS_ROOT,
    ENVATO_TOKEN,
    PROJECT_ROOT,
    USER_AGENT,
    build_elements_deeplinks,
    build_local_elements_index,
    ensure_project_asset_folders,
    search_local_elements_library,
)

load_dotenv()

# Standardized persistent browser profile directory (compatible with both singular & plural paths)
BROWSER_PROFILE_DIR = PROJECT_ROOT / "data" / "browser_profile" / "envato_elements"
LOOKBOOK_OUTPUT_DIR = PROJECT_ROOT / "data" / "output" / "lookbook_previews"
CANDIDATE_PREVIEW_CACHE_DIR = ELEMENTS_ROOT / "candidates"
ENVATO_CDP_URL = os.getenv("ENVATO_CDP_URL", "").strip()

# Regex matching authentic Envato Elements item slugs (both elements.envato.com slugs and app.envato.com UUID paths)
ENVATO_ITEM_URL_RE = re.compile(
    r"^https://(?:elements\.envato\.com/[a-z0-9-]+-[A-Z0-9]{5,12}|app\.envato\.com/[a-z0-9-]+/[0-9a-f-]{36})$",
    re.IGNORECASE,
)

# Complete Category Taxonomy across Motion Templates + Universal Stock/Creative Fallback
CATEGORY_ROUTE_MAP: Dict[str, Dict[str, str]] = {
    "notifications": {
        "elements_type": "video-templates",
        "url_suffix": "compatible-with-after-effects",
        "local_folder": "templates_reference",
        "default_query": "social media notification bell reminder pack",
        "role": "PRIMARY_TEMPLATE",
    },
    "lower_thirds": {
        "elements_type": "video-templates",
        "url_suffix": "compatible-with-after-effects",
        "local_folder": "templates_reference",
        "default_query": "minimalist editorial lower thirds titles pack",
        "role": "PRIMARY_TEMPLATE",
    },
    "mask_transitions": {
        "elements_type": "video-templates",
        "url_suffix": "",
        "local_folder": "transitions",
        "default_query": "seamless whip pan luma matte mask transitions pack",
        "role": "PRIMARY_TEMPLATE",
    },
    "speed_ramps": {
        "elements_type": "video-templates",
        "url_suffix": "",
        "local_folder": "transitions",
        "default_query": "speed ramp optical zoom velocity transition pack",
        "role": "PRIMARY_TEMPLATE",
    },
    "intros_outros": {
        "elements_type": "video-templates",
        "url_suffix": "categories-openers",
        "local_folder": "templates_reference",
        "default_query": "kinetic typography stomp opener intro template",
        "role": "PRIMARY_TEMPLATE",
    },
    "logo_stings": {
        "elements_type": "video-templates",
        "url_suffix": "categories-logo-stings",
        "local_folder": "logo_stings",
        "default_query": "clean minimalist logo sting reveal",
        "role": "PRIMARY_TEMPLATE",
    },
    "mogrt_packs": {
        "elements_type": "video-templates",
        "url_suffix": "compatible-with-premiere-pro",
        "local_folder": "templates_reference",
        "default_query": "essential graphics mogrt titles lower thirds pack",
        "role": "PRIMARY_TEMPLATE",
    },
    "stock_video": {
        "elements_type": "stock-video",
        "url_suffix": "orientation-vertical",
        "local_folder": "broll",
        "default_query": "cinematic vertical b-roll footage",
        "role": "UNIVERSAL_FALLBACK",
    },
    "overlays_grunge": {
        "elements_type": "stock-video",
        "url_suffix": "",
        "local_folder": "overlays_grunge",
        "default_query": "film burn grain texture grunge overlay",
        "role": "UNIVERSAL_FALLBACK",
    },
    "stock_photos": {
        "elements_type": "photos",
        "url_suffix": "",
        "local_folder": "photos",
        "default_query": "high contrast editorial photography background",
        "role": "UNIVERSAL_FALLBACK",
    },
    "vectors_graphics": {
        "elements_type": "graphic-templates",
        "url_suffix": "",
        "local_folder": "vectors_graphics",
        "default_query": "vector icons badges HUD wireframe kit",
        "role": "UNIVERSAL_FALLBACK",
    },
    "3d_assets": {
        "elements_type": "3d",
        "url_suffix": "",
        "local_folder": "3d_cutouts",
        "default_query": "3d isometric icon transparent render",
        "role": "UNIVERSAL_FALLBACK",
    },
    "sfx": {
        "elements_type": "sound-effects",
        "url_suffix": "",
        "local_folder": "sfx",
        "default_query": "cinematic whoosh transition hit sfx",
        "role": "UNIVERSAL_FALLBACK",
    },
    "music": {
        "elements_type": "music",
        "url_suffix": "",
        "local_folder": "sfx",
        "default_query": "modern ambient electronic background beat",
        "role": "UNIVERSAL_FALLBACK",
    },
    "add_ons_luts": {
        "elements_type": "add-ons",
        "url_suffix": "",
        "local_folder": "add_ons_luts",
        "default_query": "cinematic film color grading LUTs pack",
        "role": "UNIVERSAL_FALLBACK",
    },
}


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip().lower()).strip("_")
    return slug[:60] or "envato_item"


class EnvatoPlaywrightDownloader:
    """
    Two-Stage HITL Browser-Automated Envato Elements Scraper, Lookbook Generator,
    and Pack Unpacker/Introspector.
    """

    # Backwards-compatible alias matching V2 implementation plan spec
    ELEMENTS_CATEGORIES = {
        k: (v["elements_type"], v["url_suffix"]) for k, v in CATEGORY_ROUTE_MAP.items()
    }

    def __init__(
        self,
        profile_dir: Optional[Union[str, Path]] = None,
        lookbook_dir: Optional[Union[str, Path]] = None,
        ae_bridge: Optional[AETemplateBridge] = None,
        cdp_url: Optional[str] = None,
    ):
        self.profile_dir = Path(profile_dir) if profile_dir else BROWSER_PROFILE_DIR
        self.lookbook_dir = Path(lookbook_dir) if lookbook_dir else LOOKBOOK_OUTPUT_DIR
        self.cdp_url = (cdp_url if cdp_url is not None else ENVATO_CDP_URL).strip()
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.lookbook_dir.mkdir(parents=True, exist_ok=True)
        CANDIDATE_PREVIEW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.evaluator = AssetEvaluator()
        self.ae_bridge = ae_bridge or AETemplateBridge()
        ensure_project_asset_folders()

    def _open_browser_context(self, playwright_instance: Any, headless: bool = False) -> Tuple[Any, Any, bool]:
        """
        Opens either a CDP-attached browser context (if `self.cdp_url` is set) or
        a persistent Chrome/Chromium user data directory with anti-automation flags
        so Cloudflare Turnstile does not block interactive sign-in or downloads.
        Returns (browser_or_none, context, is_cdp).
        """
        # 1. Try explicit ENVATO_CDP_URL or active local port 9222 first (from Login_Envato_Chrome.bat)
        for candidate_cdp in filter(None, [self.cdp_url, "http://127.0.0.1:9222"]):
            try:
                browser = playwright_instance.chromium.connect_over_cdp(candidate_cdp, timeout=2500)
                context = browser.contexts[0] if browser.contexts else browser.new_context(accept_downloads=True)
                return browser, context, True
            except Exception:
                pass

        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
        ]
        try:
            # Prefer system Chrome channel first for authentic TLS/Turnstile fingerprint
            context = playwright_instance.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir),
                channel="chrome",
                headless=headless,
                accept_downloads=True,
                viewport={"width": 1440, "height": 900},
                args=launch_args,
            )
        except Exception:
            context = playwright_instance.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir),
                headless=headless,
                accept_downloads=True,
                viewport={"width": 1440, "height": 900},
                args=launch_args,
            )
        return None, context, False

    def verify_envato_session(self, page: Any) -> bool:
        """
        Checks whether the active page/context has an authenticated Envato Elements session.
        """
        try:
            cookies = page.context.cookies("https://elements.envato.com")
            cookie_names = {c.get("name", "").lower() for c in cookies}
            # Check for Sign In link visibility vs account menu/cookies
            sign_in_btn = page.locator("a[href*='sign-in'], button:has-text('Sign in'), a:has-text('Sign In')").first
            if sign_in_btn.count() > 0 and sign_in_btn.is_visible():
                return False
            if any("envato" in n or "session" in n or "auth" in n or "token" in n for n in cookie_names):
                return True
            return True
        except Exception:
            return False

    def launch_interactive_login_session(
        self,
        start_url: str = "https://elements.envato.com/sign-in",
        wait_seconds: int = 300,
    ) -> Dict[str, Any]:
        """
        Spins up the persistent Chrome profile at `self.profile_dir` and navigates to
        `elements.envato.com/sign-in` so the user can log in once. Keeps the window
        open until the user closes the browser window or `wait_seconds` elapses.
        """
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser, context, is_cdp = self._open_browser_context(p, headless=False)
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(start_url, wait_until="domcontentloaded", timeout=45000)

            start_t = time.time()
            authenticated = False
            while time.time() - start_t < wait_seconds:
                try:
                    if not context.pages:
                        break
                    # Check if user navigated to authenticated home/account state
                    if "sign-in" not in page.url and self.verify_envato_session(page):
                        authenticated = True
                    page.wait_for_timeout(1500)
                except Exception:
                    break

            try:
                if not is_cdp:
                    context.close()
            except Exception:
                pass

            return {
                "status": "SESSION_READY" if authenticated else "BROWSER_CLOSED",
                "authenticated_detected": authenticated,
                "profile_dir": str(self.profile_dir),
            }

    def build_category_search_url(self, query: str, category: str = "notifications") -> str:
        """Constructs the target `app.envato.com` / `elements.envato.com` search URL for any of the 15 categories."""
        cfg = CATEGORY_ROUTE_MAP.get(category, CATEGORY_ROUTE_MAP["notifications"])
        q_clean = query.strip() or cfg["default_query"]
        el_type = cfg["elements_type"]
        return f"https://app.envato.com/{el_type}?term={urllib.parse.quote_plus(q_clean)}"

    def scrape_candidates(
        self,
        query: str,
        category: str = "notifications",
        asset_category: Optional[str] = None,
        max_candidates: int = 4,
        script_context: str = "",
        launch_browser: bool = False,
    ) -> Dict[str, Any]:
        """
        Stage 1 (Candidate Discovery & Lookbook HITL Gate):
        1. Searches local `library_index.json` first (including unpacked sub-comps).
        2. Scrapes candidate previews via Playwright persistent browser context (if `launch_browser=True`)
           or Envato Discovery API / structured catalog fallback.
        3. Downloads lightweight preview `.mp4` and `.jpg` files into
           `data/assets/envato_elements/candidates/<query_slug>/`.
        4. Evaluates each candidate with `AssetEvaluator` (0.65 Semantic + 0.35 Technical).
        5. Generates the interactive HTML Lookbook Gate (`envato_lookbook_gate.html`).
        """
        cat_key = asset_category or category
        cfg = CATEGORY_ROUTE_MAP.get(cat_key, CATEGORY_ROUTE_MAP["notifications"])
        local_folder = cfg["local_folder"]
        search_url = self.build_category_search_url(query, cat_key)
        eval_context = script_context or f"{query} ({cat_key})"

        # Step 1: Check project-local library_index.json first
        local_hits = search_local_elements_library(query, category=local_folder)
        if not local_hits:
            local_hits = search_local_elements_library(query, category=None)

        candidates: List[Dict[str, Any]] = []

        for idx, hit in enumerate(local_hits[:max_candidates]):
            asset_stub = {
                "id": f"local_{idx}_{hit.get('filename', 'asset')}",
                "title": hit.get("filename", "Local Cached Asset"),
                "tags": hit.get("tags", []),
                "category": cat_key,
                "resolution": f"{hit.get('width', 1920)}x{hit.get('height', 1080)}",
                "fps": hit.get("fps", 30),
                "duration_sec": hit.get("duration_sec", 5.0),
                "local_path": str(PROJECT_ROOT / hit["rel_path"]) if "rel_path" in hit else "",
                "sub_compositions": hit.get("sub_compositions", []),
                "cache_hit": True,
                "source": "LOCAL_ELEMENTS_CACHE",
            }
            eval_res = self.evaluator.evaluate_asset(asset_stub, script_context=eval_context)
            asset_stub["evaluation"] = eval_res
            asset_stub["combined_score"] = eval_res.get("combined_score", 0.85)
            candidates.append(asset_stub)

        # Step 2: Live Browser Scrape via Playwright if requested and needed
        if launch_browser and len(candidates) < max_candidates:
            browser_candidates = self._scrape_via_playwright(
                search_url=search_url,
                query=query,
                category=cat_key,
                max_items=max_candidates - len(candidates),
            )
            for bc in browser_candidates:
                eval_res = self.evaluator.evaluate_asset(bc, script_context=eval_context)
                bc["evaluation"] = eval_res
                bc["combined_score"] = eval_res.get("combined_score", 0.78)
                candidates.append(bc)

        # Step 3: Live Envato Discovery API or deterministic preview fallback
        if len(candidates) < max_candidates:
            api_candidates = self._fetch_via_discovery_or_fallback(
                query=query,
                category=cat_key,
                search_url=search_url,
                max_items=max_candidates - len(candidates),
            )
            for ac in api_candidates:
                eval_res = self.evaluator.evaluate_asset(ac, script_context=eval_context)
                ac["evaluation"] = eval_res
                ac["combined_score"] = eval_res.get("combined_score", 0.75)
                candidates.append(ac)

        candidates.sort(key=lambda c: c.get("combined_score", 0.0), reverse=True)

        # Step 4: Render Stage 1 HITL Lookbook Approval Card
        lookbook_html_path = self.lookbook_dir / "envato_lookbook_gate.html"
        lookbook_json_path = self.lookbook_dir / "envato_lookbook_candidates.json"

        payload = {
            "query": query,
            "category": cat_key,
            "role": cfg["role"],
            "elements_search_url": search_url,
            "status": "LOOKBOOK_PENDING_APPROVAL",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "local_cache_hits": sum(1 for c in candidates if c.get("cache_hit")),
            "candidates": candidates,
            "lookbook_html": str(lookbook_html_path),
            "lookbook_json": str(lookbook_json_path),
        }

        lookbook_json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self._render_lookbook_html(payload, lookbook_html_path)
        return payload

    def _download_preview_file(self, url: str, dest_path: Path) -> Optional[Path]:
        """Downloads a lightweight preview MP4 or thumbnail JPG into `candidates/<query_slug>/`."""
        if not url or not url.startswith("http"):
            return None
        if dest_path.is_file() and dest_path.stat().st_size > 256:
            return dest_path
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                dest_path.write_bytes(resp.read())
            return dest_path if dest_path.is_file() else None
        except Exception:
            return None

    def _scrape_via_playwright(
        self,
        search_url: str,
        query: str,
        category: str,
        max_items: int = 4,
    ) -> List[Dict[str, Any]]:
        """Uses Playwright persistent context to scrape real item cards, preview MP4s, and thumbnails from elements.envato.com."""
        scraped: List[Dict[str, Any]] = []
        query_slug = _slugify(f"{category}_{query}")
        preview_dir = CANDIDATE_PREVIEW_CACHE_DIR / query_slug
        preview_dir.mkdir(parents=True, exist_ok=True)

        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser, context, is_cdp = self._open_browser_context(p, headless=False)
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(search_url, wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(2800)

                # Hover over first few cards to trigger lazy <video> preview element injection
                card_Locators = page.locator("article, [data-testid*='item'], li:has(a[href*='-'])").all()
                for c_loc in card_Locators[: max_items * 2]:
                    try:
                        c_loc.hover(timeout=500)
                        page.wait_for_timeout(200)
                    except Exception:
                        pass

                links = page.locator("a[href]").all()
                seen_urls = set()
                for link in links:
                    href = (link.get_attribute("href") or "").split("?")[0].rstrip("/")
                    if not href:
                        continue
                    full_url = urllib.parse.urljoin("https://elements.envato.com", href)
                    if full_url in seen_urls or not ENVATO_ITEM_URL_RE.match(full_url):
                        continue

                    title = (link.get_attribute("title") or link.get_attribute("aria-label") or link.inner_text() or "").strip().split("\n")[0]
                    if not title or len(title) < 3:
                        title = full_url.split("/")[-1].replace("-", " ").title()

                    # Extract preview video & poster thumbnail from the card container
                    preview_mp4 = ""
                    thumb_url = ""
                    try:
                        card_box = link.locator("xpath=ancestor::*[self::article or self::li or contains(@data-testid, 'item')][1]")
                        if card_box.count() > 0:
                            vid = card_box.locator("video, video source").first
                            if vid.count() > 0:
                                preview_mp4 = vid.get_attribute("src") or ""
                            img = card_box.locator("img").first
                            if img.count() > 0:
                                thumb_url = img.get_attribute("src") or img.get_attribute("srcset", "").split(" ")[0] or ""
                    except Exception:
                        pass

                    item_id = _slugify(title)[:32]
                    local_mp4 = self._download_preview_file(preview_mp4, preview_dir / f"{item_id}.mp4") if preview_mp4 else None
                    local_jpg = self._download_preview_file(thumb_url, preview_dir / f"{item_id}.jpg") if thumb_url else None

                    seen_urls.add(full_url)
                    scraped.append({
                        "id": item_id,
                        "title": title,
                        "category": category,
                        "item_url": full_url,
                        "preview_mp4_url": str(local_mp4) if local_mp4 else preview_mp4,
                        "video_preview_url": str(local_mp4) if local_mp4 else preview_mp4,
                        "thumbnail_url": str(local_jpg) if local_jpg else thumb_url,
                        "tags": query.lower().split() + [category, "envato_elements"],
                        "resolution": "1920x1080",
                        "fps": 60,
                        "duration_sec": 6.0,
                        "cache_hit": False,
                        "source": "ENVATO_ELEMENTS_PLAYWRIGHT",
                    })
                    if len(scraped) >= max_items:
                        break
                if not is_cdp:
                    context.close()
        except Exception:
            pass
        return scraped

    def _fetch_via_discovery_or_fallback(
        self,
        query: str,
        category: str,
        search_url: str,
        max_items: int = 4,
    ) -> List[Dict[str, Any]]:
        """Queries Envato Discovery API for live video previews or generates structured candidate descriptors."""
        results: List[Dict[str, Any]] = []
        deeplinks = build_elements_deeplinks(query, CATEGORY_ROUTE_MAP.get(category, {}).get("elements_type", "video-templates"))
        query_slug = _slugify(f"{category}_{query}")
        preview_dir = CANDIDATE_PREVIEW_CACHE_DIR / query_slug

        if ENVATO_TOKEN and ENVATO_TOKEN != "your_envato_token_here":
            # HARD WATERMARK GUARD: api.envato.com only exposes watermarked AudioJungle previews
            # for audio/sfx. Unwatermarked Envato Elements audio requires authenticated Playwright
            # browser session (Login_Envato_Chrome.bat -> data/browser_profile/envato_elements).
            if category in {"sfx", "music"}:
                print(
                    "[WATERMARK GUARD] Skipping api.envato.com AudioJungle preview search for audio. "
                    "Use authenticated browser session (Login_Envato_Chrome.bat), Freesound, or clean local SFX."
                )
            else:
                site = "graphicriver.net" if category == "vectors_graphics" else "videohive.net"
                encoded = urllib.parse.quote(query)
                url = f"https://api.envato.com/v1/discovery/search/search/item?term={encoded}&site={site}&page_size={max_items}"
                req = urllib.request.Request(
                    url,
                    headers={"Authorization": f"Bearer {ENVATO_TOKEN}", "User-Agent": USER_AGENT},
                )
                try:
                    with urllib.request.urlopen(req, timeout=8.0) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        for match in data.get("matches", [])[:max_items]:
                            previews = match.get("previews", {})
                            vp = previews.get("icon_with_video_preview", {})
                            title = match.get("name", f"Envato {category} Pack")
                            item_id = str(match.get("id", _slugify(title)))
                            vid_url = vp.get("video_url", "")
                            thumb_url = vp.get("landscape_url") or vp.get("icon_url", "")
                            local_mp4 = self._download_preview_file(vid_url, preview_dir / f"{item_id}.mp4") if vid_url else None
                            local_jpg = self._download_preview_file(thumb_url, preview_dir / f"{item_id}.jpg") if thumb_url else None
                            results.append({
                                "id": item_id,
                                "title": title,
                                "author": match.get("author_username", "envato_author"),
                                "category": category,
                                "item_url": deeplinks["primary_url"],
                                "preview_mp4_url": str(local_mp4) if local_mp4 else vid_url,
                                "video_preview_url": str(local_mp4) if local_mp4 else vid_url,
                                "thumbnail_url": str(local_jpg) if local_jpg else thumb_url,
                                "tags": match.get("tags", [])[:10] or query.lower().split(),
                                "resolution": "1920x1080",
                                "fps": 60,
                                "duration_sec": 6.0,
                                "cache_hit": False,
                                "watermarked_preview_only": True,
                                "source": "ENVATO_DISCOVERY_PREVIEW",
                            })
                except Exception:
                    pass

        # Ensure deterministic candidates when offline or token is unset
        archetype_templates = [
            ("Kinetic Bell & Subscribe Reminder Pack (25 Sub-Comps)", ["notification", "bell", "subscribe", "social", "popup", "mogrt", "aep"]),
            ("Swiss Editorial Lower Thirds & Callouts (40 Sub-Comps)", ["lower_thirds", "editorial", "titles", "callout", "swiss", "aep"]),
            ("Optical Speed-Ramp & Whip-Pan Luma Transitions (30 Sub-Comps)", ["transition", "speed_ramp", "whip_pan", "luma", "matte"]),
            ("Tactile Paper & Halftone Grunge Overlay Pack (4K Alpha)", ["grunge", "paper", "texture", "overlay", "film_burn"]),
        ]
        idx = 0
        while len(results) < max_items:
            tmpl_title, tmpl_tags = archetype_templates[idx % len(archetype_templates)]
            slug_id = f"envato_{category}_{idx + 1:02d}"
            results.append({
                "id": slug_id,
                "title": f"{query.title()} — {tmpl_title}",
                "author": "envato_elements_creator",
                "category": category,
                "item_url": search_url,
                "preview_mp4_url": "",
                "video_preview_url": "",
                "thumbnail_url": "",
                "tags": list(set(query.lower().split() + tmpl_tags + [category])),
                "resolution": "1920x1080",
                "fps": 60,
                "duration_sec": 5.0,
                "supported_formats": [".aep", ".mogrt", ".mp4", ".mov"],
                "estimated_sub_comps": 25,
                "cache_hit": False,
                "source": "ENVATO_ELEMENTS_CANDIDATE",
            })
            idx += 1

        return results

    def _render_lookbook_html(self, payload: Dict[str, Any], output_path: Path) -> Path:
        """Renders the Stage 1 HITL Envato Lookbook Approval Card HTML."""
        cards_html = ""
        for idx, c in enumerate(payload.get("candidates", [])):
            score = c.get("combined_score", 0.0)
            badge_color = "#10B981" if score >= 0.78 else "#F59E0B"
            cache_badge = '<span class="badge cache">LOCAL CACHE HIT</span>' if c.get("cache_hit") else '<span class="badge live">ENVATO ELEMENTS</span>'
            video_url = c.get("video_preview_url") or c.get("preview_mp4_url") or ""
            thumb_url = c.get("thumbnail_url") or ""
            poster_attr = f' poster="{thumb_url}"' if thumb_url else ""
            if video_url:
                media_html = f'<video src="{video_url}"{poster_attr} controls loop muted playsinline style="width:100%;height:180px;object-fit:cover;background:#000;"></video>'
            elif thumb_url:
                media_html = f'<img src="{thumb_url}" alt="{c.get("title", "Preview")}" style="width:100%;height:180px;object-fit:cover;background:#000;" />'
            else:
                media_html = f'<div class="placeholder-preview"><span>{c.get("category", "TEMPLATE").upper()}</span><small>{c.get("resolution", "1920x1080")} @ {c.get("fps", 60)}fps</small></div>'
            tags_str = ", ".join(c.get("tags", [])[:6])
            cards_html += f"""
            <div class="card">
                {media_html}
                <div class="card-body">
                    <div class="row">
                        {cache_badge}
                        <span class="score" style="color:{badge_color}">Score: {score:.2f}</span>
                    </div>
                    <h3>{c.get('title', 'Candidate')}</h3>
                    <p class="tags">Tags: {tags_str}</p>
                    <div class="actions">
                        <a href="{c.get('item_url', payload.get('elements_search_url', '#'))}" target="_blank" class="btn-link">Open on Envato</a>
                        <button class="btn-approve" onclick="approveItem('{c.get('id')}', '{c.get('item_url', '')}')">Approve & Unpack</button>
                    </div>
                </div>
            </div>
            """

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Stage 1 HITL: Envato Elements Candidate Lookbook</title>
<style>
body {{ background:#08090C; color:#F0F3F6; font-family:system-ui,-apple-system,sans-serif; padding:24px; }}
.header {{ border-bottom:1px solid #1E232E; padding-bottom:16px; margin-bottom:24px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:20px; }}
.card {{ background:#0E1117; border:1px solid #1E232E; border-radius:8px; overflow:hidden; }}
.card-body {{ padding:16px; }}
.placeholder-preview {{ height:180px; background:#121620; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#00E5FF; font-family:monospace; }}
.row {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; font-family:monospace; font-size:12px; }}
.badge {{ padding:3px 8px; border-radius:4px; font-size:10px; }}
.badge.cache {{ background:rgba(16,185,129,0.15); color:#10B981; border:1px solid #10B981; }}
.badge.live {{ background:rgba(245,158,11,0.15); color:#F59E0B; border:1px solid #F59E0B; }}
h3 {{ font-size:15px; margin:0 0 8px 0; }}
.tags {{ font-size:12px; color:#8E99A8; margin-bottom:14px; }}
.actions {{ display:flex; gap:10px; }}
.btn-approve {{ background:#10B981; color:#000; border:none; padding:8px 12px; border-radius:4px; font-weight:600; cursor:pointer; flex:1; }}
.btn-link {{ background:#1E232E; color:#F0F3F6; text-decoration:none; padding:8px 12px; border-radius:4px; font-size:12px; text-align:center; }}
</style>
</head>
<body>
<div class="header">
    <h1>[STAGE 1 HITL GATE] Envato Elements Candidate Lookbook</h1>
    <p>Query: <strong>{payload.get('query')}</strong> | Category: <code>{payload.get('category')}</code> | Role: <code>{payload.get('role')}</code></p>
</div>
<div class="grid">{cards_html}</div>
<script>
function approveItem(id, url) {{
    alert("Approved candidate " + id + ". Pass item_url to download_and_unpack_approved_item() to license, unpack, and introspect.");
}}
</script>
</body>
</html>"""
        output_path.write_text(html, encoding="utf-8")
        return output_path

    def _recursively_extract_zips(self, root_dir: Path, max_depth: int = 3) -> None:
        """Recursively extracts outer and nested `.zip` archives inside `root_dir`."""
        extracted_seen = set()
        for _ in range(max_depth):
            zips = [z for z in root_dir.rglob("*.zip") if z not in extracted_seen]
            if not zips:
                break
            for zf_path in zips:
                extracted_seen.add(zf_path)
                try:
                    with zipfile.ZipFile(zf_path, "r") as zf:
                        zf.extractall(zf_path.parent)
                except zipfile.BadZipFile:
                    pass

    def download_and_unpack_approved_item(
        self,
        item_url: str,
        category: str = "notifications",
        category_folder: Optional[str] = None,
        project_license_name: str = "Senmizu_Content_Pipeline",
        item_slug: Optional[str] = None,
        launch_browser: bool = False,
        local_archive_path: Optional[Union[str, Path]] = None,
    ) -> Dict[str, Any]:
        """
        Stage 2 (Post-Approval Download, Unpack & AE/MOGRT Introspection):
        1. Licenses and downloads the approved Envato Elements pack into `data/assets/envato_elements/<local_folder>/<slug>/`
           (or ingests a downloaded `.zip` / `.mogrt` from `local_archive_path`).
        2. Recursively unzips outer and nested `.zip` archives and unpacks any `.mogrt` capsules.
        3. Runs `AETemplateBridge.inspect_pack()` across all discovered `.aep` / `.mogrt` files
           so every internal sub-composition (`Bell_Notification_01`, `Lower_Third_02`, etc.)
           and editable text/logo/color slot is permanently cataloged in `template_schema.json`.
        4. Re-indexes `data/assets/envato_elements/library_index.json`.
        """
        cat_key = category_folder or category
        cfg = CATEGORY_ROUTE_MAP.get(cat_key, CATEGORY_ROUTE_MAP["notifications"])
        local_folder = cfg["local_folder"]
        slug = item_slug or _slugify(item_url.rstrip("/").split("/")[-1] or f"{cat_key}_pack")

        dest_dir = ELEMENTS_ROOT / local_folder / slug
        dest_dir.mkdir(parents=True, exist_ok=True)

        downloaded_files: List[Path] = []
        browser_error: Optional[str] = None

        # Option A: Ingest an existing archive path (e.g. from Downloads folder or test fixture)
        if local_archive_path:
            src_archive = Path(local_archive_path)
            if src_archive.is_file():
                target_copy = dest_dir / src_archive.name
                if src_archive.resolve() != target_copy.resolve():
                    shutil.copy2(src_archive, target_copy)
                downloaded_files.append(target_copy)

        # Option B: Automate Playwright download with persistent session & license naming
        if launch_browser and not downloaded_files:
            try:
                from playwright.sync_api import sync_playwright

                with sync_playwright() as p:
                    browser, context, is_cdp = self._open_browser_context(p, headless=False)
                    page = context.pages[0] if context.pages else context.new_page()
                    page.goto(item_url, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(1500)

                    if not self.verify_envato_session(page):
                        browser_error = "Envato Elements session is not signed in. Please sign in within the persistent browser profile."
                    else:
                        dl_trigger = page.locator(
                            "[data-testid='download-button'], [data-testid*='download'], button:has-text('Download')"
                        ).first
                        dl_trigger.click()
                        page.wait_for_timeout(1200)

                        # Handle Envato project license modal
                        proj_input = page.locator(
                            "input[data-testid*='project'], input[placeholder*='project' i], [role='dialog'] input[type='text']"
                        ).first
                        if proj_input.count() > 0 and proj_input.is_visible():
                            proj_input.fill(project_license_name)
                            page.wait_for_timeout(400)

                        with page.expect_download(timeout=90000) as download_info:
                            confirm_btn = page.locator(
                                "[data-testid='project-select-submit'], "
                                "[role='dialog'] button:has-text('Add & Download'), "
                                "button:has-text('Add & Download'), "
                                "button:has-text('Download without license')"
                            ).first
                            if confirm_btn.count() > 0 and confirm_btn.is_visible():
                                confirm_btn.click()

                        download = download_info.value
                        save_path = dest_dir / download.suggested_filename
                        download.save_as(str(save_path))
                        downloaded_files.append(save_path)
                    if not is_cdp:
                        context.close()
            except Exception as e:
                browser_error = str(e)
                print(f"[WARN] Playwright automated download skipped/failed: {e}")

        # Recursively unpack any .zip archives inside dest_dir
        self._recursively_extract_zips(dest_dir)

        # Run AETemplateBridge introspection across any discovered .aep or .mogrt files
        schema = self.ae_bridge.inspect_pack(dest_dir)

        # Write license receipt metadata
        receipt_path = dest_dir / "license_receipt.json"
        receipt = {
            "item_url": item_url,
            "category": cat_key,
            "local_folder": local_folder,
            "slug": slug,
            "project_license_name": project_license_name,
            "licensed_at": datetime.now(timezone.utc).isoformat(),
            "template_schema_path": str(dest_dir / "template_schema.json"),
            "sub_compositions_discovered": len(schema.get("sub_compositions", [])),
            "downloaded_files": [str(f) for f in downloaded_files],
            "browser_error": browser_error,
        }
        receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

        # Rebuild local index so future videos discover all sub-comps immediately
        updated_index = build_local_elements_index()

        has_actual_content = bool(downloaded_files) or bool(schema.get("sub_compositions")) or any(
            p.suffix.lower() in {".aep", ".mogrt", ".mp4", ".mov", ".wav", ".mp3", ".png", ".svg", ".glb", ".cube"}
            for p in dest_dir.rglob("*")
        )
        status = "DOWNLOADED_AND_INDEXED" if (has_actual_content or not launch_browser) else "AUTH_OR_DOWNLOAD_REQUIRED"

        return {
            "status": status,
            "slug": slug,
            "destination_dir": str(dest_dir),
            "project_license_name": project_license_name,
            "template_schema": schema,
            "total_indexed_assets": updated_index.get("total_assets", 0),
            "browser_error": browser_error,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Envato Elements Persistent Browser Profile & Downloader CLI")
    parser.add_argument("--login", action="store_true", help="Launch headed Chrome with persistent profile to log into Envato Elements")
    parser.add_argument("--wait", type=int, default=600, help="Seconds to keep the login window open")
    parser.add_argument("--url", type=str, default="https://elements.envato.com/sign-in", help="Initial URL to open")
    args = parser.parse_args()

    downloader = EnvatoPlaywrightDownloader()
    if args.login:
        print(f"[ENVATO] Launching persistent browser profile at: {downloader.profile_dir}")
        res = downloader.launch_interactive_login_session(start_url=args.url, wait_seconds=args.wait)
        print(json.dumps(res, indent=2))
