"""Pydantic models shared by FastAPI routes and services."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    """Request body for extracting video metadata."""

    url: str = Field(..., min_length=8)


class DownloadRequest(BaseModel):
    """Request body for creating a download task."""

    url: str = Field(..., min_length=8)
    format_id: Optional[str] = None
    write_subtitles: bool = False
    auto_subtitles: bool = False
    subtitle_langs: List[str] = Field(default_factory=lambda: ["zh-Hans", "zh", "en"])


class FormatOption(BaseModel):
    """A normalized yt-dlp format item for frontend selection."""

    format_id: str
    label: str
    ext: Optional[str] = None
    resolution: Optional[str] = None
    fps: Optional[float] = None
    filesize: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    vcodec: Optional[str] = None
    acodec: Optional[str] = None
    note: Optional[str] = None


class VideoInfo(BaseModel):
    """Metadata returned after yt-dlp analyzes a video URL."""

    id: Optional[str] = None
    title: str
    description: Optional[str] = None
    platform: Optional[str] = None
    webpage_url: Optional[str] = None
    duration: Optional[int] = None
    duration_text: Optional[str] = None
    thumbnail: Optional[str] = None
    uploader: Optional[str] = None
    view_count: Optional[int] = None
    view_count_text: Optional[str] = None
    best_format_id: Optional[str] = None
    max_height: Optional[int] = None
    has_subtitles: bool = False
    has_auto_subtitles: bool = False
    formats: List[FormatOption] = Field(default_factory=list)


class TaskResponse(BaseModel):
    """Download task state returned to the frontend."""

    task_id: str
    url: str
    status: str
    progress: float
    message: str
    title: Optional[str] = None
    file_name: Optional[str] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response with local runtime capability flags."""

    ok: bool
    ffmpeg_available: bool
    platform_limit_config: Dict[str, bool] = Field(default_factory=dict)




