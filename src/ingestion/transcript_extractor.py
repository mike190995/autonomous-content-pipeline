"""
Video Transcript Extractor
Pulls closed captions/transcripts via youtube-transcript-api and parses hook intervals.
"""

from typing import Any, Dict, List, Optional
try:
    from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
except ImportError:  # Graceful offline degradation (Project Rule 4)
    YouTubeTranscriptApi = None  # type: ignore

    class TranscriptsDisabled(Exception):  # type: ignore
        pass

    class NoTranscriptFound(Exception):  # type: ignore
        pass

from .youtube_client import YouTubeClient


class TranscriptExtractor:
    """Extracts transcripts and segments them into hook and body portions."""

    def __init__(self, preferred_languages: Optional[List[str]] = None):
        self.preferred_languages = preferred_languages or ["en", "en-US", "en-GB"]

    def extract_transcript(self, video_id_or_url: str, hook_cutoff_sec: float = 7.0) -> Dict[str, Any]:
        """Extract closed captions and segment the hook (first 0-7 seconds) and intro.
        
        Args:
            video_id_or_url: YouTube URL or 11-char video ID.
            hook_cutoff_sec: Time in seconds defining the initial hook window.
            
        Returns:
            Dict containing video_id, hook_text, intro_text (first 30s),
            full_text, word_count, and raw timed segments.
        """
        video_id = YouTubeClient.extract_video_id(video_id_or_url)

        try:
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
            # Try preferred languages, then fall back to generated, then any transcript
            try:
                transcript_obj = transcript_list.find_transcript(self.preferred_languages)
            except Exception:
                try:
                    transcript_obj = transcript_list.find_generated_transcript(self.preferred_languages)
                except Exception:
                    transcript_obj = next(iter(transcript_list))

            raw_chunks = transcript_obj.fetch()
        except (TranscriptsDisabled, NoTranscriptFound) as e:
            return {
                "video_id": video_id,
                "has_transcript": False,
                "error": str(e),
                "hook_text": "",
                "intro_text": "",
                "full_text": "",
                "word_count": 0,
                "timed_segments": []
            }
        except Exception as e:
            return {
                "video_id": video_id,
                "has_transcript": False,
                "error": f"Failed to retrieve transcript: {e}",
                "hook_text": "",
                "intro_text": "",
                "full_text": "",
                "word_count": 0,
                "timed_segments": []
            }

        hook_parts = []
        intro_parts = []
        full_parts = []

        for chunk in raw_chunks:
            text = chunk.get("text", "").strip()
            start = float(chunk.get("start", 0.0))
            if not text:
                continue

            full_parts.append(text)
            if start <= hook_cutoff_sec:
                hook_parts.append(text)
            if start <= 30.0:
                intro_parts.append(text)

        full_text = " ".join(full_parts)
        hook_text = " ".join(hook_parts)
        intro_text = " ".join(intro_parts)

        return {
            "video_id": video_id,
            "has_transcript": True,
            "hook_text": hook_text,
            "intro_text": intro_text,
            "full_text": full_text,
            "word_count": len(full_text.split()),
            "timed_segments": raw_chunks
        }
