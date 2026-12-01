"""
Caribbean Renewable Tech Social Listening & Outlier Intelligence Sprint Runner
Orchestrates multi-agent sprint across Subagents A1 & A2 (Ingestion), Agent B (Quant),
and Agent C (Strategy) to identify the Top 20 validated topic opportunities.
"""

import sys
import json
import time
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Safe UTF-8 console output for Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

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
from src.integrations.google_docs import GoogleDocsExporter

# 26 Curated Candidates (13 Regional Scout A1 + 13 Global Outlier Scout A2)
CANDIDATE_VIDEOS = [
    # Subagent A1: Regional Scout (Barbados, Guyana, Trinidad & Tobago, Island Microgrids)
    {"id": "5v8VMAyNJUM", "scout": "A1_REGIONAL", "niche": "Barbados Utility Rates & Grid Friction"},
    {"id": "ouFNu8mS6Os", "scout": "A1_REGIONAL", "niche": "Barbados Off-Grid Battery Grounding"},
    {"id": "29LxRw9u1Rw", "scout": "A1_REGIONAL", "niche": "Barbados Tropical Solar Charge Controllers"},
    {"id": "cW_XmR4CKHY", "scout": "A1_REGIONAL", "niche": "Guyana Blackout Defense & Solar Backup"},
    {"id": "juqY4GmHKxo", "scout": "A1_REGIONAL", "niche": "Guyana Plug-and-Play Solar Power"},
    {"id": "R8GGdGwQ2rI", "scout": "A1_REGIONAL", "niche": "Guyana Linden Solar Farm Expansion"},
    {"id": "c3sri-ntE4M", "scout": "A1_REGIONAL", "niche": "Trinidad Renewable Energy Transition Cost"},
    {"id": "uvjO6A1wEMQ", "scout": "A1_REGIONAL", "niche": "Trinidad T&TEC Solar Farm Financial Burden"},
    {"id": "FxIt5Bc5Bgw", "scout": "A1_REGIONAL", "niche": "Trinidad T&TEC Electricity Bill Calculation"},
    {"id": "F4pPCtaI0D8", "scout": "A1_REGIONAL", "niche": "Trinidad Islandwide Power Grid Outage"},
    {"id": "viLc6msV6Js", "scout": "A1_REGIONAL", "niche": "Bahamas Hurricane Storm-Proof Solar Microgrids"},
    {"id": "Y272IrIWlOU", "scout": "A1_REGIONAL", "niche": "Island Diesel Replacement Battery Bank (Victron)"},
    {"id": "wOIw1hs0JTE", "scout": "A1_REGIONAL", "niche": "Aruba 100% Island Wind & Solar Transition"},

    # Subagent A2: Global Outlier Scout (Hidden Costs, Battery Wars, Solar Mistakes)
    {"id": "-3dNJAe8XEc", "scout": "A2_GLOBAL", "niche": "Top 10 Beginner DIY Solar Mistakes"},
    {"id": "rAxDZWUpoHs", "scout": "A2_GLOBAL", "niche": "The Unspoken Truth About Buying Solar"},
    {"id": "v2vmzB3_MN8", "scout": "A2_GLOBAL", "niche": "Hidden Fine Print in Solar Installations"},
    {"id": "hxj8mNzv8PI", "scout": "A2_GLOBAL", "niche": "5 Years Solar ROI & Panel Degradation Reality"},
    {"id": "Wf84NJSiAeU", "scout": "A2_GLOBAL", "niche": "Battery Manufacturing Cost Plummet (CATL)"},
    {"id": "oiPSy2bKZkE", "scout": "A2_GLOBAL", "niche": "Catastrophic Solar Hardware Design Failures"},
    {"id": "u4hcpYYD2lc", "scout": "A2_GLOBAL", "niche": "Lithium-Ion vs Sodium-Ion Battery Chemistry"},
    {"id": "LGv8DQKMQXg", "scout": "A2_GLOBAL", "niche": "LFP vs NMC Chemistry & Thermal Degradation"},
    {"id": "4ZgkMsYNJFc", "scout": "A2_GLOBAL", "niche": "Hidden Financing Fees & Solar Contractor Traps"},
    {"id": "Lq1LlDMizc4", "scout": "A2_GLOBAL", "niche": "Undercover Dark Side of Solar Installation"},
    {"id": "DSpNHtFWcn0", "scout": "A2_GLOBAL", "niche": "True Cost of Solar vs Utility Rates"},
    {"id": "w1Nyql3ltC4", "scout": "A2_GLOBAL", "niche": "Battery Chemistry Trade-Offs Nobody Explains"},
    {"id": "dySSgfd8FgQ", "scout": "A2_GLOBAL", "niche": "1-Year Solar Reality Check: True Payback Period"}
]


def run_sprint():
    print("================================================================================")
    print("🚀 CARIBBEAN RENEWABLE TECH SOCIAL LISTENING & OUTLIER SPRINT")
    print("Target: 26 Ingested Candidates -> Top 20 Mathematically Validated Performers")
    print("Regional Moat: Trinidad & Tobago, Guyana, Barbados & Island Hurricane Resilience")
    print("================================================================================\n")

    client = YouTubeClient()
    extractor = TranscriptExtractor()
    scraper = CommentScraper(client)

    ingested_data = []

    print("[PHASE 1: INGESTION SPECIALISTS A1 & A2]")
    print(f"Ingesting metadata, channel baselines, transcripts & comments for {len(CANDIDATE_VIDEOS)} candidates...\n")

    for idx, cand in enumerate(CANDIDATE_VIDEOS, 1):
        vid = cand["id"]
        scout = cand["scout"]
        niche = cand["niche"]
        print(f"[{idx}/{len(CANDIDATE_VIDEOS)}] [{scout}] Ingesting: {vid} ({niche})")

        try:
            # 1. Video Details
            video_details = client.fetch_video_details(vid)
            
            # 2. Channel Recent Uploads Baseline (using uploads playlist - 1 quota unit)
            try:
                recent_videos = client.fetch_channel_recent_videos(video_details["channel_id"], max_results=10)
            except Exception as e:
                print(f"   [WARN] Could not fetch channel baseline for {video_details['channel_id']}: {e}")
                recent_videos = []

            # 3. Transcript Extraction (zero quota)
            transcript_data = extractor.extract_transcript(vid, hook_cutoff_sec=7.0)

            # 4. Comments Scraping
            comments_data = scraper.scrape_comments(vid, limit=50)

            ingested_data.append({
                "candidate_info": cand,
                "video_details": video_details,
                "recent_videos": recent_videos,
                "transcript": transcript_data,
                "comments": comments_data
            })
            print(f"   ✓ Title: {video_details['title'][:60]}...")
            print(f"   ✓ Views: {video_details['view_count']:,} | Likes: {video_details['like_count']:,} | Comments: {video_details['comment_count']}")
            print(f"   ✓ Baseline uploads: {len(recent_videos)} videos | Transcript: {'Yes' if transcript_data.get('has_transcript', True) and transcript_data.get('hook_text') else 'No'}")
        except Exception as e:
            print(f"   ❌ Ingestion error for {vid}: {e}")

        # Sleep briefly to be respectful to APIs
        time.sleep(0.2)

    print(f"\nSuccessfully ingested {len(ingested_data)} total video payloads.")

    print("\n================================================================================")
    print("[PHASE 2: AGENT B - DETERMINISTIC QUANTITATIVE ANALYSIS]")
    print("================================================================================")

    analyzed_candidates = []

    for item in ingested_data:
        vid_details = item["video_details"]
        recent = item["recent_videos"]
        comments = item["comments"]["clean_comments"]
        transcript = item["transcript"]

        # Deterministic math calculations
        quant = calculate_outlier_score(vid_details["view_count"], recent)
        eng = compute_engagement_ratios(vid_details["view_count"], vid_details["like_count"], vid_details["comment_count"])
        vpd = compute_views_per_day(vid_details["view_count"], vid_details["published_at"])

        # Strategy deconstruction
        hook_text = transcript.get("hook_text", "")
        intro_text = transcript.get("intro_text", "")
        hook_data = deconstruct_hook(hook_text, intro_text)
        pain_data = extract_audience_pain_points(comments)
        gap_data = detect_content_gaps(vid_details["title"], pain_data)

        analyzed_candidates.append({
            "candidate_info": item["candidate_info"],
            "video_details": vid_details,
            "quant": quant,
            "eng": eng,
            "vpd": vpd,
            "hook": hook_data,
            "pain_points": pain_data,
            "content_gaps": gap_data
        })

    # Sort deterministically: Primarily by Outlier Score (descending), secondarily by LTV % (descending)
    analyzed_candidates.sort(
        key=lambda x: (x["quant"]["outlier_score"], x["eng"]["like_to_view_pct"]),
        reverse=True
    )

    # Filter to Top 20 mathematically validated performers
    top_20 = analyzed_candidates[:20]

    print(f"\nFiltered down to Top {len(top_20)} Mathematically Validated Performers:")
    print(f"{'#':<3} | {'Outlier':<8} | {'Tier':<18} | {'LTV %':<7} | {'CTV %':<7} | {'Framework':<22} | Title")
    print("-" * 105)
    for idx, item in enumerate(top_20, 1):
        q = item["quant"]
        e = item["eng"]
        h = item["hook"]
        t = item["video_details"]["title"][:45]
        print(f"{idx:<3} | {q['outlier_score']:<7.2f}x | {q['tier']:<18} | {e['like_to_view_pct']:<6.2f}% | {e['comment_to_view_pct']:<6.2f}% | {h['primary_framework']:<22} | {t}")

    # Sync to Google Sheets & local CSV in dedicated tab 'Caribbean_Sprint_Top20'
    print("\n--------------------------------------------------------------------------------")
    print("Routing Top 20 records to Google Sheets Content Tracker & Local Mirror...")
    print("--------------------------------------------------------------------------------")
    tracker = GoogleSheetsTracker(tab_name="Caribbean_Sprint_Top20")
    
    records_to_append = []
    for item in top_20:
        records_to_append.append({
            "video_id": item["video_details"]["video_id"],
            "title": item["video_details"]["title"],
            "url": item["video_details"]["url"],
            "published_at": item["video_details"]["published_at"],
            "view_count": item["video_details"]["view_count"],
            "like_count": item["video_details"]["like_count"],
            "comment_count": item["video_details"]["comment_count"],
            "outlier_score": item["quant"]["outlier_score"],
            "tier": item["quant"]["tier"],
            "like_to_view_pct": item["eng"]["like_to_view_pct"],
            "comment_to_view_pct": item["eng"]["comment_to_view_pct"],
            "primary_framework": item["hook"]["primary_framework"]
        })

    sheet_result = tracker.append_records(records_to_append)
    print(f"✓ Sync Status: {sheet_result['status']}")
    print(f"✓ Destination: {sheet_result['destination']}")
    if sheet_result.get("tab_name"):
        print(f"✓ Worksheet Tab: '{sheet_result['tab_name']}'")
    if sheet_result.get("updated_range"):
        print(f"✓ Updated Range: {sheet_result['updated_range']}")
    if sheet_result.get("csv_mirror"):
        print(f"✓ Local CSV Mirror: {sheet_result['csv_mirror']}")

    print("\n================================================================================")
    print("[PHASE 3 & 4: AGENT C - QUALITATIVE STRATEGY & COMPREHENSIVE BRIEF GENERATION]")
    print("================================================================================")

    # Save complete sprint data payload for deliverable generation
    sprint_payload_path = PROJECT_ROOT / "data" / "output" / "sprint_payload_top20.json"
    sprint_payload_path.parent.mkdir(parents=True, exist_ok=True)
    with open(sprint_payload_path, "w", encoding="utf-8") as f:
        json.dump(top_20, f, indent=2, default=str)
    print(f"✓ Saved intermediate structured sprint payload to: {sprint_payload_path}")

    return top_20


if __name__ == "__main__":
    run_sprint()
