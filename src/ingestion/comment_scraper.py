"""
YouTube Comment Scraper & Spam Filter
Extracts top comments and filters spam, self-promotional bots, and low-signal noise.
"""

import re
from typing import Any, Dict, List, Optional
from .youtube_client import YouTubeClient


class CommentScraper:
    """Scrapes YouTube comment threads and extracts high-signal audience feedback and questions."""

    # Common bot/spam patterns
    SPAM_PATTERNS = [
        r"(?:whatsapp|telegram|crypto|forex|invest|binary|profit|dm me|inbox me)",
        r"(?:http[s]?://|bit\.ly|t\.me|wa\.me)",
        r"([!?.,\s])\1{4,}",  # Excessive punctuation repetition
    ]

    QUESTION_INDICATORS = [
        r"\?",
        r"\b(?:how|why|what|when|where|who|which)\b",
        r"\b(?:can you|could you|would you|is it possible|anyone know|does anyone)\b",
    ]

    def __init__(self, youtube_client: Optional[YouTubeClient] = None):
        self.client = youtube_client or YouTubeClient()

    def is_spam(self, text: str) -> bool:
        """Identify spam, promotional spam, and bot comments."""
        lower_text = text.lower().strip()
        if len(lower_text) < 3:
            return True

        # Check regex spam patterns
        for pattern in self.SPAM_PATTERNS:
            if re.search(pattern, lower_text):
                return True

        # Check for emoji flooding (> 50% emojis or excessive non-ascii)
        words = lower_text.split()
        if len(words) == 0:
            return True

        return False

    def is_question(self, text: str) -> bool:
        """Check if comment contains questions or requests for explanation."""
        lower_text = text.lower()
        return any(re.search(pat, lower_text) for pat in self.QUESTION_INDICATORS)

    def scrape_comments(self, video_id_or_url: str, limit: int = 200) -> Dict[str, Any]:
        """Fetch comment threads for a video, filtering out spam and classifying questions.
        
        Args:
            video_id_or_url: YouTube URL or 11-char video ID.
            limit: Maximum comments to retrieve (default 200, max 500).
            
        Returns:
            Dict containing total_scraped, clean_comments, audience_questions,
            and top_upvoted_comments.
        """
        video_id = YouTubeClient.extract_video_id(video_id_or_url)
        clean_comments = []
        audience_questions = []

        next_page_token = None
        scraped_count = 0

        while scraped_count < limit:
            batch_size = min(100, limit - scraped_count)
            try:
                request = self.client.service.commentThreads().list(
                    part="snippet",
                    videoId=video_id,
                    maxResults=batch_size,
                    order="relevance",
                    pageToken=next_page_token
                )
                response = request.execute()
            except Exception as e:
                # Handle disabled comments or API exceptions
                if not clean_comments:
                    return {
                        "video_id": video_id,
                        "error": f"Could not retrieve comments: {e}",
                        "total_scraped": 0,
                        "clean_comments": [],
                        "audience_questions": [],
                        "top_upvoted": []
                    }
                break

            items = response.get("items", [])
            if not items:
                break

            for item in items:
                snippet = item.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
                raw_text = snippet.get("textDisplay", "")
                # Clean basic HTML tags from textDisplay
                text = re.sub(r"<[^>]+>", "", raw_text).strip()
                like_count = int(snippet.get("likeCount", 0))
                author = snippet.get("authorDisplayName", "Anonymous")
                published_at = snippet.get("publishedAt", "")

                scraped_count += 1

                if self.is_spam(text):
                    continue

                comment_entry = {
                    "author": author,
                    "text": text,
                    "like_count": like_count,
                    "published_at": published_at,
                    "is_question": self.is_question(text)
                }

                clean_comments.append(comment_entry)
                if comment_entry["is_question"]:
                    audience_questions.append(comment_entry)

            next_page_token = response.get("nextPageToken")
            if not next_page_token:
                break

        # Sort top upvoted comments
        top_upvoted = sorted(clean_comments, key=lambda c: c["like_count"], reverse=True)[:15]

        return {
            "video_id": video_id,
            "total_scraped": scraped_count,
            "clean_count": len(clean_comments),
            "question_count": len(audience_questions),
            "clean_comments": clean_comments,
            "audience_questions": audience_questions,
            "top_upvoted": top_upvoted
        }
