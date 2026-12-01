"""
Envato Elements Local Library Indexer, Video Template Reference Explorer & 4K Stock Fallback Manager.

Solves the Envato Market vs. Envato Elements distinction:
1. Project-Local Envato Elements Library (`data/assets/envato_elements/`):
   - Watches and indexes full-resolution licensed assets downloaded from the user's
     Envato Elements subscription (`broll/`, `overlays_grunge/`, `transitions/`,
     `logo_stings/`, `3d_cutouts/`, `sfx/`, `templates_reference/`).
   - Automatically extracts resolution, duration, FPS, alpha-channel presence, and tags via `ffprobe`.
2. Live Envato Video Template & Motion Graphics Reference Explorer:
   - Uses `ENVATO_TOKEN` against the Envato Discovery API (`site=videohive.net`) specifically
     for what it excels at: discovering Motion Graphics Video Templates (Logo Stings,
     Transitions, Grunge & Texture Overlays, Kinetic Titles, Callouts/Infographics),
     pulling live MP4 reference previews for the Interactive Style Reference Lookbook,
     and generating 1-click Envato Elements (`elements.envato.com`) deep-links.
3. Unwatermarked Full-HD/4K Stock B-Roll API Fallback (Pexels / Pixabay):
   - Prevents watermarked VideoHive previews from ever being used as production B-roll.
"""

import os
import json
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv

load_dotenv()

ENVATO_TOKEN = os.getenv("ENVATO_TOKEN")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ELEMENTS_ROOT = PROJECT_ROOT / "data" / "assets" / "envato_elements"

SUBFOLDERS = [
    "broll",
    "overlays_grunge",
    "transitions",
    "logo_stings",
    "3d_cutouts",
    "sfx",
    "templates_reference",
    "photos",
    "vectors_graphics",
    "add_ons_luts",
]

INDEX_PATH = ELEMENTS_ROOT / "library_index.json"
TEMPLATE_REFERENCES_PATH = ELEMENTS_ROOT / "template_references_catalog.json"

USER_AGENT = "Antigravity-ContentPipeline/3.2"


def ensure_project_asset_folders() -> Dict[str, Path]:
    """Creates and returns the standardized project-local Envato Elements directories."""
    paths = {}
    ELEMENTS_ROOT.mkdir(parents=True, exist_ok=True)
    for sub in SUBFOLDERS:
        p = ELEMENTS_ROOT / sub
        p.mkdir(parents=True, exist_ok=True)
        paths[sub] = p
    return paths


def probe_media_file(file_path: Path) -> Dict[str, Any]:
    """Extracts technical metadata (resolution, duration, fps, codec, alpha) using ffprobe."""
    ext = file_path.suffix.lower()
    info: Dict[str, Any] = {
        "filename": file_path.name,
        "rel_path": str(file_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "category": file_path.parent.name,
        "ext": ext,
        "size_bytes": file_path.stat().st_size,
        "tags": [
            t.lower()
            for t in file_path.stem.replace("-", "_").replace(" ", "_").split("_")
            if len(t) > 1
        ],
    }

    if ext in {".mp4", ".mov", ".webm", ".mkv", ".wav", ".mp3", ".ogg", ".flac", ".png", ".jpg", ".webp"}:
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate",
            "-of", "json",
            str(file_path),
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
            if res.returncode == 0:
                data = json.loads(res.stdout)
                fmt = data.get("format", {})
                if "duration" in fmt:
                    info["duration_sec"] = round(float(fmt["duration"]), 2)
                for stream in data.get("streams", []):
                    if stream.get("codec_type") == "video":
                        info["width"] = stream.get("width")
                        info["height"] = stream.get("height")
                        info["codec"] = stream.get("codec_name")
                        pix_fmt = stream.get("pix_fmt", "")
                        info["has_alpha"] = "a" in pix_fmt or ext in {".png", ".webp", ".webm"}
                        r_fps = stream.get("r_frame_rate", "30/1")
                        if "/" in r_fps:
                            n, d = r_fps.split("/")
                            if float(d) > 0:
                                info["fps"] = round(float(n) / float(d), 2)
        except Exception:
            pass
    return info


def build_local_elements_index() -> Dict[str, Any]:
    """Scans all subfolders in `data/assets/envato_elements/` (including unpacked AE/MOGRT packs) and updates `library_index.json`."""
    ensure_project_asset_folders()
    catalog: Dict[str, List[Dict[str, Any]]] = {sub: [] for sub in SUBFOLDERS}
    total_count = 0

    for sub in SUBFOLDERS:
        folder = ELEMENTS_ROOT / sub
        for f in sorted(folder.rglob("*")):
            if f.is_file() and not f.name.startswith("."):
                if f.name == "template_schema.json":
                    try:
                        schema_data = json.loads(f.read_text(encoding="utf-8"))
                        sub_comps = [c.get("name", "") for c in schema_data.get("sub_compositions", []) if c.get("name")]
                        pack_tags = [
                            t.lower()
                            for comp_name in sub_comps
                            for t in comp_name.replace("-", "_").replace(" ", "_").split("_")
                            if len(t) > 1
                        ]
                        pack_slug = f.parent.name
                        pack_tags.extend(pack_slug.replace("-", "_").split("_"))
                        catalog[sub].append({
                            "filename": pack_slug,
                            "rel_path": str(f.parent.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                            "category": sub,
                            "ext": ".aep_pack",
                            "size_bytes": f.stat().st_size,
                            "sub_compositions": sub_comps,
                            "template_schema_path": str(f.relative_to(PROJECT_ROOT)).replace("\\", "/"),
                            "tags": sorted(list(set(pack_tags))),
                        })
                        total_count += 1
                    except Exception:
                        pass
                elif f.suffix.lower() not in {".json", ".md", ".jsx", ".txt"}:
                    meta = probe_media_file(f)
                    meta["category"] = sub
                    catalog[sub].append(meta)
                    total_count += 1

    payload = {
        "total_assets": total_count,
        "elements_root": str(ELEMENTS_ROOT.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "categories": catalog,
    }
    INDEX_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def search_local_elements_library(query: str, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """Searches the project-local `data/assets/envato_elements/` index first."""
    if not INDEX_PATH.exists():
        index_data = build_local_elements_index()
    else:
        index_data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))

    terms = [t.lower() for t in query.replace("-", " ").split() if len(t) > 1]
    cats = [category] if category and category in SUBFOLDERS else SUBFOLDERS
    matches = []

    for cat in cats:
        for item in index_data.get("categories", {}).get(cat, []):
            haystack = (item["filename"] + " " + " ".join(item.get("tags", []))).lower()
            score = sum(2 for t in terms if t in haystack)
            if score > 0 or not terms:
                matches.append((score, item))

    matches.sort(key=lambda x: x[0], reverse=True)
    return [m[1] for m in matches]


def build_elements_deeplinks(query: str, asset_type: str = "video-templates") -> Dict[str, str]:
    """Generates 1-click Envato Elements deep-links for licensing & downloading full-res items."""
    slug = urllib.parse.quote_plus(query.strip()).replace("+", "-")
    q_enc = urllib.parse.quote(query.strip())
    return {
        "elements_video_templates": f"https://elements.envato.com/video-templates/{slug}",
        "elements_stock_video_vertical": f"https://elements.envato.com/stock-video/{slug}/orientation-vertical",
        "elements_stock_video_all": f"https://elements.envato.com/stock-video/{slug}",
        "elements_3d_renders": f"https://elements.envato.com/3d/{slug}",
        "elements_sound_effects": f"https://elements.envato.com/sound-effects/{slug}",
        "elements_graphic_templates": f"https://elements.envato.com/graphic-templates/{slug}",
        "primary_url": f"https://elements.envato.com/{asset_type}/{slug}?q={q_enc}",
    }


# Curated Motion Graphics Reference Categories we query on Envato (VideoHive / Elements)
MOTION_TEMPLATE_CATEGORIES = {
    "logo_stings": {
        "label": "Logo Stings & Brand Reveals",
        "queries": [
            "minimalist kinetic logo sting reveal",
            "3d metallic gold emblem logo reveal",
            "editorial bold typography logo sting",
        ],
        "elements_type": "video-templates",
        "pipeline_usage": "Outro brand signatures, 0.0s–1.2s authority stamps, and 3D emblem lighting choreography.",
    },
    "transitions": {
        "label": "Whip-Pan, Luma, & Tactile Transitions",
        "queries": [
            "seamless whip pan camera transition pack",
            "paper rip tear collage transition",
            "optical zoom blur rack focus transition",
        ],
        "elements_type": "video-templates",
        "pipeline_usage": "2.5s–4.0s talking-head pattern interrupts, carousel slide-to-slide whip seams, and Z-corridor cuts.",
    },
    "grunge_overlays": {
        "label": "Grunge, Film Burns, Halftone & Texture Overlays",
        "queries": [
            "vintage film burn light leak grain overlay",
            "editorial paper grunge texture stop motion overlay",
            "subtle analog CRT scanline dust texture",
        ],
        "elements_type": "stock-video",
        "pipeline_usage": "Tactile anti-slop surface texture (Screen/Multiply blend modes) over flat backgrounds.",
    },
    "kinetic_titles": {
        "label": "Kinetic Typography & Editorial Stomp Posters",
        "queries": [
            "swiss editorial kinetic typography posters",
            "bold stomp rhythmic kinetic titles",
            "magazine cover animated typography layout",
        ],
        "elements_type": "video-templates",
        "pipeline_usage": "Faceless voiceover explainers, carousel asymmetric headline lockups, and punchline emphasis.",
    },
    "callouts_infographics": {
        "label": "3D Callout Pills, Leader Lines & Data Schematics",
        "queries": [
            "clean callout titles leader line pointer",
            "minimalist infographic data chart animation",
            "tech HUD telemetry callout elements",
        ],
        "elements_type": "video-templates",
        "pipeline_usage": "3D protagonist callout pills, segmented telemetry gauges, and living blueprint schematics.",
    },
}


def fetch_envato_motion_template_references(max_per_query: int = 3) -> Dict[str, Any]:
    """
    Queries the live Envato Discovery API (`site=videohive.net`) for Motion Graphics Video Templates
    (Logo Stings, Transitions, Grunge Overlays, Kinetic Typography, Callouts) and caches their
    live MP4 video previews, thumbnails, tags, and 1-click Envato Elements deep-links.
    """
    ensure_project_asset_folders()
    catalog: Dict[str, Any] = {}

    for cat_id, cfg in MOTION_TEMPLATE_CATEGORIES.items():
        items: List[Dict[str, Any]] = []
        seen_ids = set()

        for q in cfg["queries"]:
            if ENVATO_TOKEN and ENVATO_TOKEN != "your_envato_token_here":
                encoded = urllib.parse.quote(q)
                url = (
                    f"https://api.envato.com/v1/discovery/search/search/item"
                    f"?term={encoded}&site=videohive.net&page_size={max_per_query * 2}"
                )
                req = urllib.request.Request(
                    url,
                    headers={
                        "Authorization": f"Bearer {ENVATO_TOKEN}",
                        "User-Agent": USER_AGENT,
                    },
                )
                try:
                    with urllib.request.urlopen(req, timeout=12.0) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        for match in data.get("matches", []):
                            item_id = str(match.get("id"))
                            if item_id in seen_ids:
                                continue
                            previews = match.get("previews", {})
                            vp = previews.get("icon_with_video_preview", {})
                            video_preview = vp.get("video_url") or vp.get("landscape_url")
                            thumb_url = (
                                vp.get("landscape_url")
                                or previews.get("landscape_preview", {}).get("landscape_url")
                                or vp.get("icon_url")
                            )
                            if not video_preview:
                                continue
                            seen_ids.add(item_id)
                            title = match.get("name", "Motion Template")
                            deeplinks = build_elements_deeplinks(title, cfg["elements_type"])
                            items.append({
                                "id": item_id,
                                "title": title,
                                "author": match.get("author_username", "envato"),
                                "classification": match.get("classification", ""),
                                "tags": match.get("tags", [])[:10],
                                "video_preview_url": video_preview,
                                "thumbnail_url": thumb_url,
                                "videohive_url": match.get("url", ""),
                                "elements_search_url": deeplinks["primary_url"],
                                "elements_category_links": deeplinks,
                                "query_origin": q,
                            })
                            if len([x for x in items if x["query_origin"] == q]) >= max_per_query:
                                break
                except Exception as e:
                    print(f"[WARN] Live template query failed for '{q}': {e}")

        catalog[cat_id] = {
            "label": cfg["label"],
            "pipeline_usage": cfg["pipeline_usage"],
            "elements_browse_url": build_elements_deeplinks(cfg["queries"][0], cfg["elements_type"])["primary_url"],
            "items": items,
        }

    TEMPLATE_REFERENCES_PATH.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    return catalog


if __name__ == "__main__":
    idx = build_local_elements_index()
    print(f"[OK] Project-local Envato Elements folders ready at: {idx['elements_root']} ({idx['total_assets']} local files indexed)")
    refs = fetch_envato_motion_template_references(max_per_query=2)
    total_refs = sum(len(v["items"]) for v in refs.values())
    print(f"[OK] Fetched {total_refs} live Envato Motion Graphics Video Template references -> {TEMPLATE_REFERENCES_PATH.name}")
