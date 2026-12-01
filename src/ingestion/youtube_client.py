"""
YouTube Data API v3 Client
Handles extraction of video metadata, engagement statistics, and channel uploads baseline.
"""

import os
import re
from typing import Any, Dict, List, Optional
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class YouTubeClient:
    """Client for interacting with the YouTube Data API v3 with quota optimization."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("YOUTUBE_API_KEY")
        self._service = None

    @property
    def service(self):
        """Lazily initialize Google API client service."""
        if self._service is None:
            if not self.api_key or self.api_key == "your_youtube_api_key_here":
                raise ValueError(
                    "Missing YOUTUBE_API_KEY. Set it in your .env file or pass it to YouTubeClient."
                )
            from googleapiclient.discovery import build
            self._service = build("youtube", "v3", developerKey=self.api_key)
        return self._service

    @staticmethod
    def extract_video_id(url_or_id: str) -> str:
        """Extract standard 11-character YouTube video ID from URL or return raw ID."""
        url_or_id = url_or_id.strip()
        if re.fullmatch(r"^[a-zA-Z0-9_-]{11}$", url_or_id):
            return url_or_id

        patterns = [
            r"(?:v=|\/v\/|youtu\.be\/|\/embed\/|\/shorts\/)([a-zA-Z0-9_-]{11})",
            r"[?&]v=([a-zA-Z0-9_-]{11})",
        ]
        for pattern in patterns:
            match = re.search(pattern, url_or_id)
            if match:
                return match.group(1)

        raise ValueError(f"Could not extract a valid YouTube video ID from: {url_or_id}")

    def fetch_video_details(self, video_id_or_url: str) -> Dict[str, Any]:
        """Fetch video snippet, statistics, and duration.
        
        Returns:
            Dict containing videoId, title, channelTitle, channelId, publishedAt,
            viewCount, likeCount, commentCount, duration, tags, and description.
        """
        video_id = self.extract_video_id(video_id_or_url)
        request = self.service.videos().list(
            part="snippet,statistics,contentDetails",
            id=video_id
        )
        response = request.execute()
        items = response.get("items", [])
        if not items:
            raise ValueError(f"No video found on YouTube with ID: {video_id}")

        item = items[0]
        snippet = item.get("snippet", {})
        statistics = item.get("statistics", {})
        content_details = item.get("contentDetails", {})

        return {
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "title": snippet.get("title", ""),
            "channel_title": snippet.get("channelTitle", ""),
            "channel_id": snippet.get("channelId", ""),
            "published_at": snippet.get("publishedAt", ""),
            "description": snippet.get("description", ""),
            "tags": snippet.get("tags", []),
            "view_count": int(statistics.get("viewCount", 0)),
            "like_count": int(statistics.get("likeCount", 0)),
            "comment_count": int(statistics.get("commentCount", 0)),
            "duration": content_details.get("duration", ""),
        }

    def fetch_channel_recent_videos(self, channel_id: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Fetch the most recent videos uploaded by a channel to establish baseline views.
        
        Uses the uploads playlist ID (1 quota unit) instead of search (100 quota units).
        """
        # Step 1: Get the channel's uploads playlist ID
        channel_resp = self.service.channels().list(
            part="contentDetails",
            id=channel_id
        ).execute()

        items = channel_resp.get("items", [])
        if not items:
            raise ValueError(f"Channel not found for ID: {channel_id}")

        uploads_playlist_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

        # Step 2: Fetch recent items from uploads playlist
        playlist_items_resp = self.service.playlistItems().list(
            part="snippet,contentDetails",
            playlistId=uploads_playlist_id,
            maxResults=min(max_results, 50)
        ).execute()

        video_ids = [
            item["contentDetails"]["videoId"]
            for item in playlist_items_resp.get("items", [])
        ]
        if not video_ids:
            return []

        # Step 3: Fetch view statistics for these videos in one batch call
        stats_resp = self.service.videos().list(
            part="snippet,statistics",
            id=",".join(video_ids)
        ).execute()

        recent_videos = []
        for item in stats_resp.get("items", []):
            stats = item.get("statistics", {})
            snippet = item.get("snippet", {})
            recent_videos.append({
                "video_id": item["id"],
                "title": snippet.get("title", ""),
                "published_at": snippet.get("publishedAt", ""),
                "view_count": int(stats.get("viewCount", 0)),
                "like_count": int(stats.get("likeCount", 0)),
                "comment_count": int(stats.get("commentCount", 0)),
            })

        return recent_videos
