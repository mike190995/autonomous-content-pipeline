"""
Social Listening & Content Pipeline MCP Server
Exposes modular tools across:
- Phase 1: Ingestion, deterministic quantitative analytics, qualitative strategy, and Workspace sync.
- Phase 2: Triple-Hook matrix generation, angle selection, skeletal scripts, and HITL checkpoints.
- Phase 3: Voiceover failover synthesis, Envato asset search, multimodal quality evaluation, and timeline composition.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp.server.mcpserver import MCPServer

# Phase 1 imports
from src.ingestion.youtube_client import YouTubeClient
from src.ingestion.transcript_extractor import TranscriptExtractor
from src.ingestion.comment_scraper import CommentScraper
from src.analytics.outlier_score import calculate_outlier_score
from src.analytics.engagement_ratios import compute_engagement_ratios
from src.analytics.velocity import compute_views_per_day, identify_velocity_spikes
from src.strategy.hook_deconstructor import deconstruct_hook
from src.strategy.pain_point_extractor import extract_audience_pain_points
from src.strategy.content_gap_detector import detect_content_gaps
from src.ingestion.topic_keyword_researcher import TopicKeywordResearcher
from src.strategy.campaign_offer_aligner import CampaignOfferAligner
from src.strategy.campaign_dashboard_builder import CampaignDashboardBuilder
from src.integrations.google_sheets import GoogleSheetsTracker
from src.integrations.google_docs import GoogleDocsExporter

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
from src.production.ae_template_bridge import AETemplateBridge
from src.production.envato_playwright_downloader import EnvatoPlaywrightDownloader
from src.production.multi_source_asset_router import MultiSourceAssetRouter
from src.production.creative_director import CreativeDirectorAgent

# Initialize MCP Server
app = MCPServer(
    name="content-pipeline-team",
    instructions="Modular toolset for the full 3-phase Content Pipeline: Social Listening (P1), Strategy & Skeletal Scripting (P2), and Media Assembly (P3)."
)

# ---------------------------------------------------------------------------
# PHASE 1: AGENT A - Ingestion Specialist Tools
# ---------------------------------------------------------------------------

@app.tool()
def fetch_platform_metrics(video_id_or_url: str) -> Dict[str, Any]:
    """Fetch raw engagement payloads (views, likes, comments, duration, title, metadata) from YouTube."""
    client = YouTubeClient()
    return client.fetch_video_details(video_id_or_url)


@app.tool()
def fetch_channel_recent_videos(channel_id: str, max_results: int = 10) -> List[Dict[str, Any]]:
    """Retrieve the recent uploads from a channel to establish baseline view counts for the Quant Analyst."""
    client = YouTubeClient()
    return client.fetch_channel_recent_videos(channel_id=channel_id, max_results=max_results)


@app.tool()
def extract_video_transcript(video_id_or_url: str, hook_cutoff_sec: float = 7.0) -> Dict[str, Any]:
    """Pull closed captions and segment into the opening verbal hook (first 0-7 seconds), intro, and full body."""
    extractor = TranscriptExtractor()
    return extractor.extract_transcript(video_id_or_url, hook_cutoff_sec=hook_cutoff_sec)


@app.tool()
def scrape_comment_thread(video_id_or_url: str, limit: int = 200) -> Dict[str, Any]:
    """Extract top comments from a YouTube video, filtering out promotional bots, spam, and isolating viewer questions."""
    scraper = CommentScraper()
    return scraper.scrape_comments(video_id_or_url, limit=limit)


# ---------------------------------------------------------------------------
# PHASE 1: AGENT B - Quant Analyst Tools (Deterministic Math)
# ---------------------------------------------------------------------------

@app.tool()
def calculate_video_outlier_score(
    video_views: int,
    recent_video_views: List[int],
    baseline_window: int = 10
) -> Dict[str, Any]:
    """Calculate deterministic Outlier Score: Outlier Score = V_video / V_avg_last_10_videos.
    Flags breakout videos (score >= 2.0x) and viral statistical anomalies (score >= 5.0x).
    """
    return calculate_outlier_score(
        video_views=video_views,
        recent_videos=recent_video_views,
        baseline_window=baseline_window
    )


@app.tool()
def calculate_engagement_ratios(views: int, likes: int, comments: int) -> Dict[str, Any]:
    """Calculate deterministic Like-to-View and Comment-to-View metrics, benchmark ratings, and satisfaction indicators."""
    return compute_engagement_ratios(views=views, likes=likes, comments=comments)


@app.tool()
def calculate_velocity_metrics(
    views: int,
    published_at_iso: str,
    daily_views_series: Optional[List[int]] = None
) -> Dict[str, Any]:
    """Track views per day velocity and detect 7-day velocity acceleration spikes."""
    vpd_data = compute_views_per_day(views, published_at_iso)
    if daily_views_series:
        spike_data = identify_velocity_spikes(daily_views_series)
        vpd_data["velocity_spike_analysis"] = spike_data
    return vpd_data


# ---------------------------------------------------------------------------
# PHASE 1: AGENT C - Qualitative Strategist Tools
# ---------------------------------------------------------------------------

@app.tool()
def deconstruct_verbal_hook(hook_text: str, intro_text: str = "") -> Dict[str, Any]:
    """Classify the opening 0-5s / 0-15s verbal hook into structural archetypes (Negative Framing, Curiosity Gap, Bold Claim, etc.)."""
    return deconstruct_hook(hook_text, intro_text)


@app.tool()
def extract_comment_pain_points(comments: List[Dict[str, Any]], top_n: int = 5) -> Dict[str, Any]:
    """Synthesize recurring audience friction points, implementation roadblocks, and questions from comments."""
    return extract_audience_pain_points(comments, top_n=top_n)


@app.tool()
def detect_audience_content_gaps(
    source_title: str,
    pain_points_summary: Dict[str, Any]
) -> Dict[str, Any]:
    """Identify unmet audience needs and formulate content opportunity proposals with title ideas, angles, and hook frameworks."""
    return detect_content_gaps(source_title, pain_points_summary)


# ---------------------------------------------------------------------------
# PHASE 1: Workspace Sync Tools
# ---------------------------------------------------------------------------

@app.tool()
def sync_to_content_tracker_sheet(record: Dict[str, Any]) -> Dict[str, Any]:
    """Append analyzed video performance record to Google Sheets Content Tracker (or local CSV fallback)."""
    tracker = GoogleSheetsTracker()
    return tracker.append_record(record)


@app.tool()
def export_brief_to_google_docs(analysis_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Format structured Content Intelligence Brief and export as Google Doc in Google Drive (or local Markdown artifact)."""
    exporter = GoogleDocsExporter()
    return exporter.export_brief(analysis_payload)


# ---------------------------------------------------------------------------
# PHASE 2: Strategy & Skeletal Scripting Tools
# ---------------------------------------------------------------------------

@app.tool()
def generate_triple_hook_matrix_tool(
    topic: str,
    archetype: Optional[str] = "NEGATIVE_FRAMING",
    audience_question: Optional[str] = None
) -> Dict[str, Any]:
    """Generate 3 synchronized hook layers: Verbal Hook (0-3.5s), Written Hook (0-5.0s), and Visual Interrupt (0-2.0s)."""
    return generate_triple_hook_matrix(
        topic=topic,
        archetype=archetype,
        audience_question=audience_question
    )


@app.tool()
def select_content_angle_tool(
    topic: str,
    target_duration_sec: int = 60,
    preferred_angle: Optional[str] = None
) -> Dict[str, Any]:
    """Select optimal video presentation format: TALKING_HEAD, VISUAL_ESSAY, STEP_BY_STEP_TUTORIAL, or CASE_STUDY."""
    return select_content_angle(
        topic=topic,
        target_duration_sec=target_duration_sec,
        preferred_angle=preferred_angle
    )


@app.tool()
def research_topic_keywords_tool(
    seed_topic: str,
    weekly_subtopics: Optional[List[str]] = None,
    channel_ids: Optional[List[str]] = None,
    video_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Execute 4-layer zero-100pt-quota topic & keyword research (autocomplete intent, outlier scan, comment offer signals, deterministic opportunity score)."""
    researcher = TopicKeywordResearcher()
    return researcher.research_topic(
        seed_topic=seed_topic,
        weekly_subtopics=weekly_subtopics,
        channel_ids=channel_ids,
        video_ids=video_ids,
    )


@app.tool()
def align_campaign_offers_tool(
    campaign_topic: str,
    core_value_prop: str,
    total_videos: int = 24,
    total_carousels: int = 10,
    offer_mode: str = "SINGLE_MASTER_OFFER",
    user_custom_offers: Optional[List[Dict[str, Any]]] = None,
    output_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """Phase 1.5 Campaign Offer & Value-Prop Aligner: caps offers at <= 4/month, aligns Chris Do 9-1-1 roles, and exports 00_CAMPAIGN_OFFER_ALIGNMENT.md."""
    researcher = TopicKeywordResearcher()
    research_brief = researcher.research_topic(seed_topic=campaign_topic)
    aligner = CampaignOfferAligner()
    plan = aligner.propose_campaign_offers(
        campaign_topic=campaign_topic,
        core_value_prop=core_value_prop,
        research_brief=research_brief,
        total_videos=total_videos,
        total_carousels=total_carousels,
        offer_mode=offer_mode,
        user_custom_offers=user_custom_offers,
    )
    if output_dir:
        out_path = Path(output_dir) / "00_CAMPAIGN_OFFER_ALIGNMENT.md"
        plan["alignment_markdown_path"] = aligner.export_alignment_packet(plan, out_path)
    return plan


@app.tool()
def build_campaign_dashboard_tool(
    campaign_dir: Optional[str] = None,
    campaign_topic: str = "Google Gemini AI & Antigravity 2.0",
    core_value_prop: str = "Replace $500/mo of fragmented AI tools with a single autonomous Gemini + Antigravity software & content factory.",
    offer_mode: str = "SINGLE_MASTER_OFFER",
    user_custom_offers: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Build the interactive Campaign Marketing & Management Dashboard (campaign_dashboard.html + 00_CAMPAIGN_OFFER_ALIGNMENT.md)."""
    builder = CampaignDashboardBuilder(campaign_dir=campaign_dir)
    return builder.build_campaign_dashboard(
        campaign_topic=campaign_topic,
        core_value_prop=core_value_prop,
        offer_mode=offer_mode,
        user_custom_offers=user_custom_offers,
    )


@app.tool()
def build_skeletal_script_tool(
    topic: str,
    niche: str = "AI Engineering & Autonomous Workflows",
    target_duration_sec: int = 60,
    preferred_angle: Optional[str] = None,
    preferred_archetype: Optional[str] = None,
    audience_questions: Optional[List[str]] = None,
    portfolio_role: str = "GIVE",
    core_value_prop: Optional[str] = None,
    aligned_offer: Optional[Dict[str, Any]] = None,
    weekly_pillar_topic: Optional[str] = None,
    campaign_video_count: int = 1,
    alignment_manifest_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate complete Production Script & Shot List aligned to Chris Do's 9-1-1 (GIVE/SHOW/ASK) role and Phase 1.5 Offer Gate."""
    if campaign_video_count > 2:
        manager = HITLCheckpointManager()
        gate = manager.verify_campaign_alignment_gate(
            video_count=campaign_video_count,
            alignment_manifest_path=alignment_manifest_path,
        )
        if not gate.get("approved"):
            return {
                "status": "BLOCKED_BY_CAMPAIGN_ALIGNMENT_GATE",
                "gate_check": gate,
            }
    return build_skeletal_script(
        topic=topic,
        niche=niche,
        target_duration_sec=target_duration_sec,
        preferred_angle=preferred_angle,
        preferred_archetype=preferred_archetype,
        audience_questions=audience_questions,
        portfolio_role=portfolio_role,
        core_value_prop=core_value_prop,
        aligned_offer=aligned_offer,
        weekly_pillar_topic=weekly_pillar_topic,
    )


@app.tool()
def update_script_status_tool(
    script_path: str,
    new_status: str,
    raw_footage_paths: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Manage HITL checkpoint workflow: DRAFT -> APPROVED -> READY_FOR_ASSEMBLY, validating preconditions."""
    manager = HITLCheckpointManager()
    return manager.update_script_status(
        script_path=script_path,
        new_status=new_status,
        raw_footage_paths=raw_footage_paths
    )


# ---------------------------------------------------------------------------
# PHASE 3: Media Assembly & Production Tools
# ---------------------------------------------------------------------------

@app.tool()
def synthesize_voiceover_tool(
    text: str,
    filename_prefix: str = "voiceover",
    target_wpm: int = 150
) -> Dict[str, Any]:
    """Synthesize voiceover via ElevenLabs with automatic GCP TTS / offline failover, normalized to -14 LUFS."""
    synthesizer = VoiceoverSynthesizer()
    return synthesizer.synthesize(text=text, filename_prefix=filename_prefix, target_wpm=target_wpm)


@app.tool()
def search_envato_assets_tool(
    query: str,
    category: str = "stock-video",
    limit: int = 5
) -> List[Dict[str, Any]]:
    """Search Envato Elements/Market catalog for B-roll, SFX, and motion graphics with offline mock fallback."""
    client = EnvatoClient()
    return client.search_assets(query=query, category=category, limit=limit)


@app.tool()
def evaluate_asset_fit_tool(
    asset: Dict[str, Any],
    script_context: str,
    target_pacing_wpm: int = 150
) -> Dict[str, Any]:
    """Run multimodal Quality & Style Verification Pass on candidate asset (Combined Score >= 0.78 threshold)."""
    evaluator = AssetEvaluator()
    return evaluator.evaluate_asset(
        asset=asset,
        script_context=script_context,
        target_pacing_wpm=target_pacing_wpm
    )


@app.tool()
def build_media_timeline_tool(
    script_payload: Dict[str, Any],
    aspect_ratio: str = "9:16",
    raw_footage_path: Optional[str] = None
) -> Dict[str, Any]:
    """Generate multi-track composite production timeline with silence removal, Remotion captions, and export spec."""
    builder = MediaTimelineBuilder()
    return builder.build_timeline(
        script_payload=script_payload,
        aspect_ratio=aspect_ratio,
        raw_footage_path=raw_footage_path
    )


# ---------------------------------------------------------------------------
# PHASE 3 V2: Creative Director, Envato Browser Downloader, AE Bridge & Multi-Source APIs
# ---------------------------------------------------------------------------

@app.tool()
def scrape_envato_elements_candidates_tool(
    query: str,
    category: str = "notifications",
    max_candidates: int = 4,
    script_context: str = "",
    launch_browser: bool = False
) -> Dict[str, Any]:
    """Stage 1 HITL Lookbook: Checks local unpacked cache first, scrapes Envato Elements candidate previews across all 15 categories, evaluates via AssetEvaluator, and builds the Lookbook approval gate."""
    downloader = EnvatoPlaywrightDownloader()
    return downloader.scrape_candidates(
        query=query,
        category=category,
        max_candidates=max_candidates,
        script_context=script_context,
        launch_browser=launch_browser
    )


@app.tool()
def download_and_unpack_envato_pack_tool(
    item_url: str,
    category: str = "notifications",
    project_license_name: str = "Senmizu_Content_Pipeline",
    item_slug: Optional[str] = None,
    launch_browser: bool = False,
    local_archive_path: Optional[str] = None
) -> Dict[str, Any]:
    """Stage 2 HITL Unpack: Licenses and downloads an approved Envato Elements pack, unpacks .zip/.mogrt archives, runs AETemplateBridge introspection, and indexes all 10-50 internal sub-compositions in library_index.json."""
    downloader = EnvatoPlaywrightDownloader()
    return downloader.download_and_unpack_approved_item(
        item_url=item_url,
        category=category,
        project_license_name=project_license_name,
        item_slug=item_slug,
        launch_browser=launch_browser,
        local_archive_path=local_archive_path
    )


@app.tool()
def inspect_and_render_ae_template_tool(
    pack_or_aep_path: str,
    comp_name: Optional[str] = None,
    output_mov_path: Optional[str] = None,
    text_overrides: Optional[Dict[str, str]] = None,
    image_overrides: Optional[Dict[str, str]] = None,
    color_overrides: Optional[Dict[str, str]] = None,
    footage_overrides: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Introspects an After Effects (.aep) or Premiere (.mogrt) pack to extract editable slots, or injects dynamic text/logo/color/footage overrides and renders a transparent alpha clip via headless aerender.exe."""
    bridge = AETemplateBridge()
    target = Path(pack_or_aep_path)
    if not comp_name or not output_mov_path:
        return bridge.inspect_pack(target if target.is_dir() else target.parent)
    return bridge.render_customized_template(
        aep_or_mogrt_path=target,
        comp_name=comp_name,
        text_replacements=text_overrides,
        image_replacements=image_overrides,
        footage_replacements=footage_overrides,
        color_replacements=color_overrides,
        output_path=Path(output_mov_path),
    )


@app.tool()
def fetch_multi_source_creative_assets_tool(
    query: str,
    asset_type: str = "stock_video",
    script_context: str = "",
    min_score: float = 0.78,
    force_envato_fallback: bool = False
) -> Dict[str, Any]:
    """Routes asset requests across the 4 Headless Free REST API Suites (SVGL/Iconify, PolyHaven CC0, Freesound/Openverse, Pexels/Pixabay/Unsplash) and triggers EnvatoPlaywrightDownloader as universal fallback if score < 0.78."""
    router = MultiSourceAssetRouter()
    return router.resolve_with_envato_fallback(
        query=query,
        asset_type=asset_type,
        script_context=script_context,
        min_score=min_score,
        force_envato_fallback=force_envato_fallback
    )


@app.tool()
def plan_creative_director_routing_tool(
    topic: str,
    beats: List[Dict[str, Any]],
    niche: str = "Renewable Energy (Caribbean & Island Perspective)",
    angle: str = "VISUAL_ESSAY",
    previous_paradigm_ids: Optional[List[str]] = None,
    channel_name: str = "@Senmizu"
) -> Dict[str, Any]:
    """Selects a non-repeating Chameleon Visual Paradigm (P1-P8) and routes each beat across Tier 1 (AE/MOGRT), Tier 2 (Speed-Ramp/Mask), and Tier 3 (Chameleon HyperFrames + Nano Banana 2.5D)."""
    director = CreativeDirectorAgent()
    paradigm_sel = director.select_paradigm_for_script(
        topic=topic,
        niche=niche,
        angle=angle,
        previous_paradigm_ids=previous_paradigm_ids
    )
    routing = director.plan_beat_execution(
        beats=beats,
        paradigm_id=paradigm_sel["selected_paradigm_id"],
        channel_name=channel_name
    )
    return {
        "paradigm_selection": paradigm_sel,
        "beat_routing": routing
    }


# ---------------------------------------------------------------------------
# PHASE 3 V2.5: Style Specs, Visual Slop Audit & Audio-Locked Beat Triggers
# ---------------------------------------------------------------------------

@app.tool()
def load_or_list_style_specs_tool(
    style_name: Optional[str] = None,
    archetype_id: Optional[str] = None,
) -> Dict[str, Any]:
    """List available creator Style Spec v2 JSONs in `docs/styles/` or load a specific style spec."""
    director = CreativeDirectorAgent()
    available = director.list_available_styles()
    if not style_name and not archetype_id:
        return {"available_styles": available}
    spec = director.load_style_spec(style_name=style_name, archetype_id=archetype_id)
    return {"available_styles": available, "style_spec": spec}


@app.tool()
def run_visual_slop_audit_tool(
    target_type: str,
    content_or_path: str,
    archetype: str = "A1",
) -> Dict[str, Any]:
    """Run VisualSlopLinter v2.5 gates ('script', 'code', 'ecproj', 'geometry', or 'lint')."""
    from src.audit.visual_slop_linter import VisualSlopLinter

    linter = VisualSlopLinter()
    mode = target_type.strip().lower()
    if mode == "script":
        text = Path(content_or_path).read_text(encoding="utf-8") if Path(content_or_path).is_file() else content_or_path
        passed, errors = linter.audit_script(text)
        return {"passed": passed, "errors": errors}
    if mode == "code":
        code = Path(content_or_path).read_text(encoding="utf-8") if Path(content_or_path).is_file() else content_or_path
        passed, errors = linter.audit_generated_code(code, archetype=archetype)
        return {"passed": passed, "errors": errors}
    if mode == "ecproj":
        raw = Path(content_or_path).read_text(encoding="utf-8") if Path(content_or_path).is_file() else content_or_path
        passed, errors = linter.audit_ecproj(json.loads(raw))
        return {"passed": passed, "errors": errors}
    if mode == "geometry":
        passed, errors = linter.audit_layout_geometry(content_or_path)
        return {"passed": passed, "errors": errors}
    return linter.lint(content_or_path, is_faceless=archetype.upper()[:2] in linter.FACELESS_ARCHETYPES)


@app.tool()
def compute_audio_locked_beat_triggers_tool(
    beats: List[Dict[str, Any]],
    word_timestamps: List[Dict[str, Any]],
    visual_lead_ms: int = 80,
) -> List[Dict[str, Any]]:
    """Compute acoustic visual_trigger_time (-80ms lead-in on vocal_stress_word) for every beat."""
    from src.production.dialect_whisper_processor import DialectWhisperProcessor

    proc = DialectWhisperProcessor()
    enriched: List[Dict[str, Any]] = []
    for beat in beats:
        b_copy = dict(beat)
        stress = str(b_copy.get("vocal_stress_word") or "")
        b_copy["visual_trigger_time"] = proc.get_visual_trigger_timestamp(
            word_timestamps=word_timestamps,
            stress_word=stress,
            visual_lead_ms=visual_lead_ms,
        )
        enriched.append(b_copy)
    return enriched


if __name__ == "__main__":
    app.run()
