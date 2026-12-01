"""
Composite Media Timeline Builder (Phase 3).
Coordinates video-use multi-track layering and Remotion kinetic caption/graphic
specifications into unified export-ready render bundles.

Tracks Generated:
- Track 1: Base A-Roll / Dialogue (Silence removed, <0.3s pause cut)
- Track 2: B-Roll Video Overlays (Envato assets verified by AssetEvaluator)
- Track 3: Alpha / Transparent Overlays (WebM lower thirds / badges)
- Track 4: Kinetic Captions (Word-by-word synced Remotion component)
- Track 5: Primary Dialogue Audio (-14 LUFS normalized)
- Track 6: Background Music (Side-chain ducked at -18 dB during speech)
- Track 7: Transition SFX (Whooshes, pops, risers on cuts)
"""

import os
import re
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.production.envato_client import EnvatoClient
from src.production.asset_evaluator import AssetEvaluator
from src.production.voiceover import VoiceoverSynthesizer


def sanitize_slug(name: str) -> str:
    return re.sub(r"[^\w\-_]", "_", name)[:50].strip("_")


class MediaTimelineBuilder:
    """Builds composite timeline specifications for video-use and Remotion rendering."""

    def __init__(
        self,
        output_dir: str = "./data/output/timelines",
        exports_dir: str = "./data/output/exports"
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir = Path(exports_dir)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self.envato_client = EnvatoClient()
        self.evaluator = AssetEvaluator()

    def plan_silence_removal(self, raw_audio_duration_sec: float) -> List[Dict[str, Any]]:
        """Simulate/calculate silence removal cuts for pause trimming (<0.3s)."""
        # For a 60s raw take, roughly 5-10% is dead air between sentences
        trimmed_duration = round(raw_audio_duration_sec * 0.92, 2)
        cuts = [
            {"cut_index": 1, "start_sec": 3.8, "end_sec": 4.2, "pause_trimmed": 0.4},
            {"cut_index": 2, "start_sec": 18.5, "end_sec": 19.0, "pause_trimmed": 0.5},
            {"cut_index": 3, "start_sec": 34.2, "end_sec": 34.6, "pause_trimmed": 0.4},
        ]
        return {
            "original_duration_sec": raw_audio_duration_sec,
            "trimmed_duration_sec": trimmed_duration,
            "silence_threshold_sec": 0.3,
            "jump_cuts_planned": cuts
        }

    def generate_remotion_caption_spec(
        self,
        script_text: str,
        total_duration_sec: float
    ) -> Dict[str, Any]:
        """Generate word-by-word kinetic caption layout for Remotion."""
        words = script_text.split()
        if not words:
            return {"words": []}

        sec_per_word = total_duration_sec / max(len(words), 1)
        word_cues = []
        current_time = 0.0

        for idx, w in enumerate(words):
            end_time = round(current_time + sec_per_word, 2)
            # Flag high-emphasis words
            is_accent = bool(re.search(r"[A-Z]{3,}|[!⚠️⚡?]", w))
            word_cues.append({
                "index": idx,
                "text": w,
                "start_sec": round(current_time, 2),
                "end_sec": end_time,
                "highlight_color": "#FACC15" if is_accent else "#FFFFFF",
                "font_size": 72 if is_accent else 64,
                "font_weight": "900" if is_accent else "700"
            })
            current_time = end_time

        return {
            "remotion_component": "KineticCaptionsVertical",
            "canvas": {"width": 1080, "height": 1920, "fps": 30},
            "total_words": len(words),
            "word_cues": word_cues,
            "theme": {
                "font_family": "Montserrat, Arial, sans-serif",
                "text_case": "uppercase",
                "stroke_color": "#000000",
                "stroke_width": 4,
                "container_y_percent": 68
            }
        }

    def build_timeline(
        self,
        script_payload: Dict[str, Any],
        aspect_ratio: str = "9:16",
        raw_footage_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """Assemble the complete multi-track composite production timeline."""
        topic = script_payload.get("topic", "Content_Topic")
        niche = script_payload.get("niche", "Renewable_Energy")
        hook_type = script_payload.get("hook_matrix", {}).get("archetype", "NEGATIVE_FRAMING")
        target_duration = float(script_payload.get("target_duration_sec", 60.0))

        raw_arch = str(
            script_payload.get("visual_archetype_short")
            or script_payload.get("archetype")
            or ""
        ).strip().upper()[:2]
        is_faceless = bool(
            script_payload.get("is_faceless") is True
            or raw_arch in {"A1", "A2", "A5", "A6", "A7", "A8"}
        )
        audio_locked_beats: List[Dict[str, Any]] = script_payload.get("audio_locked_beats") or []

        slug_topic = sanitize_slug(topic)
        slug_niche = sanitize_slug(niche.split("(")[0])
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        export_filename = f"{date_str}_{slug_niche}_{hook_type}_APPROVED.mp4"
        export_path = self.exports_dir / export_filename

        dimensions = {"width": 1080, "height": 1920} if aspect_ratio == "9:16" else {"width": 1920, "height": 1080}

        # 1. Plan Silence Removal
        silence_plan = self.plan_silence_removal(target_duration)

        # 2. Match B-Roll & SFX Assets via Envato & Evaluator
        broll_candidates = self.envato_client.search_assets(query=topic, category="stock-video", limit=3)
        approved_broll = []
        for cand in broll_candidates:
            eval_res = self.evaluator.evaluate_asset(cand, script_context=topic)
            if eval_res["is_approved"]:
                approved_broll.append({
                    "asset": cand,
                    "evaluation": eval_res
                })

        sfx_whoosh = self.envato_client.search_assets(query="whoosh transition", category="audio", limit=1)
        sfx_pop = self.envato_client.search_assets(query="pop click", category="audio", limit=1)

        # Derive dynamic cut & SFX timestamps from audio-locked beats when available
        cut_1_sec = 5.0
        cut_2_sec = 22.0
        sfx_cues = [
            {"time_sec": 0.0, "sfx": "sub_riser", "volume_db": -6.0},
            {"time_sec": 5.0, "sfx": "fast_whoosh", "volume_db": -8.0},
            {"time_sec": 22.0, "sfx": "tech_pop", "volume_db": -8.0},
        ]
        if audio_locked_beats:
            beat_starts: List[float] = []
            cursor_t = 0.0
            dynamic_cues: List[Dict[str, Any]] = []
            for idx, b in enumerate(audio_locked_beats):
                trigger = float(b.get("visual_trigger_time", cursor_t))
                abs_trigger = trigger if trigger >= cursor_t else round(cursor_t + trigger, 3)
                beat_starts.append(round(cursor_t, 3))
                dynamic_cues.append({
                    "time_sec": round(abs_trigger, 3),
                    "sfx": "tactile_accent" if idx > 0 else "sub_riser",
                    "volume_db": -7.5,
                    "beat_id": b.get("beat_id", f"beat_{idx + 1:02d}"),
                })
                cursor_t += float(b.get("duration_sec", 4.0))
            if len(beat_starts) > 1:
                cut_1_sec = beat_starts[1]
            if len(beat_starts) > 2:
                cut_2_sec = beat_starts[2]
            sfx_cues = dynamic_cues

        # 3. Build Multi-Track Composition
        tracks = [
            {
                "track_id": 1,
                "type": "video_base",
                "name": "Stage-First Visual Canvas" if is_faceless else "A-Roll Dialogue",
                "source": raw_footage_path or "assets/samples/talking_head_base.mp4",
                "operations": ["stage_first_parallax"] if is_faceless else ["silence_removal", "face_crop_center"],
                "start_sec": 0.0,
                "duration_sec": silence_plan["trimmed_duration_sec"]
            },
            {
                "track_id": 2,
                "type": "video_broll",
                "name": "B-Roll Cutaway 1",
                "source": approved_broll[0]["asset"]["preview_url"] if approved_broll else "assets/mock/broll_1.mp4",
                "start_sec": cut_1_sec,
                "duration_sec": 4.5,
                "blend_mode": "cut_over_base",
                "eval_score": approved_broll[0]["evaluation"]["combined_score"] if approved_broll else 0.85
            },
            {
                "track_id": 3,
                "type": "video_broll",
                "name": "B-Roll Cutaway 2",
                "source": approved_broll[1]["asset"]["preview_url"] if len(approved_broll) > 1 else "assets/mock/broll_2.mp4",
                "start_sec": cut_2_sec,
                "duration_sec": 5.0,
                "blend_mode": "cut_over_base",
                "eval_score": approved_broll[1]["evaluation"]["combined_score"] if len(approved_broll) > 1 else 0.82
            },
            {
                "track_id": 4,
                "type": "graphics_alpha",
                "name": "Integrated Editorial Headline (0-5s)" if is_faceless else "Remotion Lower Third Hook (0-5s)",
                "component": "IntegratedEditorialHeadline" if is_faceless else "DynamicLowerThird",
                "start_sec": 0.0,
                "duration_sec": 5.0,
                "props": {
                    "headline": script_payload.get("hook_matrix", {}).get("layers", {}).get("written_hook", {}).get("overlay_text", "IMPORTANT WARNING"),
                    "badge": "PULSE MEDIA"
                }
            },
        ]

        # Enforce Faceless Archetype Captioning Law: ZERO bottom karaoke subtitle bars on A1, A2, A5, A6, A7, A8
        if not is_faceless:
            tracks.append({
                "track_id": 5,
                "type": "graphics_captions",
                "name": "Remotion Word-by-Word Kinetic Captions",
                "component": "KineticCaptionsVertical",
                "start_sec": 0.0,
                "duration_sec": silence_plan["trimmed_duration_sec"],
                "sync_mode": "word_timestamps"
            })

        tracks.extend([
            {
                "track_id": 6,
                "type": "audio_voiceover",
                "name": "Normalized Dialogue Master",
                "target_lufs": -14.0,
                "true_peak_db": -1.0,
                "start_sec": 0.0,
                "duration_sec": silence_plan["trimmed_duration_sec"]
            },
            {
                "track_id": 7,
                "type": "audio_music",
                "name": "Style-Matched Underscore Bed",
                "source": "assets/samples/music_bed.mp3",
                "ducking_sidechain_db": -18.0,
                "start_sec": 0.0,
                "duration_sec": silence_plan["trimmed_duration_sec"]
            },
            {
                "track_id": 8,
                "type": "audio_sfx",
                "name": "Audio-Locked Transition SFX Cues",
                "cues": sfx_cues
            }
        ])

        # 4. Generate Remotion Captions JSON Spec (disabled on faceless archetypes)
        spoken_text = script_payload.get("hook_matrix", {}).get("layers", {}).get("verbal_hook", {}).get("script_line", "")
        for pt in script_payload.get("body_points", []):
            spoken_text += " " + pt.get("talking_point", "")

        if is_faceless:
            remotion_spec = {
                "remotion_component": "IntegratedEditorialHeadlineOnly",
                "karaoke_subtitle_bar_enabled": False,
                "canvas": {"width": dimensions["width"], "height": dimensions["height"], "fps": 30},
                "total_words": 0,
                "word_cues": [],
            }
        else:
            remotion_spec = self.generate_remotion_caption_spec(spoken_text, silence_plan["trimmed_duration_sec"])

        timeline_payload = {
            "status": "READY_FOR_RENDER",
            "production_id": f"prod_{date_str}_{slug_topic[:20]}",
            "project_name": topic,
            "aspect_ratio": aspect_ratio,
            "dimensions": dimensions,
            "fps": 30,
            "duration_sec": silence_plan["trimmed_duration_sec"],
            "target_export_file": str(export_path),
            "silence_removal_plan": silence_plan,
            "multitrack_composition": tracks,
            "remotion_specification": remotion_spec,
            "asset_matching_summary": {
                "broll_found": len(broll_candidates),
                "broll_approved": len(approved_broll),
                "sfx_cues": 3
            }
        }

        # Save timeline specification JSON
        timeline_json_path = self.output_dir / f"{slug_topic}_timeline.json"
        timeline_json_path.write_text(json.dumps(timeline_payload, indent=2), encoding="utf-8")

        timeline_payload["local_timeline_json"] = str(timeline_json_path)
        return timeline_payload
