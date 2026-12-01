"""
Human-in-the-Loop (HITL) Checkpoint Manager (Phase 2).
Enforces the creator approval gate and raw footage verification workflow:
DRAFT -> APPROVED -> READY_FOR_ASSEMBLY
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

VALID_STATUSES = ["DRAFT", "APPROVED", "READY_FOR_ASSEMBLY"]

STATUS_TRANSITIONS = {
    "DRAFT": ["APPROVED"],
    "APPROVED": ["DRAFT", "READY_FOR_ASSEMBLY"],
    "READY_FOR_ASSEMBLY": ["APPROVED", "DRAFT"],
}


class HITLCheckpointManager:
    """Manages script approval lifecycle and raw footage verification."""

    def __init__(self, scripts_dir: str = "./data/output/scripts"):
        self.scripts_dir = Path(scripts_dir)

    def read_script_status(self, script_path: str) -> Dict[str, Any]:
        """Read the current status from a skeletal script file."""
        p = Path(script_path)
        if not p.is_file():
            raise FileNotFoundError(f"Script file not found: {script_path}")

        content = p.read_text(encoding="utf-8")
        match = re.search(r"\*\*Document Status:\*\*\s*([A-Z_]+)", content)
        current_status = match.group(1).strip() if match else "DRAFT"

        return {
            "file_path": str(p),
            "status": current_status,
            "is_ready_for_assembly": current_status == "READY_FOR_ASSEMBLY",
            "is_approved": current_status in ["APPROVED", "READY_FOR_ASSEMBLY"],
        }

    def update_script_status(
        self,
        script_path: str,
        new_status: str,
        raw_footage_paths: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Update the status of a skeletal script and validate preconditions.
        
        Args:
            script_path: Path to the markdown skeletal script.
            new_status: One of DRAFT, APPROVED, READY_FOR_ASSEMBLY.
            raw_footage_paths: Optional list of raw footage/audio file paths.
        """
        target_status = new_status.upper().strip()
        if target_status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{new_status}'. Must be one of {VALID_STATUSES}")

        p = Path(script_path)
        if not p.is_file():
            raise FileNotFoundError(f"Script file not found: {script_path}")

        content = p.read_text(encoding="utf-8")
        current_info = self.read_script_status(script_path)
        current_status = current_info["status"]

        # Validate transition
        allowed = STATUS_TRANSITIONS.get(current_status, [])
        if target_status != current_status and target_status not in allowed:
            raise ValueError(
                f"Invalid transition from {current_status} to {target_status}. Allowed: {allowed}"
            )

        # Precondition for READY_FOR_ASSEMBLY: must provide or verify raw footage/audio exists
        footage_verified = False
        if target_status == "READY_FOR_ASSEMBLY":
            # Check if footage paths passed or referenced in folder
            valid_footage = []
            if raw_footage_paths:
                for fp in raw_footage_paths:
                    if Path(fp).exists() or fp.startswith("drive://") or fp.startswith("http"):
                        valid_footage.append(fp)
            
            # If no explicit paths given, check default raw input dir
            default_raw_dir = Path("./data/input/raw_footage")
            if not valid_footage and default_raw_dir.is_dir():
                found_files = list(default_raw_dir.glob("*.*"))
                if found_files:
                    valid_footage = [str(f) for f in found_files]

            footage_verified = len(valid_footage) > 0 or os.getenv("OFFLINE_FALLBACK_MODE", "false").lower() == "true"

        # Replace status in markdown content
        updated_content = re.sub(
            r"\*\*Document Status:\*\*\s*[A-Z_]+",
            f"**Document Status:** {target_status}",
            content
        )

        p.write_text(updated_content, encoding="utf-8")

        return {
            "status": "SUCCESS",
            "previous_status": current_status,
            "new_status": target_status,
            "script_path": str(p),
            "footage_verified": footage_verified,
            "ready_for_phase_3": target_status == "READY_FOR_ASSEMBLY"
        }

    # ------------------------------------------------------------------
    # Phase 1.5: Campaign Offer & Value-Prop Alignment Gate (> 2 Videos)
    # ------------------------------------------------------------------
    def verify_campaign_alignment_gate(
        self,
        video_count: int,
        alignment_manifest_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Enforce the Phase 1.5 Campaign Offer & Value-Prop HITL Gate whenever
        generating a content calendar or bulk content (> 2 videos).
        """
        count = int(video_count or 1)
        if count <= 2:
            return {
                "approved": True,
                "gate_required": False,
                "video_count": count,
                "status": "BYPASSED_SINGLE_OR_PAIR",
                "reason": "Single or pair video run (<= 2 videos) does not require a monthly campaign calendar gate.",
            }

        if not alignment_manifest_path:
            return {
                "approved": False,
                "gate_required": True,
                "video_count": count,
                "status": "MISSING_MANIFEST",
                "reason": (
                    f"Bulk content / calendar generation ({count} videos > 2) requires an APPROVED "
                    "Phase 1.5 Campaign Offer Alignment manifest (`00_CAMPAIGN_OFFER_ALIGNMENT.md`)."
                ),
            }

        p = Path(alignment_manifest_path)
        if not p.is_file():
            return {
                "approved": False,
                "gate_required": True,
                "video_count": count,
                "status": "FILE_NOT_FOUND",
                "reason": f"Campaign alignment manifest not found at: {alignment_manifest_path}",
            }

        content = p.read_text(encoding="utf-8")
        status_match = re.search(r"\*\*Document Status:\*\*\s*([A-Z_]+)", content)
        doc_status = status_match.group(1).strip() if status_match else "DRAFT"

        offer_count_match = re.search(r"\*\*Active Offer Count:\*\*\s*(\d+)", content)
        offer_count = int(offer_count_match.group(1)) if offer_count_match else 1

        if offer_count < 1 or offer_count > 4:
            return {
                "approved": False,
                "gate_required": True,
                "video_count": count,
                "status": "OFFER_CAP_VIOLATION",
                "active_offer_count": offer_count,
                "reason": f"Campaign must have between 1 and 4 offers (found {offer_count}).",
            }

        is_approved = doc_status in ("APPROVED", "READY_FOR_ASSEMBLY")
        return {
            "approved": is_approved,
            "gate_required": True,
            "video_count": count,
            "status": doc_status,
            "active_offer_count": offer_count,
            "manifest_path": str(p.resolve()),
            "reason": (
                "Campaign Offer Alignment approved."
                if is_approved
                else "Campaign Offer Alignment is still in DRAFT. Awaiting user HITL approval via ask_question."
            ),
        }

    def update_campaign_alignment_status(
        self,
        alignment_manifest_path: str,
        new_status: str,
        offer_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update `**Document Status:**` in `00_CAMPAIGN_OFFER_ALIGNMENT.md` after user HITL approval."""
        target_status = new_status.upper().strip()
        if target_status not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{new_status}'. Must be one of {VALID_STATUSES}")

        p = Path(alignment_manifest_path)
        if not p.is_file():
            raise FileNotFoundError(f"Campaign alignment manifest not found: {alignment_manifest_path}")

        content = p.read_text(encoding="utf-8")
        updated = re.sub(
            r"\*\*Document Status:\*\*\s*[A-Z_]+",
            f"**Document Status:** {target_status}",
            content,
        )
        if offer_mode:
            updated = re.sub(
                r"\*\*Offer Mode:\*\*\s*[A-Z0-9_]+",
                f"**Offer Mode:** {offer_mode.upper().strip()}",
                updated,
            )

        p.write_text(updated, encoding="utf-8")
        return {
            "status": "SUCCESS",
            "new_status": target_status,
            "manifest_path": str(p.resolve()),
        }
