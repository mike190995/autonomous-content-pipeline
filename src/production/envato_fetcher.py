"""
Envato Elements & Asset Conform Engine (Project-Local Priority Architecture).

Why this architecture exists:
- Envato's public API (`api.envato.com`, `ENVATO_TOKEN`) only exposes Envato Market
  (VideoHive / AudioJungle) item discovery & watermarked previews, plus per-item Market
  purchases. Envato Elements (unlimited subscription) does NOT offer a public download API.
- Therefore, this module enforces a 3-Tier Asset Resolution Pipeline:
  1. TIER 1 (Primary): Project-Local Envato Elements Library (`data/assets/envato_elements/`)
     Scans indexed, unwatermarked full-resolution assets downloaded from the user's
     Envato Elements subscription (`broll/`, `overlays_grunge/`, `transitions/`,
     `logo_stings/`, `3d_cutouts/`, `sfx/`).
  2. TIER 2 (Unwatermarked Stock API Fallback — Pexels / Pixabay):
     If an asset is not yet in `data/assets/envato_elements/`, checks `PEXELS_API_KEY` /
     `PIXABAY_API_KEY` for clean, unwatermarked HD/4K footage and prints a 1-click
     `https://elements.envato.com/...` subscriber deep-link so you can drop the exact
     Envato Elements clip into `data/assets/envato_elements/`.
  3. TIER 3 (Envato Market API — Style Reference Lookbook & Template Previews ONLY):
     Uses `ENVATO_TOKEN` (`site=videohive.net` / `audiojungle.net`) to fetch Motion Graphics
     Video Template reference previews (Logo Stings, Transitions, Grunge Overlays, Kinetic
     Typography) for the Interactive Style Reference Lookbook. Watermarked VideoHive previews
     are BLOCKED from final production B-roll unless `allow_watermarked_preview=True`.
"""

import os
import json
import shutil
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional
from dotenv import load_dotenv

from src.production.envato_elements_manager import (
    PROJECT_ROOT,
    ELEMENTS_ROOT,
    build_elements_deeplinks,
    build_local_elements_index,
    search_local_elements_library,
    fetch_envato_motion_template_references,
)

load_dotenv()

ENVATO_TOKEN = os.getenv("ENVATO_TOKEN")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")
VIDEO_ASSET_DIR = Path("data/assets/envato/video")
AUDIO_ASSET_DIR = Path("data/assets/envato/audio")

VIDEO_ASSET_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_ASSET_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "Antigravity-ContentPipeline/3.1"


def query_envato_market(term: str, site: str, limit: int = 5) -> list:
    """Queries Envato Market discovery API for items matching search term on specific site."""
    if not ENVATO_TOKEN:
        print("[WARNING] ENVATO_TOKEN not found in environment!")
        return []

    encoded = urllib.parse.quote(term)
    url = f"https://api.envato.com/v1/discovery/search/search/item?term={encoded}&site={site}&page_size={limit}"
    headers = {
        "Authorization": f"Bearer {ENVATO_TOKEN}",
        "User-Agent": USER_AGENT,
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("matches", [])
    except Exception as e:
        print(f"[ERROR] Envato search query failed for '{term}': {e}")
        return []


def download_file(url: str, dest_path: Path, extra_headers: Optional[Dict[str, str]] = None) -> bool:
    """Downloads a file from a URL with proper headers."""
    headers = {"User-Agent": USER_AGENT}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25.0) as resp, open(dest_path, "wb") as f:
            f.write(resp.read())
        print(f"[OK] Downloaded: {dest_path.name} ({dest_path.stat().st_size} bytes)")
        return True
    except Exception as e:
        print(f"[ERROR] Failed downloading {url}: {e}")
        return False


def conform_video_vertical(src_path: Path, dest_path: Path) -> Optional[Path]:
    """Conforms any source video clip to vertical 1080x1920 H.264."""
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
    cmd = [
        "ffmpeg", "-y",
        "-i", str(src_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-an",
        str(dest_path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if res.returncode == 0:
        print(f"[CONFORMED] Vertical 1080x1920 B-Roll ready: {dest_path.name}")
        return dest_path
    print(f"[ERROR] FFmpeg conform failed for {src_path}: {res.stderr}")
    return None


def fetch_pexels_unwatermarked_broll(query: str, raw_dest: Path) -> bool:
    """Fallback to Pexels API for unwatermarked vertical/HD stock video if PEXELS_API_KEY is configured."""
    if not PEXELS_API_KEY:
        return False
    encoded = urllib.parse.quote(query)
    url = f"https://api.pexels.com/videos/search?query={encoded}&per_page=3&orientation=portrait"
    req = urllib.request.Request(url, headers={"Authorization": PEXELS_API_KEY, "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=12.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for vid in data.get("videos", []):
            files = sorted(vid.get("video_files", []), key=lambda x: x.get("height", 0), reverse=True)
            for vf in files:
                link = vf.get("link")
                if link and vf.get("height", 0) >= 720:
                    print(f"[PEXELS 4K/HD FALLBACK] Downloading unwatermarked clip for '{query}'...")
                    if download_file(link, raw_dest):
                        return True
    except Exception as e:
        print(f"[WARNING] Pexels fallback query failed for '{query}': {e}")
    return False


def fetch_and_conform_broll(
    query: str,
    target_filename: str,
    allow_watermarked_preview: bool = False,
) -> Optional[Path]:
    """
    Resolves and conforms B-roll using the 3-Tier Project-Local Envato Elements Pipeline:
      1. Project-local `data/assets/envato_elements/broll/` (unwatermarked Elements subscription files)
      2. Unwatermarked Pexels HD/4K fallback + 1-click Envato Elements subscriber deep-link
      3. Optional VideoHive preview ONLY when `allow_watermarked_preview=True` (for scratch/style previews)
    """
    dest_file = VIDEO_ASSET_DIR / target_filename

    # TIER 1: Check project-local Envato Elements library first (`data/assets/envato_elements/broll`)
    local_matches = search_local_elements_library(query, category="broll")
    if local_matches:
        best = local_matches[0]
        src_path = PROJECT_ROOT / best["rel_path"]
        if src_path.exists():
            print(f"[ENVATO ELEMENTS LOCAL HIT] Using licensed Elements file: {src_path.name}")
            return conform_video_vertical(src_path, dest_file)

    # Also check conformed cache if already built from a clean source
    if dest_file.exists() and dest_file.stat().st_size > 50000 and not allow_watermarked_preview:
        print(f"[CACHE] Conformed B-Roll asset present: {target_filename}")
        return dest_file

    # Print 1-click Envato Elements subscriber deep-link for the user
    elements_url = build_elements_deeplinks(query, asset_type="stock-video")["elements_stock_video_vertical"]
    print(f"[ENVATO ELEMENTS DEEP-LINK] Download unwatermarked clip -> {elements_url}")
    print(f"                            Drop into: {ELEMENTS_ROOT / 'broll'}")

    # TIER 2: Unwatermarked Pexels HD/4K Fallback
    raw_download = VIDEO_ASSET_DIR / f"raw_{target_filename}"
    if fetch_pexels_unwatermarked_broll(query, raw_download):
        return conform_video_vertical(raw_download, dest_file)

    # TIER 3: VideoHive Market Preview (Blocked by default to prevent watermarks in production reels!)
    if not allow_watermarked_preview:
        print(
            f"[WATERMARK GUARD] Skipping VideoHive preview download for '{query}' "
            f"(allow_watermarked_preview=False). Drop your Envato Elements MP4 into "
            f"`data/assets/envato_elements/broll/` or use the 1-click link above."
        )
        return None

    matches = query_envato_market(query, site="videohive.net", limit=5)
    video_url = None
    item_title = ""
    for item in matches:
        previews = item.get("previews", {})
        v_url = (
            previews.get("icon_with_video_preview", {}).get("video_url")
            or previews.get("icon_with_video_preview", {}).get("video_preview_download_url")
        )
        if v_url:
            video_url = v_url
            item_title = item.get("name", "")
            break

    if not video_url:
        print(f"[WARNING] No valid video preview URL found for '{query}'")
        return None

    print(f"[ENVATO REFERENCE PREVIEW] Found '{item_title}'. Downloading preview...")
    if not download_file(video_url, raw_download):
        return None
    return conform_video_vertical(raw_download, dest_file)


def fetch_and_conform_sfx(query: str, target_filename: str, target_gain_db: float = -12.0) -> Optional[Path]:
    """
    Resolves studio SFX from `data/assets/envato_elements/sfx/` first, then falls back to
    conformed local audio cache.
    """
    # TIER 1: Project-Local Envato Elements SFX folder (reject watermarked preview files)
    local_matches = [
        m for m in search_local_elements_library(query, category="sfx")
        if "audiojungle" not in m.get("filename", "").lower() and not m.get("filename", "").lower().startswith("envato_")
    ]
    dest_file = AUDIO_ASSET_DIR / target_filename
    if local_matches:
        src_path = PROJECT_ROOT / local_matches[0]["rel_path"]
        if src_path.exists():
            print(f"[ENVATO ELEMENTS LOCAL SFX] Using: {src_path.name}")
            if src_path.resolve() != dest_file.resolve():
                shutil.copy2(src_path, dest_file)
            return dest_file

    if dest_file.exists() and dest_file.stat().st_size > 5000:
        print(f"[CACHE] SFX asset already present: {target_filename}")
        return dest_file

    elements_sfx_url = build_elements_deeplinks(query, asset_type="sound-effects")["elements_sound_effects"]
    print(f"[ENVATO ELEMENTS SFX DEEP-LINK] {elements_sfx_url} -> Drop into {ELEMENTS_ROOT / 'sfx'}")
    return None


def sync_existing_assets_into_elements_folder() -> Dict:
    """
    Copies existing project SFX and clean reference assets into `data/assets/envato_elements/`
    so the project-local Envato Elements library is immediately populated and indexed.
    """
    sfx_dir = ELEMENTS_ROOT / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    if AUDIO_ASSET_DIR.exists():
        for wav in AUDIO_ASSET_DIR.glob("*.wav"):
            target = sfx_dir / wav.name
            if not target.exists():
                shutil.copy2(wav, target)
    return build_local_elements_index()


if __name__ == "__main__":
    idx = sync_existing_assets_into_elements_folder()
    print(f"[OK] Project-Local Envato Elements Library Indexed: {idx['total_assets']} assets.")
    fetch_envato_motion_template_references(max_per_query=2)
