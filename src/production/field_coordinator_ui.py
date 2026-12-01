#!/usr/bin/env python3
"""
Field Coordinator Frontend UI Generator & Local Production Server
=================================================================
Generates:
1. `<Campaign_Dir>/field_coordinator_data.json`:
   Complete structured JSON payload of the campaign's scripts, setup batches,
   shot-by-shot triage, prop manifest, pre-flight guardrails, and Mograph VO scripts.
2. `<Campaign_Dir>/field_coordinator_deck.html`:
   Self-contained, offline-capable On-Set Director's Field Monitor & Teleprompter Web App.
   Works both via direct `file://` double-click (persisting state in `localStorage` with
   1-click CSV/JSON export) AND via `--serve` (`http://localhost:8765`) with real-time
   two-way disk sync to `SHOT_CHECKLIST_TRACKER.csv` and `field_lessons_learned.md`.
"""

from __future__ import annotations

import csv
import dataclasses
import datetime as dt
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple


PREFLIGHT_ITEMS: List[Dict[str, str]] = [
    {
        "id": "pf_mic_axis",
        "group": "A. Microphone & Acoustic Guardrails (studio-audio-cleanup)",
        "title": "DJI Mic Mini Off-Axis Placement (6–8\" Below Chin)",
        "detail": "Clip transmitter on sternum/lapel 6–8 inches below chin (or boom 30–45° off-axis). NEVER hold directly in front of lips like an ice-cream cone (prevents 82–310 Hz P-pop capsule clipping).",
    },
    {
        "id": "pf_windscreen",
        "group": "A. Microphone & Acoustic Guardrails (studio-audio-cleanup)",
        "title": "Furry Windscreen (\"Deadcat\") Locked On Indoors",
        "detail": "Always attach the furry windscreen even indoors to diffuse downward nasal/vocal air blasts before they hit the electret condenser capsule.",
    },
    {
        "id": "pf_gain_float",
        "group": "A. Microphone & Acoustic Guardrails (studio-audio-cleanup)",
        "title": "Gain Staging (-6 dB to -9 dB) & 32-Bit Float Internal Backup",
        "detail": "Set transmitter/receiver gain so emphatic 0:00 hook lines peak between -12 dBFS and -6 dBFS. Confirm the red/amber internal backup recording LED is active.",
    },
    {
        "id": "pf_room_tone",
        "group": "A. Microphone & Acoustic Guardrails (studio-audio-cleanup)",
        "title": "HVAC / Appliances Silenced & 5-Second Room Tone Recorded",
        "detail": "Switch off noisy AC blowers, mini-fridges, and ceiling fans during takes. Capture 5.0 seconds of pure room silence before Take 1 so MossFormer2_SE_48K has a noise fingerprint.",
    },
    {
        "id": "pf_res_log",
        "group": "B. Camera, Optics & 15% Framing Margin (media-assembly-orchestrator)",
        "title": "4K 60fps (or 4K 30fps A-Roll + 60fps B-Roll) in Apple Log / Flat Profile",
        "detail": "Verify primary smartphone/camera is locked to 4K resolution with external SSD/storage space cleared (>60 GB free).",
    },
    {
        "id": "pf_wb_ae_lock",
        "group": "B. Camera, Optics & 15% Framing Margin (media-assembly-orchestrator)",
        "title": "Manual White Balance & AE/AF Locked on Lead Eye",
        "detail": "Lock WB strictly to the active batch spec (5600K Batch A, 4500K Batch B, 3200K Batch C Video 08). Disable auto-exposure and auto-white-balance hunting.",
    },
    {
        "id": "pf_headroom_margin",
        "group": "B. Camera, Optics & 15% Framing Margin (media-assembly-orchestrator)",
        "title": "15% Framing Safety Margin Around Head & Shoulders",
        "detail": "Leave 12–15% headroom above hair and side margin so post-production 1.22x punch-ins (A_ROLL_PUNCH) and 0.92x horizon-leveling crops never clip the forehead or chin.",
    },
    {
        "id": "pf_subtitle_zone",
        "group": "B. Camera, Optics & 15% Framing Margin (media-assembly-orchestrator)",
        "title": "Lower-Third Chest Zone Clear for Kinetic Subtitles",
        "detail": "Coach speaker to hold props and gesture at collarbone/upper-chest height so hands are never covered by captions in the bottom 25% of the 9:16 frame.",
    },
    {
        "id": "pf_no_inhale",
        "group": "C. On-Set Performance & Coaching Protocol",
        "title": "Zero Pre-Speech Inhale Before 0:00 Hook",
        "detail": "Speaker must take their breath, pause 0.3s with closed mouth, and attack Word 1 with immediate vocal energy alongside the physical prop action.",
    },
    {
        "id": "pf_outro_freeze",
        "group": "C. On-Set Performance & Coaching Protocol",
        "title": "1.0-Second Frozen Silence Tail After Final Syllable",
        "detail": "After the final word of the CTA, hold eye contact and freeze in silence for a full 1.0 second before looking away (enables clean snap-to-black + 280ms/560ms reverb tail).",
    },
    {
        "id": "pf_three_strike",
        "group": "C. On-Set Performance & Coaching Protocol",
        "title": "3-Strike Teleprompter Rule Armed",
        "detail": "If speaker stumbles twice on a scripted paragraph, switch immediately to Mode B (Conversational Interview Prompts) and verify the Mandatory Soundbites.",
    },
]


SCHEDULE_BLOCKS: List[Dict[str, Any]] = [
    {
        "block_id": "BLOCK_0",
        "clock_window": "00:00 – 00:15",
        "duration_mins": 15,
        "title": "Block 0: Pre-Flight, Acoustic Check & Prop Table Staging",
        "batch_id": "PREFLIGHT",
        "lighting_spec": "5600K Key @ 45° + Subtle Warm Practical Depth",
        "camera_spec": "4K 60fps Apple Log | Lock AE/AF | Record 5s Room Tone",
        "description": "Stage all 12 physical props in batch order on the side table. Clip DJI Mic Mini 6–8\" below chin with furry windscreen, verify -6 dB gain & internal 32-bit float backup, and record 5 seconds of silent room tone.",
        "video_ids": [],
    },
    {
        "block_id": "BLOCK_1",
        "clock_window": "00:15 – 00:53",
        "duration_mins": 38,
        "title": "Block 1: Batch A1 — Executive Studio Desk (High-Authority Teardowns)",
        "batch_id": "BATCH_A1",
        "lighting_spec": "5600K Daylight Key @ 45° | Dark Slate / Wood Background (f/1.8–2.8)",
        "camera_spec": "Locked Tripod / Gimbal | Medium-Close Chest-Up | 15% Safety Margin",
        "description": "DO NOT MOVE CAMERA OR LIGHTS. Capture all 6 high-authority executive desk scripts back-to-back while lighting and vocal warmth are locked (~6 mins per script).",
        "video_ids": ["01", "02", "03", "06", "07", "12"],
    },
    {
        "block_id": "BLOCK_2",
        "clock_window": "00:53 – 01:07",
        "duration_mins": 14,
        "title": "Block 2: Batch A2 — Direct Conversion & Funnel Desk",
        "batch_id": "BATCH_A2",
        "lighting_spec": "5600K Key + Subtle Rim Light | Clean Uncluttered Desk",
        "camera_spec": "85mm Equiv Slightly Tighter Framing | Eye-Level Direct Lens Lock",
        "description": "Same desk location — push camera 6 inches closer for high-trust conversational delivery on the Freelancer SLA checklist (04) and the $1,800 TTD Ad Refresh ASK funnel (11).",
        "video_ids": ["04", "11"],
    },
    {
        "block_id": "BLOCK_3",
        "clock_window": "01:07 – 01:25",
        "duration_mins": 18,
        "title": "Block 3: Batch B — Active Production Workstation Set",
        "batch_id": "BATCH_B",
        "lighting_spec": "4500K Warm Key + Glowing Dual-Monitor NLE/Remotion Backlight",
        "camera_spec": "Pan Camera 45° to Editing Desk | Shallow Depth of Field",
        "description": "Rotate tripod to show the active multi-monitor editing & code pipeline in the background. Shoot the 60-Min Batching breakdown (05) and the Founder Origin Story SHOW piece (10).",
        "video_ids": ["05", "10"],
    },
    {
        "block_id": "BLOCK_4",
        "clock_window": "01:25 – 01:42",
        "duration_mins": 17,
        "title": "Block 4: Batch C — Sector Context Setups (Hospitality & Real Estate)",
        "batch_id": "BATCH_C",
        "lighting_spec": "Video 08: 3200K Warm Tungsten + Amber Practicals | Video 09: 5600K High-Key Window Light",
        "camera_spec": "Clean Architectural / Lounge Corner Framing",
        "description": "Dial key light to warm 3200K for Hospitality (08), then flip to bright 5600K architectural daylight for Commercial Real Estate (09).",
        "video_ids": ["08", "09"],
    },
    {
        "block_id": "BLOCK_5",
        "clock_window": "01:42 – 01:55",
        "duration_mins": 13,
        "title": "Block 5: On-Set Physical B-Roll Blitz (4K 60fps Mute)",
        "batch_id": "BROLL_BLITZ",
        "lighting_spec": "Use Existing Lit Studio & Workstation Zones",
        "camera_spec": "4K 60fps Handheld / Gimbal | Macro & Over-the-Shoulder Angles",
        "description": "No spoken dialogue needed! Rapidly capture the 7 mandatory physical B-roll cutaways + 2-second safety macro close-ups of all 12 hook prop actions.",
        "video_ids": ["04", "05", "06", "07", "10"],
    },
    {
        "block_id": "BLOCK_6",
        "clock_window": "01:55 – 02:00",
        "duration_mins": 5,
        "title": "Block 6: Buffer, Pickup Takes & Media Offload Verification",
        "batch_id": "WRAP",
        "lighting_spec": "Hold Setup for Any Needed Hook Pickups",
        "camera_spec": "Verify Clip Counts Against SHOT_CHECKLIST_TRACKER.csv",
        "description": "Re-shoot any flubbed 0:00 hook lines, transfer camera files + DJI Mic Mini internal 32-bit float backups into 04_Raw_Inputs/, and log Post-Shoot Retrospective notes.",
        "video_ids": [],
    },
]


def build_campaign_payload(
    campaign_dir: Path,
    shoot_duration_mins: int,
    live_scripts: List[Any],
    mograph_scripts: List[Any],
    carousel_specs: List[Path],
    lessons_learned_md: str,
) -> Dict[str, Any]:
    """Serializes all parsed campaign scripts, shots, batches, and checklists into a JSON-ready dict."""
    live_list: List[Dict[str, Any]] = []
    all_shots_flat: List[Dict[str, Any]] = []

    for s in live_scripts:
        s_dict = dataclasses.asdict(s)
        s_dict["file_path"] = str(s.file_path.relative_to(campaign_dir.parent)).replace("\\", "/")
        shots_serialized = []
        for sh in s.shots:
            sh_id = f"V{s.video_id}_S{sh.shot_num}"
            sh_dict = dataclasses.asdict(sh)
            sh_dict["shot_uid"] = sh_id
            sh_dict["video_id"] = s.video_id
            sh_dict["video_title"] = s.title
            sh_dict["setup_batch_id"] = s.setup_batch_id
            sh_dict["setup_batch_name"] = s.setup_batch_name
            sh_dict["props_required"] = s.props_required
            sh_dict["input_dir"] = s.input_dir
            shots_serialized.append(sh_dict)
            all_shots_flat.append(sh_dict)
        s_dict["shots"] = shots_serialized
        live_list.append(s_dict)

    mograph_list: List[Dict[str, Any]] = []
    for m in mograph_scripts:
        m_dict = dataclasses.asdict(m)
        m_dict["file_path"] = str(m.file_path.relative_to(campaign_dir.parent)).replace("\\", "/")
        m_dict["full_vo_lines"] = [
            {"timestamp": ts, "line": ln} for ts, ln in m.full_vo_lines
        ]
        mograph_list.append(m_dict)

    carousel_list = [
        {
            "filename": p.name,
            "path": str(p.relative_to(campaign_dir.parent)).replace("\\", "/"),
        }
        for p in carousel_specs
    ]

    total_spoken_sec = sum(s.target_duration_sec for s in live_scripts)
    on_set_shots_count = sum(
        1
        for sh in all_shots_flat
        if sh["capture_category"] in ("A_ROLL_ON_SET", "ON_SET_BROLL")
    )

    return {
        "campaign_name": campaign_dir.name,
        "generated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "shoot_duration_mins": shoot_duration_mins,
        "total_assets": len(live_scripts) + len(mograph_scripts) + len(carousel_specs),
        "counts": {
            "live_reels": len(live_scripts),
            "mograph_explainers": len(mograph_scripts),
            "motion_carousels": len(carousel_specs),
            "total_shots": len(all_shots_flat),
            "on_set_shots": on_set_shots_count,
            "a_roll_shots": sum(1 for sh in all_shots_flat if sh["capture_category"] == "A_ROLL_ON_SET"),
            "on_set_broll_shots": sum(1 for sh in all_shots_flat if sh["capture_category"] == "ON_SET_BROLL"),
            "screen_capture_shots": sum(1 for sh in all_shots_flat if sh["capture_category"] == "SCREEN_CAPTURE"),
            "stock_archive_shots": sum(1 for sh in all_shots_flat if sh["capture_category"] == "STOCK_ARCHIVE"),
            "total_spoken_sec": total_spoken_sec,
            "total_spoken_min": round(total_spoken_sec / 60.0, 1),
        },
        "schedule_blocks": SCHEDULE_BLOCKS,
        "preflight_checklist": PREFLIGHT_ITEMS,
        "live_scripts": live_list,
        "mograph_scripts": mograph_list,
        "carousel_specs": carousel_list,
        "all_shots": all_shots_flat,
        "lessons_learned_markdown": lessons_learned_md,
    }


def load_html_template() -> str:
    """Loads the Studio HTML template from `field_coordinator_template.html`."""
    template_path = Path(__file__).parent / "field_coordinator_template.html"
    return template_path.read_text(encoding="utf-8")


def write_frontend_artifacts(
    campaign_dir: Path,
    payload: Dict[str, Any],
) -> Tuple[Path, Path]:
    """Writes `field_coordinator_data.json` and `field_coordinator_deck.html` into the campaign folder."""
    json_path = campaign_dir / "field_coordinator_data.json"
    html_path = campaign_dir / "field_coordinator_deck.html"

    json_str = json.dumps(payload, indent=2, ensure_ascii=False)
    json_path.write_text(json_str, encoding="utf-8")

    html_template = load_html_template()
    html_content = html_template.replace("__CAMPAIGN_DATA_JSON__", json_str)
    html_path.write_text(html_content, encoding="utf-8")
    return json_path, html_path


def serve_field_coordinator_deck(
    campaign_dir: Path,
    html_path: Path,
    csv_path: Path,
    payload: Dict[str, Any],
    log_retro_fn: Callable[[str, str, str, str, str], Path],
    port: int = 8765,
) -> None:
    """Starts a local HTTP server for the Field Coordinator Deck with live disk sync."""

    class DeckHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return  # keep console clean

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html", "/field_coordinator_deck.html"):
                body = html_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/api/ping":
                body = b'{"status":"ok"}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            data = json.loads(raw)

            if self.path == "/api/state":
                shots_captured = data.get("shotsCaptured", {})
                best_take = data.get("shotBestTake", {})
                shot_notes = data.get("shotNotes", {})
                with csv_path.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(
                        [
                            "Setup_Batch",
                            "Video_ID",
                            "Title",
                            "Shot_Num",
                            "Timestamp",
                            "Layout_Beat",
                            "Capture_Mode",
                            "Props_Required",
                            "Visual_Action",
                            "Spoken_Dialogue_Cue",
                            "Target_Input_Folder",
                            "Captured_Status",
                            "Circle_Take",
                            "Clip_Notes",
                        ]
                    )
                    for sh in payload.get("all_shots", []):
                        uid = sh["shot_uid"]
                        writer.writerow(
                            [
                                sh["setup_batch_id"],
                                f"Video_{sh['video_id']}",
                                sh["video_title"],
                                sh["shot_num"],
                                sh["timestamp"],
                                sh["layout_beat"],
                                sh["capture_category"],
                                sh["props_required"],
                                sh["visual_action"],
                                sh["spoken_dialogue"],
                                sh["input_dir"],
                                "CAPTURED" if shots_captured.get(uid) else "PENDING",
                                best_take.get(uid, ""),
                                shot_notes.get(uid, ""),
                            ]
                        )
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"synced":true}')
            elif self.path == "/api/retro":
                log_retro_fn(
                    data.get("campaign", campaign_dir.name),
                    data.get("duration", "120 mins"),
                    data.get("worked", ""),
                    data.get("hindered", ""),
                    data.get("rule", ""),
                )
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"saved":true}')
            else:
                self.send_response(404)
                self.end_headers()

    server = HTTPServer(("0.0.0.0", port), DeckHandler)
    print(f"[FIELD COORDINATOR UI] Serving On-Set Production Deck at: http://localhost:{port}")
    print("[FIELD COORDINATOR UI] Press Ctrl+C to stop server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[FIELD COORDINATOR UI] Server stopped.")
        server.server_close()
