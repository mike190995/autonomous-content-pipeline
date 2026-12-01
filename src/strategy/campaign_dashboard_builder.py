"""
Campaign Marketing & Management Dashboard Builder
=================================================
Generates the executive Campaign Marketing, Offer Alignment, Content Directory,
Props Inventory, and Keyword Intelligence Dashboard for any campaign directory:
1. `<campaign_dir>/00_CAMPAIGN_OFFER_ALIGNMENT.md`
2. `<campaign_dir>/campaign_dashboard_data.json`
3. `<campaign_dir>/campaign_dashboard.html` (via `campaign_dashboard_template.html`)
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ingestion.topic_keyword_researcher import TopicKeywordResearcher
from src.strategy.campaign_offer_aligner import CampaignOfferAligner

TEMPLATE_PATH = PROJECT_ROOT / "src" / "strategy" / "campaign_dashboard_template.html"


# Canonical 9-1-1 Role Assignment for a 34-Asset 4-Week Campaign (26 GIVE / 4 SHOW / 4 ASK)
DEFAULT_34_ASSET_ROLES: Dict[str, str] = {
    # Week 1 (7 GIVE, 1 SHOW, 1 ASK)
    "LF-01": "GIVE",
    "RL-01": "GIVE",
    "RL-02": "GIVE",
    "RL-03": "GIVE",
    "RL-04": "SHOW",
    "RL-05": "GIVE",
    "CAR-01": "GIVE",
    "CAR-02": "ASK",
    # Week 2 (7 GIVE, 1 SHOW, 1 ASK)
    "LF-02": "GIVE",
    "RL-06": "GIVE",
    "RL-07": "SHOW",
    "RL-08": "GIVE",
    "RL-09": "GIVE",
    "RL-10": "GIVE",
    "CAR-03": "GIVE",
    "CAR-04": "ASK",
    "CAR-05": "GIVE",
    # Week 3 (6 GIVE, 1 SHOW, 1 ASK)
    "LF-03": "GIVE",
    "RL-11": "GIVE",
    "RL-12": "GIVE",
    "RL-13": "GIVE",
    "RL-14": "GIVE",
    "RL-15": "SHOW",
    "CAR-06": "GIVE",
    "CAR-07": "ASK",
    # Week 4 (6 GIVE, 1 SHOW, 1 ASK)
    "LF-04": "GIVE",
    "RL-16": "GIVE",
    "RL-17": "GIVE",
    "RL-18": "GIVE",
    "RL-19": "SHOW",
    "RL-20": "ASK",
    "CAR-08": "GIVE",
    "CAR-09": "GIVE",
    "CAR-10": "GIVE",
}


class CampaignDashboardBuilder:
    """
    Compiles campaign strategy, offer alignment (<= 4 offers), 34-asset content matrix,
    keyword intelligence, and campaign-wide props into `campaign_dashboard.html`.
    """

    def __init__(self, campaign_dir: Optional[str | Path] = None) -> None:
        self.campaign_dir = Path(campaign_dir) if campaign_dir else (PROJECT_ROOT / "Google Gemini AI Campaign")
        self.researcher = TopicKeywordResearcher()
        self.aligner = CampaignOfferAligner()

    def _infer_week_from_id(self, asset_id: str) -> int:
        aid = asset_id.upper().strip()
        if aid in ("LF-01", "RL-01", "RL-02", "RL-03", "RL-04", "RL-05", "CAR-01", "CAR-02"):
            return 1
        if aid in ("LF-02", "RL-06", "RL-07", "RL-08", "RL-09", "RL-10", "CAR-03", "CAR-04", "CAR-05"):
            return 2
        if aid in ("LF-03", "RL-11", "RL-12", "RL-13", "RL-14", "RL-15", "CAR-06", "CAR-07"):
            return 3
        return 4

    def _build_campaign_props_inventory(self, assets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Build the structured 4-category campaign props, staging, software & offer inventory."""
        base_props: List[Dict[str, Any]] = [
            {
                "id": "PROP-PHYS-01",
                "category": "PHYSICAL_STUDIO",
                "category_label": "Physical Studio & Set",
                "name": "Executive Studio Desk + 5600K Key Light & Warm Practical Rim",
                "description": "Primary talking-head A-roll set for all 4 Longform masterclasses and split-screen authority walkthroughs.",
                "status": "READY",
                "used_in_assets": ["LF-01", "LF-02", "LF-03", "LF-04", "RL-04", "RL-07", "RL-10", "RL-15", "RL-18", "RL-20"],
            },
            {
                "id": "PROP-PHYS-02",
                "category": "PHYSICAL_STUDIO",
                "category_label": "Physical Studio & Set",
                "name": "Shure SM7B / Sternum Lavalier + Pop Filter (6–8\" Off-Axis)",
                "description": "Broadcast vocal chain staged to prevent 82–310 Hz plosives and capture 24-bit / 48 kHz studio dialogue.",
                "status": "READY",
                "used_in_assets": [a["id"] for a in assets if a["format_category"] in ("LONGFORM", "REEL")],
            },
            {
                "id": "PROP-PHYS-03",
                "category": "PHYSICAL_STUDIO",
                "category_label": "Physical Studio & Set",
                "name": "Dual-Monitor Workstation + Smartphone on Articulating Desk Arm",
                "description": "Used for live Gemini 3.8 Audio Reasoning interruption demos and Gemini Live screen-sharing co-pilot shots.",
                "status": "READY",
                "used_in_assets": ["LF-01", "RL-03", "LF-03", "RL-14"],
            },
            {
                "id": "PROP-ENV-01",
                "category": "DIGITAL_DEMO_ENV",
                "category_label": "Live Software & Demo Env",
                "name": "Google AI Studio — Gemini 4 Argon (1M Token Output) & 3.8 Flash Thinking Slider",
                "description": "Configured browser workspace demonstrating the Dynamic Thinking Slider (0ms -> Max) and 1,000,000 output token generation.",
                "status": "READY",
                "used_in_assets": ["LF-01", "RL-01", "RL-02", "RL-04", "CAR-01", "CAR-02"],
            },
            {
                "id": "PROP-ENV-02",
                "category": "DIGITAL_DEMO_ENV",
                "category_label": "Live Software & Demo Env",
                "name": "MuJoCo 3D Robotics & Physics Simulation Window",
                "description": "Live interactive physics viewport showing Gemini 4 Argon zero-shot C++/XML joint torque simulation.",
                "status": "READY",
                "used_in_assets": ["LF-01", "RL-05"],
            },
            {
                "id": "PROP-ENV-03",
                "category": "DIGITAL_DEMO_ENV",
                "category_label": "Live Software & Demo Env",
                "name": "Google Antigravity 2.0 IDE + AGY CLI Multi-Agent Terminal + Chrome QA Window",
                "description": "Active workspace with `.GEMINI.md` rules, MCP server connections, and autonomous headless Chrome visual verification.",
                "status": "READY",
                "used_in_assets": ["LF-02", "RL-06", "RL-07", "RL-08", "RL-09", "RL-10", "CAR-03", "CAR-04", "CAR-05"],
            },
            {
                "id": "PROP-ENV-04",
                "category": "DIGITAL_DEMO_ENV",
                "category_label": "Live Software & Demo Env",
                "name": "Composable Agent Skills (`SKILL.md`) + Deep Research 500-Source Citation View",
                "description": "Portable `.agents/skills/` folder open in Antigravity alongside Gemini Deep Research multi-source synthesis.",
                "status": "READY",
                "used_in_assets": ["LF-03", "RL-11", "RL-12", "RL-13", "RL-15", "CAR-06", "CAR-07"],
            },
            {
                "id": "PROP-ENV-05",
                "category": "DIGITAL_DEMO_ENV",
                "category_label": "Live Software & Demo Env",
                "name": "Flash Cyber Security Patching Diff + 3 Python Automation Scripts Terminal",
                "description": "Live vulnerability remediation diff and local Python media/content pipeline execution terminal.",
                "status": "READY",
                "used_in_assets": ["LF-04", "RL-16", "RL-17", "RL-18", "RL-19", "CAR-08", "CAR-09"],
            },
            {
                "id": "PROP-OFFER-01",
                "category": "OFFER_DELIVERABLE",
                "category_label": "Lead-Magnet & Offer Asset",
                "name": "The Antigravity & Gemini Master Harness (GitHub Repo + `.GEMINI.md` + 4 Skills + 3 Python Scripts)",
                "description": "Primary downloadable conversion asset delivered when viewers comment the locked campaign trigger keyword.",
                "status": "READY",
                "used_in_assets": ["CAR-02", "CAR-04", "CAR-07", "RL-20", "LF-01", "LF-02", "LF-03", "LF-04"],
            },
            {
                "id": "PROP-OFFER-02",
                "category": "OFFER_DELIVERABLE",
                "category_label": "Lead-Magnet & Offer Asset",
                "name": "ManyChat / Comment Trigger Automation & Pinned Vault Landing Page",
                "description": "Automated DM + pinned comment funnel configured for the campaign's locked keyword trigger(s) (<= 4 max).",
                "status": "READY",
                "used_in_assets": ["CAR-02", "CAR-04", "CAR-07", "RL-20"],
            },
            {
                "id": "PROP-MOGRAPH-01",
                "category": "MOGRAPH_PACK",
                "category_label": "Motion Graphics & Audio",
                "name": "5 Rotating Editorial Carousel Color Worlds + Tactile SFX Stems (`sfx_whoosh`, `sfx_pop`)",
                "description": "Sunlit Terracotta, Mediterranean Cobalt, Dusk Plum, Botanical Emerald & Sun-Faded Cream palettes with separated audio stems.",
                "status": "READY",
                "used_in_assets": [f"CAR-{i:02d}" for i in range(1, 11)],
            },
        ]
        return base_props

    def build_campaign_dashboard(
        self,
        campaign_topic: str = "Google Gemini AI & Antigravity 2.0",
        core_value_prop: str = (
            "Replace $500/mo of fragmented AI tools and brittle prompts with a single autonomous "
            "Google Gemini + Antigravity 2.0 software and content factory."
        ),
        offer_mode: str = "WEEKLY_PILLAR_OFFERS",
        user_custom_offers: Optional[List[Dict[str, Any]]] = None,
        document_status: str = "APPROVED",
    ) -> Dict[str, Any]:
        """
        Generate `00_CAMPAIGN_OFFER_ALIGNMENT.md`, `campaign_dashboard_data.json`,
        and `campaign_dashboard.html` inside `self.campaign_dir`.
        """
        weekly_subtopics = [
            "Gemini 4 Argon 1M Output Tokens & Gemini 3.8 Flash Thinking Slider",
            "Google Antigravity 2.0 Agentic IDE, MCP & Autonomous Browser QA",
            "Portable Agent Skills (SKILL.md) & Gemini Deep Research Synthesis",
            "Zero-Dollar Autonomous Agency Stack, Flash Cyber & Production Automation",
        ]

        # 1. Run 4-layer topic & keyword research
        research_brief = self.researcher.research_topic(
            seed_topic=campaign_topic,
            weekly_subtopics=weekly_subtopics,
        )

        # 2. Load existing field_coordinator_data.json if present to extract all 24 scripts + 10 carousels
        fc_json_path = self.campaign_dir / "field_coordinator_data.json"
        live_scripts: List[Dict[str, Any]] = []
        carousel_specs: List[Dict[str, Any]] = []
        if fc_json_path.exists():
            try:
                fc_data = json.loads(fc_json_path.read_text(encoding="utf-8"))
                live_scripts = fc_data.get("live_scripts") or []
                carousel_specs = fc_data.get("mograph_scripts") or fc_data.get("carousel_specs") or []
            except Exception:
                pass

        total_videos = len(live_scripts) if live_scripts else 24
        total_carousels = len(carousel_specs) if carousel_specs else 10

        # 3. Generate Campaign Offer & Value-Prop Alignment Plan (capped at <= 4 offers)
        alignment_plan = self.aligner.propose_campaign_offers(
            campaign_topic=campaign_topic,
            core_value_prop=core_value_prop,
            research_brief=research_brief,
            total_videos=total_videos,
            total_carousels=total_carousels,
            offer_mode=offer_mode,
            user_custom_offers=user_custom_offers,
            document_status=document_status,
        )

        # 4. Assemble unified 34-asset catalog with 9-1-1 roles, hooks, props, and aligned CTAs
        assets: List[Dict[str, Any]] = []

        for sc in live_scripts:
            aid = sc.get("video_id", "")
            week_num = self._infer_week_from_id(aid)
            role = DEFAULT_34_ASSET_ROLES.get(aid, "GIVE")
            week_offer = self.aligner.resolve_offer_for_week(alignment_plan, week_num)
            is_lf = aid.startswith("LF-")
            shots = sc.get("shots") or []

            # Collect unique props from shots
            props_set: List[str] = []
            for s in shots:
                p_str = s.get("props_required") or ""
                for part in [x.strip() for x in p_str.split(",") if x.strip()]:
                    if part not in props_set:
                        props_set.append(part)
            if not props_set:
                props_set = ["Studio Desk Setup", "Antigravity 2.0 Workspace"]

            hook_line = ""
            if shots:
                hook_line = shots[0].get("spoken_dialogue", "")
            if not hook_line:
                hook_line = (sc.get("teleprompter_text") or "")[:160]

            if role == "GIVE":
                cta_summary = "Pure Value (Zero Pitch) • Save & Peer Architecture Question"
            elif role == "SHOW":
                cta_summary = f"Proof Bridge -> {week_offer.get('offer_name', 'Master Harness')}"
            else:
                cta_summary = (
                    f"Direct Pitch: {week_offer.get('offer_name', 'Master Harness')} "
                    f"(Comment \"{week_offer.get('trigger_keyword', 'GEMINI')}\")"
                )

            assets.append(
                {
                    "id": aid,
                    "week": week_num,
                    "title": sc.get("title", aid),
                    "format": "16:9 Longform" if is_lf else "9:16 Reel",
                    "format_category": "LONGFORM" if is_lf else "REEL",
                    "format_badge": "16:9 Longform" if is_lf else "9:16 Reel",
                    "duration": sc.get("target_duration", "11:30" if is_lf else "0:55"),
                    "portfolio_role": role,
                    "archetype": sc.get("visual_archetype", "A3_SPLIT_AUTHORITY"),
                    "voice_persona": sc.get("voice_persona", "AUTHORITATIVE_ARCHITECT"),
                    "value_prop_angle": week_offer.get("value_prop_angle", core_value_prop),
                    "aligned_offer_name": week_offer.get("offer_name", ""),
                    "trigger_keyword": week_offer.get("trigger_keyword", "GEMINI") if role == "ASK" else "",
                    "cta_summary": cta_summary,
                    "hook_preview": hook_line[:180],
                    "props_required": props_set[:5],
                    "shots": shots,
                    "full_text": sc.get("teleprompter_text", ""),
                    "file_path": sc.get("file_path", ""),
                    "status": "APPROVED",
                }
            )

        for idx_car, car in enumerate(carousel_specs, start=1):
            cid = car.get("video_id") or car.get("carousel_id") or f"CAR-{idx_car:02d}"
            week_num = self._infer_week_from_id(cid)
            role = DEFAULT_34_ASSET_ROLES.get(cid, "GIVE")
            week_offer = self.aligner.resolve_offer_for_week(alignment_plan, week_num)

            if role == "GIVE":
                cta_summary = "Pure Value Carousel • Save & Swipe Reference"
            elif role == "SHOW":
                cta_summary = f"Proof Carousel -> {week_offer.get('offer_name', 'Master Harness')}"
            else:
                cta_summary = (
                    f"Conversion Carousel: {week_offer.get('offer_name', 'Master Harness')} "
                    f"(Comment \"{week_offer.get('trigger_keyword', 'GEMINI')}\")"
                )

            raw_title = car.get("title") or car.get("verbal_hook") or cid
            # Clean redundant prefix like "CAR-01: " if present
            clean_title = re.sub(r"^CAR-\d+\s*:\s*", "", str(raw_title)).strip()
            palette_label = car.get("palette") or car.get("color_world") or "Sunlit Terracotta"
            protagonist_label = car.get("protagonist") or "3D Protagonist Stage"
            slide_lines = car.get("full_vo_lines") or []
            slide_text = "\n".join(
                [f"{s[0]}: {s[1]}" for s in slide_lines if isinstance(s, list) and len(s) >= 2]
            )
            slide_shots = [
                {
                    "shot_id": s[0],
                    "time_window": f"{(i)*10:02d}s–{(i+1)*10:02d}s",
                    "layout": "4:5 Motion Carousel",
                    "visual_direction": f"Palette: {palette_label} | Hero: {protagonist_label}",
                    "spoken_dialogue": s[1],
                }
                for i, s in enumerate(slide_lines)
                if isinstance(s, list) and len(s) >= 2
            ]

            assets.append(
                {
                    "id": cid,
                    "week": week_num,
                    "title": clean_title,
                    "format": "4:5 Motion Carousel",
                    "format_category": "CAROUSEL",
                    "format_badge": "4:5 Motion Carousel",
                    "duration": car.get("target_duration", "50s (5x10s Loop)"),
                    "portfolio_role": role,
                    "archetype": f"MOTION_CAROUSEL ({palette_label.split('(')[0].strip()})",
                    "voice_persona": "VISUAL_EDITORIAL (Tactile SFX + Score)",
                    "value_prop_angle": week_offer.get("value_prop_angle", core_value_prop),
                    "aligned_offer_name": week_offer.get("offer_name", ""),
                    "trigger_keyword": week_offer.get("trigger_keyword", "GEMINI") if role == "ASK" else "",
                    "cta_summary": cta_summary,
                    "hook_preview": car.get("verbal_hook") or car.get("hook_headline") or f"Slide 1 Hero: {clean_title}",
                    "props_required": [
                        f"Palette: {palette_label.split('(')[0].strip()}",
                        f"Hero: {protagonist_label}",
                        "Tactile Slide SFX + Standalone Score",
                    ],
                    "shots": slide_shots,
                    "full_text": slide_text or car.get("markdown_excerpt") or car.get("summary") or clean_title,
                    "file_path": car.get("file_path") or car.get("path", ""),
                    "status": "APPROVED",
                }
            )

        # Sort assets by week then ID type (LF -> RL -> CAR)
        def _sort_key(item: Dict[str, Any]) -> tuple:
            aid = item.get("id", "")
            order = 0 if aid.startswith("LF") else (1 if aid.startswith("RL") else 2)
            return (int(item.get("week", 1)), order, aid)

        assets.sort(key=_sort_key)

        # 5. Export `00_CAMPAIGN_OFFER_ALIGNMENT.md`
        alignment_md_path = self.campaign_dir / "00_CAMPAIGN_OFFER_ALIGNMENT.md"
        self.aligner.export_alignment_packet(
            alignment_plan=alignment_plan,
            output_path=alignment_md_path,
            asset_alignment_rows=assets,
        )

        # 6. Build Weekly Pillar cards for Dashboard
        weekly_pillars: List[Dict[str, Any]] = []
        w_research = research_brief.get("weekly_pillar_research") or []
        for w_idx in range(1, 5):
            w_offer = self.aligner.resolve_offer_for_week(alignment_plan, w_idx)
            w_res = w_research[w_idx - 1] if w_idx - 1 < len(w_research) else {}
            opp_score = (w_res.get("opportunity") or {}).get("opportunity_score", 86.5)
            weekly_pillars.append(
                {
                    "week": w_idx,
                    "title": w_offer.get("pillar_name") or weekly_subtopics[w_idx - 1],
                    "value_prop_angle": w_offer.get("value_prop_angle", core_value_prop),
                    "offer_name": w_offer.get("offer_name", ""),
                    "trigger_keyword": w_offer.get("trigger_keyword", "GEMINI"),
                    "opportunity_score": opp_score,
                }
            )

        campaign_props = self._build_campaign_props_inventory(assets)

        dashboard_payload = {
            "campaign_name": campaign_topic,
            "core_value_prop": core_value_prop,
            "generated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "counts": {
                "total": len(assets),
                "longform": sum(1 for a in assets if a["format_category"] == "LONGFORM"),
                "reels": sum(1 for a in assets if a["format_category"] == "REEL"),
                "carousels": sum(1 for a in assets if a["format_category"] == "CAROUSEL"),
                "give": sum(1 for a in assets if a["portfolio_role"] == "GIVE"),
                "show": sum(1 for a in assets if a["portfolio_role"] == "SHOW"),
                "ask": sum(1 for a in assets if a["portfolio_role"] == "ASK"),
            },
            "alignment_plan": alignment_plan,
            "weekly_pillars": weekly_pillars,
            "assets": assets,
            "campaign_props": campaign_props,
            "research_brief": research_brief,
        }

        # 7. Write `campaign_dashboard_data.json` and `campaign_dashboard.html`
        self.campaign_dir.mkdir(parents=True, exist_ok=True)
        data_json_path = self.campaign_dir / "campaign_dashboard_data.json"
        json_str = json.dumps(dashboard_payload, indent=2, ensure_ascii=False)
        data_json_path.write_text(json_str, encoding="utf-8")

        html_path = self.campaign_dir / "campaign_dashboard.html"
        if TEMPLATE_PATH.exists():
            tmpl = TEMPLATE_PATH.read_text(encoding="utf-8")
            html_out = tmpl.replace("__CAMPAIGN_DASHBOARD_JSON__", json_str)
            html_path.write_text(html_out, encoding="utf-8")

        return {
            "status": "SUCCESS",
            "campaign_dir": str(self.campaign_dir.resolve()),
            "alignment_markdown_path": str(alignment_md_path.resolve()),
            "dashboard_json_path": str(data_json_path.resolve()),
            "dashboard_html_path": str(html_path.resolve()),
            "active_offer_count": alignment_plan["active_offer_count"],
            "offer_mode": alignment_plan["offer_mode"],
            "counts": dashboard_payload["counts"],
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build Campaign Marketing & Offer Alignment Dashboard")
    parser.add_argument("--campaign-dir", type=str, default="Google Gemini AI Campaign")
    parser.add_argument("--topic", type=str, default="Google Gemini AI & Antigravity 2.0")
    parser.add_argument(
        "--mode",
        type=str,
        default="WEEKLY_PILLAR_OFFERS",
        choices=["WEEKLY_PILLAR_OFFERS", "SINGLE_MASTER_OFFER", "CUSTOM_OFFERS"],
    )
    parser.add_argument("--status", type=str, default="APPROVED")
    parser.add_argument("--custom-offers-json", type=str, default="")
    args = parser.parse_args()

    custom_offers = None
    if args.custom_offers_json and Path(args.custom_offers_json).exists():
        custom_offers = json.loads(Path(args.custom_offers_json).read_text(encoding="utf-8"))

    builder = CampaignDashboardBuilder(campaign_dir=args.campaign_dir)
    result = builder.build_campaign_dashboard(
        campaign_topic=args.topic,
        offer_mode=args.mode,
        user_custom_offers=custom_offers,
        document_status=args.status,
    )
    print(f"[OK] Campaign Offer Alignment MD: {result['alignment_markdown_path']}")
    print(f"[OK] Campaign Dashboard JSON:     {result['dashboard_json_path']}")
    print(f"[OK] Campaign Dashboard HTML:     {result['dashboard_html_path']}")
