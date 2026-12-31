"""Tests for yt-dlp service integration without network access."""

import json
import ssl
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler

import pytest

from app.services import video_service
from app.services.task_store import TaskStore
from app.services.video_service import VideoService, VideoServiceError, validate_public_video_url


class FakeYoutubeDL:
    """Small yt-dlp stand-in used to test service behavior."""

    def __init__(self, options):
        """Store yt-dlp options for assertions and fake downloads."""

        self.options = options
        FakeYoutubeDL.last_options = options

    def __enter__(self):
        """Return the fake downloader for context-manager usage."""

        return self

    def __exit__(self, exc_type, exc, traceback):
        """Keep context-manager teardown as a no-op."""

        return False

    @staticmethod
    def sanitize_info(info):
        """Return fake metadata unchanged."""

        return info

    def extract_info(self, url, download=False):
        """Return metadata or create a fake downloaded media file."""

        if download:
            folder = Path(self.options["outtmpl"]).parent
            target = folder / "Demo_Video-abc123.mp4"
            target.write_bytes(b"video-content")
            for hook in self.options["progress_hooks"]:
                hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100})
                hook({"status": "finished", "filename": str(target)})
            return {"id": "abc123", "title": "Demo Video"}

        return {
            "id": "abc123",
            "title": "Demo Video",
            "description": "Demo description for the result panel.",
            "extractor_key": "Example",
            "webpage_url": url,
            "duration": 125,
            "thumbnail": "https://cdn.example.com/thumb.jpg",
            "uploader": "Demo Uploader",
            "view_count": 12345,
            "formats": [
                {
                    "format_id": "18",
                    "ext": "mp4",
                    "height": 360,
                    "width": 640,
                    "fps": 30,
                    "filesize": 1024,
                    "vcodec": "h264",
                    "acodec": "aac",
                },
                {
                    "format_id": "399",
                    "ext": "mp4",
                    "height": 1080,
                    "width": 1920,
                    "fps": 30,
                    "tbr": 9999,
                    "filesize": 4096,
                    "vcodec": "av01.0.08M.08",
                    "acodec": "none",
                },
                {
                    "format_id": "137",
                    "ext": "mp4",
                    "height": 1080,
                    "width": 1920,
                    "fps": 30,
                    "tbr": 4500,
                    "filesize": 2048,
                    "vcodec": "h264",
                    "acodec": "none",
                },
                {
                    "format_id": "140",
                    "ext": "m4a",
                    "abr": 128,
                    "tbr": 128,
                    "filesize": 512,
                    "vcodec": "none",
                    "acodec": "aac",
                },
            ],
        }


def test_validate_public_video_url_rejects_local_addresses():
    """URL validation should block local addresses for SSRF safety."""

    with pytest.raises(VideoServiceError):
        validate_public_video_url("http://127.0.0.1/video")

    with pytest.raises(VideoServiceError):
        validate_public_video_url("ftp://example.com/video")


def test_analyze_url_normalizes_metadata(monkeypatch, tmp_path):
    """VideoService should convert yt-dlp metadata into frontend-friendly output."""

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    info = service.analyze_url("https://example.com/watch?v=abc123")

    assert info.title == "Demo Video"
    assert info.platform == "Example"
    assert info.description == "Demo description for the result panel."
    assert info.uploader == "Demo Uploader"
    assert info.view_count == 12345
    assert info.view_count_text == "1.2万次观看"
    assert info.duration_text == "02:05"
    assert info.best_format_id == "137+140"
    assert info.max_height == 1080
    assert info.formats[0].format_id == "137+140"
    assert info.formats[0].height == 1080
    assert "1080" in info.formats[0].label
    assert "\u89c6\u9891+\u97f3\u9891" in info.formats[0].label
    assert info.formats[0].acodec == "aac"
    assert FakeYoutubeDL.last_options["ignore_no_formats_error"] is True
    assert "format" not in FakeYoutubeDL.last_options


def test_analyze_url_falls_back_to_heatmap_duration(monkeypatch, tmp_path):
    """VideoService should recover duration when yt-dlp omits the duration field."""

    class HeatmapYoutubeDL(FakeYoutubeDL):
        """Fake extractor that only exposes heatmap timing metadata."""

        def extract_info(self, url, download=False):
            """Return metadata without duration or formats."""

            payload = super().extract_info(url, download=download)
            if not download:
                payload["duration"] = None
                payload["formats"] = []
                payload["heatmap"] = [{"end_time": 298.6}]
            return payload

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", HeatmapYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    info = service.analyze_url("https://example.com/watch?v=abc123")

    assert info.duration == 299
    assert info.duration_text == "04:59"
    assert info.formats == []





def test_fetch_thumbnail_uses_bilibili_referer(monkeypatch, tmp_path):
    """VideoService should proxy Bilibili thumbnails with the required referer."""

    class FakeThumbnailResponse:
        """Small context manager returning a fake image response."""

        def __init__(self):
            """Create deterministic headers and one image chunk."""

            self.headers = {"Content-Type": "image/jpeg", "Content-Length": "4"}
            self.chunks = [b"demo", b""]

        def __enter__(self):
            """Return the fake response for context-manager usage."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return response bytes in chunks like urllib responses do."""

            return self.chunks.pop(0)

    captured = {}

    def fake_urlopen(request, timeout):
        """Capture the outgoing request and return a fake image."""

        captured["request"] = request
        captured["timeout"] = timeout
        return FakeThumbnailResponse()

    monkeypatch.setattr("app.services.video_service.urlopen", fake_urlopen)
    service = VideoService(tmp_path, TaskStore())

    content, media_type = service.fetch_thumbnail(
        "https://i0.hdslb.com/bfs/archive/demo.jpg"
    )

    assert content == b"demo"
    assert media_type == "image/jpeg"
    assert captured["timeout"] == 8
    assert captured["request"].get_header("Referer") == "https://www.bilibili.com"



def test_analyze_url_adds_bilibili_trylook_1080p(monkeypatch, tmp_path):
    """VideoService should add public Bilibili try_look 1080P DASH formats."""

    class BilibiliYoutubeDL(FakeYoutubeDL):
        """Fake extractor returning a Bilibili webpage URL."""

        def extract_info(self, url, download=False):
            """Return low-quality metadata before the try_look enhancement."""

            payload = super().extract_info(url, download=download)
            if not download:
                payload["extractor_key"] = "BiliBili"
                payload["webpage_url"] = "https://www.bilibili.com/video/BV1demo/"
                payload["formats"] = [payload["formats"][0], payload["formats"][-1]]
            return payload

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", BilibiliYoutubeDL)
    monkeypatch.setattr(
        "app.services.video_service._fetch_bilibili_video_context",
        lambda url, info=None: {
            "bvid": "BV1demo",
            "aid": 1,
            "cid": 2,
            "title": "Demo",
            "webpage_url": "https://www.bilibili.com/video/BV1demo/",
        },
    )
    monkeypatch.setattr(
        "app.services.video_service._fetch_bilibili_trylook_playurl",
        lambda context: {
            "timelength": 120000,
            "dash": {
                "video": [
                    {
                        "id": 80,
                        "baseUrl": "https://example.com/video.m4s",
                        "width": 1920,
                        "height": 1080,
                        "bandwidth": 1600000,
                        "codecs": "avc1.640032",
                        "frameRate": "30.000",
                    }
                ],
                "audio": [
                    {
                        "id": 30280,
                        "baseUrl": "https://example.com/audio.m4s",
                        "bandwidth": 192000,
                        "codecs": "mp4a.40.2",
                    }
                ],
            },
        },
    )
    service = VideoService(tmp_path, TaskStore())

    info = service.analyze_url("https://www.bilibili.com/video/BV1demo/")

    assert info.best_format_id == "bili_trylook:80:h264:30280"
    assert info.max_height == 1080
    assert info.formats[0].height == 1080
    assert "1080P" in info.formats[0].label


def test_runtime_options_adds_bilibili_browser_headers(monkeypatch, tmp_path):
    """VideoService should send browser-like headers for Bilibili requests."""

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://www.bilibili.com/video/BV1yU546xEqg/")

    headers = FakeYoutubeDL.last_options["http_headers"]
    assert headers["User-Agent"].startswith("Mozilla/5.0")
    assert headers["Referer"] == "https://www.bilibili.com"
    assert headers["Origin"] == "https://www.bilibili.com"


def test_bilibili_base_media_headers_do_not_contain_cookie(monkeypatch):
    """Bilibili media base headers should not carry credentials across redirects."""

    monkeypatch.setenv("YT_DLP_BILIBILI_COOKIE", "SESSDATA=demo")

    headers = video_service._bilibili_media_headers(
        "https://www.bilibili.com/video/BV1demo/"
    )

    assert "Cookie" not in headers
    assert headers["Referer"] == "https://www.bilibili.com/video/BV1demo/"


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("bilibili.com", True),
        ("api.bilibili.com", True),
        ("upos.bilivideo.com", True),
        ("evilbilibili.com", False),
        ("notbilibili.com", False),
    ],
)
def test_bilibili_host_requires_a_domain_boundary(host, expected):
    """Only Bilibili's actual domains and subdomains are trusted for cookies."""

    assert video_service._is_bilibili_host(host) is expected


@pytest.mark.parametrize(
    ("url", "cookie_name", "cookie_value"),
    [
        (
            "http://www.bilibili.com/video/BV1demo/",
            "YT_DLP_BILIBILI_COOKIE",
            "SESSDATA=bili-demo",
        ),
        (
            "http://upos.bilivideo.com/video.m4s",
            "YT_DLP_BILIBILI_COOKIE",
            "SESSDATA=bili-demo",
        ),
        (
            "http://www.douyin.com/video/123",
            "YT_DLP_DOUYIN_COOKIE",
            "sessionid=douyin-demo",
        ),
    ],
)
def test_site_headers_never_send_cookies_over_http(
    monkeypatch,
    url,
    cookie_name,
    cookie_value,
):
    """Platform cookies should only be sent to matching HTTPS sites."""

    monkeypatch.setenv(cookie_name, cookie_value)

    assert "Cookie" not in video_service._site_http_headers(url)


def test_runtime_options_do_not_load_cookie_sources_for_http(monkeypatch, tmp_path):
    """yt-dlp must not send cookies from files or browsers over plaintext HTTP."""

    monkeypatch.setenv("YT_DLP_BILIBILI_COOKIES_FILE", str(tmp_path / "bili.txt"))
    monkeypatch.setenv("YT_DLP_COOKIES_FILE", str(tmp_path / "global.txt"))
    monkeypatch.setenv("YT_DLP_COOKIES_FROM_BROWSER", "chrome:Default")

    options = video_service._runtime_options(
        "http://www.bilibili.com/video/BV1demo/"
    )

    assert "cookiefile" not in options
    assert "cookiesfrombrowser" not in options


def test_bilibili_api_cookie_is_unredirected_and_target_scoped(monkeypatch):
    """API cookies must match the destination host and not follow redirects."""

    class FakeJsonResponse:
        """Return a minimal valid API response."""

        def __enter__(self):
            """Return the response for the context manager."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Leave response teardown to the test runtime."""

            return False

        def read(self, size=-1):
            """Return JSON bytes understood by the API reader."""

            return b"{}"

    requests = []

    def capture_urlopen(request, timeout):
        """Record each outgoing API request and return a small response."""

        requests.append(request)
        return FakeJsonResponse()

    monkeypatch.setattr("app.services.video_service.urlopen", capture_urlopen)
    headers = {"Cookie": "SESSDATA=demo", "User-Agent": "test"}

    video_service._read_json_url("https://api.bilibili.com/example", headers)
    video_service._read_json_url("https://notbilibili.com/example", headers)

    assert requests[0].unredirected_hdrs.get("Cookie") == "SESSDATA=demo"
    assert "Cookie" not in requests[0].headers
    assert "Cookie" not in requests[1].headers
    assert "Cookie" not in requests[1].unredirected_hdrs
    redirected = HTTPRedirectHandler().redirect_request(
        requests[0], None, 302, "Found", {}, "https://evil.example.com/example"
    )
    assert redirected is not None
    assert "Cookie" not in redirected.headers
    assert "Cookie" not in redirected.unredirected_hdrs


def test_bilibili_media_cookie_is_unredirected_and_host_scoped(monkeypatch, tmp_path):
    """Bilibili cookies should reach HTTPS Bilibili media without crossing redirects."""

    class FakeMediaResponse:
        """Provide one complete media payload to the real stream downloader."""

        headers = {"Content-Length": "5"}

        def __init__(self):
            """Prepare one media chunk followed by EOF."""

            self.chunks = [b"media", b""]

        def __enter__(self):
            """Return the response for the context manager."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Leave response teardown to the test runtime."""

            return False

        def read(self, size=-1):
            """Return the next fake media chunk."""

            return self.chunks.pop(0)

    monkeypatch.setenv("YT_DLP_BILIBILI_COOKIE", "SESSDATA=demo")
    requests = []

    def fake_urlopen(request, timeout):
        """Capture the exact request and return a complete stream."""

        requests.append(request)
        return FakeMediaResponse()

    monkeypatch.setattr("app.services.video_service.urlopen", fake_urlopen)
    progress = []

    video_service._download_bilibili_stream(
        {"baseUrl": "https://upos-sz-mirror.bilivideo.com/video.m4s"},
        tmp_path / "video.m4s",
        video_service._bilibili_media_headers(
            "https://www.bilibili.com/video/BV1demo/"
        ),
        progress.append,
    )

    request = requests[0]
    assert "Cookie" not in request.headers
    assert request.unredirected_hdrs.get("Cookie") == "SESSDATA=demo"
    redirected = HTTPRedirectHandler().redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://evil.example.com/video.m4s",
    )
    assert redirected.get_header("Cookie") is None
    assert "Cookie" not in redirected.unredirected_hdrs
    assert progress[-1] == 100.0


@pytest.mark.parametrize(
    "media_url",
    [
        "http://upos-sz-mirror.bilivideo.com/video.m4s",
        "https://notbilibili.com/video.m4s",
        "https://evil.example.com/video.m4s",
    ],
)
def test_bilibili_media_cookie_is_not_sent_to_untrusted_targets(
    monkeypatch,
    tmp_path,
    media_url,
):
    """Bilibili credentials should stay off HTTP and unrelated CDN hosts."""

    class FakeMediaResponse:
        """Provide one complete media payload to the stream downloader."""

        headers = {"Content-Length": "5"}

        def __init__(self):
            """Prepare one media chunk followed by EOF."""

            self.chunks = [b"media", b""]

        def __enter__(self):
            """Return the response for the context manager."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Leave response teardown to the test runtime."""

            return False

        def read(self, size=-1):
            """Return the next fake media chunk."""

            return self.chunks.pop(0)

    requests = []

    def fake_urlopen(request, timeout):
        """Capture the outbound request and return a fake response."""

        requests.append(request)
        return FakeMediaResponse()

    monkeypatch.setenv("YT_DLP_BILIBILI_COOKIE", "SESSDATA=demo")
    monkeypatch.setattr("app.services.video_service.urlopen", fake_urlopen)

    video_service._download_bilibili_stream(
        {"baseUrl": media_url},
        tmp_path / "video.m4s",
        video_service._bilibili_media_headers(
            "https://www.bilibili.com/video/BV1demo/"
        ),
        lambda progress: None,
    )

    assert "Cookie" not in requests[0].headers
    assert "Cookie" not in requests[0].unredirected_hdrs


def test_bilibili_video_context_rejects_non_bilibili_url(monkeypatch):
    """Bilibili try_look requests should never reuse cookies from another platform."""

    requests = []

    def capture_urlopen(request, timeout):
        """Record a request if invalid cross-platform routing occurs."""

        requests.append(request)
        raise AssertionError("Bilibili API should not be called for a Douyin URL")

    monkeypatch.setenv("YT_DLP_DOUYIN_COOKIE", "sessionid=douyin-demo")
    monkeypatch.setattr("app.services.video_service.urlopen", capture_urlopen)

    with pytest.raises(VideoServiceError, match="Bilibili"):
        video_service._fetch_bilibili_video_context(
            "https://www.douyin.com/video/BV1demo"
        )

    assert requests == []


def test_bilibili_stream_failure_preserves_http_412(monkeypatch, tmp_path):
    """Bilibili CDN errors should retain their HTTP status for useful diagnosis."""

    def reject_download(request, timeout):
        """Simulate the Bilibili CDN's 412 risk-control response."""

        raise HTTPError(request.full_url, 412, "Precondition Failed", None, None)

    monkeypatch.setattr("app.services.video_service.urlopen", reject_download)

    with pytest.raises(VideoServiceError, match="Bilibili.*412") as error:
        video_service._download_bilibili_stream(
            {"baseUrl": "https://media.example.com/video.m4s"},
            tmp_path / "video.m4s",
            {},
            lambda progress: None,
        )

    assert video_service._friendly_error(error.value) == (
        "B\u7ad9\u63a5\u53e3\u8fd4\u56de 412 \u98ce\u63a7\u62e6\u622a\uff0c"
        "\u8bf7\u7a0d\u540e\u91cd\u8bd5\u6216\u68c0\u67e5\u4ee3\u7406/IP \u72b6\u6001"
    )


def test_bilibili_api_412_is_wrapped_with_platform_context(monkeypatch):
    """Bilibili API 412 responses should be recognized as Bilibili risk control."""

    def reject_request(request, timeout):
        """Simulate the details API rejecting a Bilibili request with HTTP 412."""

        raise HTTPError(request.full_url, 412, "Precondition Failed", None, None)

    monkeypatch.setattr("app.services.video_service.urlopen", reject_request)

    with pytest.raises(VideoServiceError, match="Bilibili.*412") as error:
        video_service._read_json_url("https://api.bilibili.com/x/web-interface/view", {})

    assert "412" in video_service._friendly_error(error.value)
    assert "\u98ce\u63a7\u62e6\u622a" in video_service._friendly_error(error.value)


def test_friendly_error_explains_bilibili_tls_eof():
    """Bilibili TLS EOF errors should direct the user to the proxy/network cause."""

    error = RuntimeError(
        "ERROR: [BiliBili] Unable to download webpage: [SSL: "
        "UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol"
    )

    assert video_service._friendly_error(error) == (
        "B\u7ad9\u8fde\u63a5\u7684 TLS \u8fde\u63a5\u88ab\u63d0\u524d\u5173\u95ed\uff0c"
        "\u8bf7\u68c0\u67e5\u4ee3\u7406\u6216\u7f51\u7edc\u540e\u91cd\u8bd5"
    )


def test_friendly_error_only_maps_actual_bilibili_412():
    """HTTP status handling should not misclassify IDs or errors from other sites."""

    other_site_412 = RuntimeError("HTTP Error 412: Precondition Failed")
    bilibili_403_with_412_in_id = RuntimeError(
        "ERROR: [BiliBili] BV1412DEMO: HTTP Error 403: Forbidden"
    )

    assert video_service._friendly_error(
        other_site_412,
        "https://example.com/watch/412",
    ) == "HTTP Error 412: Precondition Failed"
    assert not video_service._friendly_error(
        bilibili_403_with_412_in_id,
        "https://www.bilibili.com/video/BV1412DEMO/",
    ).startswith("B站接口返回 412")


def test_bilibili_api_response_read_wraps_tls_eof(monkeypatch):
    """TLS errors while reading an API body should keep Bilibili context."""

    class FakeResponse:
        """Raise the TLS error from the response body instead of connection setup."""

        def __enter__(self):
            """Return the response for the context manager."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Leave response teardown to the test runtime."""

            return False

        def read(self, size=-1):
            """Simulate an interrupted TLS response body."""

            raise ssl.SSLEOFError("UNEXPECTED_EOF_WHILE_READING")

    monkeypatch.setattr(
        "app.services.video_service.urlopen",
        lambda request, timeout: FakeResponse(),
    )

    with pytest.raises(VideoServiceError, match="Bilibili API") as error:
        video_service._read_json_url("https://api.bilibili.com/example", {})

    assert "TLS" in video_service._friendly_error(
        error.value,
        "https://www.bilibili.com/video/BV1demo/",
    )


def test_bilibili_stream_retries_after_incomplete_response(monkeypatch, tmp_path):
    """A truncated media response should be discarded before trying its backup URL."""

    class FakeMediaResponse:
        """Return a declared content size and controlled stream chunks."""

        def __init__(self, chunks):
            """Prepare a specific sequence of media chunks."""

            self.headers = {"Content-Length": "8"}
            self.chunks = list(chunks)

        def __enter__(self):
            """Return the response for the context manager."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Leave response teardown to the test runtime."""

            return False

        def read(self, size=-1):
            """Return the next chunk from this fake response."""

            return self.chunks.pop(0)

    responses = [FakeMediaResponse([b"short", b""]), FakeMediaResponse([b"complete", b""])]
    requested_urls = []
    progress = []

    def fake_urlopen(request, timeout):
        """Serve the partial primary URL then the complete backup URL."""

        requested_urls.append(request.full_url)
        return responses.pop(0)

    monkeypatch.setattr("app.services.video_service.urlopen", fake_urlopen)
    target = tmp_path / "video.m4s"

    video_service._download_bilibili_stream(
        {
            "baseUrl": "https://media.example.com/primary.m4s",
            "backupUrl": ["https://media.example.com/backup.m4s"],
        },
        target,
        {},
        progress.append,
    )

    assert len(requested_urls) == 2
    assert requested_urls[-1].endswith("backup.m4s")
    assert target.read_bytes() == b"complete"
    assert progress[-1] == 100.0


def test_bilibili_trylook_download_reports_readable_progress(monkeypatch, tmp_path):
    """Bilibili try_look tasks should publish readable Chinese progress messages."""

    store = TaskStore()
    task = store.create("https://www.bilibili.com/video/BV1demo/")
    task_dir = tmp_path / task.task_id
    task_dir.mkdir()
    messages = []
    original_update = store.update

    def capture_update(task_id, **kwargs):
        """Record task messages while keeping normal task state updates."""

        if "message" in kwargs:
            messages.append(kwargs["message"])
        return original_update(task_id, **kwargs)

    def write_stream(item, target, headers, on_progress):
        """Write a small fake media stream and report its completion."""

        target.write_bytes(b"media")
        on_progress(100.0)

    def merge_streams(ffmpeg, video_path, audio_path, output_path):
        """Write a fake merged MP4 file."""

        output_path.write_bytes(b"merged-video")

    monkeypatch.setattr(store, "update", capture_update)
    monkeypatch.setattr(
        "app.services.video_service._select_bilibili_trylook_streams",
        lambda url, format_id: {
            "context": {
                "bvid": "BV1demo",
                "title": "Demo",
                "webpage_url": "https://www.bilibili.com/video/BV1demo/",
            },
            "video": {"baseUrl": "https://media.example.com/video.m4s"},
            "audio": {"baseUrl": "https://media.example.com/audio.m4s"},
        },
    )
    monkeypatch.setattr("app.services.video_service._ffmpeg_location", lambda: "ffmpeg")
    monkeypatch.setattr("app.services.video_service._download_bilibili_stream", write_stream)
    monkeypatch.setattr("app.services.video_service._merge_bilibili_streams", merge_streams)

    video_service._run_bilibili_trylook_download(
        store,
        task.task_id,
        task.url,
        "bili_trylook:80:h264:30280",
        task_dir,
    )

    assert store.get(task.task_id).status == "completed"
    assert store.get(task.task_id).message == "\u4e0b\u8f7d\u5b8c\u6210"
    assert messages == [
        "\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u89c6\u9891\u6d41",
        "\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u89c6\u9891\u6d41",
        "\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u97f3\u9891\u6d41",
        "\u6b63\u5728\u4e0b\u8f7d B \u7ad9\u97f3\u9891\u6d41",
        "\u6b63\u5728\u5408\u5e76 B \u7ad9\u97f3\u89c6\u9891",
        "\u4e0b\u8f7d\u5b8c\u6210",
    ]



def test_runtime_options_adds_bilibili_service_cookie_header(monkeypatch, tmp_path):
    """VideoService should use server-side Bilibili cookies when configured."""

    monkeypatch.setenv("YT_DLP_BILIBILI_COOKIE", "SESSDATA=demo")
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    config = service.platform_limit_config()
    service.analyze_url("https://www.bilibili.com/video/BV1yU546xEqg/")

    assert config["bilibili_cookie_header"] is True
    assert FakeYoutubeDL.last_options["http_headers"]["Cookie"] == "SESSDATA=demo"


def test_runtime_options_adds_bilibili_service_cookie_file(monkeypatch, tmp_path):
    """VideoService should prefer a Bilibili-specific server cookie file."""

    cookie_file = tmp_path / "bilibili-cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File", encoding="utf-8")
    monkeypatch.setenv("YT_DLP_BILIBILI_COOKIES_FILE", str(cookie_file))
    monkeypatch.setenv("YT_DLP_COOKIES_FILE", str(tmp_path / "global-cookies.txt"))
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://www.bilibili.com/video/BV1yU546xEqg/")

    assert FakeYoutubeDL.last_options["cookiefile"] == str(cookie_file)


def test_runtime_options_do_not_add_bilibili_headers_to_other_sites(monkeypatch, tmp_path):
    """VideoService should keep Bilibili-only headers scoped to Bilibili domains."""

    monkeypatch.setattr("app.services.video_service.active_provider_url", lambda: None)
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://example.com/watch?v=abc123")

    assert "http_headers" not in FakeYoutubeDL.last_options
def test_runtime_options_adds_pot_provider_args(monkeypatch, tmp_path):
    """VideoService should pass bgutil PO Token Provider args to yt-dlp."""

    monkeypatch.setattr("app.services.video_service.active_provider_url", lambda: "http://127.0.0.1:4416")
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://example.com/watch?v=abc123")

    provider_args = FakeYoutubeDL.last_options["extractor_args"]["youtubepot-bgutilhttp"]
    assert provider_args["base_url"] == ["http://127.0.0.1:4416"]
    assert "youtube" not in FakeYoutubeDL.last_options["extractor_args"]


def test_runtime_options_skips_unsupported_node_for_bundled_node(monkeypatch, tmp_path):
    """YouTube extraction should prefer a bundled Node.js 22+ runtime."""

    old_node = tmp_path / "node-20.exe"
    new_node = tmp_path / "node-24.exe"
    old_node.write_bytes(b"old")
    new_node.write_bytes(b"new")

    class FakeResult:
        """Return deterministic Node.js version command results."""

        def __init__(self, stdout):
            """Store fake process output."""

            self.stdout = stdout
            self.returncode = 0

    def fake_run(command, text, capture_output, timeout):
        """Return a version matching the requested fake executable."""

        version = "v24.14.0" if command[0] == str(new_node) else "v20.19.5"
        return FakeResult(version)

    monkeypatch.setenv("YT_DLP_NODE_PATH", str(old_node))
    monkeypatch.setattr(video_service.shutil, "which", lambda name: str(old_node))
    monkeypatch.setattr(
        video_service,
        "_bundled_node_candidates",
        lambda: [new_node],
    )
    monkeypatch.setattr(video_service.subprocess, "run", fake_run)
    monkeypatch.setattr(video_service, "active_provider_url", lambda: None)
    monkeypatch.setattr(video_service.yt_dlp, "YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path / "downloads", TaskStore())

    service.analyze_url("https://www.youtube.com/watch?v=abc123")

    node_runtime = FakeYoutubeDL.last_options["js_runtimes"]["node"]
    assert node_runtime["path"] == str(new_node)


def test_runtime_options_accept_platform_limit_configuration(monkeypatch, tmp_path):
    """VideoService should pass opt-in platform-limit options to yt-dlp."""

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    monkeypatch.setenv("YT_DLP_COOKIES_FILE", str(tmp_path / "cookies.txt"))
    monkeypatch.setenv("YT_DLP_COOKIES_FROM_BROWSER", "chrome:Default")
    monkeypatch.setenv("YT_DLP_PROXY", "http://127.0.0.1:7890")
    monkeypatch.setenv("YT_DLP_YOUTUBE_PLAYER_CLIENTS", "mweb,web_safari")
    monkeypatch.setenv("YT_DLP_YOUTUBE_PO_TOKEN", "mweb.gvs+dGVzdA")
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://example.com/watch?v=abc123")

    assert FakeYoutubeDL.last_options["cookiefile"].endswith("cookies.txt")
    assert FakeYoutubeDL.last_options["cookiesfrombrowser"] == (
        "chrome",
        "Default",
        None,
        None,
    )
    assert FakeYoutubeDL.last_options["proxy"] == "http://127.0.0.1:7890"
    youtube_args = FakeYoutubeDL.last_options["extractor_args"]["youtube"]
    assert youtube_args["player_client"] == ["mweb", "web_safari"]
    assert youtube_args["po_token"] == ["mweb.gvs+dGVzdA"]


def test_runtime_options_adds_bundled_ffmpeg_location(monkeypatch, tmp_path):
    """VideoService should pass bundled FFmpeg location to yt-dlp."""

    class FakeImageioFfmpeg:
        """Fake imageio-ffmpeg module for deterministic path discovery."""

        @staticmethod
        def get_ffmpeg_exe():
            """Return the fake executable path."""

            return str(tmp_path / "ffmpeg.exe")

    ffmpeg_exe = tmp_path / "ffmpeg.exe"
    ffmpeg_exe.write_bytes(b"fake-ffmpeg")
    monkeypatch.setattr("app.services.video_service.shutil.which", lambda name: None)
    monkeypatch.setattr("app.services.video_service.imageio_ffmpeg", FakeImageioFfmpeg)
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://example.com/watch?v=abc123")

    assert service.ffmpeg_available() is True
    assert FakeYoutubeDL.last_options["ffmpeg_location"] == str(ffmpeg_exe)


def test_analyze_url_uses_douyin_api_bitrate_ladder(monkeypatch, tmp_path):
    """VideoService should expose native qualities plus a generated 360P option."""

    class DouyinErrorYoutubeDL(FakeYoutubeDL):
        """Fake extractor reproducing yt-dlp's current Douyin cookie error."""

        def extract_info(self, url, download=False):
            """Raise the known error returned by the Douyin extractor."""

            raise RuntimeError(
                "ERROR: [Douyin] 7655617444987309312: "
                "Fresh cookies (not necessarily logged in) are needed"
            )

    bitrates = []
    for index, (width, height, bitrate) in enumerate(
        ((1920, 1080, 1400000), (1280, 720, 900000), (1024, 576, 600000))
    ):
        bitrates.append(
            {
                "gear_name": "native-%s" % height,
                "bit_rate": bitrate,
                "is_h265": 0,
                "play_addr": {
                    "width": width,
                    "height": height,
                    "data_size": bitrate * 10,
                    "url_list": ["https://media.example.com/%s.mp4" % index],
                },
            }
        )

    api_payload = {
        "code": 200,
        "data": {
            "status_code": 0,
            "aweme_detail": {
                "aweme_id": "7655617444987309312",
                "desc": "Douyin multi-quality demo",
                "create_time": 1700000000,
                "author": {"nickname": "Demo Author"},
                "statistics": {"play_count": 45678},
                "video": {
                    "duration": 232000,
                    "width": 1920,
                    "height": 1080,
                    "cover": {"url_list": ["https://cdn.example.com/cover.webp"]},
                    "bit_rate": bitrates,
                },
            },
        },
    }

    class FakeApiResponse:
        """Return a deterministic multi-bitrate API response."""

        def __init__(self):
            """Expose empty headers like urllib responses."""

            self.headers = {}

        def __enter__(self):
            """Return the fake response."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return encoded API JSON."""

            return json.dumps(api_payload).encode("utf-8")

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", DouyinErrorYoutubeDL)
    monkeypatch.setattr(
        "app.services.video_service.urlopen",
        lambda request, timeout: FakeApiResponse(),
    )
    monkeypatch.setattr(
        "app.services.video_service.validate_public_video_url",
        lambda value: value,
    )
    service = VideoService(tmp_path, TaskStore())

    info = service.analyze_url("https://www.douyin.com/video/7655617444987309312")
    short_edges = {
        min(format_item.width, format_item.height)
        for format_item in info.formats
        if format_item.width and format_item.height
    }

    assert info.platform == "Douyin"
    assert info.best_format_id.startswith("douyin_api:7655617444987309312:")
    assert short_edges == {360, 576, 720, 1080}
    assert any(
        item.format_id == "douyin_transcode:7655617444987309312:360"
        for item in info.formats
    )


def test_analyze_url_passes_douyin_cookie_header_to_ytdlp(monkeypatch, tmp_path):
    """VideoService should pass configured Douyin cookies to strict Douyin pages."""

    monkeypatch.setenv("YT_DLP_DOUYIN_COOKIE", "sessionid=demo; ttwid=demo")
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    service = VideoService(tmp_path, TaskStore())

    service.analyze_url("https://www.douyin.com/video/7684198868020904805")

    headers = FakeYoutubeDL.last_options["http_headers"]
    assert headers["Cookie"] == "sessionid=demo; ttwid=demo"
    assert headers["Referer"] == "https://www.douyin.com/"


def test_douyin_share_fallback_uses_configured_cookie_header(monkeypatch, tmp_path):
    """VideoService should send configured Douyin cookies to Douyin share pages."""

    class DouyinErrorYoutubeDL(FakeYoutubeDL):
        """Fake extractor reproducing yt-dlp's current Douyin cookie error."""

        def extract_info(self, url, download=False):
            """Raise the known error returned by the Douyin extractor."""

            raise RuntimeError(
                "ERROR: [Douyin] 7684198868020904805: "
                "Fresh cookies (not necessarily logged in) are needed"
            )

    router_payload = {
        "loaderData": {
            "video_(id)/page": {
                "videoInfoRes": {
                    "item_list": [
                        {
                            "aweme_id": "7684198868020904805",
                            "desc": "Cookie fallback demo",
                            "statistics": {"play_count": 7890},
                            "video": {
                                "duration": 1000,
                                "width": 1080,
                                "height": 1920,
                                "play_addr": {
                                    "url_list": [
                                        "https://media.example.com/aweme/v1/playwm/"
                                        "?video_id=demo"
                                    ],
                                },
                            },
                        }
                    ]
                }
            }
        }
    }
    page_html = (
        "<html><script>window._ROUTER_DATA = "
        + json.dumps(router_payload)
        + "</script></html>"
    ).encode("utf-8")
    seen_headers = []

    class FakeShareResponse:
        """Return a deterministic public Douyin share page."""

        def __enter__(self):
            """Return the fake response."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return the complete fake share page."""

            return page_html

    def fake_urlopen(request, timeout):
        """Capture the outgoing share-page headers and return a fake page."""

        seen_headers.append(dict(request.header_items()))
        return FakeShareResponse()

    monkeypatch.setenv("YT_DLP_DOUYIN_METADATA_API_URL", "")
    monkeypatch.setenv("YT_DLP_DOUYIN_COOKIE", "sessionid=demo; ttwid=demo")
    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", DouyinErrorYoutubeDL)
    monkeypatch.setattr("app.services.video_service.urlopen", fake_urlopen)
    monkeypatch.setattr(
        "app.services.video_service.validate_public_video_url",
        lambda value: value,
    )
    service = VideoService(tmp_path, TaskStore())

    info = service.analyze_url("https://www.douyin.com/video/7684198868020904805")

    assert info.view_count == 7890
    assert seen_headers[0]["Cookie"] == "sessionid=demo; ttwid=demo"


def test_analyze_url_falls_back_to_douyin_share_page(monkeypatch, tmp_path):
    """VideoService should parse Douyin's public share page when its API is blocked."""

    class DouyinErrorYoutubeDL(FakeYoutubeDL):
        """Fake extractor reproducing yt-dlp's current Douyin cookie error."""

        def extract_info(self, url, download=False):
            """Raise the known error returned by the Douyin extractor."""

            raise RuntimeError(
                "ERROR: [Douyin] 7656640613539273609: "
                "Fresh cookies (not necessarily logged in) are needed"
            )

    router_payload = {
        "loaderData": {
            "video_(id)/page": {
                "videoInfoRes": {
                    "item_list": [
                        {
                            "aweme_id": "7656640613539273609",
                            "desc": "Douyin fallback demo",
                            "create_time": 1700000000,
                            "author": {"nickname": "Demo Author"},
                            "statistics": {"play_count": 12345},
                            "video": {
                                "duration": 228434,
                                "width": 1080,
                                "height": 1920,
                                "cover": {
                                    "url_list": ["https://cdn.example.com/cover.webp"]
                                },
                                "play_addr": {
                                    "url_list": [
                                        "https://media.example.com/aweme/v1/playwm/"
                                        "?video_id=demo"
                                    ],
                                    "data_size": 4096,
                                },
                            },
                        }
                    ]
                }
            }
        }
    }
    page_html = (
        "<html><script>window._ROUTER_DATA = "
        + json.dumps(router_payload)
        + "</script></html>"
    ).encode("utf-8")

    class FakeShareResponse:
        """Return a deterministic public Douyin share page."""

        def __enter__(self):
            """Return the fake response."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return the complete fake share page."""

            return page_html

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", DouyinErrorYoutubeDL)
    monkeypatch.setattr(
        "app.services.video_service.urlopen",
        lambda request, timeout: FakeShareResponse(),
    )
    monkeypatch.setattr(
        "app.services.video_service.validate_public_video_url",
        lambda value: value,
    )
    service = VideoService(tmp_path, TaskStore())

    info = service.analyze_url("https://www.douyin.com/video/7656640613539273609")

    assert info.id == "7656640613539273609"
    assert info.title == "Douyin fallback demo"
    assert info.platform == "Douyin"
    assert info.duration == 228
    assert info.uploader == "Demo Author"
    assert info.view_count == 12345
    assert info.best_format_id == "douyin_share:7656640613539273609"
    assert info.formats[0].height == 1920
    assert {
        min(format_item.width, format_item.height)
        for format_item in info.formats
        if format_item.width and format_item.height
    } == {360, 480, 720, 1080}
    assert {
        format_item.format_id
        for format_item in info.formats
        if format_item.format_id.startswith("douyin_transcode:")
    } == {
        "douyin_transcode:7656640613539273609:360",
        "douyin_transcode:7656640613539273609:480",
        "douyin_transcode:7656640613539273609:720",
    }


def test_douyin_share_failure_updates_task_without_name_error(tmp_path):
    """Invalid share downloads should preserve the original task failure."""

    store = TaskStore()
    task = store.create("https://www.douyin.com/")
    task_dir = tmp_path / task.task_id
    task_dir.mkdir()

    video_service._run_douyin_share_download(
        store,
        task.task_id,
        "douyin_share",
        task.url,
        task_dir,
    )

    failed = store.get(task.task_id)
    assert failed.status == "failed"
    assert "视频 ID" in failed.error


def test_run_download_uses_douyin_share_stream(monkeypatch, tmp_path):
    """VideoService should download a selected Douyin share-page MP4 stream."""

    class FakeMediaResponse:
        """Return a small deterministic MP4-like response."""

        def __init__(self):
            """Create response headers and media chunks."""

            self.headers = {"Content-Type": "video/mp4", "Content-Length": "13"}
            self.chunks = [b"video-content", b""]

        def __enter__(self):
            """Return the fake media response."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return media bytes in deterministic chunks."""

            return self.chunks.pop(0)

    monkeypatch.setattr(
        "app.services.video_service._fetch_douyin_share_info",
        lambda url: {
            "id": "7656640613539273609",
            "title": "Douyin fallback demo",
            "formats": [
                {
                    "format_id": "douyin_share:7656640613539273609",
                    "url_candidates": [
                        "https://media.example.com/aweme/v1/play/?video_id=demo"
                    ],
                }
            ],
        },
    )
    monkeypatch.setattr(
        "app.services.video_service.urlopen",
        lambda request, timeout: FakeMediaResponse(),
    )
    monkeypatch.setattr(
        "app.services.video_service.validate_public_video_url",
        lambda value: value,
    )
    store = TaskStore()
    task = store.create("https://www.douyin.com/video/7656640613539273609")
    service = VideoService(tmp_path, store)

    service.run_download(task.task_id, task.url, "douyin_share")
    completed = store.get(task.task_id)

    assert completed.status == "completed"
    assert completed.progress == 100.0
    assert completed.title == "Douyin fallback demo"
    assert Path(completed.file_path).read_bytes() == b"video-content"


def test_run_download_uses_embedded_id_and_retries_douyin_cdn(monkeypatch, tmp_path):
    """Douyin downloads should survive short links and a failed first CDN URL."""

    class FakeMediaResponse:
        """Return a small deterministic MP4-like response."""

        def __init__(self):
            """Create response headers and media chunks."""

            self.headers = {"Content-Type": "video/mp4", "Content-Length": "13"}
            self.chunks = [b"video-content", b""]

        def __enter__(self):
            """Return the fake media response."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return media bytes in deterministic chunks."""

            return self.chunks.pop(0)

    format_id = "douyin_api:7655617444987309312:0"
    monkeypatch.setattr(
        "app.services.video_service._fetch_douyin_api_info",
        lambda url: {
            "id": "7655617444987309312",
            "title": "Douyin CDN retry demo",
            "formats": [
                {
                    "format_id": format_id,
                    "url_candidates": [
                        "https://bad.example.com/video.mp4",
                        "https://good.example.com/video.mp4",
                    ],
                    "width": 1920,
                    "height": 1080,
                    "tbr": 1400,
                    "vcodec": "h264",
                }
            ],
        },
    )
    attempted_urls = []

    def fake_urlopen(request, timeout):
        """Fail the first CDN URL and return media from the second."""

        attempted_urls.append(request.full_url)
        if "bad.example.com" in request.full_url:
            raise OSError("simulated CDN failure")
        return FakeMediaResponse()

    monkeypatch.setattr("app.services.video_service.urlopen", fake_urlopen)
    monkeypatch.setattr(
        "app.services.video_service.validate_public_video_url",
        lambda value: value,
    )
    store = TaskStore()
    task = store.create("https://v.douyin.com/demo-short-link/")
    service = VideoService(tmp_path, store)

    service.run_download(task.task_id, task.url, format_id)
    completed = store.get(task.task_id)

    assert completed.status == "completed"
    assert completed.title == "Douyin CDN retry demo"
    assert len(attempted_urls) == 2
    assert Path(completed.file_path).read_bytes() == b"video-content"


def test_run_download_transcodes_missing_douyin_quality(monkeypatch, tmp_path):
    """Douyin generated qualities should download a source and run FFmpeg."""

    class FakeMediaResponse:
        """Return a small deterministic source media response."""

        def __init__(self):
            """Create response headers and media chunks."""

            self.headers = {"Content-Type": "video/mp4", "Content-Length": "13"}
            self.chunks = [b"video-content", b""]

        def __enter__(self):
            """Return the fake media response."""

            return self

        def __exit__(self, exc_type, exc, traceback):
            """Keep context-manager teardown as a no-op."""

            return False

        def read(self, size=-1):
            """Return source media bytes in deterministic chunks."""

            return self.chunks.pop(0)

    format_id = "douyin_transcode:7655617444987309312:360"
    monkeypatch.setattr(
        "app.services.video_service._fetch_douyin_api_info",
        lambda url: {
            "id": "7655617444987309312",
            "title": "Douyin transcode demo",
            "formats": [
                {
                    "format_id": "douyin_api:7655617444987309312:0",
                    "url_candidates": ["https://media.example.com/source.mp4"],
                    "width": 1920,
                    "height": 1080,
                    "tbr": 1400,
                    "vcodec": "h264",
                }
            ],
        },
    )
    monkeypatch.setattr(
        "app.services.video_service.urlopen",
        lambda request, timeout: FakeMediaResponse(),
    )
    monkeypatch.setattr(
        "app.services.video_service.validate_public_video_url",
        lambda value: value,
    )
    monkeypatch.setattr("app.services.video_service._ffmpeg_location", lambda: "ffmpeg")
    captured = {}

    class FakeCompletedProcess:
        """Represent a successful FFmpeg invocation."""

        returncode = 0
        stderr = ""

    def fake_run(command, text, capture_output, timeout):
        """Capture FFmpeg arguments and create its expected output file."""

        captured["command"] = command
        Path(command[-1]).write_bytes(b"transcoded-content")
        return FakeCompletedProcess()

    monkeypatch.setattr("app.services.video_service.subprocess.run", fake_run)
    store = TaskStore()
    task = store.create("https://v.douyin.com/demo-short-link/")
    service = VideoService(tmp_path, store)

    service.run_download(task.task_id, task.url, format_id)
    completed = store.get(task.task_id)

    assert completed.status == "completed"
    assert "scale=-2:360" in captured["command"]
    assert Path(completed.file_path).read_bytes() == b"transcoded-content"
    assert not list((tmp_path / task.task_id).glob("*source.mp4"))


def test_run_download_marks_task_completed(monkeypatch, tmp_path):
    """VideoService should complete a task and expose the downloaded file path."""

    monkeypatch.setattr("app.services.video_service.yt_dlp.YoutubeDL", FakeYoutubeDL)
    store = TaskStore()
    task = store.create("https://example.com/watch?v=abc123")
    service = VideoService(tmp_path, store)

    service.run_download(task.task_id, task.url)
    completed = store.get(task.task_id)

    assert completed.status == "completed"
    assert completed.progress == 100.0
    assert completed.title == "Demo Video"
    assert callable(FakeYoutubeDL.last_options["format"])
    assert completed.file_path.endswith(".mp4")
    assert Path(completed.file_path).exists()











