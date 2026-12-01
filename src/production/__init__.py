"""
Phase 3: Media Assembly & Production Package.
Provides failover voiceover synthesis (ElevenLabs -> GCP TTS -> offline fallback),
Envato Elements & Market asset search, multimodal quality evaluation, and
composite video timeline assembly (Remotion captions, video-use layering).
"""

from src.production.voiceover import VoiceoverSynthesizer
from src.production.envato_client import EnvatoClient
from src.production.asset_evaluator import AssetEvaluator
from src.production.timeline_builder import MediaTimelineBuilder

__all__ = [
    "VoiceoverSynthesizer",
    "EnvatoClient",
    "AssetEvaluator",
    "MediaTimelineBuilder",
]
