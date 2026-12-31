"""Regression tests for platform behavior observed during public video downloads."""

from io import BytesIO
from pathlib import Path

import pytest
from yt_dlp.utils import DownloadError

from app.services import video_service as service
from app.services.task_store import TaskStore


@pytest.mark.parametrize("source", [
    {"format_id": "mp4", "ext": "mp4"},
    {"format_id": "1080", "ext": "mp4", "height": 1080},
    {"format_id": "webm", "ext": "webm", "vcodec": "vp9", "acodec": "none"},
])
def test_direct_video_without_codec_or_audio_can_be_downloaded(source):
    """The analyzer and the automatic download must agree on the source format."""

    data = {"formats": [source]}
    info = service._build_video_info(data)
    assert info.best_format_id == source["format_id"]
    selected = list(service._default_download_format_selector(data))
    assert selected == [source]


def test_hls_audio_without_codec_is_merged_with_video():
    """HLS manifests on X and Vimeo can omit the audio codec."""

    data = {"formats": [
        {"format_id": "hls", "ext": "mp4", "vcodec": "avc1", "acodec": "none"},
        {"format_id": "lo", "ext": "mp4", "vcodec": "none", "format_note": "Audio, low"},
        {"format_id": "hi", "ext": "mp4", "vcodec": "none", "format_note": "Audio, high"},
        {"format_id": "opus", "ext": "webm", "vcodec": "none", "abr": 128},
    ]}
    info = service._build_video_info(data)
    assert info.best_format_id == "hls+hi"
    selected = next(service._default_download_format_selector(data))
    assert selected["format_id"] == info.best_format_id
    assert len(selected["requested_formats"]) == 2


def test_audio_and_storyboards_cannot_be_selected_as_video():
    """An explicitly absent video track takes precedence over the file extension."""

    data = {"formats": [
        {"format_id": "audio", "ext": "mp4", "vcodec": "none"},
        {"format_id": "board", "ext": "mhtml", "height": 200},
    ]}
    assert service._build_video_info(data).best_format_id is None
    assert not list(service._default_download_format_selector(data))


@pytest.mark.parametrize("automatic", [False, True])
def test_subtitles_are_embedded_in_the_served_video(monkeypatch, tmp_path, automatic):
    """Selectable languages are exposed and the merge step runs for both caption types."""

    key = "automatic_captions" if automatic else "subtitles"
    info = service._build_video_info({key: {"en": [{"ext": "vtt"}]}})
    assert info.has_subtitles == (not automatic)
    assert info.has_auto_subtitles == automatic
    assert not service._build_video_info({"subtitles": {"fr": [{}]}}).has_subtitles
    options = {}

    def extract(url, params, download):
        """Capture the requested post-processing configuration."""

        options.update(params)
        folder = Path(params["outtmpl"]).parent
        (folder / "test.mp4").write_bytes(b"video")
        return {"title": "test"}

    monkeypatch.setattr(service, "_extract_media_info", extract)
    monkeypatch.setattr(service, "_runtime_options", lambda url: {"ffmpeg_location": "ffmpeg"})
    store = TaskStore()
    task = store.create("https://example.org/test.mp4")
    service.VideoService(tmp_path, store).run_download(
        task.task_id, task.url, write_subtitles=not automatic, auto_subtitles=automatic
    )
    assert task.status == "completed"
    assert options["postprocessors"] == [{"key": "FFmpegEmbedSubtitle"}]
    assert options["writeautomaticsub"] == automatic
    assert options["writesubtitles"] == (not automatic)


@pytest.mark.parametrize("download", [False, True])
def test_vimeo_player_fallback_is_shared_by_analysis_and_download(monkeypatch, download):
    """Retry only a public Vimeo numeric link after the client OAuth failure."""

    calls = []

    def extract(self, url, download):
        """Simulate a failed client and an available public player."""

        calls.append((url, download))
        if len(calls) == 1:
            raise DownloadError("Failed to fetch macos OAuth token: HTTP Error 401")
        return {"id": "123"}

    monkeypatch.setattr(service.yt_dlp.YoutubeDL, "extract_info", extract)
    url = "https://vimeo.com/123"
    assert service._extract_media_info(url, {}, download)["id"] == "123"
    assert calls == [(url, download), ("https://player.vimeo.com/video/123", download)]
    calls.clear()
    with pytest.raises(DownloadError):
        service._extract_media_info("https://example.org/123", {}, download)
    assert len(calls) == 1


def test_worker_records_setup_errors(tmp_path):
    """A task directory conflict must produce a terminal, retryable state."""

    store = TaskStore()
    task = store.create("https://example.org/test.mp4")
    (tmp_path / task.task_id).write_bytes(b"conflict")
    service.VideoService(tmp_path, store).run_download(task.task_id, task.url)
    assert task.status == "failed"
    assert task.error and not task.file_path


def test_final_hook_takes_priority_over_filename_patterns(monkeypatch, tmp_path):
    """A real filename ending in .final must not be confused with a split stream."""

    def extract(url, options, download):
        """Report a merged video alongside a larger leftover track."""

        folder = Path(options["outtmpl"]).parent
        name = folder / "movie.final-movie.final.mp4"
        name.write_bytes(b"file")
        (folder / "movie.f137.mp4").write_bytes(b"leftover")
        options["post_hooks"][0](str(name))
        return {"title": "movie"}

    monkeypatch.setattr(service, "_extract_media_info", extract)
    monkeypatch.setattr(service, "_runtime_options", lambda url: {})
    store = TaskStore()
    task = store.create("https://example.org/movie.final.mp4")
    service.VideoService(tmp_path, store).run_download(task.task_id, task.url)
    assert task.status == "completed"
    assert Path(task.file_path).name == "movie.final-movie.final.mp4"
    assert service._pick_downloaded_file(tmp_path, [task.file_path]) is None


def test_download_without_a_final_video_fails(monkeypatch, tmp_path):
    """The presence of temporary tracks or subtitles is insufficient for success."""

    def extract(url, options, download):
        """Report a completed track followed by an incomplete merge."""

        folder = Path(options["outtmpl"]).parent
        for name in ["test.mp4.part", "test.f133.mp4", "test.en.vtt", "test.ytdl"]:
            (folder / name).write_bytes(b"partial")
        (folder / "test.mp4").touch()
        options["progress_hooks"][0]({"status": "finished", "filename": "test.f133.mp4"})
        return {"title": "test"}

    monkeypatch.setattr(service, "_extract_media_info", extract)
    monkeypatch.setattr(service, "_runtime_options", lambda url: {})
    store = TaskStore()
    task = store.create("https://example.org/test.mp4")
    service.VideoService(tmp_path, store).run_download(task.task_id, task.url)
    assert task.status == "failed"
    assert "完整" in task.error
    assert not task.file_path


def media_response(data, content_range=None, size=None):
    """Construct an in-memory HTTP media response for the two custom downloaders."""

    response = BytesIO(data)
    response.headers = {"Content-Length": str(size or len(data)), "Content-Type": "video/mp4"}
    if content_range:
        response.headers["Content-Range"] = content_range
    return response


def test_bilibili_uses_finite_ranges_and_reassembles_bytes(monkeypatch, tmp_path):
    """The DASH server may refuse unbounded downloads with HTTP 403."""

    monkeypatch.setattr(service, "_supported_youtube_node_path", lambda: None)
    monkeypatch.setattr(service, "active_provider_url", lambda: None)
    monkeypatch.setattr(service, "MEDIA_CHUNK_SIZE", 4)
    assert service._runtime_options("https://b23.tv/test")["http_chunk_size"] == 4
    assert "http_chunk_size" not in service._runtime_options("https://example.org")
    responses = iter([
        media_response(b"abcd", "bytes 0-3/6"),
        media_response(b"ef", "bytes 4-5/6"),
    ])
    ranges = []

    def read(request, timeout):
        """Capture each finite range before the next request updates it."""

        ranges.append(request.get_header("Range"))
        return next(responses)

    monkeypatch.setattr(service, "urlopen", read)
    target = tmp_path / "track.m4s"
    progress = []
    service._download_bilibili_stream(
        {"baseUrl": "https://example.org/track"}, target, {}, progress.append
    )
    assert ranges == ["bytes=0-3", "bytes=4-5"]
    assert target.read_bytes() == b"abcdef"
    assert progress[-1] == 100


@pytest.mark.parametrize("second", ["bytes 0-1/6", "bytes 4-5/7", "invalid", None])
def test_bilibili_never_appends_misaligned_or_repeated_data(monkeypatch, tmp_path, second):
    """Invalid offsets, changed totals and ignored follow-up ranges must fail."""

    responses = iter([
        media_response(b"abcd", "bytes 0-3/6"),
        media_response(b"ef", second),
    ])
    monkeypatch.setattr(service, "urlopen", lambda request, timeout: next(responses))
    target = tmp_path / "video.m4s"
    with pytest.raises(service.VideoServiceError):
        service._download_bilibili_stream(
            {"baseUrl": "https://example.org/video"}, target, {}, lambda value: None
        )
    assert not target.exists()


def test_douyin_retries_a_truncated_response(monkeypatch, tmp_path):
    """An interrupted first CDN must not be published as a completed MP4."""

    responses = iter([media_response(b"bad", size=12), media_response(b"complete")])
    monkeypatch.setattr(service, "urlopen", lambda request, timeout: next(responses))
    target = tmp_path / "video.part"
    urls = ["https://example.org/video1", "https://example.org/video2"]
    service._download_douyin_candidates(TaskStore(), "test", urls, target)
    assert target.read_bytes() == b"complete"


def test_douyin_continues_after_a_transient_range_failure(monkeypatch, tmp_path):
    """Retry the exact missing range without duplicating earlier data."""

    monkeypatch.setattr(service, "MEDIA_CHUNK_SIZE", 4)
    ranges = []

    def read(request, timeout):
        """Interrupt the second range only once."""

        ranges.append(request.get_header("Range"))
        if len(ranges) == 1:
            return media_response(b"abcd", "bytes 0-3/6")
        if len(ranges) == 2:
            raise TimeoutError()
        return media_response(b"ef", "bytes 4-5/6")

    monkeypatch.setattr(service, "urlopen", read)
    target = tmp_path / "video.part"
    service._download_douyin_candidates(
        TaskStore(), "test", ["https://example.org/video"], target
    )
    assert ranges == ["bytes=0-3", "bytes=4-5", "bytes=4-5"]
    assert target.read_bytes() == b"abcdef"


def test_douyin_scaled_dimensions_match_ffmpeg():
    """The quality card should match the actual MP4 dimensions in both orientations."""

    assert service._scaled_douyin_dimensions(1080, 1920, 480) == (480, 854)
    assert service._scaled_douyin_dimensions(1920, 1080, 480) == (854, 480)


@pytest.mark.parametrize(("error", "hint"), [
    ("ERROR: This format is DRM protected", "DRM"),
    ("ERROR: Your IP address is blocked", "网络"),
    ("ERROR: Login required", "登录"),
    ("ERROR: HTTP Error 403: Forbidden", "拒绝访问"),
    ("ERROR: read timed out", "超时"),
])
def test_platform_errors_are_actionable(error, hint):
    """Map common upstream errors without echoing the underlying error output."""

    assert hint in service._friendly_error(RuntimeError(error))
