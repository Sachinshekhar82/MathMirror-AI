"""YouTube Data API v3 integration for Smart Learning Rescue.

Uses official public REST endpoints (`search.list` and `videos.list`) via
httpx without OAuth or scraping. Never fabricates video metadata.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from threading import Lock
import time
from typing import Optional

import httpx

from ..config import Settings, get_settings
from ..schemas import LearningLanguage

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


class YouTubeServiceError(Exception):
    """Base error for YouTube Data API failures."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


class YouTubeConfigError(YouTubeServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503)


class YouTubeQuotaError(YouTubeServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=429)


class YouTubeTimeoutError(YouTubeServiceError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=504)


@dataclass
class YouTubeCandidateVideo:
    video_id: str
    title: str
    channel_name: str
    description: str
    thumbnail_url: str
    video_url: str
    duration_seconds: int
    duration_display: str
    published_at: Optional[str]
    caption_available: Optional[bool]
    embeddable: bool
    default_audio_language: Optional[str]
    metadata_source: str = "youtube_data_api_v3"


_DURATION_RE = re.compile(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$")


def parse_iso8601_duration(duration: str) -> tuple[int, str]:
    """Parse YouTube ISO-8601 duration (e.g. PT7M42S) into (seconds, M:SS)."""
    if not duration:
        return 0, "0:00"
    m = _DURATION_RE.match(duration.strip())
    if not m:
        return 0, "0:00"
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    total = hours * 3600 + minutes * 60 + seconds
    if hours > 0:
        return total, f"{hours}:{minutes:02d}:{seconds:02d}"
    return total, f"{minutes}:{seconds:02d}"


def _relevance_language_for(lang: LearningLanguage) -> str:
    if lang == "hindi":
        return "hi"
    return "en"


def _pick_thumbnail(thumbnails: dict) -> str:
    for key in ("high", "medium", "standard", "default"):
        entry = thumbnails.get(key)
        if isinstance(entry, dict) and entry.get("url"):
            return str(entry["url"])
    return ""


class YouTubeService:
    """Async REST client + TTL cache over official YouTube Data API v3."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._cache: dict[tuple[str, str, str], tuple[float, list[YouTubeCandidateVideo]]] = {}
        self._lock = Lock()

    def _get_cached(self, key: tuple[str, str, str]) -> Optional[list[YouTubeCandidateVideo]]:
        ttl = self.settings.youtube_cache_ttl
        if ttl <= 0:
            return None
        with self._lock:
            item = self._cache.get(key)
            if not item:
                return None
            expires_at, videos = item
            if time.monotonic() > expires_at:
                self._cache.pop(key, None)
                return None
            return [
                YouTubeCandidateVideo(
                    video_id=v.video_id,
                    title=v.title,
                    channel_name=v.channel_name,
                    description=v.description,
                    thumbnail_url=v.thumbnail_url,
                    video_url=v.video_url,
                    duration_seconds=v.duration_seconds,
                    duration_display=v.duration_display,
                    published_at=v.published_at,
                    caption_available=v.caption_available,
                    embeddable=v.embeddable,
                    default_audio_language=v.default_audio_language,
                    metadata_source="session_cache",
                )
                for v in videos
            ]

    def _set_cached(
        self,
        key: tuple[str, str, str],
        videos: list[YouTubeCandidateVideo],
    ) -> None:
        ttl = self.settings.youtube_cache_ttl
        if ttl <= 0 or not videos:
            return
        with self._lock:
            self._cache[key] = (time.monotonic() + ttl, videos)

    async def search_videos(
        self,
        query: str,
        preferred_language: LearningLanguage = "english",
        max_results: int = 10,
    ) -> tuple[list[YouTubeCandidateVideo], bool]:
        """Search YouTube Data API v3 and enrich with videos.list metadata.

        Returns `(candidates, from_cache)`.
        """
        if not self.settings.youtube_recommendations_enabled:
            raise YouTubeConfigError("YouTube video recommendations are disabled on the server.")
        if not self.settings.has_youtube_key:
            raise YouTubeConfigError(
                "YOUTUBE_API_KEY is not configured on the server. "
                "Add YOUTUBE_API_KEY in backend environment variables to enable live video search."
            )

        rel_lang = _relevance_language_for(preferred_language)
        region = self.settings.youtube_region_code or "IN"
        cache_key = (query.strip().lower(), rel_lang, region)
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached, True

        search_params = {
            "part": "snippet",
            "type": "video",
            "order": "relevance",
            "safeSearch": "strict",
            "videoEmbeddable": "true",
            "regionCode": region,
            "relevanceLanguage": rel_lang,
            "maxResults": max(1, min(10, max_results)),
            "q": query.strip(),
            "key": self.settings.youtube_api_key,
        }

        try:
            async with httpx.AsyncClient(timeout=self.settings.youtube_request_timeout) as client:
                search_resp = await client.get(YOUTUBE_SEARCH_URL, params=search_params)
                self._raise_for_api_error(search_resp)
                search_data = search_resp.json()

                video_ids: list[str] = []
                for item in search_data.get("items", []):
                    vid = (item.get("id") or {}).get("videoId")
                    if isinstance(vid, str) and vid and vid not in video_ids:
                        video_ids.append(vid)

                if not video_ids:
                    return [], False

                videos_params = {
                    "part": "snippet,contentDetails,status",
                    "id": ",".join(video_ids),
                    "key": self.settings.youtube_api_key,
                }
                videos_resp = await client.get(YOUTUBE_VIDEOS_URL, params=videos_params)
                self._raise_for_api_error(videos_resp)
                videos_data = videos_resp.json()
        except httpx.TimeoutException as exc:
            raise YouTubeTimeoutError(
                f"YouTube Data API timed out after {self.settings.youtube_request_timeout}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise YouTubeServiceError(f"Network error contacting YouTube Data API: {exc}") from exc

        candidates: list[YouTubeCandidateVideo] = []
        for item in videos_data.get("items", []):
            vid = str(item.get("id") or "").strip()
            if not vid:
                continue
            snippet = item.get("snippet") or {}
            content_details = item.get("contentDetails") or {}
            status = item.get("status") or {}

            dur_secs, dur_disp = parse_iso8601_duration(
                str(content_details.get("duration") or "")
            )
            caption_raw = content_details.get("caption")
            caption_available: Optional[bool]
            if caption_raw == "true":
                caption_available = True
            elif caption_raw == "false":
                caption_available = False
            else:
                caption_available = None

            lang_meta = (
                snippet.get("defaultAudioLanguage")
                or snippet.get("defaultLanguage")
                or None
            )
            candidates.append(
                YouTubeCandidateVideo(
                    video_id=vid,
                    title=str(snippet.get("title") or "").strip() or "Untitled Video",
                    channel_name=str(snippet.get("channelTitle") or "").strip() or "Unknown Channel",
                    description=str(snippet.get("description") or "").strip()[:600],
                    thumbnail_url=_pick_thumbnail(snippet.get("thumbnails") or {}),
                    video_url=f"https://www.youtube.com/watch?v={vid}",
                    duration_seconds=dur_secs,
                    duration_display=dur_disp,
                    published_at=snippet.get("publishedAt"),
                    caption_available=caption_available,
                    embeddable=bool(status.get("embeddable", True)),
                    default_audio_language=str(lang_meta) if lang_meta else None,
                    metadata_source="youtube_data_api_v3",
                )
            )

        self._set_cached(cache_key, candidates)
        return candidates, False

    @staticmethod
    def _raise_for_api_error(resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        detail = ""
        reason = ""
        try:
            body = resp.json()
            err = body.get("error") or {}
            detail = str(err.get("message") or "")
            errors = err.get("errors") or []
            if errors and isinstance(errors[0], dict):
                reason = str(errors[0].get("reason") or "")
        except ValueError:
            detail = resp.text[:200]

        if resp.status_code == 429 or "quota" in reason.lower() or "quota" in detail.lower():
            raise YouTubeQuotaError(
                "YouTube Data API quota exceeded. Please try again later or continue with the AI tutor."
            )
        if resp.status_code in (401, 403):
            raise YouTubeConfigError(
                f"YouTube API access rejected ({resp.status_code}): {detail or 'Check YOUTUBE_API_KEY configuration.'}"
            )
        raise YouTubeServiceError(
            f"YouTube API returned HTTP {resp.status_code}: {detail}",
            status_code=502,
        )
