"""FastAPI application entrypoint for the FluxSave Video MVP."""

import mimetypes
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from yt_dlp.plugins import load_all_plugins

from app.models import AnalyzeRequest, DownloadRequest, HealthResponse, TaskResponse, VideoInfo
from app.services.task_store import TaskStore
from app.services.video_service import VideoService, VideoServiceError, validate_public_video_url


BASE_DIR = Path(__file__).resolve().parents[2]
DOWNLOAD_ROOT = BASE_DIR / "downloads"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

task_store = TaskStore()
video_service = VideoService(DOWNLOAD_ROOT, task_store)
executor = ThreadPoolExecutor(max_workers=2)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start optional runtime helpers such as the YouTube PO Token Provider."""

    # Finish provider registration before concurrent requests instantiate YoutubeDL.
    load_all_plugins()
    video_service.ensure_youtube_pot_provider()
    yield


app = FastAPI(title="FluxSave Video API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Return API health and local FFmpeg availability."""

    return HealthResponse(
        ok=True,
        ffmpeg_available=video_service.ffmpeg_available(),
        platform_limit_config=video_service.platform_limit_config(),
    )


@app.post("/api/analyze", response_model=VideoInfo)
def analyze_video(request: AnalyzeRequest) -> VideoInfo:
    """Analyze a video URL and return metadata plus format options."""

    try:
        return video_service.analyze_url(request.url)
    except VideoServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/download", response_model=TaskResponse)
def create_download(request: DownloadRequest) -> TaskResponse:
    """Create a background download task for a video URL."""

    try:
        # Reject invalid URLs synchronously so they never occupy a queue slot.
        safe_url = validate_public_video_url(request.url)
        task = task_store.create(safe_url)
        executor.submit(
            video_service.run_download,
            task.task_id,
            safe_url,
            request.format_id,
            request.write_subtitles,
            request.auto_subtitles,
            request.subtitle_langs,
        )
        return task_store.to_response(task)
    except VideoServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/tasks/{task_id}", response_model=TaskResponse)
def get_task(task_id: str) -> TaskResponse:
    """Return the current state for a download task."""

    task = task_store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task_store.to_response(task)



@app.get("/api/thumbnail")
def proxy_thumbnail(url: str) -> Response:
    """Proxy a remote thumbnail image with platform-compatible headers."""

    try:
        content, media_type = video_service.fetch_thumbnail(url)
    except VideoServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(
        content=content,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/api/files/{task_id}")
def download_file(task_id: str) -> FileResponse:
    """Return the completed local file for a download task."""

    task = task_store.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "completed" or not task.file_path:
        raise HTTPException(status_code=409, detail="文件尚未准备完成")

    file_path = Path(task.file_path)
    if not file_path.is_file() or not file_path.stat().st_size:
        raise HTTPException(status_code=404, detail="文件不存在或已被清理")

    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type="application/octet-stream",
    )


# Windows registry overrides can otherwise serve ES modules as text/plain.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    """Serve the built React app when frontend/dist exists."""

    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "FluxSave Video API is running. Start the Vite frontend for UI."}









