"""
Content Pipeline Master CLI Runner
Supports multi-phase execution:
- Phase 1: Social Listening, Outliers & Briefs (Agent A, B, C)
- Phase 2: Strategy & Skeletal Scripting (Triple-Hook, Angle, Shot List, HITL Checkpoints)
- Phase 3: Media Assembly & Production (Voiceover Failover, Envato Assets, Timeline Builder)
- Full: End-to-end multi-phase execution
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Safe UTF-8 console output for Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Phase 1 imports
from src.ingestion.youtube_client import YouTubeClient
from src.ingestion.transcript_extractor import TranscriptExtractor
from src.ingestion.comment_scraper import CommentScraper
from src.analytics.outlier_score import calculate_outlier_score
from src.analytics.engagement_ratios import compute_engagement_ratios
from src.analytics.velocity import compute_views_per_day
from src.strategy.hook_deconstructor import deconstruct_hook
from src.strategy.pain_point_extractor import extract_audience_pain_points
from src.strategy.content_gap_detector import detect_content_gaps
from src.integrations.google_sheets import GoogleSheetsTracker
from src.integrations.google_docs import GoogleDocsExporter, format_markdown_brief

# Phase 2 imports
from src.scripting.triple_hook import generate_triple_hook_matrix
from src.scripting.angle_selector import select_content_angle
from src.scripting.skeletal_builder import build_skeletal_script
from src.scripting.hitl_checkpoint import HITLCheckpointManager

# Phase 3 imports
from src.production.voiceover import VoiceoverSynthesizer
from src.production.envato_client import EnvatoClient
from src.production.asset_evaluator import AssetEvaluator
from src.production.timeline_builder import MediaTimelineBuilder


def run_phase1_analysis(video_id_or_url: str) -> Dict[str, Any]:
    """Execute Phase 1 Social Listening on a single video."""
    print("\n=======================================================")
    print(f"> [Phase 1] Social Listening Ingestion & Analytics: {video_id_or_url}")
    print("=======================================================")
    client = YouTubeClient()
    video_data = client.fetch_video_details(video_id_or_url)
    channel_id = video_data.get("channel_id")
    title = video_data.get("title")
    print(f"[OK] Ingested: {title}")

    recent_videos = client.fetch_channel_recent_videos(channel_id, max_results=10)
    baseline_views = [v.get("view_count", 0) for v in recent_videos if v.get("video_id") != video_data.get("video_id")]

    extractor = TranscriptExtractor()
    transcript_data = extractor.extract_transcript(video_id_or_url, hook_cutoff_sec=7.0)

    scraper = CommentScraper(youtube_client=client)
    comments_data = scraper.scrape_comments(video_id_or_url, limit=50)

    quant = calculate_outlier_score(video_data["view_count"], baseline_views)
    eng = compute_engagement_ratios(video_data["view_count"], video_data["like_count"], video_data["comment_count"])
    vpd = compute_views_per_day(video_data["view_count"], video_data.get("published_at", ""))

    print(f"[OK] Outlier Score: {quant['outlier_score']}x ({quant['tier']})")
    print(f"[OK] Engagement: LTV={eng['like_to_view_pct']}% | CTV={eng['comment_to_view_pct']}%")

    hook_data = deconstruct_hook(transcript_data.get("hook_text", ""), transcript_data.get("intro_text", ""))
    pain_data = extract_audience_pain_points(comments_data.get("comments", []))
    gaps_data = detect_content_gaps(title, pain_data)

    payload = {
        "video": video_data,
        "quant": quant,
        "engagement": eng,
        "velocity": vpd,
        "hook_strategy": hook_data,
        "audience_pain_points": pain_data,
        "content_gaps": gaps_data
    }

    record = {
        "video_id": video_data.get("video_id"),
        "title": title,
        "channel_title": video_data.get("channel_title"),
        "published_at": video_data.get("published_at"),
        "views": video_data.get("view_count"),
        "likes": video_data.get("like_count"),
        "comments": video_data.get("comment_count"),
        "outlier_score": quant["outlier_score"],
        "ltv_pct": eng["like_to_view_pct"],
        "ctv_pct": eng["comment_to_view_pct"],
        "primary_hook_framework": hook_data["primary_framework"],
        "top_audience_friction": pain_data["key_takeaways"][:80],
        "top_content_opportunity": gaps_data["content_opportunities"][0]["suggested_title"] if gaps_data.get("content_opportunities") else ""
    }

    tracker = GoogleSheetsTracker()
    sheet_res = tracker.append_record(record)
    print(f"[OK] Tracker Sheet Sync: {sheet_res['destination']}")

    exporter = GoogleDocsExporter()
    doc_res = exporter.export_brief(payload)
    print(f"[OK] Content Intelligence Brief: {doc_res['destination']}")
    payload["brief_destination"] = doc_res["destination"]
    return payload


def run_phase2_scripting(
    topic: str,
    niche: str = "Renewable Energy (Caribbean & Island Perspective)",
    target_duration_sec: int = 60,
    preferred_angle: Optional[str] = None,
    preferred_archetype: Optional[str] = None,
    audience_questions: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Execute Phase 2: Triple-Hook Matrix, Angle Selection & Skeletal Script."""
    print("\n=======================================================")
    print(f"> [Phase 2] Strategy & Skeletal Scripting: '{topic}'")
    print("=======================================================")

    script_result = build_skeletal_script(
        topic=topic,
        niche=niche,
        target_duration_sec=target_duration_sec,
        preferred_angle=preferred_angle,
        preferred_archetype=preferred_archetype,
        audience_questions=audience_questions
    )

    print(f"[OK] Angle Selected: {script_result['selected_angle']}")
    print(f"[OK] Verbal Hook: \"{script_result['hook_matrix']['layers']['verbal_hook']['script_line']}\"")
    print(f"[OK] Written Hook: \"{script_result['hook_matrix']['layers']['written_hook']['overlay_text']}\"")
    print(f"[OK] Visual Hook: {script_result['hook_matrix']['layers']['visual_hook']['action_description'][:70]}...")
    print(f"[OK] Skeletal Script File: {script_result['local_file_path']}")
    print(f"[OK] Document Status: {script_result['document_status']} (Awaiting HITL Approval)")
    return script_result


def run_phase3_assembly(
    script_payload_or_path: Any,
    aspect_ratio: str = "9:16",
    synthesize_audio: bool = True
) -> Dict[str, Any]:
    """Execute Phase 3: Media Assembly, Asset Matching & Timeline Builder."""
    print("\n=======================================================")
    print(f"> [Phase 3] Media Assembly & Production Specification")
    print("=======================================================")

    script_data = script_payload_or_path
    if isinstance(script_payload_or_path, str):
        p = Path(script_payload_or_path)
        if p.is_file():
            # Parse topic from script file
            content = p.read_text(encoding="utf-8")
            topic = "Renewable Energy Analysis"
            for line in content.splitlines():
                if line.startswith("# [SKELETAL SCRIPT] Title:"):
                    topic = line.replace("# [SKELETAL SCRIPT] Title:", "").strip()
                    break
            script_data = {
                "topic": topic,
                "niche": "Renewable Energy (Caribbean)",
                "target_duration_sec": 60,
                "hook_matrix": {"archetype": "NEGATIVE_FRAMING", "layers": {"verbal_hook": {"script_line": topic}}}
            }

    # 1. Voiceover Synthesis (Failover)
    if synthesize_audio:
        print("[*] Running Voiceover Synthesizer...")
        synthesizer = VoiceoverSynthesizer()
        hook_text = script_data.get("hook_matrix", {}).get("layers", {}).get("verbal_hook", {}).get("script_line", script_data.get("topic", ""))
        vo_res = synthesizer.synthesize(text=hook_text, filename_prefix="phase3_vo")
        print(f"[OK] Voiceover Synthesized via: {vo_res['provider']}")
        print(f"[OK] Audio File (-14 LUFS): {vo_res['audio_file_path']}")

    # 2. Asset Matching & Multimodal Evaluation
    print("[*] Sourcing B-Roll & SFX via Envato Integration...")
    client = EnvatoClient()
    evaluator = AssetEvaluator()
    assets = client.search_assets(query=script_data.get("topic", "solar energy"), category="stock-video", limit=3)
    for asset in assets:
        ev = evaluator.evaluate_asset(asset, script_context=script_data.get("topic", ""))
        print(f"[OK] Asset '{asset['title'][:35]}' -> Score: {ev['combined_score']} [{ev['status']}]")

    # 3. Composite Timeline Assembly
    print("[*] Building Composite Multitrack Video Timeline...")
    builder = MediaTimelineBuilder()
    timeline = builder.build_timeline(script_payload=script_data, aspect_ratio=aspect_ratio)
    print(f"[OK] Multitrack Timeline JSON: {timeline['local_timeline_json']}")
    print(f"[OK] Target Video Export Path: {timeline['target_export_file']}")
    print(f"[OK] Remotion Caption Specification: {timeline['remotion_specification']['remotion_component']} ({timeline['remotion_specification']['total_words']} words)")
    return timeline


def run_full_pipeline_demo(topic: str = "Solar Battery Degradation in Island Heat") -> None:
    """Run an end-to-end demonstration from Discovery -> Scripting -> Assembly."""
    print("\n=======================================================")
    print(f"> RUNNING END-TO-END PIPELINE FOR: '{topic}'")
    print("=======================================================")

    # Step 1: Scripting
    script = run_phase2_scripting(
        topic=topic,
        niche="Renewable Energy (Caribbean Perspective)",
        preferred_archetype="NEGATIVE_FRAMING",
        audience_questions=["How long do lithium batteries last in tropical humidity?"]
    )

    # Step 2: HITL Approval Simulation
    hitl = HITLCheckpointManager()
    hitl.update_script_status(script["local_file_path"], "APPROVED")
    print(f"\n[HITL Checkpoint] Creator reviewed & APPROVED script: {script['local_file_path']}")
    hitl.update_script_status(script["local_file_path"], "READY_FOR_ASSEMBLY")
    print(f"[HITL Checkpoint] Raw takes/VO logged -> Status updated to READY_FOR_ASSEMBLY")

    # Step 3: Assembly
    timeline = run_phase3_assembly(script, aspect_ratio="9:16")

    print("\n=======================================================")
    print("[SUCCESS] Full 3-Phase Content Pipeline Completed!")
    print(f"- Skeletal Script: {script['local_file_path']}")
    print(f"- Render Timeline: {timeline['local_timeline_json']}")
    print(f"- Target Video Export: {timeline['target_export_file']}")
    print("=======================================================\n")


def main():
    parser = argparse.ArgumentParser(description="Content Pipeline CLI (Phases 1, 2, 3)")
    subparsers = parser.add_subparsers(dest="command", help="Phase commands")

    # Phase 1
    p1 = subparsers.add_parser("phase1", help="Run Phase 1 Social Listening")
    p1.add_argument("--url", help="YouTube video URL or Video ID")
    p1.add_argument("--search", help="Topic discovery query")
    p1.add_argument("--limit", type=int, default=3, help="Max videos to analyze")

    # Phase 2
    p2 = subparsers.add_parser("phase2", help="Run Phase 2 Strategy & Skeletal Scripting")
    p2.add_argument("--topic", required=True, help="Topic for skeletal script")
    p2.add_argument("--niche", default="Renewable Energy (Caribbean Perspective)", help="Target niche")
    p2.add_argument("--angle", choices=["TALKING_HEAD", "VISUAL_ESSAY", "STEP_BY_STEP_TUTORIAL", "CASE_STUDY"], help="Preferred narrative angle")
    p2.add_argument("--archetype", default="NEGATIVE_FRAMING", help="Preferred hook framework")

    # Phase 3
    p3 = subparsers.add_parser("phase3", help="Run Phase 3 Media Assembly & Production")
    p3.add_argument("--script", required=True, help="Path to skeletal script markdown file")
    p3.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16", help="Aspect ratio")

    # Full
    p_full = subparsers.add_parser("full", help="Run end-to-end pipeline demonstration")
    p_full.add_argument("--topic", default="Solar Battery Degradation in Island Heat", help="Topic to process")

    # Legacy flags fallback
    parser.add_argument("--url", help="Direct URL for Phase 1")
    parser.add_argument("--search", help="Direct search query for Phase 1")
    parser.add_argument("--limit", type=int, default=3, help="Search limit")
    parser.add_argument("--demo", action="store_true", help="Run mock demo")

    args = parser.parse_args()

    if args.command == "phase1" or (not args.command and (args.url or args.search)):
        url = getattr(args, "url", None)
        search = getattr(args, "search", None)
        limit = getattr(args, "limit", 3)
        if url:
            run_phase1_analysis(url)
        elif search:
            client = YouTubeClient()
            search_resp = client.service.search().list(
                part="snippet", q=search, type="video", order="viewCount", maxResults=limit
            ).execute()
            for idx, item in enumerate(search_resp.get("items", []), 1):
                vid_id = item["id"]["videoId"]
                print(f"[{idx}/{limit}] Analyzing: {item['snippet']['title']} ({vid_id})")
                try:
                    run_phase1_analysis(vid_id)
                except Exception as e:
                    print(f"[WARN] Error: {e}")
        return

    if args.command == "phase2":
        run_phase2_scripting(
            topic=args.topic,
            niche=args.niche,
            preferred_angle=args.angle,
            preferred_archetype=args.archetype
        )
        return

    if args.command == "phase3":
        run_phase3_assembly(script_payload_or_path=args.script, aspect_ratio=args.aspect)
        return

    if args.command == "full" or args.demo:
        topic = getattr(args, "topic", "Solar Battery Degradation in Island Heat")
        run_full_pipeline_demo(topic=topic)
        return

    # Default to full demo if no arguments provided
    run_full_pipeline_demo()


if __name__ == "__main__":
    main()
