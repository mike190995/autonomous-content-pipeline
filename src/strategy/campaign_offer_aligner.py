"""
Campaign Offer & Value-Proposition Aligner (Phase 1.5)
======================================================
Aligns keyword research, audience friction signals, and the creator's core value
proposition into a coherent monthly campaign offer architecture before scripting:
- Hard cap of MAX_OFFERS_PER_CAMPAIGN = 4 offers per 1-month campaign.
- Dual Offer Modes:
  1. SINGLE_MASTER_OFFER (1 flagship offer angled across 4 weekly pillars)
  2. WEEKLY_PILLAR_OFFERS (Up to 4 modular weekly offers laddering into the core value prop)
- Supports Data-Suggested Offers, User Custom Offers, or Hybrid selection.
- Enforces Chris Do's 9-1-1 (GIVE : SHOW : ASK) role alignment across every asset.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.analytics.keyword_opportunity import (
    MAX_OFFERS_PER_CAMPAIGN,
    compute_911_portfolio_allocation,
)


VALID_OFFER_MODES = ("SINGLE_MASTER_OFFER", "WEEKLY_PILLAR_OFFERS")


class CampaignOfferAligner:
    """
    Synthesizes topic/keyword research and user value propositions into a
    locked Campaign Offer & 9-1-1 Asset Alignment Plan (capped at <= 4 offers/month).
    """

    def __init__(self, max_offers: int = MAX_OFFERS_PER_CAMPAIGN) -> None:
        if max_offers > MAX_OFFERS_PER_CAMPAIGN or max_offers < 1:
            raise ValueError(
                f"CampaignOfferAligner requires 1 <= max_offers <= {MAX_OFFERS_PER_CAMPAIGN} (got {max_offers})."
            )
        self.max_offers = max_offers

    def _build_suggested_offers(
        self,
        campaign_topic: str,
        core_value_prop: str,
        research_brief: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate both the Unified Master Offer (Mode A) and 4 Weekly Pillar Offers (Mode B) from research data."""
        weekly_research = research_brief.get("weekly_pillar_research") or []
        pain_summary = research_brief.get("pain_points_summary") or {}
        offer_signals = pain_summary.get("offer_signals") or []
        top_signal_quote = (
            offer_signals[0].get("text")
            if offer_signals
            else f"Can you share the starter repo and config for {campaign_topic}?"
        )

        # Default 4 weekly angles / modular pillar offers grounded in research
        default_pillars = [
            {
                "week": 1,
                "pillar_name": "Week 1: Frontier Models — Speed, Thinking Depth & 1M Token Output",
                "offer_id": "OFFER-W1",
                "offer_name": "Gemini 4 Argon & 3.8 Flash Model Router Config Pack",
                "trigger_keyword": "FLASH",
                "deliverable": "Ready-to-run Model Router JSON + Dynamic Thinking Slider Cheat Sheet + 1M Output Prompt Harness",
                "value_prop_angle": "Eliminate model latency and context truncation by routing fast tasks to 3.8 Flash and deep architecture to 4 Argon.",
                "delivery_mechanism": "Auto-DM / Pinned Comment Link -> GitHub Release & Notion Vault",
            },
            {
                "week": 2,
                "pillar_name": "Week 2: Agentic Software Engineering — Google Antigravity 2.0 & MCP",
                "offer_id": "OFFER-W2",
                "offer_name": "Antigravity 2.0 Workspace & .GEMINI.md Architecture Kit",
                "trigger_keyword": "AGY",
                "deliverable": "Production `.GEMINI.md` Rules File + MCP Server Config + Autonomous Chrome QA Checklist",
                "value_prop_angle": "Replace brittle single-file IDE autocomplete with a parallel multi-agent software factory that tests its own UI.",
                "delivery_mechanism": "Auto-DM / Pinned Comment Link -> GitHub Repo Template",
            },
            {
                "week": 3,
                "pillar_name": "Week 3: The Agent Skills Revolution — Composable SKILL.md Workflows",
                "offer_id": "OFFER-W3",
                "offer_name": "Composable Agent Skills Library (4 Production SKILL.md Packs)",
                "trigger_keyword": "SKILLS",
                "deliverable": "4 Portable `SKILL.md` Bundles (Deep Research Memo, Live Co-Pilot, Design Audit, Code Reviewer)",
                "value_prop_angle": "Stop re-typing 1,000-line mega-prompts; package your best SOPs once into portable Skills that run in Gemini App & Antigravity.",
                "delivery_mechanism": "Auto-DM / Pinned Comment Link -> Zipped Skills Bundle",
            },
            {
                "week": 4,
                "pillar_name": "Week 4: Enterprise Production Systems — The $0 Autonomous Content & Code Factory",
                "offer_id": "OFFER-W4",
                "offer_name": "The Complete Antigravity & Gemini 3.1 Master Harness",
                "trigger_keyword": "GEMINI",
                "deliverable": "Full End-to-End Autonomous Agency Repo: `.GEMINI.md` + 4 Core Skills + 3 Python Automation Scripts + Motion Carousel Engine",
                "value_prop_angle": "Consolidate $500/mo of fragmented SaaS subscriptions into a single local-first, zero-overhead autonomous production stack.",
                "delivery_mechanism": "Auto-DM / Pinned Comment Link -> Master GitHub Repository & Setup Runbook",
            },
        ]

        # Enrich with live research signals from weekly_research if available
        weekly_pillar_offers: List[Dict[str, Any]] = []
        for idx, base in enumerate(default_pillars):
            w_res = weekly_research[idx] if idx < len(weekly_research) else {}
            opp_score = (w_res.get("opportunity") or {}).get("opportunity_score", 84.5)
            top_asset_q = w_res.get("top_asset_intent_query") or f"{campaign_topic} starter template"
            top_pain_q = w_res.get("top_pain_query") or f"{campaign_topic} setup mistake"
            weekly_pillar_offers.append(
                {
                    **base,
                    "pillar_name": w_res.get("pillar_topic") or base["pillar_name"],
                    "research_backing": {
                        "opportunity_score": opp_score,
                        "search_asset_intent": top_asset_q,
                        "audience_pain_trigger": top_pain_q,
                        "viewer_comment_signal": top_signal_quote,
                    },
                }
            )

        unified_master_offer = {
            "offer_id": "OFFER-MASTER-01",
            "offer_name": "The Complete Antigravity & Gemini Master Harness (Repo + Skills + Scripts)",
            "trigger_keyword": "GEMINI",
            "deliverable": (
                "1-Click GitHub Repository containing: (1) Gemini 4 Argon / 3.8 Flash Router Config, "
                "(2) Production `.GEMINI.md` & MCP Harness, (3) 4 Reusable `SKILL.md` Workflow Packs, and "
                "(4) 3 Python Automation & Motion Carousel Scripts."
            ),
            "core_value_prop": core_value_prop,
            "delivery_mechanism": "Single Unified Keyword Trigger ('GEMINI') -> Instant Auto-DM & Pinned Vault Link",
            "weekly_value_angles": [
                {
                    "week": w["week"],
                    "pillar_name": w["pillar_name"],
                    "weekly_angle_hook": w["value_prop_angle"],
                    "highlighted_module_inside_master_offer": w["deliverable"],
                    "trigger_keyword": "GEMINI",
                    "opportunity_score": w["research_backing"]["opportunity_score"],
                }
                for w in weekly_pillar_offers
            ],
        }

        return {
            "unified_master_offer": unified_master_offer,
            "weekly_pillar_offers": weekly_pillar_offers,
        }

    def propose_campaign_offers(
        self,
        campaign_topic: str,
        core_value_prop: str,
        research_brief: Dict[str, Any],
        total_videos: int = 24,
        total_carousels: int = 10,
        offer_mode: str = "SINGLE_MASTER_OFFER",
        user_custom_offers: Optional[List[Dict[str, Any]]] = None,
        document_status: str = "DRAFT",
    ) -> Dict[str, Any]:
        """
        Build a complete Campaign Offer & 9-1-1 Value-Proposition Alignment Plan.
        - Raises ValueError if user_custom_offers contains > 4 offers.
        - Supports SINGLE_MASTER_OFFER (1 offer, 4 weekly angles) and WEEKLY_PILLAR_OFFERS (up to 4 offers).
        """
        mode = (offer_mode or "SINGLE_MASTER_OFFER").upper().strip()
        if mode not in VALID_OFFER_MODES:
            raise ValueError(f"Invalid offer_mode '{offer_mode}'. Must be one of {VALID_OFFER_MODES}.")

        if user_custom_offers and len(user_custom_offers) > self.max_offers:
            raise ValueError(
                f"Campaign offer cap exceeded: received {len(user_custom_offers)} custom offers, "
                f"but maximum allowed per 1-month campaign is {self.max_offers}."
            )

        suggested = self._build_suggested_offers(campaign_topic, core_value_prop, research_brief)
        total_assets = max(1, int(total_videos) + int(total_carousels))
        portfolio_911 = compute_911_portfolio_allocation(total_assets=total_assets, weeks=4)

        # Determine active locked offers (never exceeding 4)
        if user_custom_offers:
            offer_source = "USER_CUSTOM"
            active_offers: List[Dict[str, Any]] = []
            for idx, custom in enumerate(user_custom_offers[: self.max_offers], start=1):
                active_offers.append(
                    {
                        "offer_id": custom.get("offer_id") or f"CUSTOM-OFFER-0{idx}",
                        "week": int(custom.get("week") or idx),
                        "offer_name": custom.get("offer_name") or f"Custom Campaign Offer #{idx}",
                        "trigger_keyword": (custom.get("trigger_keyword") or "GEMINI").upper().strip(),
                        "deliverable": custom.get("deliverable") or core_value_prop,
                        "value_prop_angle": custom.get("value_prop_angle") or core_value_prop,
                        "delivery_mechanism": custom.get("delivery_mechanism")
                        or "Comment Trigger -> Auto-DM & Pinned Link",
                    }
                )
        elif mode == "SINGLE_MASTER_OFFER":
            offer_source = "DATA_SUGGESTED_MASTER"
            master = suggested["unified_master_offer"]
            active_offers = [
                {
                    "offer_id": master["offer_id"],
                    "week": 0,  # Applies across Weeks 1-4 via weekly_value_angles
                    "offer_name": master["offer_name"],
                    "trigger_keyword": master["trigger_keyword"],
                    "deliverable": master["deliverable"],
                    "value_prop_angle": core_value_prop,
                    "delivery_mechanism": master["delivery_mechanism"],
                    "weekly_value_angles": master["weekly_value_angles"],
                }
            ]
        else:
            offer_source = "DATA_SUGGESTED_WEEKLY_PILLARS"
            active_offers = suggested["weekly_pillar_offers"][: self.max_offers]

        if len(active_offers) > self.max_offers:
            raise ValueError(f"Active offers ({len(active_offers)}) cannot exceed {self.max_offers}.")

        # Build CTA governance rules for Chris Do's 9-1-1 framework
        cta_rules_by_role = {
            "GIVE": {
                "ratio_target": "~81.8% (9 of every 11 assets)",
                "purpose": "Deliver 100% standalone tactical/architectural value on screen with zero gated friction.",
                "cta_rule": (
                    "NO keyword trigger pitch. Close with a topic-aligned save/bookmark prompt, "
                    "a specific peer architectural question, or a continuity bridge to that week's Longform breakdown."
                ),
            },
            "SHOW": {
                "ratio_target": "~9.1% (1 of every 11 assets)",
                "purpose": "Demonstrate undeniable live proof, benchmarks, or behind-the-scenes execution of the core value prop.",
                "cta_rule": (
                    "Curiosity & Proof Bridge: Show the measurable Before -> After outcome and invite viewers "
                    "to inspect the full architecture or comment which edge-case benchmark they want tested next."
                ),
            },
            "ASK": {
                "ratio_target": "~9.1% (1 of every 11 assets)",
                "purpose": "Convert high-trust viewers into leads by pitching the locked campaign offer and exact keyword trigger.",
                "cta_rule": (
                    "Direct Value-Stack Pitch: Name the exact deliverable inside the locked offer, explain the "
                    "immediate time/cost saved, and give the single clear call-to-action: Comment '<TRIGGER_KEYWORD>'."
                ),
            },
        }

        return {
            "campaign_topic": campaign_topic,
            "core_value_prop": core_value_prop,
            "document_status": document_status.upper(),
            "offer_mode": mode,
            "offer_source": offer_source,
            "max_offers_cap": self.max_offers,
            "active_offer_count": len(active_offers),
            "active_offers": active_offers,
            "data_suggested_options": suggested,
            "portfolio_911_allocation": portfolio_911,
            "cta_rules_by_role": cta_rules_by_role,
            "generated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

    def resolve_offer_for_week(self, alignment_plan: Dict[str, Any], week: int) -> Dict[str, Any]:
        """Return the active offer and week-specific value angle for Week 1..4."""
        active_offers = alignment_plan.get("active_offers") or []
        if not active_offers:
            return {
                "offer_name": "Master Campaign Resource Pack",
                "trigger_keyword": "GEMINI",
                "deliverable": alignment_plan.get("core_value_prop", ""),
                "value_prop_angle": alignment_plan.get("core_value_prop", ""),
            }

        if len(active_offers) == 1:
            master = active_offers[0]
            angles = master.get("weekly_value_angles") or []
            matched_angle = next((a for a in angles if int(a.get("week", 0)) == int(week)), None)
            if matched_angle:
                return {
                    "offer_id": master.get("offer_id", "OFFER-MASTER-01"),
                    "offer_name": master.get("offer_name", ""),
                    "trigger_keyword": master.get("trigger_keyword", "GEMINI"),
                    "deliverable": matched_angle.get("highlighted_module_inside_master_offer")
                    or master.get("deliverable", ""),
                    "value_prop_angle": matched_angle.get("weekly_angle_hook")
                    or master.get("value_prop_angle", ""),
                    "pillar_name": matched_angle.get("pillar_name", f"Week {week}"),
                }
            return master

        # Multi-offer (up to 4 weekly pillar offers)
        matched = next((o for o in active_offers if int(o.get("week", 0)) == int(week)), None)
        return matched or active_offers[min(max(int(week) - 1, 0), len(active_offers) - 1)]

    def export_alignment_packet(
        self,
        alignment_plan: Dict[str, Any],
        output_path: str | Path,
        asset_alignment_rows: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """
        Write the human-readable Phase 1.5 Campaign Offer & Value-Prop Alignment Markdown manifest.
        Used both as the single source of truth for HITLCheckpointManager (`**Document Status:**`)
        and as `00_CAMPAIGN_OFFER_ALIGNMENT.md` inside the campaign directory.
        """
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        status = alignment_plan.get("document_status", "DRAFT")
        active_offers = alignment_plan.get("active_offers") or []
        suggested = alignment_plan.get("data_suggested_options") or {}
        weekly_suggested = suggested.get("weekly_pillar_offers") or []
        alloc = alignment_plan.get("portfolio_911_allocation") or {}

        lines: List[str] = [
            f"# [CAMPAIGN OFFER & VALUE-PROP ALIGNMENT] {alignment_plan.get('campaign_topic', 'Campaign')}",
            f"**Document Status:** {status}",
            f"**Offer Mode:** {alignment_plan.get('offer_mode', 'SINGLE_MASTER_OFFER')} | **Offer Source:** {alignment_plan.get('offer_source', 'DATA_SUGGESTED')}",
            f"**Active Offer Count:** {len(active_offers)} (Max Allowed Per 1-Month Campaign: {self.max_offers})",
            f"**Core Value Proposition:** {alignment_plan.get('core_value_prop', '')}",
            f"**Generated At:** {alignment_plan.get('generated_at', '')}",
            "",
            "---",
            "",
            "## 1. Topic & Keyword Research Intelligence (Why These Offers Win)",
            "",
            "| Week | Weekly Topic Pillar | Opportunity Score | Top Search Asset Intent (`ASK` Signal) | Top Troubleshooting Pain (`GIVE` Signal) |",
            "| :---: | :--- | :---: | :--- | :--- |",
        ]

        for w_item in weekly_suggested:
            rb = w_item.get("research_backing") or {}
            lines.append(
                f"| **Week {w_item.get('week')}** | {w_item.get('pillar_name')} | "
                f"**{rb.get('opportunity_score', 85.0)} / 100** | `{rb.get('search_asset_intent', '')}` | "
                f"`{rb.get('audience_pain_trigger', '')}` |"
            )

        lines.extend(
            [
                "",
                "---",
                "",
                "## 2. Locked Campaign Offer Architecture (Capped at <= 4 Offers / Month)",
                "",
                "| Offer ID | Scope | Offer Name | Keyword Trigger | Deliverable Value Stack | Weekly Value-Prop Angle |",
                "| :---: | :---: | :--- | :---: | :--- | :--- |",
            ]
        )

        for off in active_offers:
            scope = "All 4 Weeks (Master)" if int(off.get("week", 0)) == 0 else f"Week {off.get('week')}"
            lines.append(
                f"| `{off.get('offer_id', 'OFFER-01')}` | **{scope}** | **{off.get('offer_name', '')}** | "
                f"**`{off.get('trigger_keyword', 'GEMINI')}`** | {off.get('deliverable', '')} | {off.get('value_prop_angle', '')} |"
            )

        if len(active_offers) == 1 and active_offers[0].get("weekly_value_angles"):
            lines.extend(
                [
                    "",
                    "### Weekly Value-Proposition Angles for the Unified Master Offer",
                    "",
                    "| Week | Weekly Pillar | Highlighted Module Inside Master Offer | Weekly Value Angle | Keyword Trigger |",
                    "| :---: | :--- | :--- | :--- | :---: |",
                ]
            )
            for ang in active_offers[0]["weekly_value_angles"]:
                lines.append(
                    f"| **Week {ang.get('week')}** | {ang.get('pillar_name')} | "
                    f"{ang.get('highlighted_module_inside_master_offer')} | {ang.get('weekly_angle_hook')} | "
                    f"**`{ang.get('trigger_keyword', 'GEMINI')}`** |"
                )

        lines.extend(
            [
                "",
                "---",
                "",
                "## 3. Alternative Data-Suggested Weekly Pillar Offers (Mode B Reference / Custom Override Slots)",
                "",
                "| Slot | Pillar Offer Name | Suggested Trigger | Deliverable | Custom Override Option |",
                "| :---: | :--- | :---: | :--- | :--- |",
            ]
        )
        for w_item in weekly_suggested:
            lines.append(
                f"| **Offer Slot {w_item.get('week')}** | {w_item.get('offer_name')} | "
                f"`{w_item.get('trigger_keyword')}` | {w_item.get('deliverable')} | "
                f"*Replaceable with User Custom Offer #{w_item.get('week')}* |"
            )

        lines.extend(
            [
                "",
                "---",
                "",
                "## 4. Chris Do 9-1-1 Portfolio Allocation (`GIVE` : `SHOW` : `ASK`)",
                "",
                f"- **Total Campaign Assets:** `{alloc.get('total_assets', 34)}`",
                f"- **`GIVE` Assets (`{alloc.get('give_count', 26)}` / `{alloc.get('give_pct', 76.5)}%`):** Pure educational/architectural value. **Zero gated keyword pitch.** Ends with a save/bookmark prompt, peer engineering question, or continuity bridge.",
                f"- **`SHOW` Assets (`{alloc.get('show_count', 4)}` / `{alloc.get('show_pct', 11.8)}%`):** Live proof, benchmark comparisons, and case studies validating the core value proposition.",
                f"- **`ASK` Assets (`{alloc.get('ask_count', 4)}` / `{alloc.get('ask_pct', 11.8)}%`):** Direct conversion pitch for the locked campaign offer using the approved keyword trigger.",
            ]
        )

        if asset_alignment_rows:
            lines.extend(
                [
                    "",
                    "### Master 34-Asset 9-1-1 & Offer Alignment Matrix",
                    "",
                    "| Asset ID | Week | Format | Title | 9-1-1 Role | Value-Prop Angle | Aligned CTA / Trigger |",
                    "| :---: | :---: | :---: | :--- | :---: | :--- | :--- |",
                ]
            )
            for row in asset_alignment_rows:
                lines.append(
                    f"| **`{row.get('id', '')}`** | W{row.get('week', 1)} | {row.get('format', '')} | "
                    f"{row.get('title', '')} | **`[ {row.get('portfolio_role', 'GIVE')} ]`** | "
                    f"{row.get('value_prop_angle', '')} | {row.get('cta_summary', '')} |"
                )

        content = "\n".join(lines) + "\n"
        out.write_text(content, encoding="utf-8")
        return str(out.resolve())
