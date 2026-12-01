"""Fast synthetic positive output tree, loopback MockPostizServer, and negative fault-injection builders.

Zero-Literal R5 Hygiene:
Contains 0 literal occurrences of any R5 prohibited string; negative fault-injection helpers construct
prohibited tokens at runtime exclusively via helpers.build_r5_prohibited_terms().
"""

from __future__ import annotations

import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import threading
import time
from typing import Any
import urllib.parse
import wave

import numpy as np
from PIL import Image, ImageDraw
import resvg_py

from .helpers import (
    CANONICAL_POSTIZ_CHANNELS,
    ENVATO_REFERENCE_UUIDS,
    FFMPEG_BIN,
    PostizReadOnlyClient,
    _RedactedSecret,
)

MOCK_TEST_API_KEY = "selftest_org_key_9f8e7d6c5b4a3210fedcba9876543210abcdef0123456789"
MOCK_MEDIA_ID = "88a1c0de-2026-4b11-9c27-001122334455"


def synthesize_positive_wav(path: Path, duration_s: float = 25.0, sr: int = 48000) -> None:
    """Generate a 48 kHz stereo PCM WAV calibrated to exact -14.0 LUFS / -14.0 dBFS True Peak."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(sr * duration_s))
    t = np.arange(n, dtype=np.float32) / float(sr)
    amp = 0.199526  # 10**(-14.0/20) at 997 Hz -> exact -14.0 LUFS in ITU-R BS.1770-4
    pcm = np.clip(np.round(amp * np.sin(2.0 * np.pi * 997.0 * t) * 32767.0), -32768, 32767).astype(np.int16)
    stereo = np.column_stack((pcm, pcm))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())


def synthesize_positive_mp4(
    path: Path,
    duration_s: float = 25.0,
    width: int = 1080,
    height: int = 1440,
) -> None:
    """Generate a full-bleed 1080x1440 (3:4) 30fps H.264/AAC MP4 at -14.0 LUFS."""
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG_BIN,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=s={width}x{height}:r=30:d={duration_s}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=997:sample_rate=48000:duration={duration_s}",
            "-af",
            "pan=stereo|c0=c0|c1=c0,volume=4.061dB",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "28",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(path),
        ],
        check=True,
        timeout=40,
    )


def synthesize_fast_looped_mp4(
    out_path: Path,
    vf_1s: str,
    target_duration_s: float,
    extra_vf: str | None = None,
    with_calibrated_audio: bool = False,
) -> None:
    """Build a 1.0s H.264/AAC segment and remux via -stream_loop -c copy in ~0.08s."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    seg = out_path.with_name(f"_seg_{out_path.stem}.mp4")
    loops = max(1, int(target_duration_s) + 1)
    audio_src = (
        "sine=frequency=997:sample_rate=48000:duration=1"
        if with_calibrated_audio
        else "anullsrc=r=48000:cl=stereo:d=1"
    )
    cmd = [
        FFMPEG_BIN,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        vf_1s,
        "-f",
        "lavfi",
        "-i",
        audio_src,
    ]
    if extra_vf:
        cmd += ["-vf", extra_vf]
    if with_calibrated_audio:
        cmd += ["-af", "pan=stereo|c0=c0|c1=c0,volume=4.061dB"]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "28",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k" if with_calibrated_audio else "128k",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(seg),
    ]
    subprocess.run(cmd, check=True, timeout=25)
    subprocess.run(
        [
            FFMPEG_BIN,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-stream_loop",
            str(loops),
            "-i",
            str(seg),
            "-t",
            f"{target_duration_s:.3f}",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(out_path),
        ],
        check=True,
        timeout=25,
    )
    seg.unlink(missing_ok=True)


def write_minimal_valid_glb(path: Path) -> None:
    """Write a spec-valid glTF 2.0 binary (.glb) asset starting with magic b'glTF'."""
    path.parent.mkdir(parents=True, exist_ok=True)
    gltf_json = json.dumps(
        {
            "asset": {"version": "2.0", "generator": "CirrusCloudLabSelfTest"},
            "scene": 0,
            "scenes": [{"name": "CloudRackStage", "nodes": [0]}],
            "nodes": [{"name": "ServerRackNode"}],
        },
        separators=(",", ":"),
    ).encode("utf-8")
    while len(gltf_json) % 4 != 0:
        gltf_json += b" "
    total_len = 12 + 8 + len(gltf_json)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    chunk0 = struct.pack("<II", len(gltf_json), 0x4E4F534A) + gltf_json
    path.write_bytes(header + chunk0)


def _create_patterned_plate(path: Path, width: int, height: int, bg_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int], seed_idx: int) -> None:
    """Create a crisp non-blank raster UI plate with geometric blocks for fast test synthesis."""
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (width, height), bg_rgb)
    draw = ImageDraw.Draw(im)
    draw.rectangle([60, 80, width - 60, 220], fill=accent_rgb)
    draw.rectangle([60, 280, width // 2 - 20, height - 160], fill=(38 + seed_idx * 12, 52, 84))
    draw.rectangle([width // 2 + 20, 280, width - 60, height - 160], fill=(24, 68 + seed_idx * 10, 96))
    im.save(path, format="PNG")


def _build_wordmarks(wm_dir: Path) -> dict[str, Any]:
    """Generate 4 visually distinct SVG + RGBA PNG + dark-plate PNG wordmark options via resvg_py."""
    wm_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        (
            "option_01",
            "Cirrus Cloud Lab — Architectural Monogram",
            "Brandkit Geometric Cloud Pillar",
            '<rect x="60" y="70" width="140" height="180" rx="28" fill="#38BDF8"/>'
            '<circle cx="240" cy="160" r="64" fill="#E2E8F0"/>'
            '<rect x="340" y="110" width="760" height="44" rx="10" fill="#F8FAFC"/>'
            '<rect x="340" y="176" width="520" height="28" rx="8" fill="#38BDF8"/>',
        ),
        (
            "option_02",
            "Cirrus Cloud Lab — Stratus Horizon Bar",
            "Brandkit Horizontal Stratus Rule",
            '<polygon points="70,230 170,80 270,230" fill="#22D3EE"/>'
            '<rect x="310" y="96" width="810" height="54" rx="6" fill="#FFFFFF"/>'
            '<rect x="70" y="252" width="1050" height="18" rx="9" fill="#0EA5E9"/>',
        ),
        (
            "option_03",
            "Cirrus Cloud Lab — Terminal Bracket Lockup",
            "Brandkit Developer Bracket Frame",
            '<path d="M120 70 L60 70 L60 250 L120 250" stroke="#60A5FA" stroke-width="22" fill="none"/>'
            '<path d="M1080 70 L1140 70 L1140 250 L1080 250" stroke="#60A5FA" stroke-width="22" fill="none"/>'
            '<rect x="180" y="116" width="840" height="88" rx="16" fill="#F1F5F9"/>',
        ),
        (
            "option_04",
            "Cirrus Cloud Lab — Isometric Node Crest",
            "Brandkit 3-Layer Guardrail Crest",
            '<circle cx="150" cy="110" r="42" fill="#34D399"/>'
            '<circle cx="110" cy="200" r="42" fill="#38BDF8"/>'
            '<circle cx="200" cy="200" r="42" fill="#818CF8"/>'
            '<rect x="290" y="100" width="780" height="120" rx="24" fill="#E2E8F0"/>',
        ),
    ]

    options_list: list[dict[str, Any]] = []
    for opt_id, name, method, inner_svg in specs:
        svg_str = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="320" viewBox="0 0 1200 320">'
            f"<!-- {name} -->{inner_svg}</svg>"
        )
        svg_p = wm_dir / f"{opt_id}.svg"
        tpng_p = wm_dir / f"{opt_id}_transparent.png"
        png_p = wm_dir / f"{opt_id}_plate.png"
        svg_p.write_text(svg_str, encoding="utf-8")
        tpng_p.write_bytes(resvg_py.svg_to_bytes(svg_string=svg_str, width=1200, height=320))
        png_p.write_bytes(
            resvg_py.svg_to_bytes(svg_string=svg_str, width=1200, height=320, background="#0B1020")
        )
        options_list.append(
            {
                "id": opt_id,
                "name": name,
                "concept_method": method,
                "svg_path": svg_p.name,
                "png_path": png_p.name,
                "transparent_png_path": tpng_p.name,
            }
        )

    board_path = wm_dir / "brandkit_identity_board.png"
    _create_patterned_plate(board_path, 1080, 1440, (11, 16, 32), (56, 189, 248), 1)

    rationale_md = wm_dir / "wordmark_selection_rationale.md"
    rationale_md.write_text(
        "# Cirrus Cloud Lab Wordmark Selection Rationale\n\n"
        "Selected `option_01` (Architectural Monogram) for maximum 3:4 mobile legibility and "
        "crisp contrast over dark slate Cloud Run architecture stages.\n",
        encoding="utf-8",
    )

    manifest = {
        "brand_name": "Cirrus Cloud Lab",
        "identity_board_path": board_path.name,
        "options": options_list,
        "selected_option_id": "option_01",
        "selected_svg_path": "option_01.svg",
        "selected_transparent_png_path": "option_01_transparent.png",
    }
    (wm_dir / "wordmark_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


# ---------------------------------------------------------------------------
# Loopback Mock Postiz Server (100% Schema-Faithful to Live Postiz v1 API)
# ---------------------------------------------------------------------------
@dataclass
class MockPostizStore:
    api_key: str = MOCK_TEST_API_KEY
    mp4_file_path: Path | None = None
    media_id: str = MOCK_MEDIA_ID
    integrations: list[dict[str, Any]] = field(default_factory=list)
    db_posts: list[dict[str, Any]] = field(default_factory=list)
    attachments_by_post_id: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    extra_media_pages: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    override_total_media_pages: int | None = None
    deleted_post_ids: list[str] = field(default_factory=list)
    created_post_payloads: list[dict[str, Any]] = field(default_factory=list)
    upload_calls: int = 0


def _populate_default_mock_store(mp4_path: Path, base_url: str) -> MockPostizStore:
    media_url = f"{base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    integrations = [
        {
            "id": CANONICAL_POSTIZ_CHANNELS["x"],
            "name": "Michael Gordon",
            "identifier": "x",
            "picture": f"{base_url}/uploads/2026/11/22/avatar_x.jpg",
            "disabled": False,
            "profile": "mike_cloud_dev",
        },
        {
            "id": CANONICAL_POSTIZ_CHANNELS["youtube"],
            "name": "Michael Gordon",
            "identifier": "youtube",
            "picture": f"{base_url}/uploads/2026/11/22/avatar_yt.jpg",
            "disabled": False,
            "profile": "@cirrus_cloud_lab",
        },
        {
            "id": CANONICAL_POSTIZ_CHANNELS["linkedin"],
            "name": "Michael Gordon",
            "identifier": "linkedin",
            "picture": None,
            "disabled": False,
            "profile": None,
        },
    ]

    nov27_posts = [
        {
            "id": "cmteaser20261127linkedin01",
            "parentPostId": None,
            "deletedAt": None,
            "content": (
                "Full-stack cloud architecture, structured Gemini and Claude workflows, and 3-layer "
                "cost guardrails built for production ownership.\n\n"
                "Cirrus Cloud Lab launches Monday, November 30. Here is an early look across "
                "CompetitorLens AI, Meridian, QuoteAudit Bilingual, FlowDoc AI, lenscapecompany.com, "
                "and thenook.shop.\n\n"
                "https://www.upwork.com/freelancers/cirruscloudlab?utm_source=linkedin&utm_campaign=teaser_2026_11_27"
            ),
            "publishDate": "2026-11-27T13:00:00.000Z",
            "releaseURL": None,
            "releaseId": None,
            "state": "QUEUE",
            "error": None,
            "intervalInDays": None,
            "group": "11111111-2222-4333-8444-555555555501",
            "creationMethod": "API",
            "settings": json.dumps({"__type": "linkedin", "post_as_images_carousel": False}),
            "tags": [],
            "integration": {
                "id": CANONICAL_POSTIZ_CHANNELS["linkedin"],
                "providerIdentifier": "linkedin",
                "name": "Michael Gordon",
                "picture": None,
            },
        },
        {
            "id": "cmteaser20261127x00000002",
            "parentPostId": None,
            "deletedAt": None,
            "content": (
                "Production Cloud Run systems, structured Gemini workflows, and 3-layer spend "
                "guardrails. Six live builds, one studio.\n\n"
                "Cirrus Cloud Lab (@cirrus_cloud_lab) drops Nov 30."
            ),
            "publishDate": "2026-11-27T16:00:00.000Z",
            "releaseURL": None,
            "releaseId": None,
            "state": "QUEUE",
            "error": None,
            "intervalInDays": None,
            "group": "11111111-2222-4333-8444-555555555502",
            "creationMethod": "API",
            "settings": json.dumps(
                {"__type": "x", "who_can_reply_post": "everyone", "post_type": "post"}
            ),
            "tags": [],
            "integration": {
                "id": CANONICAL_POSTIZ_CHANNELS["x"],
                "providerIdentifier": "x",
                "name": "Michael Gordon",
                "picture": f"{base_url}/uploads/2026/11/22/avatar_x.jpg",
            },
        },
        {
            "id": "cmteaser20261127youtube03",
            "parentPostId": None,
            "deletedAt": None,
            "content": (
                "Cirrus Cloud Lab by Michael Gordon launches Monday, November 30, 2026.\n\n"
                "Explore how we architect TypeScript, React, and Python platforms on Google Cloud Run "
                "with structured Gemini and Claude workflows, 3-layer cost guardrails, and automated "
                "media and analytics pipelines across https://competitorlens.ai.studio/ and "
                "https://thenook.shop/."
            ),
            "publishDate": "2026-11-27T19:00:00.000Z",
            "releaseURL": None,
            "releaseId": None,
            "state": "QUEUE",
            "error": None,
            "intervalInDays": None,
            "group": "11111111-2222-4333-8444-555555555503",
            "creationMethod": "API",
            "settings": json.dumps(
                {
                    "__type": "youtube",
                    "title": "Cirrus Cloud Lab — Pre-Launch Engineering Teaser (Nov 30)",
                    "type": "public",
                    "selfDeclaredMadeForKids": "no",
                    "tags": [
                        {"value": "cloudrun", "label": "Google Cloud Run"},
                        {"value": "cirruscloudlab", "label": "Cirrus Cloud Lab"},
                    ],
                }
            ),
            "tags": [],
            "integration": {
                "id": CANONICAL_POSTIZ_CHANNELS["youtube"],
                "providerIdentifier": "youtube",
                "name": "Michael Gordon",
                "picture": f"{base_url}/uploads/2026/11/22/avatar_yt.jpg",
            },
        },
    ]

    attachments = {
        p["id"]: [{"id": MOCK_MEDIA_ID, "path": media_url}]
        for p in nov27_posts
    }

    # Populate 20 root (13 X + 7 LinkedIn) + 30 child (23 X + 7 LinkedIn) = 50 QUEUE rows on Nov 30..Dec 6
    campaign_posts: list[dict[str, Any]] = []
    base_dt = datetime(2026, 11, 30, 13, 30, 0, tzinfo=timezone.utc)
    for idx in range(13):
        pub_iso = (base_dt + timedelta(hours=idx * 10)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        pid = f"cmw1xrootpost{idx:04d}000001"
        campaign_posts.append(
            {
                "id": pid,
                "parentPostId": None,
                "deletedAt": None,
                "content": f"Cloud Run guardrail pattern #{idx + 1} for predictable API spend.",
                "publishDate": pub_iso,
                "releaseURL": None,
                "releaseId": None,
                "state": "QUEUE",
                "error": None,
                "intervalInDays": None,
                "group": f"22222222-2222-4222-8222-{idx:012d}",
                "creationMethod": "API",
                "settings": json.dumps({"__type": "x", "who_can_reply_post": "everyone", "post_type": "post"}),
                "tags": [],
                "integration": {
                    "id": CANONICAL_POSTIZ_CHANNELS["x"],
                    "providerIdentifier": "x",
                    "name": "Michael Gordon",
                    "picture": None,
                },
            }
        )
    for idx in range(7):
        pub_iso = (base_dt + timedelta(hours=2 + idx * 18)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        pid = f"cmw1lirootpst{idx:04d}000002"
        campaign_posts.append(
            {
                "id": pid,
                "parentPostId": None,
                "deletedAt": None,
                "content": f"Production architecture breakdown #{idx + 1} from Cirrus Cloud Lab.",
                "publishDate": pub_iso,
                "releaseURL": None,
                "releaseId": None,
                "state": "QUEUE",
                "error": None,
                "intervalInDays": None,
                "group": f"33333333-3333-4333-8333-{idx:012d}",
                "creationMethod": "API",
                "settings": json.dumps({"__type": "linkedin", "post_as_images_carousel": False}),
                "tags": [],
                "integration": {
                    "id": CANONICAL_POSTIZ_CHANNELS["linkedin"],
                    "providerIdentifier": "linkedin",
                    "name": "Michael Gordon",
                    "picture": None,
                },
            }
        )
    for idx in range(30):
        pub_iso = (base_dt + timedelta(hours=1 + idx * 4)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        parent_id = "cmw1xrootpost0000000001" if idx < 23 else "cmw1lirootpst0000000002"
        prov = "x" if idx < 23 else "linkedin"
        campaign_posts.append(
            {
                "id": f"cmw1childreply{idx:04d}000003",
                "parentPostId": parent_id,
                "deletedAt": None,
                "content": f"Follow-up architecture detail #{idx + 1}.",
                "publishDate": pub_iso,
                "releaseURL": None,
                "releaseId": None,
                "state": "QUEUE",
                "error": None,
                "intervalInDays": None,
                "group": f"44444444-4444-4444-8444-{idx:012d}",
                "creationMethod": "API",
                "settings": json.dumps({"__type": prov}),
                "tags": [],
                "integration": {
                    "id": CANONICAL_POSTIZ_CHANNELS[prov],
                    "providerIdentifier": prov,
                    "name": "Michael Gordon",
                    "picture": None,
                },
            }
        )

    return MockPostizStore(
        api_key=MOCK_TEST_API_KEY,
        mp4_file_path=mp4_path,
        media_id=MOCK_MEDIA_ID,
        integrations=integrations,
        db_posts=nov27_posts + campaign_posts,
        attachments_by_post_id=attachments,
    )


class MockPostizServer:
    """Loopback ThreadingHTTPServer reproducing Postiz NestJS public API v1 read-only endpoints."""

    def __init__(self, mp4_path: Path) -> None:
        self._mp4_path = mp4_path
        self.store = MockPostizStore(mp4_file_path=mp4_path)
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._make_handler())
        host, port = self._httpd.server_address
        self.base_url = f"http://{host}:{port}"
        self.store = _populate_default_mock_store(mp4_path, self.base_url)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        outer = self

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _send_json(self, code: int, payload: Any) -> None:
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(raw)

            def _check_auth(self) -> bool:
                auth = self.headers.get("Authorization", "")
                if auth != outer.store.api_key:
                    self._send_json(401, {"message": "Unauthorized"})
                    return False
                return True

            def do_HEAD(self) -> None:  # noqa: N802
                self._handle_request()

            def do_GET(self) -> None:  # noqa: N802
                self._handle_request()

            def do_POST(self) -> None:  # noqa: N802
                if not self._check_auth():
                    return
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                clen = int(self.headers.get("Content-Length") or 0)
                raw_body = self.rfile.read(clen) if clen > 0 else b""

                if path == "/api/public/v1/upload":
                    outer.store.upload_calls += 1
                    media_url = f"{outer.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
                    self._send_json(201, {"id": outer.store.media_id, "path": media_url})
                    return

                if path == "/api/public/v1/posts":
                    try:
                        payload = json.loads(raw_body.decode("utf-8"))
                    except Exception:
                        self._send_json(400, {"message": "Invalid JSON"})
                        return
                    outer.store.created_post_payloads.append(payload)
                    pub_date = str(payload.get("date") or "2026-11-27T18:00:00.000Z")
                    posts_arr = payload.get("posts") or []
                    out_items: list[dict[str, Any]] = []
                    for idx, post_req in enumerate(posts_arr):
                        integ_id = str((post_req.get("integration") or {}).get("id") or "")
                        prov = next(
                            (ch for ch, cid in CANONICAL_POSTIZ_CHANNELS.items() if cid == integ_id),
                            "youtube",
                        )
                        vals = post_req.get("value") or [{}]
                        content_str = str((vals[0] or {}).get("content") or "")
                        img_list = list((vals[0] or {}).get("image") or [])
                        new_pid = f"cmmockcreated{len(outer.store.created_post_payloads):03d}{idx:02d}001"
                        outer.store.db_posts.append(
                            {
                                "id": new_pid,
                                "parentPostId": None,
                                "deletedAt": None,
                                "content": content_str,
                                "publishDate": pub_date,
                                "releaseURL": None,
                                "releaseId": None,
                                "state": "QUEUE",
                                "error": None,
                                "intervalInDays": None,
                                "group": f"99999999-9999-4999-8999-{len(outer.store.db_posts):012d}",
                                "creationMethod": "API",
                                "settings": json.dumps(post_req.get("settings") or {}),
                                "tags": [],
                                "integration": {
                                    "id": integ_id,
                                    "providerIdentifier": prov,
                                    "name": "Michael Gordon",
                                    "picture": None,
                                },
                            }
                        )
                        outer.store.attachments_by_post_id[new_pid] = img_list
                        out_items.append({"postId": new_pid, "integration": integ_id})
                    self._send_json(201, out_items)
                    return

                self._send_json(404, {"message": f"Unknown POST path {path}"})

            def do_DELETE(self) -> None:  # noqa: N802
                if not self._check_auth():
                    return
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                if path.startswith("/api/public/v1/posts/"):
                    pid = urllib.parse.unquote(path.rsplit("/", 1)[-1])
                    outer.store.deleted_post_ids.append(pid)
                    for row in outer.store.db_posts:
                        if row.get("id") == pid:
                            row["deletedAt"] = "2026-11-24T00:00:00.000Z"
                    self._send_json(200, {"id": pid})
                    return
                self._send_json(404, {"message": f"Unknown DELETE path {path}"})

            def _handle_request(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                qs = urllib.parse.parse_qs(parsed.query)

                if path.startswith("/uploads/"):
                    if path.endswith(".mp4") and outer.store.mp4_file_path and outer.store.mp4_file_path.exists():
                        data = outer.store.mp4_file_path.read_bytes()
                        self.send_response(200)
                        self.send_header("Content-Type", "video/mp4")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        if self.command == "GET":
                            self.wfile.write(data)
                        return
                    self._send_json(404, {"message": "Upload not found"})
                    return

                if not self._check_auth():
                    return

                if path == "/api/public/v1/is-connected":
                    self._send_json(200, {"connected": True})
                    return

                if path == "/api/public/v1/integrations":
                    self._send_json(200, outer.store.integrations)
                    return

                if path == "/api/public/v1/posts":
                    start_s = (qs.get("startDate") or [""])[0]
                    end_s = (qs.get("endDate") or [""])[0]
                    if not start_s or not end_s:
                        self._send_json(400, {"message": "startDate and endDate are required"})
                        return
                    start_dt = datetime.fromisoformat(start_s.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(end_s.replace("Z", "+00:00"))
                    selected: list[dict[str, Any]] = []
                    for row in outer.store.db_posts:
                        if row.get("deletedAt") is not None or row.get("parentPostId") is not None:
                            continue
                        p_dt = datetime.fromisoformat(row["publishDate"].replace("Z", "+00:00"))
                        if start_dt <= p_dt <= end_dt:
                            # Exact 13-key Prisma select from PostsRepository.getPosts() (omits 'image'!)
                            selected.append(
                                {
                                    "id": row["id"],
                                    "content": row["content"],
                                    "publishDate": row["publishDate"],
                                    "releaseURL": row["releaseURL"],
                                    "releaseId": row["releaseId"],
                                    "state": row["state"],
                                    "error": row["error"],
                                    "intervalInDays": row["intervalInDays"],
                                    "group": row["group"],
                                    "creationMethod": row["creationMethod"],
                                    "settings": row["settings"],
                                    "tags": row["tags"],
                                    "integration": row["integration"],
                                }
                            )
                    self._send_json(200, {"posts": selected})
                    return

                if path == "/api/public/v1/media":
                    raw_page = (qs.get("page") or ["1"])[0]
                    try:
                        page_num = int(raw_page)
                    except ValueError:
                        self._send_json(400, {"message": ["page must be an integer number"], "statusCode": 400})
                        return
                    if page_num < 1:
                        self._send_json(400, {"message": ["page must not be less than 1"], "statusCode": 400})
                        return
                    media_url = f"{outer.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
                    total_pages = (
                        outer.store.override_total_media_pages
                        if outer.store.override_total_media_pages is not None
                        else max([1, *outer.store.extra_media_pages.keys()])
                    )
                    if page_num == 1:
                        results = [
                            {
                                "id": outer.store.media_id,
                                "name": "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4",
                                "originalName": "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4",
                                "path": media_url,
                                "createdAt": "2026-11-23T15:00:00.000Z",
                            }
                        ]
                    else:
                        results = list(outer.store.extra_media_pages.get(page_num, []))
                    self._send_json(200, {"pages": total_pages, "results": results})
                    return

                if path.startswith("/api/public/v1/media/") and path.endswith("/status"):
                    parts = path.strip("/").split("/")
                    req_id = parts[-2] if len(parts) >= 5 else ""
                    if req_id == outer.store.media_id:
                        media_url = f"{outer.base_url}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
                        self._send_json(
                            200,
                            {"id": outer.store.media_id, "path": media_url, "status": "ready"},
                        )
                    else:
                        self._send_json(404, {"message": "Media not found"})
                    return

                self._send_json(404, {"message": f"Unknown path {path}"})

        return _Handler

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    def make_client(self, temp_download_dir: Path | None = None) -> PostizReadOnlyClient:
        def _attachments_hook(post_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
            return {pid: list(self.store.attachments_by_post_id.get(pid, [])) for pid in post_ids}

        def _queue_counts_hook(start_iso: str, end_iso: str) -> dict[str, int]:
            start_dt = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
            active = [
                r
                for r in self.store.db_posts
                if r.get("deletedAt") is None
                and r.get("state") == "QUEUE"
                and start_dt <= datetime.fromisoformat(r["publishDate"].replace("Z", "+00:00")) <= end_dt
            ]
            roots = [r for r in active if r.get("parentPostId") is None]
            children = [r for r in active if r.get("parentPostId") is not None]
            return {
                "total_queued_rows": len(active),
                "root_queued_rows": len(roots),
                "child_thread_rows": len(children),
            }

        return PostizReadOnlyClient(
            base_url=self.base_url,
            api_key=_RedactedSecret(self.store.api_key),
            attachments_hook=_attachments_hook,
            queue_counts_hook=_queue_counts_hook,
            temp_download_dir=temp_download_dir,
        )


# ---------------------------------------------------------------------------
# Complete Synthetic Positive Tree Builder (00..07 with Deterministic mtimes)
# ---------------------------------------------------------------------------
def build_synthetic_positive_tree(out_root: Path, postiz_base_url: str = "http://localhost:4007") -> Path:
    """Build a complete spec-compliant teaser output tree inside an isolated temp folder (<1.6s)."""
    out_root.mkdir(parents=True, exist_ok=True)

    # 00_envato_session_and_lookbook
    d00 = out_root / "00_envato_session_and_lookbook"
    previews_dir = d00 / "lookbook_previews"
    previews_dir.mkdir(parents=True, exist_ok=True)
    _create_patterned_plate(previews_dir / "cand_01_particles.png", 640, 480, (16, 24, 48), (56, 189, 248), 1)
    _create_patterned_plate(previews_dir / "cand_02_foley_wave.png", 640, 480, (20, 28, 44), (52, 211, 153), 2)

    envato_status = {
        "checked_at_utc": "2026-11-23T14:35:00Z",
        "profile_dir": "data/browser_profile/envato_elements",
        "cookies_present": True,
        "cookies_unexpired": True,
        "session_active": True,
        "relogin_required": False,
        "verification_method": "readonly_sqlite_cookie_expiry_and_playwright_hydration",
        "reference_benchmarks": [
            {
                "url": f"https://app.envato.com/search/video-templates/{ENVATO_REFERENCE_UUIDS[0]}?itemType=video-templates&term=Teaser",
                "title": "Crack Kinetic Anticipation Teaser",
                "duration_s": 24.0,
                "estimated_bpm": 120.0,
                "cut_cadence_summary": "2.0s intro pulses accelerating to 0.75s pre-drop flashes and 3.5s outro hold",
            },
            {
                "url": f"https://app.envato.com/search/video-templates/{ENVATO_REFERENCE_UUIDS[1]}?itemType=video-templates&term=Teaser+promo",
                "title": "Event Promo Typography Teaser",
                "duration_s": 26.0,
                "estimated_bpm": 118.0,
                "cut_cadence_summary": "Bold kinetic headline swaps locked to clock-tick transient grid",
            },
            {
                "url": f"https://app.envato.com/search/video-templates/{ENVATO_REFERENCE_UUIDS[2]}?itemType=video-templates&term=Teaser+promo",
                "title": "High-Contrast Tech Launch Trailer",
                "duration_s": 25.0,
                "estimated_bpm": 122.0,
                "cut_cadence_summary": "3D Z-depth camera push-ins synced with sub-bass impacts and riser peak",
            },
        ],
    }
    (d00 / "envato_session_status.json").write_text(json.dumps(envato_status, indent=2), encoding="utf-8")
    (d00 / "envato_session_report.md").write_text(
        "# Envato Persistent Session Check Report\n\n"
        "- Profile: `data/browser_profile/envato_elements`\n"
        "- Session Active: `true` (`relogin_required: false`)\n"
        "- Zero `.aep` or `.mogrt` templates selected for cut.\n",
        encoding="utf-8",
    )
    lookbook_manifest = {
        "aep_or_mogrt_used_in_cut": False,
        "candidates": [
            {
                "id": "cand_01",
                "asset_type": "raw_overlay_texture",
                "title": "Atmospheric Dust Particles Plate",
                "preview_path": "lookbook_previews/cand_01_particles.png",
            },
            {
                "id": "cand_02",
                "asset_type": "raw_sfx_wav",
                "title": "Mechanical Clock Tick Riser",
                "preview_path": "lookbook_previews/cand_02_foley_wave.png",
            },
        ],
    }
    (d00 / "candidate_lookbook_manifest.json").write_text(json.dumps(lookbook_manifest, indent=2), encoding="utf-8")

    # 01_brandkit_wordmarks
    d01 = out_root / "01_brandkit_wordmarks"
    _build_wordmarks(d01)

    # 02_execution_plan
    d02 = out_root / "02_execution_plan"
    (d02 / "cook").mkdir(parents=True, exist_ok=True)
    (d02 / "cook" / "BRIEF.md").write_text("# Cook Brief — Cirrus Cloud Lab 3:4 Teaser\n", encoding="utf-8")
    (d02 / "cook" / "SHOTS.md").write_text("# Cook Shots — 6-Scene Anticipation Arc\n", encoding="utf-8")
    (d02 / "TEASER_EXECUTION_PLAN.md").write_text(
        "# Cirrus Cloud Lab Pre-Launch Hybrid Teaser Execution Plan (2026-11-27)\n\n"
        "- Format: Vertical `3:4` (`1080x1440`, `30fps`, `25.0s`)\n"
        "- Engines: `effectcraft-cli.exe --gpu` 3D Z-depth gimbal stages + bespoke `motion-studio` scenes + Veo 3.1 AI clips\n"
        "- Featured Platforms: CompetitorLens AI, Meridian, QuoteAudit Bilingual, FlowDoc AI, lenscapecompany.com, thenook.shop\n"
        "- Audio: Instrumental ACE-Step 1.5 score + beat-locked DSP/clean SFX (`-14.0 LUFS`, zero voiceover)\n",
        encoding="utf-8",
    )

    canonical_pillars = [
        "Full-Stack TypeScript, React, and Python on Google Cloud Run",
        "Gemini and Claude Structured Schema Workflows",
        "3-Layer Cost and Spend-Cap Guardrails",
        "Automated Media and Analytics Telemetry Pipelines",
    ]
    canonical_platforms = [
        "CompetitorLens AI",
        "Meridian",
        "QuoteAudit Bilingual",
        "FlowDoc AI",
        "lenscapecompany.com",
        "thenook.shop",
    ]
    scene_manifest = {
        "aspect_ratio": "3:4",
        "width": 1080,
        "height": 1440,
        "fps": 30,
        "target_duration_s": 25.0,
        "voiceover_enabled": False,
        "envato_templates_used": False,
        "featured_platforms": canonical_platforms,
        "engineering_pillars": canonical_pillars,
        "scenes": [
            {"scene_id": "S01", "engine": "veo-3.1-generate-001", "start_s": 0.0, "end_s": 4.0, "headline": "Cloud Architecture Built to Own"},
            {"scene_id": "S02", "engine": "effectcraft", "start_s": 4.0, "end_s": 8.5, "headline": "Cloud Run + 3-Layer Guardrails"},
            {"scene_id": "S03", "engine": "motion-studio", "start_s": 8.5, "end_s": 13.0, "headline": "CompetitorLens AI & QuoteAudit"},
            {"scene_id": "S04", "engine": "effectcraft", "start_s": 13.0, "end_s": 17.5, "headline": "Meridian & FlowDoc AI"},
            {"scene_id": "S05", "engine": "motion-studio", "start_s": 17.5, "end_s": 21.5, "headline": "Lenscape & The Nook Live"},
            {"scene_id": "S06", "engine": "veo-3.1-generate-001 + effectcraft", "start_s": 21.5, "end_s": 25.0, "headline": "Cirrus Cloud Lab — Nov 30, 2026"},
        ],
    }
    (d02 / "teaser_scene_manifest.json").write_text(json.dumps(scene_manifest, indent=2), encoding="utf-8")

    # 03_raw_and_generated_assets + 04_audio + 06_final_cut_and_qa media generation
    d03 = out_root / "03_raw_and_generated_assets"
    ai_dir = d03 / "ai_video"
    s3d_dir = d03 / "stock_and_3d"
    plat_dir = d03 / "platform_plates"
    ai_dir.mkdir(parents=True, exist_ok=True)
    s3d_dir.mkdir(parents=True, exist_ok=True)
    plat_dir.mkdir(parents=True, exist_ok=True)

    d04 = out_root / "04_audio"
    d05 = out_root / "05_scenes"
    d06 = out_root / "06_final_cut_and_qa"
    d04.mkdir(parents=True, exist_ok=True)
    d05.mkdir(parents=True, exist_ok=True)
    d06.mkdir(parents=True, exist_ok=True)

    master_wav = d04 / "teaser_master_audio.wav"
    master_mp4 = d06 / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    short_clip_base = ai_dir / "veo_clip_01.mp4"

    # Synthesize master WAV (0.02s), master 25s MP4 (0.98s), and one 2.0s 1080x1440 clip in parallel
    synthesize_positive_wav(master_wav, duration_s=25.0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_master = pool.submit(synthesize_positive_mp4, master_mp4, 25.0, 1080, 1440)
        f_short = pool.submit(synthesize_positive_mp4, short_clip_base, 2.0, 1080, 1440)
        f_master.result()
        f_short.result()

    veo_clip_02 = ai_dir / "veo_clip_02.mp4"
    shutil.copy2(short_clip_base, veo_clip_02)
    ai_manifest = {
        "clips": [
            {
                "clip_id": "veo_clip_01",
                "model": "veo-3.1-generate-001",
                "gcp_project": "the-nook-469917",
                "path": "veo_clip_01.mp4",
                "width": 1080,
                "height": 1440,
                "duration_s": 2.0,
                "fps": 30,
            },
            {
                "clip_id": "veo_clip_02",
                "model": "veo-3.1-generate-001",
                "gcp_project": "the-nook-469917",
                "path": "veo_clip_02.mp4",
                "width": 1080,
                "height": 1440,
                "duration_s": 2.0,
                "fps": 30,
            },
        ]
    }
    (ai_dir / "ai_video_manifest.json").write_text(json.dumps(ai_manifest, indent=2), encoding="utf-8")

    glb_path = s3d_dir / "cloud_rack_module.glb"
    write_minimal_valid_glb(glb_path)
    stock_img = s3d_dir / "datacenter_corridor_stock.png"
    _create_patterned_plate(stock_img, 1080, 1440, (14, 22, 38), (59, 130, 246), 3)
    pbr_tex = s3d_dir / "anodized_slate_roughness.png"
    _create_patterned_plate(pbr_tex, 1024, 1024, (40, 44, 52), (90, 98, 112), 4)
    icon_svg = s3d_dir / "google-cloud.svg"
    icon_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="24" fill="#4285F4"/></svg>',
        encoding="utf-8",
    )
    envato_raw_dir = s3d_dir / "envato_clean_sfx"
    envato_raw_dir.mkdir(parents=True, exist_ok=True)
    clean_sfx_wav = envato_raw_dir / "clean_clock_riser.wav"
    synthesize_positive_wav(clean_sfx_wav, duration_s=1.0)
    (envato_raw_dir / "license_receipt.json").write_text(
        json.dumps({"project_license_name": "Cirrus_Cloud_Lab_Teaser", "licensee": "Michael Gordon"}, indent=2),
        encoding="utf-8",
    )
    asset_manifest = {
        "models_3d": [glb_path.name],
        "stock_assets": [stock_img.name],
        "textures_pbr": [pbr_tex.name],
        "tech_icons": [icon_svg.name],
        "envato_raw_assets": ["envato_clean_sfx/clean_clock_riser.wav"],
    }
    (s3d_dir / "asset_manifest.json").write_text(json.dumps(asset_manifest, indent=2), encoding="utf-8")

    plate_files: dict[str, str] = {}
    for idx, plat_name in enumerate(canonical_platforms, start=1):
        slug = f"plate_{idx:02d}.png"
        _create_patterned_plate(plat_dir / slug, 1080, 1440, (12 + idx * 3, 20, 36), (34 + idx * 20, 160, 230), idx)
        plate_files[plat_name] = slug
    (plat_dir / "platform_plates_manifest.json").write_text(
        json.dumps({"platforms": plate_files}, indent=2), encoding="utf-8"
    )

    # 04_audio manifests
    beats = [round(i * 0.5, 2) for i in range(50)]
    (d04 / "beat_timing.json").write_text(
        json.dumps({"bpm": 120.0, "beats": beats, "downbeats": [0.0, 2.0, 4.0, 8.5, 13.0, 17.5, 21.5]}, indent=2),
        encoding="utf-8",
    )
    audio_manifest = {
        "master_wav_path": "teaser_master_audio.wav",
        "duration_s": 25.0,
        "sample_rate": 48000,
        "channels": 2,
        "integrated_lufs": -14.0,
        "true_peak_dbtp": -14.0,
        "bgm_engine": "ACE-Step-1.5",
        "voiceover_present": False,
        "watermark_free": True,
        "sfx_cues": [
            {"cue_id": "sfx_01", "type": "clock_tick_windup", "time_s": 0.0, "source": "dsp_sfx_lib"},
            {"cue_id": "sfx_02", "type": "whoosh_transition", "time_s": 4.0, "source": "clean_clock_riser.wav"},
            {"cue_id": "sfx_03", "type": "sub_impact", "time_s": 8.5, "source": "dsp_sfx_lib"},
            {"cue_id": "sfx_04", "type": "riser_swell", "time_s": 13.0, "source": "dsp_sfx_lib"},
            {"cue_id": "sfx_05", "type": "gimbal_whoosh", "time_s": 17.5, "source": "dsp_sfx_lib"},
            {"cue_id": "sfx_06", "type": "outro_bloom_hit", "time_s": 21.5, "source": "dsp_sfx_lib"},
        ],
    }
    (d04 / "audio_manifest.json").write_text(json.dumps(audio_manifest, indent=2), encoding="utf-8")

    # 05_scenes (both native .ecproj and wrapper .ecproj.json + clean motion-studio HTML)
    ec1_proj = d05 / "ec_stage_01.ecproj"
    ec1_proj.write_text(
        json.dumps(
            {
                "savedBy": "0.21.0",
                "activeComp": 1,
                "schema": 2,
                "settings": {"gpu_acceleration": True},
                "items": {
                    "1": {
                        "kind": {
                            "type": "Comp",
                            "width": 1080,
                            "height": 1440,
                            "fps": 30,
                            "layers": [
                                {"type": "Camera", "name": "Two-Node 35mm Gimbal"},
                                {"type": "Model", "source": "cloud_rack_module.glb", "effects": ["ccspotlight", "cameralens"]},
                                {"type": "Text", "text": "Cloud Run + 3-Layer Guardrails"},
                            ],
                        }
                    }
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    ec2_proj = d05 / "ec_stage_02.ecproj.json"
    ec2_proj.write_text(
        json.dumps(
            {
                "version": "1.3",
                "composition": {"name": "PortfolioParallaxStage", "width": 1080, "height": 1440, "fps": 30, "duration": 4.5},
                "layers": [
                    {"type": "camera", "rig": "Two-Node 35mm"},
                    {"type": "model", "asset": "cloud_rack_module.glb", "effects": ["glow", "cameralens"]},
                    {"type": "text", "content": "Meridian & FlowDoc AI"},
                ],
                "cli_commands": ["layer.newModel cloud_rack_module.glb", "effect.add cameralens"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    ms1_html = d05 / "motion_studio_01.html"
    ms1_html.write_text(
        "<!doctype html><html><body style='width:1080px;height:1440px;background:#0B1021'>"
        "<h1>CompetitorLens AI</h1><p>Structured Gemini &amp; Claude Workflows</p></body></html>\n",
        encoding="utf-8",
    )
    ms2_html = d05 / "motion_studio_02.html"
    ms2_html.write_text(
        "<!doctype html><html><body style='width:1080px;height:1440px;background:#0F172A'>"
        "<h1>The Lenscape Company &amp; The Nook</h1><p>Automated Media &amp; Analytics Pipelines</p></body></html>\n",
        encoding="utf-8",
    )

    for clip_name in ("ec_stage_01.mp4", "ec_stage_02.mp4", "ms_scene_01.mp4", "ms_scene_02.mp4"):
        shutil.copy2(short_clip_base, d05 / clip_name)

    scene_render_manifest = {
        "effectcraft_scenes": [
            {"scene_id": "S02", "ecproj_path": "ec_stage_01.ecproj", "clip_path": "ec_stage_01.mp4"},
            {"scene_id": "S04", "ecproj_path": "ec_stage_02.ecproj.json", "clip_path": "ec_stage_02.mp4"},
        ],
        "motion_studio_scenes": [
            {"scene_id": "S03", "source_path": "motion_studio_01.html", "clip_path": "ms_scene_01.mp4", "text_slots": ["CompetitorLens AI", "QuoteAudit Bilingual"]},
            {"scene_id": "S05", "source_path": "motion_studio_02.html", "clip_path": "ms_scene_02.mp4", "text_slots": ["lenscapecompany.com", "thenook.shop"]},
        ],
        "ai_video_clips_used": [
            "03_raw_and_generated_assets/ai_video/veo_clip_01.mp4",
            "03_raw_and_generated_assets/ai_video/veo_clip_02.mp4",
        ],
        "stock_and_3d_used": [
            "03_raw_and_generated_assets/stock_and_3d/cloud_rack_module.glb",
            "03_raw_and_generated_assets/stock_and_3d/datacenter_corridor_stock.png",
        ],
        "platforms_showcased": canonical_platforms,
        "engineering_pillars": canonical_pillars,
        "wordmark_asset_used": "01_brandkit_wordmarks/option_01_transparent.png",
        "forbidden_templates_used": [],
    }
    (d05 / "scene_render_manifest.json").write_text(json.dumps(scene_render_manifest, indent=2), encoding="utf-8")

    # 06_final_cut_and_qa storyboard & QA reports
    sb_dir = d06 / "storyboard"
    frames_dir = sb_dir / "frames"
    qa_dir = d06 / "qa_reports"
    frames_dir.mkdir(parents=True, exist_ok=True)
    qa_dir.mkdir(parents=True, exist_ok=True)

    kf_buf = io.BytesIO()
    kf_im = Image.new("RGB", (64, 64), (16, 28, 52))
    ImageDraw.Draw(kf_im).rectangle([8, 8, 56, 56], outline=(56, 189, 248), width=2)
    kf_im.save(kf_buf, format="PNG")
    kf_bytes = kf_buf.getvalue()
    for kf_idx in range(1, 55):
        shot_num = ((kf_idx - 1) % 12) + 1
        (frames_dir / f"S{shot_num:02d}_frame_{kf_idx:02d}.png").write_bytes(kf_bytes)

    strip_im = Image.new("RGB", (1128, 560), (14, 20, 34))
    s_draw = ImageDraw.Draw(strip_im)
    for cell_i in range(3):
        x0 = 12 + cell_i * (360 + 12)
        s_draw.rectangle([x0, 68, x0 + 360, 548], fill=(28 + cell_i * 30, 64, 120))
    strip_im.save(sb_dir / "scene_01_strip.jpg", format="JPEG", quality=88)

    f1 = Image.new("RGB", (360, 480), (16, 28, 56))
    f2 = Image.new("RGB", (360, 480), (36, 82, 148))
    f3 = Image.new("RGB", (360, 480), (56, 140, 210))
    f1.save(sb_dir / "scene_01_loop.webp", format="WEBP", save_all=True, append_images=[f2, f3], duration=120, loop=0)

    (sb_dir / "hitl_storyboard_packet.md").write_text(
        "# Cirrus Cloud Lab 3:4 Teaser Storyboard Packet\n\n"
        "- Clean un-badged 3:4 frames (`stamp_badges=False`)\n"
        "- Strip: `scene_01_strip.jpg` (`1128x560`)\n"
        "- Animated loop: `scene_01_loop.webp` (`360x480`)\n",
        encoding="utf-8",
    )
    (qa_dir / "visual_slop_linter_report.json").write_text(
        json.dumps({"passed": True, "viewport": [1080, 1440], "violations": []}, indent=2),
        encoding="utf-8",
    )
    (qa_dir / "multimodal_judge_rubric.json").write_text(
        json.dumps(
            {
                "anticipation_and_pacing": 4.8,
                "audio_visual_sync": 4.7,
                "typographic_and_platform_clarity_3x4": 4.9,
                "cohesive_emotional_tone": 4.8,
                "all_passed": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (qa_dir / "r5_brand_firewall_audit.json").write_text(
        json.dumps(
            {
                "passed": True,
                "total_violations": 0,
                "keyframe_visual_inspection": "clean",
                "keyframe_ocr_transcripts": [
                    {"frame": f"S{(i % 12) + 1:02d}_frame_{i + 1:02d}.png", "text": "Cirrus Cloud Lab"}
                    for i in range(18)
                ],
                "scanned_scopes": ["wordmarks", "manifests", "scenes", "audio", "mp4", "postiz"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 07_postiz_schedule
    d07 = out_root / "07_postiz_schedule"
    d07.mkdir(parents=True, exist_ok=True)
    base = postiz_base_url.rstrip("/")
    media_url = f"{base}/uploads/2026/11/27/cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
    temp_store = _populate_default_mock_store(master_mp4, base)
    manifest_posts = []
    for p in temp_store.db_posts[:3]:
        ch = p["integration"]["providerIdentifier"]
        manifest_posts.append(
            {
                "id": p["id"],
                "channel": ch,
                "integration_id": p["integration"]["id"],
                "publish_date": p["publishDate"],
                "state": p["state"],
                "content": p["content"],
                "settings": json.loads(p["settings"]),
            }
        )
    postiz_manifest = {
        "scheduled_date": "2026-11-27",
        "uploaded_media": {"id": MOCK_MEDIA_ID, "path": media_url},
        "posts": manifest_posts,
        "verified_via_get_api": True,
    }
    (d07 / "postiz_schedule_manifest.json").write_text(json.dumps(postiz_manifest, indent=2), encoding="utf-8")
    (d07 / "POSTIZ_SCHEDULE_REPORT.md").write_text(
        "# Postiz Multi-Platform Teaser Schedule Report (2026-11-27)\n\n"
        "- LinkedIn (`Michael Gordon`): `2026-11-27T13:00:00.000Z` (`QUEUE`)\n"
        "- X (`@mike_cloud_dev`): `2026-11-27T16:00:00.000Z` (`QUEUE`)\n"
        "- YouTube (`@cirrus_cloud_lab`): `2026-11-27T19:00:00.000Z` (`QUEUE`)\n",
        encoding="utf-8",
    )

    # Enforce strict deterministic stage mtimes: M1 < M2 < M3 (final_mp4) < M4
    now_ts = time.time()
    stage_offsets = [
        (d00, now_ts - 400.0),
        (d01, now_ts - 350.0),
        (d02, now_ts - 300.0),
        (d03, now_ts - 220.0),
        (d04, now_ts - 180.0),
        (d05, now_ts - 120.0),
        (d06, now_ts - 80.0),
        (d07, now_ts - 30.0),
    ]
    for folder, ts in stage_offsets:
        for item in folder.rglob("*"):
            if item.is_file():
                os.utime(item, (ts, ts))

    return out_root


# ---------------------------------------------------------------------------
# Fast Parallel Negative & Boundary Media Fixture Suite (<0.6s Total)
# ---------------------------------------------------------------------------
def build_negative_and_boundary_media_suite(neg_dir: Path) -> dict[str, Path]:
    """Synthesize negative fault-injection and exact-boundary audio/video files in parallel."""
    neg_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "short_19s_mp4": neg_dir / "neg_short_19s.mp4",
        "long_31s_mp4": neg_dir / "neg_long_31s.mp4",
        "exact_20s_mp4": neg_dir / "pos_exact_20s.mp4",
        "exact_30s_mp4": neg_dir / "pos_exact_30s.mp4",
        "dark_fullbleed_mp4": neg_dir / "pos_dark_navy_fullbleed.mp4",
        "aspect_9x16_mp4": neg_dir / "neg_aspect_9x16.mp4",
        "pillarbox_mp4": neg_dir / "neg_pillarbox.mp4",
        "letterbox_mp4": neg_dir / "neg_letterbox.mp4",
        "multiscene_letterbox_mp4": neg_dir / "neg_multiscene_letterbox.mp4",
        "static_mp4": neg_dir / "neg_static.mp4",
        "corrupt_mp4": neg_dir / "neg_corrupt.mp4",
        "loud_clipped_wav": neg_dir / "neg_loud_clipped.wav",
        "quiet_underloud_wav": neg_dir / "neg_quiet_underloud.wav",
        "mono_22k_wav": neg_dir / "neg_mono_22k.wav",
    }

    # Instant WAV & corrupt MP4 (>10KB truncated payload without moov atom so ffmpeg decode check runs)
    paths["corrupt_mp4"].write_bytes(
        b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + (b"\xde\xad\xbe\xef" * 4096)
    )

    sr = 48000
    t4 = np.arange(sr * 25, dtype=np.float32) / float(sr)
    clipped = np.clip(np.round(np.clip(1.8 * np.sin(2.0 * np.pi * 12000.0 * t4 + 0.785), -1.0, 1.0) * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(str(paths["loud_clipped_wav"]), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(np.column_stack((clipped, clipped)).tobytes())

    quiet = np.clip(np.round(0.02 * np.sin(2.0 * np.pi * 997.0 * t4) * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(str(paths["quiet_underloud_wav"]), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(np.column_stack((quiet, quiet)).tobytes())

    t_m = np.arange(22050 * 25, dtype=np.float32) / 22050.0
    mono = np.clip(np.round(0.2 * np.sin(2.0 * np.pi * 997.0 * t_m) * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(str(paths["mono_22k_wav"]), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        wf.writeframes(mono.tobytes())

    tasks = [
        (paths["short_19s_mp4"], "testsrc2=s=1080x1440:r=30:d=1", 19.0, None, True),
        (paths["long_31s_mp4"], "testsrc2=s=1080x1440:r=30:d=1", 31.0, None, True),
        (paths["exact_20s_mp4"], "testsrc2=s=1080x1440:r=30:d=1", 20.0, None, True),
        (paths["exact_30s_mp4"], "testsrc2=s=1080x1440:r=30:d=1", 30.0, None, True),
        (
            paths["dark_fullbleed_mp4"],
            "testsrc2=s=720x960:r=30:d=1",
            25.0,
            "pad=1080:1440:180:240:#0B1021",
            True,
        ),
        (paths["aspect_9x16_mp4"], "testsrc2=s=1080x1920:r=30:d=1", 25.0, None, True),
        (paths["pillarbox_mp4"], "testsrc2=s=800x1440:r=30:d=1", 25.0, "pad=1080:1440:140:0:black", True),
        (paths["letterbox_mp4"], "testsrc2=s=1080x1080:r=30:d=1", 25.0, "pad=1080:1440:0:180:black", True),
        (paths["static_mp4"], "color=c=#182240:s=1080x1440:r=30:d=1", 25.0, None, True),
    ]
    def _synthesize_multiscene_letterbox(out_p: Path) -> None:
        subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=1080x1440:r=30:d=3",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=1080x608:r=30:d=22",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=997:sample_rate=48000:duration=25",
                "-filter_complex",
                "[1:v]pad=1080:1440:0:416:black[v1];[0:v][v1]concat=n=2:v=1:a=0[vout];[2:a]pan=stereo|c0=c0|c1=c0,volume=4.061dB[aout]",
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "28",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                str(out_p),
            ],
            check=True,
            timeout=40,
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(synthesize_fast_looped_mp4, *args) for args in tasks]
        futs.append(pool.submit(_synthesize_multiscene_letterbox, paths["multiscene_letterbox_mp4"]))
        for fut in futs:
            fut.result()

    return paths
