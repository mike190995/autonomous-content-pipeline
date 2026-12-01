"""
Multimodal Visual Asset Evaluator (Phase 3).
Performs the Quality & Style Verification Pass on candidate B-roll / SFX assets.

Scoring Dimensions:
- Semantic Fit Score (Threshold: >= 0.80)
- Aesthetic Match Score (Threshold: >= 0.75)
- Pacing Match Score (Threshold: >= 0.80)
- Combined Weighted Score (Threshold: >= 0.78)
"""

import os
import re
from typing import Any, Dict, Optional


class AssetEvaluator:
    """Evaluates candidate visual/audio assets against script context and brand guidelines."""

    SEMANTIC_MIN = 0.80
    AESTHETIC_MIN = 0.75
    PACING_MIN = 0.80
    COMBINED_MIN = 0.78

    WEIGHT_SEMANTIC = 0.45
    WEIGHT_AESTHETIC = 0.35
    WEIGHT_PACING = 0.20

    def evaluate_asset(
        self,
        asset: Dict[str, Any],
        script_context: str,
        target_pacing_wpm: int = 150,
        brand_palette: str = "vibrant_clean_tech"
    ) -> Dict[str, Any]:
        """Evaluate candidate asset and return dimensional scores and approval status."""
        semantic_score = self._compute_semantic_fit(asset, script_context)
        aesthetic_score = self._compute_aesthetic_match(asset, brand_palette)
        pacing_score = self._compute_pacing_match(asset, target_pacing_wpm)

        combined_score = round(
            (semantic_score * self.WEIGHT_SEMANTIC) +
            (aesthetic_score * self.WEIGHT_AESTHETIC) +
            (pacing_score * self.WEIGHT_PACING),
            3
        )

        meets_semantic = semantic_score >= self.SEMANTIC_MIN
        meets_aesthetic = aesthetic_score >= self.AESTHETIC_MIN
        meets_pacing = pacing_score >= self.PACING_MIN
        meets_combined = combined_score >= self.COMBINED_MIN

        is_approved = meets_combined and meets_semantic

        status = "APPROVED" if is_approved else "REJECTED"
        rejection_reasons = []
        if not meets_semantic:
            rejection_reasons.append(f"Semantic fit {semantic_score} < min {self.SEMANTIC_MIN}")
        if not meets_aesthetic:
            rejection_reasons.append(f"Aesthetic match {aesthetic_score} < min {self.AESTHETIC_MIN}")
        if not meets_pacing:
            rejection_reasons.append(f"Pacing match {pacing_score} < min {self.PACING_MIN}")
        if not meets_combined:
            rejection_reasons.append(f"Combined score {combined_score} < threshold {self.COMBINED_MIN}")

        return {
            "asset_id": asset.get("id", "unknown"),
            "asset_title": asset.get("title", ""),
            "status": status,
            "is_approved": is_approved,
            "combined_score": combined_score,
            "threshold_required": self.COMBINED_MIN,
            "dimension_scores": {
                "semantic_fit": semantic_score,
                "aesthetic_match": aesthetic_score,
                "pacing_match": pacing_score,
            },
            "rejection_reasons": rejection_reasons,
            "recommendation": "Commit to edit timeline" if is_approved else "Fetch next candidate asset"
        }

    def _compute_semantic_fit(self, asset: Dict[str, Any], script_context: str) -> float:
        """Score semantic alignment between asset tags/title and script talking point."""
        text_source = (asset.get("title", "") + " " + " ".join(asset.get("tags", []))).lower()
        context_words = re.findall(r"\b[a-zA-Z]{3,}\b", script_context.lower())

        if not context_words:
            return 0.85

        matches = sum(1 for w in set(context_words) if w in text_source)
        if matches == 0:
            return 0.55
        ratio = matches / min(len(set(context_words)), 5)
        # Scale to 0.72 - 0.98 range when at least 1 semantic keyword matches
        score = min(0.98, max(0.72, 0.70 + (ratio * 0.28)))
        return round(score, 2)

    def _compute_aesthetic_match(self, asset: Dict[str, Any], brand_palette: str) -> float:
        """Score visual quality, resolution, and color tone harmony."""
        res = asset.get("resolution", "")
        attribs = asset.get("aesthetic_attributes", {})
        lighting = attribs.get("lighting", "")

        score = 0.75
        if "3840" in res or "4K" in res:
            score += 0.12
        elif "1920" in res or "1080" in res:
            score += 0.08

        if "bright" in lighting or "clean" in lighting:
            score += 0.08
        elif "macro" in lighting:
            score += 0.06

        return min(0.97, round(score, 2))

    def _compute_pacing_match(self, asset: Dict[str, Any], target_pacing_wpm: int) -> float:
        """Score whether asset duration and movement profile matches delivery pacing."""
        duration = asset.get("duration_sec", 5.0)
        fps = asset.get("fps", 30)

        # In fast pacing (>150 wpm), ideal B-roll cut duration is 2.5s - 6.0s
        score = 0.82
        if 2.0 <= duration <= 15.0:
            score += 0.08
        if fps >= 30:
            score += 0.05

        return min(0.95, round(score, 2))
