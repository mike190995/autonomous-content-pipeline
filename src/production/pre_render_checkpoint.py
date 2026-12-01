"""
Pre-Render Human-in-the-Loop (HITL) Checkpoint Manager.
Enforces the pre-visualization gate before committing CPU/GPU rendering resources.
Lifecycle:
STORYBOARD_PENDING -> STORYBOARD_READY -> STORYBOARD_APPROVED (or REVISION_REQUESTED)
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from datetime import datetime, timezone

from src.production.storyboard_generator import StoryboardGenerator


class PreRenderGateError(Exception):
    """Raised when assembly or rendering is attempted without explicit HITL storyboard approval."""
    pass


class PreRenderCheckpointManager:
    """
    Manages the pre-render storyboard inspection and approval gatekeeper.
    Ensures that no final render can proceed without visual human approval.
    """

    def __init__(self, output_root: str = "data/output/storyboards"):
        self.output_root = Path(output_root)
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.generator = StoryboardGenerator(output_root=str(self.output_root))

    def _get_project_dir(self, project_id: str) -> Path:
        slug = "".join([c if c.isalnum() or c in "-_" else "_" for c in project_id]).strip("_")[:40]
        return self.output_root / slug

    def _get_manifest_path(self, project_id: str) -> Path:
        return self._get_project_dir(project_id) / "storyboard_manifest.json"

    def initiate_checkpoint(
        self,
        project_id: str,
        edl_or_timeline: Union[List[Any], Dict[str, Any]],
        canvas_size: tuple = (1080, 1920),
        transcript_review: Optional[Union[List[Dict[str, Any]], Dict[str, Any]]] = None,
        ae_slot_mappings: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Generate keyframe frames, contact sheet, and interactive HTML viewer with transcript inspector
        and Stage 2 HITL After Effects (.aep / .mogrt) slot mapping audit.
        Initializes status to STORYBOARD_PENDING_APPROVAL.
        """
        manifest = self.generator.generate_storyboard(
            project_name=project_id,
            edl_or_timeline=edl_or_timeline,
            canvas_size=canvas_size,
            transcript_review=transcript_review,
            ae_slot_mappings=ae_slot_mappings
        )
        manifest["status"] = "STORYBOARD_PENDING_APPROVAL"
        manifest["initiated_at"] = datetime.now(timezone.utc).isoformat()
        manifest["review_notes"] = []

        manifest_path = self._get_manifest_path(project_id)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    def get_checkpoint_status(self, project_id: str) -> Dict[str, Any]:
        """Retrieve current checkpoint state and visual artifact links."""
        manifest_path = self._get_manifest_path(project_id)
        if not manifest_path.is_file():
            return {
                "project_id": project_id,
                "status": "NOT_INITIATED",
                "can_render": False
            }

        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            status = data.get("status", "UNKNOWN")
            return {
                "project_id": project_id,
                "status": status,
                "can_render": status == "STORYBOARD_APPROVED",
                "total_shots": data.get("total_shots", 0),
                "contact_sheet": data.get("contact_sheet"),
                "html_gallery": data.get("html_gallery"),
                "markdown_summary": data.get("markdown_summary"),
                "review_notes": data.get("review_notes", [])
            }
        except Exception as e:
            return {
                "project_id": project_id,
                "status": "CORRUPTED",
                "can_render": False,
                "error": str(e)
            }

    def approve_storyboard(
        self,
        project_id: str,
        approved_by: str = "Creator",
        notes: str = "",
        transcript_overrides: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """Approve the visual storyboard and lock transcript choices, clearing the gate for final assembly."""
        manifest_path = self._get_manifest_path(project_id)
        if not manifest_path.is_file():
            raise FileNotFoundError(f"No storyboard manifest found for project '{project_id}'. Initiate checkpoint first.")

        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        data["status"] = "STORYBOARD_APPROVED"
        data["approved_at"] = datetime.now(timezone.utc).isoformat()
        data["approved_by"] = approved_by
        if transcript_overrides:
            data["transcript_resolutions"] = transcript_overrides
        if notes:
            data.setdefault("review_notes", []).append({
                "type": "APPROVAL",
                "by": approved_by,
                "note": notes,
                "timestamp": datetime.now(timezone.utc).isoformat()
            })

        manifest_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

        # Update markdown summary badge
        md_path = Path(data.get("markdown_summary", ""))
        if md_path.is_file():
            content = md_path.read_text(encoding="utf-8")
            content = content.replace("STORYBOARD_PENDING_APPROVAL", "STORYBOARD_APPROVED")
            content += f"\n\n> **[HITL APPROVAL]** Approved by {approved_by} at {data['approved_at']}. Notes: {notes or 'None'}"
            if transcript_overrides:
                content += f"\n> **[TRANSCRIPT CHOICES LOCKED]** {len(transcript_overrides)} dialect tokens confirmed."
            md_path.write_text(content, encoding="utf-8")

        return {
            "project_id": project_id,
            "status": "STORYBOARD_APPROVED",
            "can_render": True,
            "approved_by": approved_by,
            "transcript_resolutions": transcript_overrides or {}
        }

    def request_revisions(
        self,
        project_id: str,
        feedback_notes: str,
        requested_by: str = "Creator"
    ) -> Dict[str, Any]:
        """Record revision feedback and lock the rendering gate until updated."""
        manifest_path = self._get_manifest_path(project_id)
        if not manifest_path.is_file():
            raise FileNotFoundError(f"No storyboard manifest found for project '{project_id}'.")

        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        data["status"] = "REVISION_REQUESTED"
        data.setdefault("review_notes", []).append({
            "type": "REVISION_REQUEST",
            "by": requested_by,
            "note": feedback_notes,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

        manifest_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

        # Update markdown summary
        md_path = Path(data.get("markdown_summary", ""))
        if md_path.is_file():
            content = md_path.read_text(encoding="utf-8")
            content = content.replace("STORYBOARD_PENDING_APPROVAL", "REVISION_REQUESTED")
            content += f"\n\n> **[HITL REVISION REQUEST]** Feedback from {requested_by}: {feedback_notes}"
            md_path.write_text(content, encoding="utf-8")

        return {
            "project_id": project_id,
            "status": "REVISION_REQUESTED",
            "can_render": False,
            "feedback_notes": feedback_notes
        }

    def verify_can_render(self, project_id: str) -> bool:
        """
        Hard gatekeeper check: raises PreRenderGateError if storyboard is not approved.
        Use this inside render pipelines before launching expensive ffmpeg encoding.
        """
        status_info = self.get_checkpoint_status(project_id)
        if not status_info.get("can_render", False):
            raise PreRenderGateError(
                f"PRE-RENDER GATE ENFORCED: Project '{project_id}' has status '{status_info.get('status')}'. "
                f"Rendering is strictly blocked until the storyboard is reviewed and approved.\n"
                f"Review storyboard gallery: {status_info.get('html_gallery', 'N/A')}"
            )
        return True
