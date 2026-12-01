"""
Phase 2: Strategy & Skeletal Scripting Package.
Provides deterministic Triple-Hook matrix generation, narrative angle selection,
skeletal script & shot list assembly, and HITL checkpoint state tracking.
"""

from src.scripting.triple_hook import generate_triple_hook_matrix
from src.scripting.angle_selector import select_content_angle
from src.scripting.skeletal_builder import build_skeletal_script
from src.scripting.hitl_checkpoint import HITLCheckpointManager

__all__ = [
    "generate_triple_hook_matrix",
    "select_content_angle",
    "build_skeletal_script",
    "HITLCheckpointManager",
]
