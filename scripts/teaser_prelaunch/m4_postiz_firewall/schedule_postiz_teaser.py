import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

"""
Milestone 4 Idempotent Postiz Teaser Uploader & 3-Call Multi-Platform Scheduler (`F15` + `F16`).

Responsibilities:
  1. Verifies the locked Milestone 3 master video (`cirrus_cloud_lab_prelaunch_teaser_3x4.mp4`,
     `19,495,912` bytes, `1080x1440` `3:4`, `SHA-256 == 6dd38649e176ca74d537352e52146f5b563beaf89619e1b5a2b5a941bdb41700`).
  2. Validates voice-calibrated Trinidadian Standard English (TSE) teaser copy (`voice_profile.json`
     75/25 balance, `[7, 14]` word clause cadence, ownership-first framing, zero rates/fake stats/cliches,
     zero R5 prohibited terms, zero em-dashes, zero telemetry headers, zero shortcut tokens) across:
       - X (`@mike_cloud_dev`, `cmwrf5q8m0001mn960xel4ueo`, `2026-11-27T13:30:00.000Z`)
       - LinkedIn (`Michael Gordon`, `cmwryoups0001mn8mllx6w1ah`, `2026-11-27T15:00:00.000Z`)
       - YouTube (`@cirrus_cloud_lab`, `cmwret4gr0001ld8xlupz478p`, `2026-11-27T18:00:00.000Z`)
  3. Performs stateless idempotent lossless upload (`POST /api/public/v1/upload`, `adjust="false"`)
     after checking existing manifest + `GET /api/public/v1/media?page=1..pages` by byte size & SHA-256.
  4. Executes 3 separate idempotent `POST /api/public/v1/posts` calls (`type="schedule"`, `shortLink=false`)
     for Friday, November 27, 2026 (`2026-11-27`), preserving 100% of the `50` existing `QUEUE` rows on
     `2026-11-30`+ untouched.
  5. Verifies live read-back via `GET /api/public/v1/posts` + PostgreSQL `Post.image` attachment check
     and writes `07_postiz_schedule/postiz_schedule_manifest.json` & `POSTIZ_SCHEDULE_REPORT.md`.

Zero-Literal R5 & Secret Hygiene:
  - Contains 0 literal occurrences of prohibited R5 brand tokens (runtime integer codepoints only).
  - Never prints, logs, echoes, or persists the Postiz `apiKey`.
"""

import datetime as dt
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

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
MASTER_MP4_PATH = OUT_ROOT / "06_final_cut_and_qa" / "cirrus_cloud_lab_prelaunch_teaser_3x4.mp4"
SCHED_DIR = OUT_ROOT / "07_postiz_schedule"
MANIFEST_PATH = SCHED_DIR / "postiz_schedule_manifest.json"
REPORT_MD_PATH = SCHED_DIR / "POSTIZ_SCHEDULE_REPORT.md"

POSTIZ_BASE_URL = os.environ.get("POSTIZ_BASE_URL", "http://localhost:4007").rstrip("/")
SCHEDULED_DATE = "2026-11-27"
MASTER_MP4_EXPECTED_BYTES = 19_495_912
MASTER_MP4_EXPECTED_SHA256 = "6dd38649e176ca74d537352e52146f5b563beaf89619e1b5a2b5a941bdb41700"

NOV27_START_ISO = "2026-11-27T00:00:00.000Z"
NOV27_END_ISO = "2026-11-27T23:59:59.999Z"
NOV30_START_ISO = "2026-11-30T00:00:00.000Z"
NOV30_END_ISO = "2026-12-31T23:59:59.999Z"

# ---------------------------------------------------------------------------
# Verified TSE Multi-Platform Teaser Copy & DTO Specs (F15)
# ---------------------------------------------------------------------------
X_COPY = (
    "Aight, look at six Cloud Run builds from CompetitorLens AI to Meridian.\n"
    "Gemini schemas and 3-layer guardrails keep production tight.\n"
    "\n"
    "Cirrus Cloud Lab launches Monday, Nov 30, 2026.\n"
    "https://competitorlens.ai.studio/?utm_source=x&utm_medium=post&utm_campaign=prelaunch_teaser"
)

LINKEDIN_COPY = (
    "Aight, look at what we wired up inside Cirrus Cloud Lab.\n"
    "\n"
    "Over ten years of web development shaped how I engineer cloud software today. "
    "Every production build pairs TypeScript, React, and Python on Google Cloud Run. "
    "We lock in structured Gemini and Claude workflows before touching frontend state. "
    "Every public endpoint runs behind 3-layer cost guardrails and server rate limits. "
    "Automated media and analytics pipelines keep heavy visuals fast from day one.\n"
    "\n"
    "This vertical teaser previews six real builds from one engineering studio:\n"
    "\u2022 CompetitorLens AI exports 3-page jsPDF positioning briefs with cached workspace presets.\n"
    "\u2022 QuoteAudit Bilingual checks English and Spanish vendor PDFs with deterministic Python math.\n"
    "\u2022 FlowDoc AI turns workflow screen recordings into timestamped SOPs and Notion Markdown.\n"
    "\u2022 Meridian connects Google Drive folders and QuickBooks for Trinidad wholesale prototypes.\n"
    "\u2022 The Lenscape Company and The Nook run custom media pipelines in live production.\n"
    "\n"
    "Our full Month 1 engineering breakdown launches Monday, November 30, 2026. "
    "Keep your cloud architecture tight and your API spend predictable.\n"
    "\n"
    "Explore a live preset inside CompetitorLens AI before Monday's campaign launch:\n"
    "https://competitorlens.ai.studio/?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser\n"
    "\n"
    "Inspect our live custom web platforms in production right now:\n"
    "https://lenscapecompany.com/?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser\n"
    "https://thenook.shop/?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser\n"
    "\n"
    "Scope a custom Google Cloud or Gemini workflow with me on Upwork:\n"
    "https://www.upwork.com/freelancers/cirruscloudlab?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser"
)

YOUTUBE_TITLE = "Cirrus Cloud Lab: Cloud Run & Gemini Systems Teaser (Launches Nov 30, 2026)"

YOUTUBE_COPY = (
    "Cirrus Cloud Lab by Michael Gordon launches Monday, November 30, 2026.\n"
    "\n"
    "Here is how we handle full-stack TypeScript, React, and Python on Cloud Run. "
    "We lock in structured Gemini and Claude workflows with strict JSON responseSchema contracts. "
    "Every public deployment ships with 3-layer cost guardrails and automated media analytics pipelines.\n"
    "\n"
    "Featured platforms and active prototypes inside this pre-launch teaser:\n"
    "- CompetitorLens AI delivers live 3-page jsPDF positioning audits with three cached presets.\n"
    "- QuoteAudit Bilingual verifies English and Spanish vendor PDFs through sandboxed Python execution.\n"
    "- FlowDoc AI converts software screen recordings into timestamped SOPs and Notion Markdown.\n"
    "- Meridian streamlines wholesale inventory, Google Drive folders, and QuickBooks across Trinidad prototypes.\n"
    "- The Lenscape Company and The Nook run custom production storefronts and media pipelines.\n"
    "\n"
    "Test a live preset inside CompetitorLens AI right now:\n"
    "https://competitorlens.ai.studio/?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser\n"
    "\n"
    "Inspect our custom full-stack web builds in live production:\n"
    "https://lenscapecompany.com/?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser\n"
    "https://thenook.shop/?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser\n"
    "\n"
    "Follow @cirrus_cloud_lab and @mike_cloud_dev or scope a Cloud Run build:\n"
    "https://www.upwork.com/freelancers/cirruscloudlab?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser\n"
    "https://github.com/cirrus-cloudlab?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser"
)

YOUTUBE_TAGS: List[Dict[str, str]] = [
    {"value": "cirruscloudlab", "label": "Cirrus Cloud Lab"},
    {"value": "michaelgordon", "label": "Michael Gordon"},
    {"value": "googlecloudrun", "label": "Google Cloud Run"},
    {"value": "geminiworkflows", "label": "Gemini AI Workflows"},
    {"value": "typescript", "label": "TypeScript"},
    {"value": "competitorlens", "label": "CompetitorLens AI"},
    {"value": "meridian", "label": "Meridian"},
]

CHANNEL_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "channel": "x",
        "account_label": "@mike_cloud_dev",
        "integration_id": "cmwrf5q8m0001mn960xel4ueo",
        "publish_date": "2026-11-27T13:30:00.000Z",
        "ast_window": "09:30 AST (Friday morning developer scroll)",
        "content": X_COPY,
        "settings": {
            "__type": "x",
            "post_type": "post",
            "who_can_reply_post": "everyone",
        },
    },
    {
        "channel": "linkedin",
        "account_label": "Michael Gordon",
        "integration_id": "cmwryoups0001mn8mllx6w1ah",
        "publish_date": "2026-11-27T15:00:00.000Z",
        "ast_window": "11:00 AST (Friday late-morning executive & founder window)",
        "content": LINKEDIN_COPY,
        "settings": {
            "__type": "linkedin",
            "post_as_images_carousel": False,
        },
    },
    {
        "channel": "youtube",
        "account_label": "@cirrus_cloud_lab",
        "integration_id": "cmwret4gr0001ld8xlupz478p",
        "publish_date": "2026-11-27T18:00:00.000Z",
        "ast_window": "14:00 AST (Friday afternoon YouTube Shorts & discovery peak)",
        "content": YOUTUBE_COPY,
        "settings": {
            "__type": "youtube",
            "title": YOUTUBE_TITLE,
            "type": "public",
            "selfDeclaredMadeForKids": "no",
            "tags": YOUTUBE_TAGS,
        },
    },
)


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_clause_metrics(text: str) -> Dict[str, Any]:
    prose = e2e_h.URL_RE.sub(" ", text)
    raw_clauses = [c.strip() for c in re.split(r"[.!?;\n]+", prose) if c.strip()]
    word_counts: List[int] = []
    for cl in raw_clauses:
        words = re.findall(r"[A-Za-z0-9'\u2019-]+", cl)
        if len(words) >= 2:
            word_counts.append(len(words))
    if not word_counts:
        return {"clause_count": 0, "min_words": 0, "max_words": 0, "avg_words": 0.0}
    return {
        "clause_count": len(word_counts),
        "min_words": min(word_counts),
        "max_words": max(word_counts),
        "avg_words": round(sum(word_counts) / len(word_counts), 2),
    }


class PostizSchedulerClient:
    """Secret-safe Postiz Public API v1 client supporting idempotent upload, schedule, and scoped cleanup."""

    def __init__(self, base_url: str, api_key: e2e_h._RedactedSecret) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.ro = e2e_h.PostizReadOnlyClient(self.base_url, api_key)

    def _scrub_secret(self, msg: str) -> str:
        return e2e_h.scrub_secret_text(msg, self._api_key)

    def _parse_json_safe(self, resp_bytes: bytes, context_label: str) -> Any:
        utf8_err_msg: str | None = None
        decoded = ""
        try:
            decoded = resp_bytes.decode("utf-8")
        except UnicodeDecodeError:
            utf8_err_msg = self._scrub_secret(f"Invalid UTF-8 response from {context_label}")
        if utf8_err_msg is not None:
            err = RuntimeError(utf8_err_msg)
            err.__cause__ = None
            err.__context__ = None
            raise err

        json_err_msg: str | None = None
        parsed: Any = None
        try:
            parsed = json.loads(decoded)
        except json.JSONDecodeError as exc:
            json_err_msg = self._scrub_secret(
                f"Malformed JSON from {context_label}: {exc.msg} | body={exc.doc[:400]}"
            )
        if json_err_msg is not None:
            err = RuntimeError(json_err_msg)
            err.__cause__ = None
            err.__context__ = None
            raise err
        return parsed

    def _request_mutating(
        self,
        method: str,
        api_path: str,
        body_bytes: bytes | None = None,
        content_type: str | None = None,
        timeout: int = 120,
    ) -> Tuple[int, bytes]:
        upper_m = method.upper().strip()
        url = f"{self.base_url}/{api_path.lstrip('/')}"
        headers: Dict[str, str] = {
            "Authorization": self._api_key.reveal(),
            "Accept": "application/json",
        }
        if content_type:
            headers["Content-Type"] = content_type

        req = urllib.request.Request(url, data=body_bytes, method=upper_m, headers=headers)
        err_msg: str | None = None
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return int(resp.status), resp.read()
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read(1024).decode("utf-8", errors="ignore")[:600]
            except Exception:
                err_body = ""
            try:
                exc.close()
            except Exception:
                pass
            err_msg = self._scrub_secret(
                f"Postiz {upper_m} {api_path} failed with HTTP {exc.code}: {err_body}"
            )
        except Exception as exc:
            err_msg = self._scrub_secret(
                f"Postiz {upper_m} {api_path} network error: {type(exc).__name__}: {exc}"
            )

        if err_msg is not None:
            clean_exc = RuntimeError(err_msg)
            clean_exc.__cause__ = None
            clean_exc.__context__ = None
            raise clean_exc
        raise AssertionError("Unreachable")

    def upload_mp4_lossless(self, filename: str, mp4_bytes: bytes) -> Dict[str, Any]:
        boundary = f"----CirrusPostizUpload{uuid.uuid4().hex}"
        parts = [
            f"--{boundary}\r\n".encode("ascii"),
            b'Content-Disposition: form-data; name="adjust"\r\n\r\n',
            b"false\r\n",
            f"--{boundary}\r\n".encode("ascii"),
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("utf-8"),
            b"Content-Type: video/mp4\r\n\r\n",
            mp4_bytes,
            f"\r\n--{boundary}--\r\n".encode("ascii"),
        ]
        payload = b"".join(parts)
        status, resp_bytes = self._request_mutating(
            "POST",
            "/api/public/v1/upload",
            body_bytes=payload,
            content_type=f"multipart/form-data; boundary={boundary}",
            timeout=180,
        )
        if status not in {200, 201}:
            raise RuntimeError(f"Unexpected HTTP {status} from POST /api/public/v1/upload")
        parsed = self._parse_json_safe(resp_bytes, "POST /api/public/v1/upload")
        if not isinstance(parsed, dict) or not parsed.get("id") or not str(parsed.get("path", "")).lower().endswith(".mp4"):
            raise RuntimeError(self._scrub_secret(f"Invalid upload response shape from Postiz: {parsed!r}"))
        return parsed

    def schedule_channel_post(self, spec: Dict[str, Any], media_id: str, media_path: str) -> str:
        payload_obj = {
            "type": "schedule",
            "date": spec["publish_date"],
            "shortLink": False,
            "tags": [],
            "posts": [
                {
                    "integration": {"id": spec["integration_id"]},
                    "value": [
                        {
                            "content": spec["content"],
                            "image": [
                                {
                                    "id": media_id,
                                    "path": media_path,
                                }
                            ],
                        }
                    ],
                    "settings": spec["settings"],
                }
            ],
        }
        body_bytes = json.dumps(payload_obj, ensure_ascii=False).encode("utf-8")
        status, resp_bytes = self._request_mutating(
            "POST",
            "/api/public/v1/posts",
            body_bytes=body_bytes,
            content_type="application/json; charset=utf-8",
            timeout=60,
        )
        if status not in {200, 201}:
            raise RuntimeError(f"Unexpected HTTP {status} from POST /api/public/v1/posts ({spec['channel']})")
        parsed = self._parse_json_safe(resp_bytes, f"POST /api/public/v1/posts ({spec['channel']})")
        if not isinstance(parsed, list) or not parsed or not isinstance(parsed[0], dict) or not parsed[0].get("postId"):
            raise RuntimeError(
                self._scrub_secret(f"Unexpected POST /posts response shape on {spec['channel']}: {parsed!r}")
            )
        return str(parsed[0]["postId"])

    def delete_nov27_stale_post(self, post_obj: Dict[str, Any], protected_nov30_ids: set[str]) -> None:
        raw_id = post_obj.get("id", "")
        if not isinstance(raw_id, str) or not raw_id or not e2e_h.CUID_SAFE_RE.match(raw_id):
            raise ValueError(f"Refusing DELETE on invalid post ID: {raw_id!r}")
        pid = raw_id
        state_up = str(post_obj.get("state", "")).strip().upper()
        if state_up in {"PUBLISHED", "RELEASED"} or post_obj.get("releaseId") or post_obj.get("releaseURL"):
            raise PermissionError(f"Hard guard blocked DELETE on already-PUBLISHED post: id={pid} state={state_up}")
        if pid in protected_nov30_ids:
            raise PermissionError(f"Hard guard blocked DELETE on protected Nov 30+ campaign post: id={pid}")

        pub_date = str(post_obj.get("publishDate", "")).strip()
        try:
            pub_utc = e2e_h.parse_postiz_utc_datetime(pub_date)
        except ValueError:
            raise PermissionError(f"Hard guard blocked DELETE on invalid publishDate: id={pid} publishDate={pub_date!r}") from None
        if pub_utc.strftime("%Y-%m-%d") != "2026-11-27":
            raise PermissionError(
                f"Hard guard blocked DELETE outside 2026-11-27 UTC: id={pid} publishDate={pub_date!r} (UTC={pub_utc.isoformat()})"
            )

        safe_id = urllib.parse.quote(pid, safe="")
        status, _ = self._request_mutating("DELETE", f"/api/public/v1/posts/{safe_id}", timeout=30)
        if status not in {200, 201, 204}:
            raise RuntimeError(f"Unexpected HTTP {status} deleting stale 2026-11-27 post {pid}")


def preflight_validate_specs_and_master_mp4(voice_profile: Dict[str, Any]) -> bytes:
    """Validate master MP4 SHA-256 lock and all 3 F15 platform copy/DTO payloads before touching Postiz."""
    if not MASTER_MP4_PATH.is_file():
        raise FileNotFoundError(f"Missing M3 master teaser video: {MASTER_MP4_PATH}")

    mp4_bytes = MASTER_MP4_PATH.read_bytes()
    actual_size = len(mp4_bytes)
    actual_sha = sha256_bytes(mp4_bytes)
    if actual_size != MASTER_MP4_EXPECTED_BYTES:
        raise RuntimeError(
            f"Master MP4 byte size mismatch: expected {MASTER_MP4_EXPECTED_BYTES}, got {actual_size}"
        )
    if actual_sha != MASTER_MP4_EXPECTED_SHA256:
        raise RuntimeError(
            f"Master MP4 SHA-256 lock violation: expected {MASTER_MP4_EXPECTED_SHA256}, got {actual_sha}"
        )

    linter = VisualSlopLinter()
    seen_dates: set[str] = set()
    for spec in CHANNEL_SPECS:
        ch = spec["channel"]
        content = spec["content"]
        settings = spec["settings"]
        seen_dates.add(spec["publish_date"])

        if "\u2014" in content or "\u2014" in json.dumps(settings, ensure_ascii=False):
            raise AssertionError(f"Em-dash found in {ch} copy or settings")

        dto_errs = e2e_h.validate_platform_post_dto(ch, content, settings, voice_profile=voice_profile)
        if dto_errs:
            raise AssertionError(f"Pre-flight DTO/voice guardrail failure on {ch}: {dto_errs}")

        r5_hits = e2e_h.scan_text_for_r5(content + "\n" + json.dumps(settings, ensure_ascii=False))
        if r5_hits:
            raise AssertionError(f"Pre-flight R5 firewall failure on {ch}: {r5_hits}")

        lint_rep = linter.lint(content, is_faceless=True)
        if not lint_rep["passed"]:
            raise AssertionError(f"VisualSlopLinter.lint failed on {ch} copy: {lint_rep['violations']}")
        ok_s, s_errs = linter.audit_script(content)
        if not ok_s:
            raise AssertionError(f"VisualSlopLinter.audit_script failed on {ch} copy: {s_errs}")

        cm = compute_clause_metrics(content)
        if cm["min_words"] < 7 or cm["max_words"] > 14:
            raise AssertionError(f"Clause cadence outside [7, 14] words on {ch}: {cm}")

    if len(seen_dates) != 3:
        raise AssertionError(f"Expected 3 distinct Friday timestamps, got {seen_dates}")

    return mp4_bytes


def discover_or_upload_lossless_mp4(
    sched: PostizSchedulerClient,
    mp4_bytes: bytes,
) -> Tuple[Dict[str, str], bool, int]:
    """Reuse an already-uploaded lossless master MP4 if present, else upload once with adjust='false'."""
    candidates: List[Dict[str, str]] = []
    seen_ids: set[str] = set()

    if MANIFEST_PATH.is_file():
        try:
            existing_manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            up = existing_manifest.get("uploaded_media")
            if isinstance(up, dict):
                cid = str(up.get("id", "")).strip()
                cpath = str(up.get("path", "")).strip()
                if cid and cpath.lower().endswith(".mp4"):
                    candidates.append({"id": cid, "path": cpath})
                    seen_ids.add(cid)
        except Exception:
            pass

    all_media_items: List[Dict[str, Any]] = []
    for media_page in sched.ro.iter_all_media_pages():
        all_media_items.extend(media_page.get("results") or [])

    for item in all_media_items:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id", "")).strip()
        cpath = str(item.get("path", "")).strip()
        if cid and cid not in seen_ids and cpath.lower().endswith(".mp4"):
            candidates.append({"id": cid, "path": cpath})
            seen_ids.add(cid)

    for cand in candidates:
        cid = cand["id"]
        cpath = cand["path"]
        try:
            st_obj = sched.ro.get_media_status(cid)
            if st_obj.get("status") != "ready":
                continue
            resolved_path = str(st_obj.get("path") or cpath).strip()
            h_code, h_headers, _ = sched.ro.request_raw("HEAD", resolved_path, include_auth=False)
            if h_code != 200:
                continue
            clen = int(h_headers.get("content-length") or 0)
            if clen != MASTER_MP4_EXPECTED_BYTES:
                continue
            g_code, _, body = sched.ro.request_raw("GET", resolved_path, include_auth=False)
            if g_code == 200 and sha256_bytes(body) == MASTER_MP4_EXPECTED_SHA256:
                probe = sched.ro.probe_upload_url(resolved_path)
                if probe.width == 1080 and probe.height == 1440 and 19.95 <= probe.duration_s <= 30.05:
                    return {"id": cid, "path": resolved_path}, True, 0
        except Exception:
            continue

    up_resp = sched.upload_mp4_lossless(MASTER_MP4_PATH.name, mp4_bytes)
    new_id = str(up_resp["id"]).strip()
    new_path = str(up_resp["path"]).strip()

    st_check = sched.ro.get_media_status(new_id)
    if st_check.get("status") != "ready":
        raise RuntimeError(sched._scrub_secret(f"Uploaded MP4 {new_id} did not enter 'ready' status: {st_check!r}"))

    g_code, _, body = sched.ro.request_raw("GET", new_path, include_auth=False)
    if g_code != 200 or sha256_bytes(body) != MASTER_MP4_EXPECTED_SHA256:
        raise RuntimeError("Uploaded MP4 failed lossless SHA-256 read-back verification")

    probe = sched.ro.probe_upload_url(new_path)
    if probe.width != 1080 or probe.height != 1440 or not (19.95 <= probe.duration_s <= 30.05):
        raise RuntimeError(f"Uploaded MP4 failed ffprobe spec check: {probe}")

    return {"id": new_id, "path": new_path}, False, 1


def post_matches_spec(
    post_obj: Dict[str, Any],
    spec: Dict[str, Any],
    media_id: str,
    media_path: str,
    attachments_map: Dict[str, List[Dict[str, Any]]],
    voice_profile: Dict[str, Any],
) -> bool:
    if post_obj.get("state") != "QUEUE" or post_obj.get("error") is not None:
        return False
    integ = post_obj.get("integration")
    if not isinstance(integ, dict) or str(integ.get("id", "")) != spec["integration_id"]:
        return False
    pub_date = str(post_obj.get("publishDate", "")).strip()
    try:
        live_utc = e2e_h.parse_postiz_utc_datetime(pub_date)
        spec_utc = e2e_h.parse_postiz_utc_datetime(str(spec["publish_date"]).strip())
    except ValueError:
        return False
    if abs((live_utc - spec_utc).total_seconds()) >= 1.0:
        return False
    live_content = str(post_obj.get("content", ""))
    if live_content.strip() != spec["content"].strip():
        return False
    try:
        live_settings = e2e_h.parse_postiz_settings(post_obj.get("settings"))
    except Exception:
        return False
    for k, expected_v in spec["settings"].items():
        if live_settings.get(k) != expected_v:
            return False
    if e2e_h.validate_platform_post_dto(spec["channel"], live_content, live_settings, voice_profile=voice_profile):
        return False

    pid = str(post_obj.get("id", "")).strip()
    att_list = attachments_map.get(pid, [])
    if len(att_list) != 1:
        return False
    att = att_list[0]
    att_id = str(att.get("id", "")).strip()
    att_fname = urllib.parse.urlparse(str(att.get("path", ""))).path.rstrip("/").split("/")[-1]
    exp_fname = urllib.parse.urlparse(media_path).path.rstrip("/").split("/")[-1]
    return att_id == media_id and bool(att_fname) and att_fname == exp_fname


def reconcile_nov27_schedule(
    sched: PostizSchedulerClient,
    uploaded_media: Dict[str, str],
    protected_nov30_ids: set[str],
    voice_profile: Dict[str, Any],
    channel_specs: List[Dict[str, Any]] | None = None,
) -> Dict[str, int]:
    """Ensure exact 1-to-1 QUEUE posts exist across X, LinkedIn, and YouTube on 2026-11-27."""
    specs = channel_specs if channel_specs is not None else CHANNEL_SPECS
    nov27_posts = sched.ro.get_posts(NOV27_START_ISO, NOV27_END_ISO)["posts"]

    def _is_nov27_utc(p_row: Dict[str, Any]) -> bool:
        raw_pd = str(p_row.get("publishDate", "")).strip()
        try:
            return e2e_h.parse_postiz_utc_datetime(raw_pd).strftime("%Y-%m-%d") == "2026-11-27"
        except ValueError:
            return raw_pd.startswith("2026-11-27T")

    nov27_channel_posts = [
        p
        for p in nov27_posts
        if isinstance(p.get("integration"), dict)
        and p["integration"].get("providerIdentifier") in e2e_h.CANONICAL_POSTIZ_CHANNELS
        and _is_nov27_utc(p)
    ]
    existing_ids = [str(p["id"]) for p in nov27_channel_posts if p.get("id")]
    attachments_map = sched.ro.get_post_attachments(existing_ids) if existing_ids else {}

    by_channel: Dict[str, List[Dict[str, Any]]] = {"x": [], "linkedin": [], "youtube": []}
    for p in nov27_channel_posts:
        ch = str(p["integration"]["providerIdentifier"]).lower()
        if ch in by_channel:
            by_channel[ch].append(p)

    stats = {"posts_reused": 0, "posts_created": 0, "stale_posts_deleted": 0}
    for spec in specs:
        ch = spec["channel"]
        existing_for_ch = by_channel.get(ch, [])
        matching: List[Dict[str, Any]] = []
        non_matching: List[Dict[str, Any]] = []
        for p_item in existing_for_ch:
            if post_matches_spec(
                p_item,
                spec,
                uploaded_media["id"],
                uploaded_media["path"],
                attachments_map,
                voice_profile,
            ):
                matching.append(p_item)
            else:
                non_matching.append(p_item)

        if matching:
            stats["posts_reused"] += 1
            for extra_p in matching[1:] + non_matching:
                sched.delete_nov27_stale_post(extra_p, protected_nov30_ids)
                stats["stale_posts_deleted"] += 1
            continue

        for stale_p in non_matching:
            sched.delete_nov27_stale_post(stale_p, protected_nov30_ids)
            stats["stale_posts_deleted"] += 1

        sched.schedule_channel_post(spec, uploaded_media["id"], uploaded_media["path"])
        stats["posts_created"] += 1

    return stats


def render_schedule_report_md(
    manifest: Dict[str, Any],
    upload_probe: e2e_h.PostizUploadProbe,
    s06_after: Dict[str, Any],
) -> str:
    posts_by_ch = {p["channel"]: p for p in manifest["posts"]}
    x_p = posts_by_ch["x"]
    li_p = posts_by_ch["linkedin"]
    yt_p = posts_by_ch["youtube"]

    x_cm = compute_clause_metrics(x_p["content"])
    li_cm = compute_clause_metrics(li_p["content"])
    yt_cm = compute_clause_metrics(yt_p["content"])

    lines = [
        "# Cirrus Cloud Lab Pre-Launch Teaser Schedule Report (2026-11-27)",
        "",
        "## 1. Executive Summary",
        f"- **Brand & Founder**: Cirrus Cloud Lab / Michael Gordon",
        f"- **Scheduled Date**: Friday, November 27, 2026 (`{manifest['scheduled_date']}`)",
        f"- **Campaign Launch Hook**: Monday, November 30, 2026",
        f"- **Live API Read-Back Verified**: `{str(manifest['verified_via_get_api']).lower()}` (`3` of `3` channels in `QUEUE` state, `0` errors)",
        f"- **Uploaded Master Video**: `{manifest['uploaded_media']['path']}` (`{upload_probe.width}x{upload_probe.height}` vertical `3:4`, `{upload_probe.duration_s:.3f}s`, `{upload_probe.content_length:,}` bytes, lossless `SHA-256 = {MASTER_MP4_EXPECTED_SHA256}`)",
        f"- **Campaign Queue Non-Regression (`2026-11-30`+)**: `{s06_after['http_queued_roots']}` HTTP root posts (`{s06_after['x_roots']}` X + `{s06_after['linkedin_roots']}` LinkedIn) and `{s06_after['counts']['total_queued_rows']}` PostgreSQL `QUEUE` rows (`{s06_after['counts']['root_queued_rows']}` root + `{s06_after['counts']['child_thread_rows']}` child) verified 100% untouched",
        "",
        "## 2. Multi-Platform Schedule Matrix",
        "",
        "| Channel | Account | Integration ID | Post ID | Scheduled UTC | Local AST Window | State | Raw Length | Clause Cadence |",
        "|---|---|---|---|---|---|---|---:|---|",
        f"| `x` | `@mike_cloud_dev` | `{x_p['integration_id']}` | `{x_p['id']}` | `{x_p['publish_date']}` | `09:30 AST` | `{x_p['state']}` | `{len(x_p['content'])} / 280` | `{x_cm['min_words']}..{x_cm['max_words']}` words (`avg {x_cm['avg_words']}`) |",
        f"| `linkedin` | `Michael Gordon` | `{li_p['integration_id']}` | `{li_p['id']}` | `{li_p['publish_date']}` | `11:00 AST` | `{li_p['state']}` | `{len(li_p['content'])} / 3000` | `{li_cm['min_words']}..{li_cm['max_words']}` words (`avg {li_cm['avg_words']}`) |",
        f"| `youtube` | `@cirrus_cloud_lab` | `{yt_p['integration_id']}` | `{yt_p['id']}` | `{yt_p['publish_date']}` | `14:00 AST` | `{yt_p['state']}` | `{len(yt_p['content'])} / 5000` | `{yt_cm['min_words']}..{yt_cm['max_words']}` words (`avg {yt_cm['avg_words']}`) |",
        "",
        "## 3. UTM Attribution Links Verified",
        "",
        "| Channel | Destination | Full Lowercase UTM URL |",
        "|---|---|---|",
        "| `x` | CompetitorLens AI | `https://competitorlens.ai.studio/?utm_source=x&utm_medium=post&utm_campaign=prelaunch_teaser` |",
        "| `linkedin` | CompetitorLens AI | `https://competitorlens.ai.studio/?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser` |",
        "| `linkedin` | The Lenscape Company | `https://lenscapecompany.com/?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser` |",
        "| `linkedin` | The Nook | `https://thenook.shop/?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser` |",
        "| `linkedin` | Upwork Profile | `https://www.upwork.com/freelancers/cirruscloudlab?utm_source=linkedin&utm_medium=organic&utm_campaign=prelaunch_teaser` |",
        "| `youtube` | CompetitorLens AI | `https://competitorlens.ai.studio/?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser` |",
        "| `youtube` | The Lenscape Company | `https://lenscapecompany.com/?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser` |",
        "| `youtube` | The Nook | `https://thenook.shop/?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser` |",
        "| `youtube` | Upwork Profile | `https://www.upwork.com/freelancers/cirruscloudlab?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser` |",
        "| `youtube` | GitHub Organization | `https://github.com/cirrus-cloudlab?utm_source=youtube&utm_medium=short&utm_campaign=prelaunch_teaser` |",
        "",
        "## 4. Scheduled Platform Copy & Settings",
        "",
        "### 4.1 X (`@mike_cloud_dev`)",
        "```text",
        x_p["content"],
        "```",
        "",
        "### 4.2 LinkedIn (`Michael Gordon`, `post_as_images_carousel: false`)",
        "```text",
        li_p["content"],
        "```",
        "",
        f"### 4.3 YouTube (`@cirrus_cloud_lab`, Title: `{yt_p['settings']['title']}`)",
        "```text",
        yt_p["content"],
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    voice_profile = e2e_h.load_voice_profile()
    mp4_bytes = preflight_validate_specs_and_master_mp4(voice_profile)

    api_key = e2e_h.resolve_live_postiz_api_key()
    sched = PostizSchedulerClient(POSTIZ_BASE_URL, api_key)

    conn = sched.ro.is_connected()
    if not conn or conn.get("connected") is not True:
        raise RuntimeError(sched._scrub_secret(f"Postiz /is-connected failed: {conn!r}"))

    # Baseline snapshot of Monday 2026-11-30+ campaign queue before any mutation
    nov30_before_posts = sched.ro.get_posts(NOV30_START_ISO, NOV30_END_ISO)["posts"]
    nov30_before_ids = {str(p["id"]) for p in nov30_before_posts if p.get("id")}
    s06_before = e2e_h.validate_campaign_queue_non_regression(sched.ro)

    # Step 1: Idempotent lossless MP4 upload
    uploaded_media, upload_reused, uploads_created = discover_or_upload_lossless_mp4(sched, mp4_bytes)

    # Step 2: Idempotent 3-call scheduling across X, LinkedIn, and YouTube on Friday 2026-11-27
    reconcile_stats = reconcile_nov27_schedule(
        sched=sched,
        uploaded_media=uploaded_media,
        protected_nov30_ids=nov30_before_ids,
        voice_profile=voice_profile,
    )

    # Step 3: Live GET read-back & campaign queue non-regression verification
    live_nov27 = sched.ro.get_posts(NOV27_START_ISO, NOV27_END_ISO)["posts"]
    queued_nov27 = [
        p
        for p in live_nov27
        if isinstance(p.get("integration"), dict)
        and p["integration"].get("providerIdentifier") in e2e_h.CANONICAL_POSTIZ_CHANNELS
        and str(p.get("publishDate", "")).startswith("2026-11-27T")
        and p.get("state") == "QUEUE"
        and p.get("error") is None
    ]
    if len(queued_nov27) != 3:
        raise RuntimeError(f"Expected 3 live QUEUE posts on 2026-11-27, found {len(queued_nov27)}")

    live_by_ch = {str(p["integration"]["providerIdentifier"]).lower(): p for p in queued_nov27}
    manifest_posts: List[Dict[str, Any]] = []
    for spec in CHANNEL_SPECS:
        ch = spec["channel"]
        ap = live_by_ch[ch]
        parsed_settings = e2e_h.parse_postiz_settings(ap.get("settings"))
        clean_settings = {k: v for k, v in parsed_settings.items() if v is not None}
        manifest_posts.append(
            {
                "id": str(ap["id"]),
                "channel": ch,
                "integration_id": str(ap["integration"]["id"]),
                "publish_date": str(ap["publishDate"]),
                "state": str(ap["state"]),
                "content": str(ap["content"]),
                "settings": clean_settings,
            }
        )

    nov30_after_posts = sched.ro.get_posts(NOV30_START_ISO, NOV30_END_ISO)["posts"]
    nov30_after_ids = {str(p["id"]) for p in nov30_after_posts if p.get("id")}
    s06_after = e2e_h.validate_campaign_queue_non_regression(sched.ro)
    if nov30_before_ids != nov30_after_ids or s06_before["counts"] != s06_after["counts"]:
        raise RuntimeError("Campaign queue non-regression mismatch detected on 2026-11-30+ posts")

    manifest_obj: Dict[str, Any] = {
        "scheduled_date": SCHEDULED_DATE,
        "uploaded_media": {
            "id": uploaded_media["id"],
            "path": uploaded_media["path"],
        },
        "posts": manifest_posts,
        "verified_via_get_api": True,
    }

    SCHED_DIR.mkdir(parents=True, exist_ok=True)
    manifest_txt = json.dumps(manifest_obj, indent=2, ensure_ascii=False) + "\n"
    upload_probe = sched.ro.probe_upload_url(uploaded_media["path"])
    report_txt = render_schedule_report_md(manifest_obj, upload_probe, s06_after)

    # Pre-write hygiene checks on generated manifest & Markdown report
    raw_secret = api_key.reveal()
    for label, txt in (("postiz_schedule_manifest.json", manifest_txt), ("POSTIZ_SCHEDULE_REPORT.md", report_txt)):
        if raw_secret and raw_secret in txt:
            raise RuntimeError(f"Secret hygiene block: apiKey detected in {label}")
        if "\u2014" in txt:
            raise RuntimeError(f"Style polish block: em-dash detected in {label}")
        if e2e_h.scan_text_for_r5(txt):
            raise RuntimeError(f"R5 block: prohibited term detected in {label}")

    if e2e_h.find_forbidden_shortcuts_in_manifest(manifest_obj, MANIFEST_PATH.name):
        raise RuntimeError("Forbidden shortcut token detected in postiz_schedule_manifest.json")

    linter = VisualSlopLinter()
    for label, txt in (("postiz_schedule_manifest.json", manifest_txt), ("POSTIZ_SCHEDULE_REPORT.md", report_txt)):
        rep = linter.lint(txt, is_faceless=True)
        if not rep["passed"]:
            raise RuntimeError(f"VisualSlopLinter.lint failed on {label}: {rep['violations']}")
        ok_s, s_errs = linter.audit_script(txt)
        if not ok_s:
            raise RuntimeError(f"VisualSlopLinter.audit_script failed on {label}: {s_errs}")

    MANIFEST_PATH.write_text(manifest_txt, encoding="utf-8", newline="\n")
    REPORT_MD_PATH.write_text(report_txt, encoding="utf-8", newline="\n")

    # Full end-to-end helper verification against written artifacts + live Postiz
    e2e_h.validate_postiz_schedule_end_to_end(OUT_ROOT, sched.ro, voice_profile=voice_profile)

    summary = {
        "scheduled_at_utc": utc_now_iso(),
        "scheduled_date": SCHEDULED_DATE,
        "upload_reused": upload_reused,
        "uploads_created": uploads_created,
        "uploaded_media_id": uploaded_media["id"],
        "uploaded_media_path": uploaded_media["path"],
        "posts_reused": reconcile_stats["posts_reused"],
        "posts_created": reconcile_stats["posts_created"],
        "stale_posts_deleted": reconcile_stats["stale_posts_deleted"],
        "live_nov27_queue_count": len(manifest_posts),
        "nov30_campaign_queue_rows": s06_after["counts"]["total_queued_rows"],
        "verified_via_get_api": True,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
