"""yt-dlp integration for video metadata extraction and downloads."""

import ipaddress
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import yt_dlp

from app.models import FormatOption, VideoInfo
from app.services.task_store import TaskStore
from app.services.pot_provider import active_provider_url, ensure_provider_running

try:
    import imageio_ffmpeg
except ImportError:
    imageio_ffmpeg = None


BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
MAX_THUMBNAIL_BYTES = 5 * 1024 * 1024
DEFAULT_DOWNLOAD_FORMAT = "bv*+ba/b"
SUBTITLE_LANGUAGES = ("zh-Hans", "zh", "en")
VIDEO_EXTENSIONS = {
    "mp4", "webm", "mov", "mkv", "m4v", "avi", "flv", "ts", "m2ts", "3gp", "ogv", "wmv",
}
MIN_YOUTUBE_NODE_VERSION = (22, 0, 0)
BILIBILI_TRYLOOK_PREFIX = "bili_trylook"
BILIBILI_API_TIMEOUT = 12
MEDIA_CHUNK_SIZE = 2 * 1024 * 1024
DOUYIN_SHARE_FORMAT_ID = "douyin_share"
DOUYIN_API_FORMAT_PREFIX = "douyin_api"
DOUYIN_TRANSCODE_FORMAT_PREFIX = "douyin_transcode"
DOUYIN_METADATA_API_URL = (
    "https://douyin.wtf/api/douyin/web/fetch_one_video"
)
DOUYIN_API_MAX_BYTES = 8 * 1024 * 1024
DOUYIN_SHARE_PAGE_MAX_BYTES = 2 * 1024 * 1024
DOUYIN_SHARE_TIMEOUT = 20
DOUYIN_MOBILE_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"
)
BILIBILI_QUALITY_NAMES = {
    120: "4K",
    116: "1080P60",
    112: "1080P+",
    80: "1080P",
    64: "720P",
    32: "480P",
    16: "360P",
}


class VideoServiceError(RuntimeError):
    """Raised when a user-facing video operation fails."""


class VideoService:
    """Wrap yt-dlp with a small API tailored to the MVP."""

    def __init__(self, download_root: Path, task_store: TaskStore):
        """Create the service and ensure the download folder exists."""

        self.download_root = download_root
        self.task_store = task_store
        self.download_root.mkdir(parents=True, exist_ok=True)

    def ffmpeg_available(self) -> bool:
        """Return whether FFmpeg is available for high-quality merging."""

        return _ffmpeg_location() is not None


    def ensure_youtube_pot_provider(self) -> bool:
        """Start the YouTube PO Token Provider when the bundled service exists."""

        return ensure_provider_running()

    def platform_limit_config(self) -> Dict[str, bool]:
        """Return whether optional platform-limit strategies are configured."""

        return _platform_limit_config()

    def fetch_thumbnail(self, url: str) -> Tuple[bytes, str]:
        """Fetch a public thumbnail through backend headers for hotlink-safe display."""

        safe_url = validate_public_asset_url(url)
        request = Request(safe_url, headers=_thumbnail_http_headers(safe_url))

        try:
            with urlopen(request, timeout=8) as response:
                media_type = (response.headers.get("Content-Type") or "").split(";")[0]
                media_type = media_type.strip().lower()
                if not media_type.startswith("image/"):
                    raise VideoServiceError("封面资源不是图片，已拒绝代理")

                content_length = response.headers.get("Content-Length")
                if content_length and int(content_length) > MAX_THUMBNAIL_BYTES:
                    raise VideoServiceError("封面图片过大，已拒绝代理")

                chunks = []
                total_size = 0
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    total_size += len(chunk)
                    if total_size > MAX_THUMBNAIL_BYTES:
                        raise VideoServiceError("封面图片过大，已拒绝代理")
                    chunks.append(chunk)
        except (HTTPError, URLError, TimeoutError) as exc:
            raise VideoServiceError("封面加载失败，请稍后重试") from exc

        return b"".join(chunks), media_type

    def analyze_url(self, url: str) -> VideoInfo:
        """Extract safe metadata from a URL without downloading media."""

        safe_url = validate_public_video_url(url)
        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "ignore_no_formats_error": True,
        }

        options.update(_runtime_options(safe_url))

        try:
            info = _extract_media_info(safe_url, options, download=False)
        except Exception as exc:
            if _is_douyin_cookie_error(exc):
                # Prefer the richer bitrate ladder exposed by the metadata API.
                try:
                    info = _fetch_douyin_api_info(safe_url, str(exc))
                except VideoServiceError:
                    # The public share page remains a dependency-free last resort.
                    info = _fetch_douyin_share_info(safe_url, str(exc))
                return _build_video_info(info)

            raise VideoServiceError(_friendly_error(exc, safe_url)) from exc

        return _build_video_info(info)

    def run_download(
        self,
        task_id: str,
        url: str,
        format_id: Optional[str] = None,
        write_subtitles: bool = False,
        auto_subtitles: bool = False,
        subtitle_langs: Optional[List[str]] = None,
    ) -> None:
        """Download a URL in the background and update task progress."""

        # ThreadPoolExecutor stores uncaught exceptions without notifying the client.
        try:
            self._download(
                task_id, url, format_id, write_subtitles, auto_subtitles, subtitle_langs
            )
        except Exception as exc:
            self.task_store.update(
                task_id,
                status="failed",
                progress=100.0,
                file_path=None,
                error=_friendly_error(exc, url),
                message="下载失败",
            )

    def _download(
        self,
        task_id: str,
        url: str,
        format_id: Optional[str],
        write_subtitles: bool,
        auto_subtitles: bool,
        subtitle_langs: Optional[List[str]],
    ) -> None:
        """Prepare the task folder and run the selected platform downloader."""

        safe_url = validate_public_video_url(url)
        task_dir = self.download_root / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        output_template = str(task_dir / "%(title).180B-%(id)s.%(ext)s")

        self.task_store.update(
            task_id,
            status="running",
            progress=1.0,
            message="正在连接视频平台",
        )

        def progress_hook(payload: Dict) -> None:
            """Translate yt-dlp progress events into public task state."""

            status = payload.get("status")
            if status == "downloading":
                total = payload.get("total_bytes") or payload.get("total_bytes_estimate") or 0
                downloaded = payload.get("downloaded_bytes") or 0
                progress = 5.0
                if total:
                    progress = min(95.0, max(5.0, downloaded / total * 90.0))
                speed_text = _format_speed(payload.get("speed"))
                self.task_store.update(
                    task_id,
                    status="running",
                    progress=progress,
                    message="正在下载%s" % speed_text,
                )
            elif status == "finished":
                self.task_store.update(
                    task_id,
                    status="processing",
                    progress=96.0,
                    message="正在整理文件",
                )

        if _is_bilibili_trylook_format(format_id):
            _run_bilibili_trylook_download(
                self.task_store,
                task_id,
                safe_url,
                format_id or "",
                task_dir,
            )
            return

        if _is_douyin_share_format(format_id):
            # The public share-page stream bypasses yt-dlp's currently broken detail API.
            _run_douyin_share_download(
                self.task_store,
                task_id,
                format_id or DOUYIN_SHARE_FORMAT_ID,
                safe_url,
                task_dir,
            )
            return

        final_paths: List[str] = []
        options = {
            "format": format_id or _default_download_format_selector,
            "outtmpl": output_template,
            "restrictfilenames": True,
            "windowsfilenames": True,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [progress_hook],
            "post_hooks": [final_paths.append],
            "merge_output_format": "mp4",
            "skip_unavailable_fragments": False,
            "noprogress": True,
        }

        options.update(_runtime_options(safe_url))
        if write_subtitles or auto_subtitles:
            if not options.get("ffmpeg_location"):
                raise VideoServiceError("嵌入字幕需要 FFmpeg，请取消字幕选项后重试")
            options.update(
                {
                    "writesubtitles": write_subtitles,
                    "writeautomaticsub": auto_subtitles,
                    "subtitlesformat": "vtt/srt/best",
                    "subtitleslangs": subtitle_langs or list(SUBTITLE_LANGUAGES),
                    # Only the final media file is served by /api/files.
                    "postprocessors": [{"key": "FFmpegEmbedSubtitle"}],
                }
            )

        try:
            info = _extract_media_info(safe_url, options, download=True)
        except Exception as exc:
            if format_id or not _is_douyin_cookie_error(exc):
                raise
            # A direct download without an explicit format needs the same share fallback.
            video_id = _extract_douyin_video_id(safe_url, str(exc))
            if not video_id:
                raise
            _run_douyin_share_download(
                self.task_store, task_id, f"douyin_share:{video_id}", safe_url, task_dir
            )
            return

        file_path = _pick_downloaded_file(task_dir, final_paths)
        if not file_path:
            raise VideoServiceError("下载未生成完整的视频文件，请重试或更换清晰度")
        title = info.get("title") if isinstance(info, dict) else None
        self.task_store.update(
            task_id,
            status="completed",
            progress=100.0,
            title=title,
            file_path=str(file_path),
            message="下载完成",
        )



def _extract_media_info(url: str, options: Dict, download: bool) -> Dict:
    """Use the public Vimeo player for plain video links if client authorization fails."""

    with yt_dlp.YoutubeDL(options) as ydl:
        try:
            raw = ydl.extract_info(url, download=download)
        except yt_dlp.utils.DownloadError as exc:
            parsed = urlparse(url)
            match = re.fullmatch(r"/(\d+)/?", parsed.path)
            if (
                parsed.hostname not in {"vimeo.com", "www.vimeo.com"}
                or not match
                or "oauth token" not in str(exc).lower()
            ):
                raise
            player_url = f"https://player.vimeo.com/video/{match.group(1)}"
            raw = ydl.extract_info(player_url, download=download)
        if not raw:
            raise VideoServiceError("平台未返回视频信息，请检查链接后重试")
        return yt_dlp.YoutubeDL.sanitize_info(raw)


def _runtime_options(video_url: Optional[str] = None) -> Dict:
    """Return optional yt-dlp runtime settings discovered from the host."""

    options: Dict = {"socket_timeout": 20}
    if _is_bilibili_host(urlparse(video_url or "").hostname or ""):
        # DASH servers may require a finite byte range for each media request.
        options["http_chunk_size"] = MEDIA_CHUNK_SIZE
    node_path = _supported_youtube_node_path()
    if node_path is not None:
        options["js_runtimes"] = {"node": {"path": node_path}}

    http_headers = _site_http_headers(video_url)
    if http_headers:
        options["http_headers"] = http_headers

    ffmpeg_location = _ffmpeg_location()
    if ffmpeg_location:
        options["ffmpeg_location"] = ffmpeg_location

    is_https_url = urlparse(video_url or "").scheme.lower() == "https"
    if is_https_url:
        cookie_file = _site_cookie_file(video_url) or os.environ.get(
            "YT_DLP_COOKIES_FILE"
        )
        if cookie_file:
            options["cookiefile"] = cookie_file

        cookies_from_browser = _parse_cookies_from_browser(
            os.environ.get("YT_DLP_COOKIES_FROM_BROWSER")
        )
        if cookies_from_browser:
            options["cookiesfrombrowser"] = cookies_from_browser

    proxy = os.environ.get("YT_DLP_PROXY")
    if proxy:
        options["proxy"] = proxy

    extractor_args = {}
    youtube_args = _youtube_extractor_args()
    if youtube_args:
        extractor_args["youtube"] = youtube_args

    pot_provider_args = _youtube_pot_provider_args()
    if pot_provider_args:
        extractor_args["youtubepot-bgutilhttp"] = pot_provider_args

    if extractor_args:
        options["extractor_args"] = extractor_args

    return options


def _supported_youtube_node_path() -> Optional[str]:
    """Return the first Node.js 22+ executable suitable for YouTube challenges."""

    candidates = [
        os.environ.get("YT_DLP_NODE_PATH"),
        shutil.which("node"),
        *[str(path) for path in _bundled_node_candidates()],
    ]
    seen = set()
    for candidate in candidates:
        if not candidate:
            continue
        normalized = os.path.normcase(os.path.abspath(candidate))
        if normalized in seen:
            continue
        seen.add(normalized)
        version = _node_version(candidate)
        if version is not None and version >= MIN_YOUTUBE_NODE_VERSION:
            return candidate
    return None


def _bundled_node_candidates() -> List[Path]:
    """Return known app-bundled Node.js paths without requiring global installation."""

    executable = "node.exe" if os.name == "nt" else "node"
    return [
        Path.home()
        / ".cache"
        / "codex-runtimes"
        / "codex-primary-runtime"
        / "dependencies"
        / "node"
        / "bin"
        / executable,
    ]


def _node_version(node_path: str) -> Optional[Tuple[int, int, int]]:
    """Return a Node.js semantic version tuple for one executable."""

    try:
        result = subprocess.run(
            [node_path, "--version"],
            text=True,
            capture_output=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"v?(\d+)\.(\d+)\.(\d+)", result.stdout or "")
    if result.returncode != 0 or not match:
        return None
    return tuple(int(value) for value in match.groups())


def _is_douyin_cookie_error(exc: Exception) -> bool:
    """Return whether yt-dlp hit Douyin's known empty detail API response."""

    text = str(exc).lower()
    return "douyin" in text and "fresh cookies" in text


def _douyin_metadata_api_url() -> str:
    """Return the configurable public-metadata API used for bitrate discovery."""

    configured_url = os.environ.get("YT_DLP_DOUYIN_METADATA_API_URL")
    if configured_url is not None:
        return configured_url.strip()
    return DOUYIN_METADATA_API_URL


def _is_douyin_share_format(format_id: Optional[str]) -> bool:
    """Return whether a format uses any Douyin fallback download path."""

    if not format_id:
        return False
    return format_id == DOUYIN_SHARE_FORMAT_ID or format_id.startswith(
        (
            "%s:" % DOUYIN_SHARE_FORMAT_ID,
            "%s:" % DOUYIN_API_FORMAT_PREFIX,
            "%s:" % DOUYIN_TRANSCODE_FORMAT_PREFIX,
        )
    )


def _douyin_format_video_id(format_id: Optional[str]) -> Optional[str]:
    """Extract the video id embedded in a Douyin fallback format id."""

    parts = (format_id or "").split(":")
    if len(parts) >= 2 and parts[1].isdigit():
        return parts[1]
    return None


def _extract_douyin_video_id(video_url: str, error_text: Optional[str] = None) -> Optional[str]:
    """Extract a Douyin numeric video id from a URL or yt-dlp error."""

    url_match = re.search(r"/(?:video|share/video)/(\d+)", video_url)
    if url_match:
        return url_match.group(1)

    error_match = re.search(r"\[Douyin\]\s+(\d+)", error_text or "", re.IGNORECASE)
    if error_match:
        return error_match.group(1)
    return None


def _extract_douyin_router_data(page_html: str) -> Dict:
    """Decode the JSON assigned to Douyin's public share-page router data."""

    marker = "window._ROUTER_DATA ="
    marker_index = page_html.find(marker)
    if marker_index < 0:
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u672a\u8fd4\u56de"
            "\u53ef\u89e3\u6790\u7684\u89c6\u9891\u6570\u636e"
        )

    json_text = page_html[marker_index + len(marker):].lstrip()
    try:
        payload, _ = json.JSONDecoder().raw_decode(json_text)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u6570\u636e\u683c\u5f0f\u5df2\u53d8\u5316\uff0c"
            "\u8bf7\u7a0d\u540e\u91cd\u8bd5"
        ) from exc

    if not isinstance(payload, dict):
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u8fd4\u56de\u4e86"
            "\u65e0\u6548\u7684\u89c6\u9891\u6570\u636e"
        )
    return payload


def _first_public_url(value: Dict) -> Optional[str]:
    """Return the first public URL from a Douyin URL-list object."""

    if not isinstance(value, dict):
        return None
    urls = value.get("url_list") or []
    for item in urls:
        if isinstance(item, str) and item.startswith(("http://", "https://")):
            return item
    return None


def _douyin_short_edge(width, height) -> int:
    """Return the shorter positive video edge used for quality buckets."""

    dimensions = [value for value in (_safe_int(width), _safe_int(height)) if value]
    return min(dimensions) if dimensions else 0


def _douyin_quality_bucket(short_edge: int) -> Optional[int]:
    """Map a native short edge to one of the four frontend quality cards."""

    if short_edge >= 1080:
        return 1080
    if short_edge >= 720:
        return 720
    if short_edge >= 480:
        return 480
    if short_edge >= 360:
        return 360
    return None


def _scaled_douyin_dimensions(width: int, height: int, target_edge: int) -> Tuple[int, int]:
    """Scale dimensions so the shorter edge matches the requested quality."""

    if width <= 0 or height <= 0:
        return 0, target_edge
    # Match FFmpeg scale=-2:height and scale=width:-2 by rounding to the nearest pair.
    short, long_edge = sorted((width, height))
    scaled_long = (long_edge * target_edge + short) // (2 * short) * 2
    return (scaled_long, target_edge) if width >= height else (target_edge, scaled_long)


def _append_douyin_transcode_formats(video_id: str, formats: List[Dict]) -> List[Dict]:
    """Add generated quality options missing from a Douyin source ladder."""

    if not formats:
        return formats

    available_buckets = {
        _douyin_quality_bucket(_douyin_short_edge(item.get("width"), item.get("height")))
        for item in formats
    }
    source_format = max(
        formats,
        key=lambda item: (
            _douyin_short_edge(item.get("width"), item.get("height")),
            1 if item.get("vcodec") == "h264" else 0,
            item.get("tbr") or 0,
        ),
    )
    source_edge = _douyin_short_edge(
        source_format.get("width"),
        source_format.get("height"),
    )

    # Fill missing lower quality cards with real server-side FFmpeg outputs.
    for target_edge in (360, 480, 720, 1080):
        if target_edge > source_edge or target_edge in available_buckets:
            continue
        width, height = _scaled_douyin_dimensions(
            source_format.get("width") or 0,
            source_format.get("height") or 0,
            target_edge,
        )
        formats.append(
            {
                "format_id": "%s:%s:%s" % (
                    DOUYIN_TRANSCODE_FORMAT_PREFIX,
                    video_id,
                    target_edge,
                ),
                "format_note": "Server-generated %sP" % target_edge,
                "ext": "mp4",
                "width": width,
                "height": height,
                "vcodec": "h264",
                "acodec": "aac",
            }
        )

    return formats


def _extract_douyin_bitrate_formats(video_id: str, video: Dict) -> List[Dict]:
    """Convert Douyin's native bitrate ladder into selectable formats."""

    formats: List[Dict] = []
    for index, bitrate in enumerate(video.get("bit_rate") or []):
        if not isinstance(bitrate, dict):
            continue
        play_addr = bitrate.get("play_addr") or {}
        urls = [
            item
            for item in play_addr.get("url_list") or []
            if isinstance(item, str) and item.startswith(("http://", "https://"))
        ]
        width = _safe_int(play_addr.get("width")) or _safe_int(video.get("width"))
        height = _safe_int(play_addr.get("height")) or _safe_int(video.get("height"))
        if not urls or not _douyin_short_edge(width, height):
            continue

        is_h265 = bool(bitrate.get("is_h265"))
        formats.append(
            {
                "format_id": "%s:%s:%s" % (DOUYIN_API_FORMAT_PREFIX, video_id, index),
                "format_note": bitrate.get("gear_name") or "Douyin native bitrate",
                "url_candidates": urls,
                "ext": "mp4",
                "width": width,
                "height": height,
                "filesize": _safe_int(play_addr.get("data_size")),
                "tbr": (_safe_int(bitrate.get("bit_rate")) or 0) / 1000,
                "vcodec": "h265" if is_h265 else "h264",
                "acodec": "aac",
            }
        )

    return _append_douyin_transcode_formats(video_id, formats)


def _fetch_douyin_api_info(video_url: str, error_text: Optional[str] = None) -> Dict:
    """Fetch the full public Douyin bitrate ladder from a configurable API."""

    video_id = _extract_douyin_video_id(video_url, error_text)
    api_url = _douyin_metadata_api_url()
    if not video_id or not api_url:
        raise VideoServiceError("Douyin metadata API is not configured")

    separator = "&" if "?" in api_url else "?"
    request = Request(
        "%s%s%s" % (api_url, separator, urlencode({"aweme_id": video_id})),
        headers={
            "User-Agent": BROWSER_USER_AGENT,
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=DOUYIN_SHARE_TIMEOUT) as response:
            response_bytes = response.read(DOUYIN_API_MAX_BYTES + 1)
        if len(response_bytes) > DOUYIN_API_MAX_BYTES:
            raise VideoServiceError("Douyin metadata response is too large")
        payload = json.loads(response_bytes.decode("utf-8", "replace"))
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError) as exc:
        raise VideoServiceError("Douyin metadata API request failed") from exc

    detail = ((payload.get("data") or {}).get("aweme_detail") or {})
    video = detail.get("video") or {}
    formats = _extract_douyin_bitrate_formats(video_id, video)
    if not detail or not formats:
        raise VideoServiceError("Douyin metadata API returned no bitrate ladder")

    author = detail.get("author") or {}
    statistics = detail.get("statistics") or {}
    duration_ms = _safe_int(video.get("duration"))
    description = str(detail.get("desc") or "").strip()
    return {
        "id": str(detail.get("aweme_id") or video_id),
        "title": description or "Douyin video %s" % video_id,
        "description": description or None,
        "extractor_key": "Douyin",
        "webpage_url": "https://www.douyin.com/video/%s" % video_id,
        "original_url": video_url,
        "duration": int(duration_ms / 1000) if duration_ms else None,
        "thumbnail": _first_public_url(video.get("cover") or {}),
        "uploader": author.get("nickname"),
        "view_count": _safe_int(statistics.get("play_count")),
        "timestamp": _safe_int(detail.get("create_time")),
        "formats": formats,
    }


def _fetch_douyin_share_info(video_url: str, error_text: Optional[str] = None) -> Dict:
    """Fetch metadata and a media URL from Douyin's anonymous public share page."""

    video_id = _extract_douyin_video_id(video_url, error_text)
    if not video_id:
        raise VideoServiceError(
            "\u65e0\u6cd5\u4ece\u8be5\u6296\u97f3\u94fe\u63a5\u8bc6\u522b\u89c6\u9891 ID\uff0c"
            "\u8bf7\u4f7f\u7528\u5b8c\u6574\u94fe\u63a5\u91cd\u8bd5"
        )

    share_url = "https://www.iesdouyin.com/share/video/%s/" % video_id
    headers = {
        "User-Agent": DOUYIN_MOBILE_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.douyin.com/",
        "Origin": "https://www.douyin.com",
    }
    cookie_header = _site_cookie_header(share_url)
    if cookie_header:
        # This request goes directly to Douyin's share page, so Douyin cookies are safe here.
        headers["Cookie"] = cookie_header

    request = Request(
        share_url,
        headers=headers,
    )

    try:
        with urlopen(request, timeout=DOUYIN_SHARE_TIMEOUT) as response:
            page_bytes = response.read(DOUYIN_SHARE_PAGE_MAX_BYTES + 1)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u8bbf\u95ee\u5931\u8d25\uff0c"
            "\u8bf7\u7a0d\u540e\u91cd\u8bd5"
        ) from exc

    if len(page_bytes) > DOUYIN_SHARE_PAGE_MAX_BYTES:
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u54cd\u5e94\u8fc7\u5927\uff0c"
            "\u5df2\u505c\u6b62\u89e3\u6790"
        )

    page_html = page_bytes.decode("utf-8", "replace")
    payload = _extract_douyin_router_data(page_html)
    loader_data = payload.get("loaderData") or {}
    page_data = next(
        (
            value
            for value in loader_data.values()
            if isinstance(value, dict) and isinstance(value.get("videoInfoRes"), dict)
        ),
        None,
    )
    item_list = (page_data or {}).get("videoInfoRes", {}).get("item_list") or []
    item = item_list[0] if item_list and isinstance(item_list[0], dict) else None
    if not item:
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u6682\u672a\u8fd4\u56de\u8be5\u89c6\u9891\uff0c"
            "\u8bf7\u7a0d\u540e\u91cd\u8bd5"
        )

    video = item.get("video") or {}
    play_addr = video.get("play_addr") or {}
    media_url = _first_public_url(play_addr)
    if not media_url:
        raise VideoServiceError(
            "\u6296\u97f3\u5206\u4eab\u9875\u672a\u63d0\u4f9b"
            "\u53ef\u4e0b\u8f7d\u7684\u89c6\u9891\u5730\u5740"
        )

    # The /play/ endpoint returns the same public MP4 without the share-page watermark.
    media_url = media_url.replace("/playwm/", "/play/")
    media_url = validate_public_video_url(media_url)
    author = item.get("author") or {}
    statistics = item.get("statistics") or {}
    duration_ms = _safe_int(video.get("duration"))
    description = str(item.get("desc") or "").strip()
    title = description or "\u6296\u97f3\u89c6\u9891 %s" % video_id

    share_formats = [
        {
            "format_id": "%s:%s" % (DOUYIN_SHARE_FORMAT_ID, video_id),
            "format_note": "\u6296\u97f3\u516c\u5f00\u5206\u4eab\u6d41",
            "url_candidates": [media_url],
            "ext": "mp4",
            "width": _safe_int(video.get("width")),
            "height": _safe_int(video.get("height")),
            "filesize_approx": _safe_int(play_addr.get("data_size")),
            "vcodec": "h264",
            "acodec": "aac",
        }
    ]
    _append_douyin_transcode_formats(video_id, share_formats)

    return {
        "id": str(item.get("aweme_id") or video_id),
        "title": title,
        "description": description or None,
        "extractor_key": "Douyin",
        "webpage_url": "https://www.douyin.com/video/%s" % video_id,
        "original_url": video_url,
        "duration": int(duration_ms / 1000) if duration_ms else None,
        "thumbnail": _first_public_url(video.get("cover") or {}),
        "uploader": author.get("nickname"),
        "view_count": _safe_int(statistics.get("play_count")),
        "timestamp": _safe_int(item.get("create_time")),
        "formats": share_formats,
    }


def _run_douyin_share_download(
    task_store: TaskStore,
    task_id: str,
    format_id: str,
    video_url: str,
    task_dir: Path,
) -> None:
    """Download a native or server-generated Douyin MP4 without user cookies."""

    temporary_paths: List[Path] = []
    try:
        video_id = _douyin_format_video_id(format_id) or _extract_douyin_video_id(video_url)
        if not video_id:
            raise VideoServiceError(
                "\u65e0\u6cd5\u4ece\u6296\u97f3\u4e0b\u8f7d\u4efb\u52a1\u4e2d"
                "\u8bc6\u522b\u89c6\u9891 ID"
            )
        canonical_url = "https://www.douyin.com/video/%s" % video_id

        if format_id.startswith((DOUYIN_API_FORMAT_PREFIX, DOUYIN_TRANSCODE_FORMAT_PREFIX)):
            try:
                info = _fetch_douyin_api_info(canonical_url)
            except VideoServiceError:
                if not format_id.startswith(DOUYIN_TRANSCODE_FORMAT_PREFIX):
                    raise
                info = _fetch_douyin_share_info(canonical_url)
        else:
            info = _fetch_douyin_share_info(canonical_url)

        selected_format = _select_douyin_download_format(info, format_id)
        target_height = _douyin_transcode_height(format_id)
        quality_height = target_height or _douyin_short_edge(
            selected_format.get("width"),
            selected_format.get("height"),
        )
        quality_suffix = "%sp" % quality_height if quality_height else "source"
        target_path = task_dir / ("douyin-%s-%s.mp4" % (video_id, quality_suffix))
        source_path = target_path

        if target_height:
            source_path = task_dir / ("douyin-%s-source.mp4" % video_id)
            temporary_paths.append(source_path)

        part_path = source_path.with_suffix(".mp4.part")
        temporary_paths.append(part_path)
        _download_douyin_candidates(
            task_store,
            task_id,
            selected_format.get("url_candidates") or [],
            part_path,
        )
        part_path.replace(source_path)
        temporary_paths.remove(part_path)

        if target_height:
            ffmpeg_location = _ffmpeg_location()
            if not ffmpeg_location:
                raise VideoServiceError("FFmpeg is required for generated Douyin qualities")
            task_store.update(
                task_id,
                status="processing",
                progress=96.0,
                message="\u6b63\u5728\u751f\u6210 %sP \u89c6\u9891" % target_height,
            )
            _transcode_douyin_video(
                ffmpeg_location,
                source_path,
                target_path,
                selected_format,
                target_height,
            )
            source_path.unlink(missing_ok=True)
            temporary_paths.remove(source_path)

        task_store.update(
            task_id,
            status="completed",
            progress=100.0,
            title=info.get("title"),
            file_path=str(target_path),
            message="\u4e0b\u8f7d\u5b8c\u6210",
        )
    except Exception as exc:
        for temporary_path in temporary_paths:
            temporary_path.unlink(missing_ok=True)
        task_store.update(
            task_id,
            status="failed",
            progress=100.0,
            error=_friendly_error(exc, video_url),
            message="\u4e0b\u8f7d\u5931\u8d25",
        )


def _select_douyin_download_format(info: Dict, format_id: str) -> Dict:
    """Select the requested native stream or a source for server transcoding."""

    formats = info.get("formats") or []
    if format_id.startswith(DOUYIN_TRANSCODE_FORMAT_PREFIX):
        candidates = [item for item in formats if item.get("url_candidates")]
        if not candidates:
            raise VideoServiceError("No Douyin source stream is available for transcoding")
        return max(
            candidates,
            key=lambda item: (
                _douyin_short_edge(item.get("width"), item.get("height")),
                1 if item.get("vcodec") == "h264" else 0,
                item.get("tbr") or 0,
            ),
        )

    for item in formats:
        if item.get("format_id") == format_id:
            return item
    if format_id == DOUYIN_SHARE_FORMAT_ID and formats:
        return formats[0]
    raise VideoServiceError("The selected Douyin quality is no longer available")


def _douyin_transcode_height(format_id: str) -> Optional[int]:
    """Return the requested generated short-edge height from a format id."""

    parts = format_id.split(":")
    if len(parts) == 3 and parts[0] == DOUYIN_TRANSCODE_FORMAT_PREFIX:
        return _safe_int(parts[2])
    return None


def _download_douyin_candidates(
    task_store: TaskStore,
    task_id: str,
    urls: List[str],
    part_path: Path,
) -> None:
    """Download the first working Douyin CDN candidate with progress updates."""

    last_error: Optional[Exception] = None
    for media_url in urls:
        try:
            safe_url = validate_public_video_url(media_url)
            request = Request(
                safe_url,
                headers={
                    "User-Agent": DOUYIN_MOBILE_USER_AGENT,
                    "Referer": "https://www.douyin.com/",
                },
            )
            _write_media_ranges(
                request,
                part_path,
                lambda progress: task_store.update(
                    task_id,
                    status="running",
                    progress=5.0 + progress * 0.9,
                    message="正在下载抖音视频",
                ),
                require_video=True,
            )
            return
        except Exception as exc:
            last_error = exc
            part_path.unlink(missing_ok=True)

    raise VideoServiceError("All Douyin CDN download addresses failed") from last_error


def _transcode_douyin_video(
    ffmpeg_location: str,
    source_path: Path,
    target_path: Path,
    source_format: Dict,
    target_height: int,
) -> None:
    """Generate a lower-resolution H.264 MP4 from the best public source."""

    width = _safe_int(source_format.get("width")) or 0
    height = _safe_int(source_format.get("height")) or 0
    scale_filter = "scale=-2:%s" % target_height
    if height > width:
        scale_filter = "scale=%s:-2" % target_height

    command = [
        ffmpeg_location,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source_path),
        "-vf",
        scale_filter,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(target_path),
    ]
    result = subprocess.run(command, text=True, capture_output=True, timeout=600)
    if result.returncode != 0:
        raise VideoServiceError(result.stderr.strip() or "Douyin transcoding failed")




def _is_oversized_content_length(content_length: Optional[str]) -> bool:
    """Return whether an optional content length exceeds thumbnail limits."""

    if not content_length:
        return False
    try:
        return int(content_length) > MAX_THUMBNAIL_BYTES
    except ValueError:
        return False




def _is_bilibili_host(host: str) -> bool:
    """Return whether a hostname belongs to Bilibili or its CDN."""

    host = host.lower().rstrip(".")
    domains = ("bilibili.com", "b23.tv", "hdslb.com", "bilivideo.com")
    return any(host == domain or host.endswith("." + domain) for domain in domains)


def _is_secure_bilibili_url(url: str) -> bool:
    """Return whether a URL is HTTPS on a trusted Bilibili-owned domain."""

    parsed = urlparse(url)
    return parsed.scheme.lower() == "https" and _is_bilibili_host(
        (parsed.hostname or "").lower()
    )


def _is_douyin_host(host: str) -> bool:
    """Return whether a hostname belongs to Douyin public web pages."""

    host = host.lower().rstrip(".")
    domains = ("douyin.com", "iesdouyin.com")
    return any(host == domain or host.endswith("." + domain) for domain in domains)


def _is_secure_douyin_url(url: str) -> bool:
    """Return whether a URL is HTTPS on a trusted Douyin-owned domain."""

    parsed = urlparse(url)
    return parsed.scheme.lower() == "https" and _is_douyin_host(
        (parsed.hostname or "").lower()
    )


def _site_cookie_file(video_url: Optional[str]) -> Optional[str]:
    """Return a platform-specific server-side cookie file when configured."""

    host = (urlparse(video_url or "").hostname or "").lower()
    if _is_douyin_host(host):
        return os.environ.get("YT_DLP_DOUYIN_COOKIES_FILE")
    if _is_bilibili_host(host):
        return os.environ.get("YT_DLP_BILIBILI_COOKIES_FILE")
    return None


def _site_cookie_header(video_url: Optional[str]) -> Optional[str]:
    """Return a platform-specific server-side Cookie header when configured."""

    host = (urlparse(video_url or "").hostname or "").lower()
    if _is_douyin_host(host):
        return os.environ.get("YT_DLP_DOUYIN_COOKIE") or os.environ.get("DOUYIN_COOKIE")
    if _is_bilibili_host(host):
        return os.environ.get("YT_DLP_BILIBILI_COOKIE") or os.environ.get("BILIBILI_COOKIE")
    return None


def _site_http_headers(video_url: Optional[str]) -> Dict[str, str]:
    """Return platform-specific browser headers for sites with strict checks."""

    if not video_url:
        return {}

    host = (urlparse(video_url).hostname or "").lower()
    if _is_douyin_host(host):
        headers = {
            "User-Agent": BROWSER_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Sec-Fetch-Mode": "navigate",
            "Referer": "https://www.douyin.com/",
            "Origin": "https://www.douyin.com",
        }
        cookie_header = _site_cookie_header(video_url)
        if cookie_header and _is_secure_douyin_url(video_url):
            # Never send account credentials over plaintext HTTP.
            headers["Cookie"] = cookie_header
        return headers

    if _is_bilibili_host(host):
        headers = {
            "User-Agent": BROWSER_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Sec-Fetch-Mode": "navigate",
            "Referer": "https://www.bilibili.com",
            "Origin": "https://www.bilibili.com",
        }
        cookie_header = _site_cookie_header(video_url)
        if cookie_header and _is_secure_bilibili_url(video_url):
            headers["Cookie"] = cookie_header
        return headers

    return {}

def _thumbnail_http_headers(image_url: str) -> Dict[str, str]:
    """Return headers for backend thumbnail proxy requests."""

    headers = {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    site_headers = _site_http_headers(image_url)
    for key in ("Referer", "Origin"):
        if site_headers.get(key):
            headers[key] = site_headers[key]
    return headers


def _ffmpeg_location() -> Optional[str]:
    """Return a system or bundled FFmpeg location usable by yt-dlp."""

    configured_location = os.environ.get("YT_DLP_FFMPEG_LOCATION")
    if configured_location:
        return configured_location

    system_location = shutil.which("ffmpeg")
    if system_location:
        return system_location

    if imageio_ffmpeg is None:
        return None

    try:
        bundled_location = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None

    if bundled_location and Path(bundled_location).exists():
        return bundled_location
    return None

def _platform_limit_config() -> Dict[str, bool]:
    """Expose configured platform-limit strategies without leaking secrets."""

    return {
        "cookies_file": bool(os.environ.get("YT_DLP_COOKIES_FILE")),
        "cookies_from_browser": bool(os.environ.get("YT_DLP_COOKIES_FROM_BROWSER")),
        "proxy": bool(os.environ.get("YT_DLP_PROXY")),
        "douyin_metadata_api": bool(_douyin_metadata_api_url()),
        "douyin_cookie_file": bool(os.environ.get("YT_DLP_DOUYIN_COOKIES_FILE")),
        "douyin_cookie_header": bool(
            os.environ.get("YT_DLP_DOUYIN_COOKIE") or os.environ.get("DOUYIN_COOKIE")
        ),
        "bilibili_cookie_file": bool(os.environ.get("YT_DLP_BILIBILI_COOKIES_FILE")),
        "bilibili_cookie_header": bool(
            os.environ.get("YT_DLP_BILIBILI_COOKIE") or os.environ.get("BILIBILI_COOKIE")
        ),
        "youtube_po_token": bool(os.environ.get("YT_DLP_YOUTUBE_PO_TOKEN")),
        "youtube_player_clients": bool(os.environ.get("YT_DLP_YOUTUBE_PLAYER_CLIENTS")),
        "youtube_pot_provider": active_provider_url() is not None,
    }


def _youtube_extractor_args() -> Dict[str, List[str]]:
    """Build safe YouTube extractor args for public and restricted videos."""

    clients = _split_csv(os.environ.get("YT_DLP_YOUTUBE_PLAYER_CLIENTS"))
    po_tokens = _split_csv(os.environ.get("YT_DLP_YOUTUBE_PO_TOKEN"))
    # Static mweb tokens are client-bound; provider mode uses yt-dlp's current defaults.
    if po_tokens and not clients:
        clients = ["mweb"]

    args: Dict[str, List[str]] = {}
    if clients:
        args["player_client"] = clients
    if po_tokens:
        args["po_token"] = po_tokens
    return args


def _youtube_pot_provider_args() -> Dict[str, List[str]]:
    """Return bgutil PO Token Provider extractor args when available."""

    provider_url = active_provider_url()
    if not provider_url:
        return {}
    return {"base_url": [provider_url]}

def _parse_cookies_from_browser(value: Optional[str]) -> Optional[Tuple[str, Optional[str], Optional[str], Optional[str]]]:
    """Parse yt-dlp's BROWSER[+KEYRING][:PROFILE][::CONTAINER] cookie spec."""

    if not value:
        return None

    match = re.fullmatch(
        r"(?P<name>[^+:]+)(?:\s*\+\s*(?P<keyring>[^:]+))?"
        r"(?:\s*:\s*(?!:)(?P<profile>.+?))?(?:\s*::\s*(?P<container>.+))?",
        value.strip(),
    )
    if not match:
        raise VideoServiceError("YT_DLP_COOKIES_FROM_BROWSER 配置格式无效")

    browser_name, keyring, profile, container = match.group(
        "name", "keyring", "profile", "container"
    )
    return browser_name.lower(), profile, keyring.upper() if keyring else None, container


def _split_csv(value: Optional[str]) -> List[str]:
    """Split a comma-separated environment variable into clean values."""

    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]



def _is_blocked_ip_address(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return whether an IP address should be blocked from user-provided URLs."""

    return (
        address.is_private
        or address.is_loopback
        or address.is_reserved
        or address.is_link_local
        or address.is_multicast
        or address.is_unspecified
    )


def validate_public_video_url(url: str) -> str:
    """Validate that the URL is an HTTP(S) address suitable for yt-dlp."""

    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").rstrip(".")
        # Accessing .port also validates its numeric range.
        port = parsed.port
    except ValueError as exc:
        raise VideoServiceError("请输入有效的视频链接") from exc
    if (
        parsed.scheme not in {"http", "https"}
        or not host
        or parsed.username is not None
        or port == 0
        or re.search(r"[\s\\]", parsed.netloc)
    ):
        raise VideoServiceError("请输入有效的视频链接")

    if host == "localhost" or host.endswith(".localhost"):
        raise VideoServiceError("不支持本机地址，请输入公开视频平台链接")

    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return parsed.geturl()

    if _is_blocked_ip_address(address):
        raise VideoServiceError("不支持内网地址，请输入公开视频平台链接")
    return parsed.geturl()


def validate_public_asset_url(url: str) -> str:
    """Validate a remote image URL before proxying it through the backend."""

    value = url.strip()
    if value.startswith("//"):
        value = "https:%s" % value
    return validate_public_video_url(value)


def _build_video_info(info: Dict) -> VideoInfo:
    """Normalize yt-dlp metadata for frontend consumption."""

    title = info.get("title") or "未知标题"
    duration = _extract_duration(info)
    view_count = _safe_int(info.get("view_count"))
    base_formats = _extract_formats(info.get("formats") or [])
    enhanced_formats = _extract_bilibili_trylook_formats(info)
    formats = _merge_format_options(enhanced_formats + base_formats)
    subtitles = info.get("subtitles") or {}
    automatic = info.get("automatic_captions") or {}
    return VideoInfo(
        id=info.get("id"),
        title=title,
        description=_clean_description(info.get("description")),
        platform=info.get("extractor_key") or info.get("extractor"),
        webpage_url=info.get("webpage_url") or info.get("original_url"),
        duration=duration,
        duration_text=_format_duration(duration),
        thumbnail=info.get("thumbnail"),
        uploader=info.get("uploader") or info.get("channel"),
        view_count=view_count,
        view_count_text=_format_count(view_count),
        best_format_id=_best_format_id(formats),
        max_height=_max_format_height(formats),
        has_subtitles=any(subtitles.get(lang) for lang in SUBTITLE_LANGUAGES),
        has_auto_subtitles=any(automatic.get(lang) for lang in SUBTITLE_LANGUAGES),
        formats=formats,
    )


def _clean_description(value: Optional[str]) -> Optional[str]:
    """Return a compact public description suitable for the result panel."""

    if not value:
        return None

    cleaned = re.sub(r"\n{3,}", "\n\n", str(value)).strip()
    if not cleaned:
        return None
    return cleaned[:1200]


def _safe_int(value) -> Optional[int]:
    """Return an integer when yt-dlp exposes numeric-like metadata."""

    if value in {None, ""}:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _format_count(count: Optional[int]) -> Optional[str]:
    """Format a public view count for compact frontend metadata."""

    if count is None:
        return None
    if count >= 100_000_000:
        return "%.1f亿次观看" % (count / 100_000_000)
    if count >= 10_000:
        return "%.1f万次观看" % (count / 10_000)
    return "{:,}次观看".format(count)


def _extract_duration(info: Dict) -> Optional[int]:
    """Return the best duration value available from yt-dlp metadata."""

    duration = info.get("duration")
    if duration is not None:
        return int(float(duration))

    parsed_duration = _parse_duration_text(
        info.get("duration_string") or info.get("duration_text")
    )
    if parsed_duration is not None:
        return parsed_duration

    heatmap_duration = _max_end_time(info.get("heatmap") or [])
    if heatmap_duration is not None:
        return heatmap_duration

    chapter_duration = _max_end_time(info.get("chapters") or [])
    if chapter_duration is not None:
        return chapter_duration

    return None


def _extract_formats(formats: Iterable[Dict]) -> List[FormatOption]:
    """Convert yt-dlp formats into concise selectable options."""

    cleaned_formats = [
        item
        for item in formats
        if item.get("format_id") and item.get("ext") not in {"mhtml", "storyboard"}
    ]
    sorted_formats = sorted(cleaned_formats, key=_format_sort_key, reverse=True)
    audio_formats = [item for item in cleaned_formats if _has_audio(item) and not _has_video(item)]

    options: List[FormatOption] = []
    seen = set()

    for item in sorted_formats:
        if len(options) >= 60:
            break

        format_id = item.get("format_id")
        if _has_video(item) and not _has_audio(item) and audio_formats:
            best_audio = _best_compatible_audio_format(item, audio_formats)
            combined_id = "%s+%s" % (format_id, best_audio.get("format_id"))
            if combined_id not in seen:
                combined_item = dict(item)
                combined_item["format_id"] = combined_id
                combined_item["acodec"] = best_audio.get("acodec")
                combined_item["ext"] = item.get("ext") or "mp4"
                combined_item["filesize"] = _combined_filesize(item, best_audio, "filesize")
                combined_item["filesize_approx"] = _combined_filesize(
                    item,
                    best_audio,
                    "filesize_approx",
                )
                combined_item["tbr"] = (item.get("tbr") or 0) + (best_audio.get("tbr") or 0)
                seen.add(combined_id)
                options.append(_format_option_from_item(combined_item))
            continue

        if not _has_video(item) and _has_audio(item):
            continue

        if format_id in seen:
            continue
        seen.add(format_id)
        options.append(_format_option_from_item(item))

    for item in audio_formats:
        if len(options) >= 60:
            break
        format_id = item.get("format_id")
        if format_id in seen:
            continue
        seen.add(format_id)
        options.append(_format_option_from_item(item))

    return options


def _format_option_from_item(item: Dict) -> FormatOption:
    """Build a frontend format option from one yt-dlp format item."""

    resolution = item.get("resolution") or _resolution_text(item)
    filesize = item.get("filesize") or item.get("filesize_approx")
    note = item.get("format_note") or item.get("format")
    label = _format_label(item, resolution, filesize)
    return FormatOption(
        format_id=item.get("format_id"),
        label=label,
        ext=item.get("ext"),
        resolution=resolution,
        fps=item.get("fps"),
        filesize=filesize,
        width=item.get("width"),
        height=item.get("height"),
        vcodec=item.get("vcodec") or ("unknown" if _has_video(item) else "none"),
        acodec=item.get("acodec"),
        note=note,
    )


def _has_video(item: Dict) -> bool:
    """Distinguish missing codec metadata from an explicitly absent video track."""

    if item.get("vcodec"):
        return item["vcodec"] != "none"
    if item.get("resolution") == "audio only":
        return False
    return bool(item.get("height") or item.get("width") or item.get("ext") in VIDEO_EXTENSIONS)


def _has_audio(item: Dict) -> bool:
    """Return whether a yt-dlp format contains audio."""

    # HLS audio tracks and direct MP4s often omit the codec. Only "none" rules it out.
    return item.get("acodec") != "none"


def _best_audio_format(audio_formats: List[Dict]) -> Optional[Dict]:
    """Pick the best available audio-only format for merged downloads."""

    if not audio_formats:
        return None
    return max(
        audio_formats,
        key=lambda item: (
            item.get("abr") or item.get("tbr") or 0,
            item.get("preference") or 0,
            item.get("quality") or 0,
            "high" in (item.get("format_note") or "").lower(),
            item.get("filesize") or item.get("filesize_approx") or 0,
        ),
    )


def _combined_filesize(video_item: Dict, audio_item: Dict, key: str) -> Optional[int]:
    """Return a combined filesize when both video and audio expose one."""

    video_size = video_item.get(key)
    audio_size = audio_item.get(key)
    if video_size and audio_size:
        return int(video_size) + int(audio_size)
    return video_size or audio_size




def _best_format_id(formats: List[FormatOption]) -> Optional[str]:
    """Return the best video-capable format id for automatic downloads."""

    for item in formats:
        if item.vcodec and item.vcodec != "none":
            return item.format_id
    return None


def _max_format_height(formats: List[FormatOption]) -> Optional[int]:
    """Return the largest short edge exposed by extracted formats."""

    heights = [
        _douyin_short_edge(item.width, item.height)
        for item in formats
        if item.width or item.height
    ]
    heights = [height for height in heights if height]
    if not heights:
        return None
    return max(heights)


def _format_sort_key(item: Dict) -> Tuple[int, float, int, float, int]:
    """Sort formats by resolution first, then by broad playback compatibility."""

    return (
        _douyin_short_edge(item.get("width"), item.get("height")),
        item.get("fps") or 0,
        _video_codec_score(item.get("vcodec")),
        item.get("tbr") or 0,
        item.get("filesize") or item.get("filesize_approx") or 0,
    )


def _video_codec_score(vcodec: Optional[str]) -> int:
    """Score codecs so automatic downloads favor broadly playable MP4 files."""

    codec = (vcodec or "").lower()
    if codec.startswith("avc") or codec.startswith("h264"):
        return 40
    if codec.startswith("hev") or codec.startswith("hvc") or codec.startswith("h265"):
        return 30
    if codec.startswith("vp9"):
        return 20
    if codec.startswith("av01") or codec.startswith("av1"):
        return 10
    if codec and codec != "none":
        return 1
    return 0


def _quality_tier(item: Dict) -> Optional[str]:
    """Return a user-friendly quality tier from the shorter video edge."""

    height = _douyin_short_edge(item.get("width"), item.get("height"))
    if height >= 2160:
        return "4K"
    if height >= 1440:
        return "2K"
    if height >= 1080:
        return "1080P"
    if height >= 720:
        return "720P"
    if height >= 480:
        return "480P"
    if height >= 360:
        return "360P"
    return None




def _extract_bilibili_trylook_formats(info: Dict) -> List[FormatOption]:
    """Return Bilibili public try_look DASH formats when the API exposes them."""

    source_url = info.get("webpage_url") or info.get("original_url") or ""
    if not _is_bilibili_host((urlparse(source_url).hostname or "").lower()):
        return []

    try:
        context = _fetch_bilibili_video_context(source_url, info)
        playurl = _fetch_bilibili_trylook_playurl(context)
    except Exception:
        return []

    audio_item = _best_bilibili_audio(playurl)
    if not audio_item:
        return []

    options: List[FormatOption] = []
    for video_item in (playurl.get("dash") or {}).get("video") or []:
        if not video_item.get("baseUrl") and not video_item.get("base_url"):
            continue
        height = video_item.get("height")
        width = video_item.get("width")
        if not height or not width:
            continue
        format_id = _bilibili_trylook_format_id(video_item, audio_item)
        filesize = _estimate_bilibili_filesize(video_item, audio_item, playurl)
        format_dict = {
            "format_id": format_id,
            "height": height,
            "width": width,
            "ext": "mp4",
            "fps": _parse_bilibili_fps(video_item.get("frameRate") or video_item.get("frame_rate")),
            "filesize": filesize,
            "vcodec": video_item.get("codecs"),
            "acodec": audio_item.get("codecs"),
        }
        options.append(_format_option_from_item(format_dict))

    return sorted(options, key=_format_option_sort_key, reverse=True)


def _merge_format_options(formats: List[FormatOption]) -> List[FormatOption]:
    """Merge enhanced and yt-dlp formats while preserving the best options first."""

    seen = set()
    merged: List[FormatOption] = []
    for item in sorted(formats, key=_format_option_sort_key, reverse=True):
        if item.format_id in seen:
            continue
        seen.add(item.format_id)
        merged.append(item)
    return merged[:80]


def _format_option_sort_key(item: FormatOption) -> Tuple[int, float, int, int, int]:
    """Sort normalized format options by quality and playback compatibility."""

    return (
        item.height or 0,
        item.fps or 0,
        _video_codec_score(item.vcodec),
        item.filesize or 0,
        1 if _is_bilibili_trylook_format(item.format_id) else 0,
    )


def _extract_bilibili_bvid(url: str, info: Optional[Dict] = None) -> Optional[str]:
    """Extract a BVID from a Bilibili URL or yt-dlp metadata."""

    candidates = [url]
    if info:
        candidates.extend([
            str(info.get("id") or ""),
            str(info.get("webpage_url") or ""),
            str(info.get("original_url") or ""),
        ])
    for candidate in candidates:
        match = re.search(r"BV[0-9A-Za-z]+", candidate)
        if match:
            return match.group(0)
    return None


def _fetch_bilibili_video_context(video_url: str, info: Optional[Dict] = None) -> Dict:
    """Fetch Bilibili view metadata required for playurl requests."""

    if not _is_bilibili_host((urlparse(video_url).hostname or "").lower()):
        raise VideoServiceError("Bilibili video details require a Bilibili URL")

    bvid = _extract_bilibili_bvid(video_url, info)
    if not bvid:
        raise VideoServiceError(
            "\u65e0\u6cd5\u4ece B \u7ad9\u94fe\u63a5\u4e2d\u8bc6\u522b BV \u53f7"
        )
    view_url = "https://api.bilibili.com/x/web-interface/view?%s" % urlencode({"bvid": bvid})
    canonical_url = "https://www.bilibili.com/video/%s/" % bvid
    payload = _read_json_url(view_url, _site_http_headers(canonical_url))
    if payload.get("code") != 0 or not payload.get("data"):
        raise VideoServiceError(
            payload.get("message")
            or "Bilibili \u89c6\u9891\u8be6\u60c5\u63a5\u53e3\u8fd4\u56de\u9519\u8bef"
        )
    data = payload["data"]
    return {
        "bvid": bvid,
        "aid": data.get("aid"),
        "cid": data.get("cid"),
        "title": data.get("title") or "Bilibili Video",
        "webpage_url": "https://www.bilibili.com/video/%s/" % bvid,
    }


def _fetch_bilibili_trylook_playurl(context: Dict) -> Dict:
    """Fetch Bilibili DASH playurl with the public try_look high-quality flag."""

    params = {
        "avid": context.get("aid"),
        "bvid": context.get("bvid"),
        "cid": context.get("cid"),
        "qn": 120,
        "fnval": 16,
        "fnver": 0,
        "fourk": 1,
        "otype": "json",
        "try_look": 1,
    }
    api_url = "https://api.bilibili.com/x/player/playurl?%s" % urlencode(params)
    payload = _read_json_url(api_url, _site_http_headers(context.get("webpage_url")))
    if payload.get("code") != 0 or not payload.get("data"):
        raise VideoServiceError(
            payload.get("message")
            or "Bilibili \u89c6\u9891\u64ad\u653e\u63a5\u53e3\u8fd4\u56de\u9519\u8bef"
        )
    return payload["data"]


def _read_json_url(url: str, headers: Dict[str, str]) -> Dict:
    """Read a JSON endpoint with browser-like headers."""

    request_headers = {
        key: value for key, value in headers.items() if key.lower() != "cookie"
    }
    request = Request(url, headers=request_headers)
    cookie_header = next(
        (value for key, value in headers.items() if key.lower() == "cookie"),
        None,
    )
    if cookie_header and _is_secure_bilibili_url(url):
        # Unredirected credentials cannot follow the request to an unrelated host.
        request.add_unredirected_header("Cookie", cookie_header)
    try:
        with urlopen(request, timeout=BILIBILI_API_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        # Keep the platform context so shared error handling can identify Bilibili 412s.
        raise VideoServiceError("Bilibili API request failed: %s" % exc) from exc


def _best_bilibili_audio(playurl: Dict) -> Optional[Dict]:
    """Return the best audio stream from a Bilibili DASH response."""

    audio_formats = (playurl.get("dash") or {}).get("audio") or []
    if not audio_formats:
        return None
    return max(
        audio_formats,
        key=lambda item: (
            item.get("bandwidth") or 0,
            item.get("id") or 0,
        ),
    )


def _bilibili_trylook_format_id(video_item: Dict, audio_item: Dict) -> str:
    """Build a stable internal format id for Bilibili try_look DASH streams."""

    return "%s:%s:%s:%s" % (
        BILIBILI_TRYLOOK_PREFIX,
        video_item.get("id"),
        _codec_key(video_item.get("codecs")),
        audio_item.get("id"),
    )


def _is_bilibili_trylook_format(format_id: Optional[str]) -> bool:
    """Return whether a format id belongs to the Bilibili try_look downloader."""

    return bool(format_id and format_id.startswith("%s:" % BILIBILI_TRYLOOK_PREFIX))


def _codec_key(codec: Optional[str]) -> str:
    """Return a compact codec key suitable for internal format ids."""

    value = (codec or "unknown").lower()
    if value.startswith("avc") or value.startswith("h264"):
        return "h264"
    if value.startswith("hev") or value.startswith("hvc") or value.startswith("h265"):
        return "h265"
    if value.startswith("av01") or value.startswith("av1"):
        return "av1"
    return re.sub(r"[^a-z0-9]+", "", value) or "unknown"


def _parse_bilibili_fps(value) -> Optional[float]:
    """Parse Bilibili frame-rate values such as 30.000."""

    if value in {None, ""}:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _estimate_bilibili_filesize(video_item: Dict, audio_item: Dict, playurl: Dict) -> Optional[int]:
    """Estimate DASH stream size from bandwidth and duration when exact size is absent."""

    duration_ms = playurl.get("timelength") or 0
    bandwidth = (video_item.get("bandwidth") or 0) + (audio_item.get("bandwidth") or 0)
    if not duration_ms or not bandwidth:
        return None
    return int(bandwidth * (duration_ms / 1000) / 8)


def _select_bilibili_trylook_streams(video_url: str, format_id: str) -> Dict:
    """Resolve an internal try_look format id to concrete video/audio URLs."""

    context = _fetch_bilibili_video_context(video_url)
    playurl = _fetch_bilibili_trylook_playurl(context)
    parts = format_id.split(":")
    if len(parts) != 4:
        raise VideoServiceError("Bilibili \u6e05\u6670\u5ea6\u6807\u8bc6\u65e0\u6548")

    _, video_quality, codec_key, audio_quality = parts
    video_item = None
    for item in (playurl.get("dash") or {}).get("video") or []:
        if str(item.get("id")) == video_quality and _codec_key(item.get("codecs")) == codec_key:
            video_item = item
            break
    audio_item = None
    for item in (playurl.get("dash") or {}).get("audio") or []:
        if str(item.get("id")) == audio_quality:
            audio_item = item
            break

    if not video_item or not audio_item:
        raise VideoServiceError(
            "Bilibili \u9009\u5b9a\u7684\u89c6\u9891\u6216\u97f3\u9891\u6d41\u5df2\u5931\u6548\uff0c"
            "\u8bf7\u91cd\u65b0\u89e3\u6790"
        )

    return {
        "context": context,
        "video": video_item,
        "audio": audio_item,
    }


def _run_bilibili_trylook_download(
    task_store: TaskStore,
    task_id: str,
    safe_url: str,
    format_id: str,
    task_dir: Path,
) -> None:
    """Download Bilibili public try_look DASH streams and merge them with FFmpeg."""

    try:
        streams = _select_bilibili_trylook_streams(safe_url, format_id)
        ffmpeg_location = _ffmpeg_location()
        if not ffmpeg_location:
            raise VideoServiceError(
                "FFmpeg \u672a\u5b89\u88c5\uff0c\u65e0\u6cd5\u5408\u5e76 B \u7ad9\u97f3\u89c6\u9891\uff0c"
                "\u8bf7\u5b89\u88c5 FFmpeg \u540e\u91cd\u8bd5"
            )

        context = streams["context"]
        headers = _bilibili_media_headers(context["webpage_url"])
        video_path = task_dir / "bilibili-video.m4s"
        audio_path = task_dir / "bilibili-audio.m4s"
        output_path = task_dir / ("%s-%s.mp4" % (_safe_filename(context["title"]), context["bvid"]))

        task_store.update(
            task_id,
            status="running",
            progress=5.0,
            message="\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u89c6\u9891\u6d41",
        )
        _download_bilibili_stream(
            streams["video"],
            video_path,
            headers,
            lambda progress: task_store.update(
                task_id,
                status="running",
                progress=5.0 + progress * 0.55,
                message="\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u89c6\u9891\u6d41",
            ),
        )
        task_store.update(
            task_id,
            status="running",
            progress=62.0,
            message="\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u97f3\u9891\u6d41",
        )
        _download_bilibili_stream(
            streams["audio"],
            audio_path,
            headers,
            lambda progress: task_store.update(
                task_id,
                status="running",
                progress=62.0 + progress * 0.25,
                message="\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u97f3\u9891\u6d41",
            ),
        )

        task_store.update(
            task_id,
            status="processing",
            progress=92.0,
            message="\u6b63\u5728\u5408\u5e76 B \u7ad9\u97f3\u89c6\u9891",
        )
        _merge_bilibili_streams(ffmpeg_location, video_path, audio_path, output_path)
        task_store.update(
            task_id,
            status="completed",
            progress=100.0,
            title=context["title"],
            file_path=str(output_path),
            message="\u4e0b\u8f7d\u5b8c\u6210",
        )
    except Exception as exc:
        task_store.update(
            task_id,
            status="failed",
            progress=100.0,
            error=_friendly_error(
                exc if isinstance(exc, Exception) else Exception(str(exc)), safe_url
            ),
            message="\u4e0b\u8f7d\u5931\u8d25",
        )


def _bilibili_media_headers(webpage_url: str) -> Dict[str, str]:
    """Return headers required by Bilibili media CDN URLs."""

    headers = {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": webpage_url,
        "Origin": "https://www.bilibili.com",
    }
    return headers


def _bilibili_stream_urls(item: Dict) -> List[str]:
    """Return primary and backup URLs for one Bilibili DASH stream."""

    urls = []
    for key in ("baseUrl", "base_url"):
        if item.get(key):
            urls.append(item[key])
    for key in ("backupUrl", "backup_url"):
        urls.extend(item.get(key) or [])
    return list(dict.fromkeys(urls))


def _download_bilibili_stream(item: Dict, target: Path, headers: Dict[str, str], on_progress) -> None:
    """Download one Bilibili DASH stream to disk."""

    last_error: Optional[Exception] = None
    for media_url in _bilibili_stream_urls(item):
        try:
            request = Request(media_url, headers=headers)
            if _is_secure_bilibili_url(media_url):
                cookie_header = _site_cookie_header(media_url)
                if cookie_header:
                    # Keep credentials off normal headers so redirects cannot forward them.
                    request.add_unredirected_header("Cookie", cookie_header)
            _write_media_ranges(request, target, on_progress)
            return
        except Exception as exc:
            last_error = exc
            if target.exists():
                target.unlink()
    if last_error is None:
        raise VideoServiceError(
            "Bilibili \u6ca1\u6709\u8fd4\u56de\u53ef\u7528\u7684 CDN \u5730\u5740"
        )
    raise VideoServiceError(
        "Bilibili media download failed: %s" % last_error
    ) from last_error


def _write_media_ranges(
    request: Request, target: Path, on_progress, require_video: bool = False
) -> None:
    """Fetch consecutive bounded ranges and verify the CDN's offsets and total size."""

    offset = 0
    total = None
    with target.open("wb") as output:
        while total is None or offset < total:
            end = offset + MEDIA_CHUNK_SIZE - 1
            if total is not None:
                end = min(end, total - 1)
            request.add_header("Range", f"bytes={offset}-{end}")
            try:
                response = urlopen(request, timeout=30)
            except HTTPError:
                raise
            except (URLError, TimeoutError, ConnectionError):
                # Retry a transient connection failure at the current byte offset.
                response = urlopen(request, timeout=30)
            with response:
                header = response.headers.get("Content-Range")
                content_type = (response.headers.get("Content-Type") or "").lower()
                if content_type.startswith(("text/", "application/json")):
                    raise VideoServiceError("视频源返回了无效数据")
                if header or getattr(response, "status", 200) == 206:
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", header or "", re.I)
                    if not match:
                        raise VideoServiceError("视频源返回了无效的分段信息")
                    start, last, size = map(int, match.groups())
                    if start != offset or not start <= last <= end or last >= size:
                        raise VideoServiceError("视频分段位置不匹配")
                    if total is not None and size != total:
                        raise VideoServiceError("视频大小已变化，请重新解析")
                    total = size
                    expected = last + 1
                elif offset == 0:
                    # Some CDNs ignore Range and return the whole file with status 200.
                    total = _safe_int(response.headers.get("Content-Length"))
                    expected = total
                else:
                    raise VideoServiceError("视频分段传输已中断")

                while chunk := response.read(512 * 1024):
                    if require_video and not offset and not content_type.startswith("video/"):
                        if b"ftyp" not in chunk[:64]:
                            raise VideoServiceError("视频源没有返回有效的 MP4 文件")
                    output.write(chunk)
                    offset += len(chunk)
                    if total:
                        on_progress(min(100.0, offset / total * 100.0))
                if not offset or (expected is not None and offset != expected):
                    raise VideoServiceError("视频传输不完整，请重试")
                if total is None:
                    break
    on_progress(100.0)


def _merge_bilibili_streams(
    ffmpeg_location: str, video_path: Path, audio_path: Path, output_path: Path
) -> None:
    """Merge Bilibili video and audio streams into one MP4 file."""

    command = [
        ffmpeg_location,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    result = subprocess.run(command, text=True, capture_output=True, timeout=300)
    if result.returncode != 0:
        raise VideoServiceError(
            result.stderr.strip()
            or "Bilibili \u97f3\u89c6\u9891\u5408\u5e76\u5931\u8d25"
        )


def _safe_filename(value: str) -> str:
    """Return a Windows-safe compact filename."""

    cleaned = re.sub(r"[\\/:*?\"<>|]+", "_", value).strip(" ._")
    return (cleaned or "bilibili-video")[:120]


def _resolution_text(item: Dict) -> Optional[str]:
    """Build a readable resolution string from height and width fields."""

    height = item.get("height")
    width = item.get("width")
    if height and width:
        return "%sx%s" % (width, height)
    if height:
        return "%sp" % height
    return None




def _display_format_id(item: Dict) -> Optional[str]:
    """Return the format id when it is useful for users to see."""

    format_id = item.get("format_id")
    if _is_bilibili_trylook_format(format_id):
        return None
    return format_id


def _format_label(item: Dict, resolution: Optional[str], filesize: Optional[int]) -> str:
    """Build the format label shown in the React select control."""

    parts = [
        _display_format_id(item),
        _quality_tier(item),
        resolution,
        item.get("ext"),
        _codec_text(item),
        _format_filesize(filesize),
    ]
    return " / ".join([str(part) for part in parts if part])


def _codec_text(item: Dict) -> Optional[str]:
    """Summarize whether a format contains video, audio, or both."""

    if not item.get("acodec") and _has_video(item):
        return "视频"
    has_video = _has_video(item)
    has_audio = _has_audio(item)
    if has_video and has_audio:
        return "视频+音频"
    if has_video:
        return "仅视频"
    if has_audio:
        return "仅音频"
    return None


def _format_duration(seconds: Optional[int]) -> Optional[str]:
    """Format a duration in seconds as HH:MM:SS or MM:SS."""

    if seconds is None:
        return None
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return "%02d:%02d:%02d" % (hours, minutes, secs)
    return "%02d:%02d" % (minutes, secs)


def _parse_duration_text(value: Optional[str]) -> Optional[int]:
    """Parse a yt-dlp duration string such as 04:59 or 01:02:03."""

    if not value:
        return None

    try:
        parts = [int(part) for part in str(value).split(":")]
    except ValueError:
        return None

    if len(parts) == 2:
        minutes, seconds = parts
        return minutes * 60 + seconds
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return hours * 3600 + minutes * 60 + seconds
    return None


def _max_end_time(items: Iterable[Dict]) -> Optional[int]:
    """Return the largest end_time found in heatmap or chapter metadata."""

    end_times = [
        float(item["end_time"])
        for item in items
        if isinstance(item, dict) and item.get("end_time") is not None
    ]
    if not end_times:
        return None
    return int(round(max(end_times)))


def _format_filesize(size: Optional[int]) -> Optional[str]:
    """Format bytes as a compact file size string."""

    if not size:
        return None
    units = ["B", "KB", "MB", "GB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return "%.1f%s" % (value, unit)
        value /= 1024
    return None


def _format_speed(speed: Optional[float]) -> str:
    """Format yt-dlp speed for progress messages."""

    if not speed:
        return ""
    return "，速度 %s/s" % _format_filesize(int(speed))




def _default_download_format_selector(ctx):
    """Yield the best compatible video+audio format for yt-dlp downloads."""

    formats = [
        item
        for item in ctx.get("formats") or []
        if item.get("format_id") and item.get("ext") not in {"mhtml", "storyboard"}
    ]
    audio_formats = [item for item in formats if _has_audio(item) and not _has_video(item)]
    candidates = []

    for item in formats:
        if _has_video(item) and not _has_audio(item):
            audio_item = _best_compatible_audio_format(item, audio_formats)
            if audio_item:
                candidates.append(_merged_download_format(item, audio_item))
            elif not any(_has_video(fmt) and _has_audio(fmt) for fmt in formats):
                candidates.append(dict(item))
        elif _has_video(item) and _has_audio(item):
            candidates.append(dict(item))

    candidates = sorted(candidates, key=_format_sort_key, reverse=True)
    if candidates:
        yield candidates[0]


def _best_compatible_audio_format(video_item: Dict, audio_formats: List[Dict]) -> Optional[Dict]:
    """Pick an audio-only format that is suitable for the selected video container."""

    video_ext = (video_item.get("ext") or "").lower()
    preferred_exts = {"m4a", "mp4"} if video_ext in {"mp4", "m4v"} else set()
    if video_ext == "webm":
        preferred_exts = {"webm"}
    compatible_audio = [
        item for item in audio_formats if not preferred_exts or item.get("ext") in preferred_exts
    ]
    return _best_audio_format(compatible_audio or audio_formats)


def _merged_download_format(video_item: Dict, audio_item: Dict) -> Dict:
    """Build the minimum merged-format dictionary required by yt-dlp."""

    merged_item = dict(video_item)
    merged_item.update(
        {
            "format_id": "%s+%s" % (video_item.get("format_id"), audio_item.get("format_id")),
            "ext": video_item.get("ext") or "mp4",
            "acodec": audio_item.get("acodec"),
            "requested_formats": [video_item, audio_item],
            "protocol": "%s+%s" % (video_item.get("protocol"), audio_item.get("protocol")),
            "filesize": _combined_filesize(video_item, audio_item, "filesize"),
            "filesize_approx": _combined_filesize(video_item, audio_item, "filesize_approx"),
            "tbr": (video_item.get("tbr") or 0) + (audio_item.get("tbr") or 0),
        }
    )
    return merged_item


def _pick_downloaded_file(
    folder: Path, final_paths: Optional[List[str]] = None
) -> Optional[Path]:
    """Prefer the post-merge path, even when a real filename ends in '.final' or '.fhd'."""

    root = folder.resolve()
    paths = map(Path, final_paths) if final_paths else folder.iterdir()
    files = []
    for path in paths:
        if path.resolve().parent != root or not path.is_file() or path.is_symlink():
            continue
        if path.suffix.lower()[1:] not in VIDEO_EXTENSIONS or not path.stat().st_size:
            continue
        # Older extractors may only leave an intermediate track and no final hook.
        if not final_paths and re.search(r"\.(?:f[\w-]+|temp|part)$", path.stem):
            continue
        files.append(path)
    return max(files, key=lambda path: path.stat().st_size, default=None)


def _friendly_error(exc: Exception, video_url: Optional[str] = None) -> str:
    """Convert low-level yt-dlp errors into a concise user-facing message."""

    text = str(exc)
    lowered = text.lower()
    try:
        source_host = (urlparse(video_url or "").hostname or "").lower()
    except ValueError:
        return "请输入有效的视频链接"
    is_bilibili_error = "bilibili" in lowered or _is_bilibili_host(source_host)
    if isinstance(exc, VideoServiceError) and text.startswith("嵌入字幕"):
        return text
    if "ffmpeg" in text.lower():
        return "当前下载可能需要 FFmpeg 合并音视频，请安装 FFmpeg 后重试"
    if re.search(r"\bHTTP Error 412\b", text, re.IGNORECASE) and is_bilibili_error:
        return "B\u7ad9\u63a5\u53e3\u8fd4\u56de 412 \u98ce\u63a7\u62e6\u622a\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u6216\u68c0\u67e5\u4ee3\u7406/IP \u72b6\u6001"
    if is_bilibili_error and "unexpected_eof_while_reading" in lowered:
        return (
            "B\u7ad9\u8fde\u63a5\u7684 TLS \u8fde\u63a5\u88ab\u63d0\u524d\u5173\u95ed\uff0c"
            "\u8bf7\u68c0\u67e5\u4ee3\u7406\u6216\u7f51\u7edc\u540e\u91cd\u8bd5"
        )
    if "requested format is not available" in text.lower():
        return "该视频当前没有匹配到可下载格式，请更新 yt-dlp 或选择解析出的其他格式后重试"
    if "drm protected" in lowered or "drm-protected" in lowered:
        return "该视频受 DRM 保护，无法下载"
    if "unsupported url" in text.lower():
        return "该链接暂不被 yt-dlp 支持，请确认平台或链接格式"
    if "not a bot" in text.lower() or "sign in to confirm" in text.lower():
        return "YouTube 当前触发了登录/机器人校验，需要人工确认后启用浏览器 Cookie 或 Cookie 文件方案"
    if "private" in lowered or "login" in lowered or "log in" in lowered:
        return "平台要求登录或限制了访问，请换用可公开观看的视频链接"
    if "ip address is blocked" in lowered or "tls fingerprint" in lowered:
        return "平台限制了当前网络的访问，请稍后重试或更换公开视频"
    if "geo-restricted" in lowered or "no longer exists" in lowered:
        return "视频已下架或当前地区不可用，请检查原链接"
    if "all douyin cdn" in lowered:
        return "抖音视频源暂时无法完整下载，请稍后重新解析"
    if "timed out" in lowered or isinstance(exc, TimeoutError):
        return "连接视频平台超时，请稍后重试"
    if "http error 403" in lowered or "http error 401" in lowered:
        return "平台拒绝访问该资源，请检查视频权限或重新解析"
    if "http error 404" in lowered:
        return "未找到视频资源，请检查原链接"
    if isinstance(exc, OSError):
        return "无法读取或保存视频，请检查网络连接和可用磁盘空间"
    if lowered.startswith("error:"):
        return "平台暂时无法提供该视频，请检查链接或稍后重试"
    return text[:300] or "视频处理失败"




















