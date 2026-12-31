"""API route tests for the FastAPI application."""

import pytest
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient

from app.main import app, task_store


client = TestClient(app)


def test_health_route_returns_runtime_flags():
    """Health route should return a simple status payload."""

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert "ffmpeg_available" in response.json()


def test_unknown_task_returns_404():
    """Task lookup should return 404 for missing ids."""

    response = client.get("/api/tasks/not-found")

    assert response.status_code == 404


def test_file_route_waits_until_task_completed():
    """File route should reject queued tasks until the file is ready."""

    task = task_store.create("https://example.com/video")
    response = client.get(f"/api/files/{task.task_id}")

    assert response.status_code == 409


def test_frontend_modules_have_javascript_mime_type(tmp_path):
    """Browser module scripts must use an executable type, including on Windows."""

    (tmp_path / "index.js").write_text("export default 1;", encoding="utf-8")
    assets = TestClient(StaticFiles(directory=tmp_path))
    response = assets.get("/index.js")
    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "text/javascript"


@pytest.mark.parametrize("path", ["/api/analyze", "/api/download"])
@pytest.mark.parametrize("url", [
    "ftp://example.com/video",
    "https://[bad/video",
    "https://example.com:bad/watch",
    "https://localhost./watch",
    "http://127.0.0.1/video",
    "https://not a hostname/video",
])
def test_invalid_links_are_rejected_before_starting_work(path, url):
    """Malformed URLs must never crash analysis or leave a queued task."""

    response = client.post(path, json={"url": url})
    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)


def test_completed_file_can_be_saved_and_missing_file_is_reported(tmp_path):
    """Check exact attachment contents, then simulate an empty or cleaned file."""

    task = task_store.create("https://example.org/demo.mp4")
    video = tmp_path / "demo.mp4"
    video.write_bytes(b"video")
    task_store.update(task.task_id, status="completed", file_path=str(video))
    url = f"/api/files/{task.task_id}"
    response = client.get(url)
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.content == b"video"
    video.write_bytes(b"")
    assert client.get(url).status_code == 404
    video.unlink()
    assert client.get(url).status_code == 404
