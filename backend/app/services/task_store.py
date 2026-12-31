"""Thread-safe in-memory store for MVP download tasks."""

import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

from app.models import TaskResponse


@dataclass
class DownloadTask:
    """Internal mutable state for one background download task."""

    task_id: str
    url: str
    status: str = "queued"
    progress: float = 0.0
    message: str = "等待开始"
    title: Optional[str] = None
    file_path: Optional[str] = None
    error: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


class TaskStore:
    """Store download tasks in memory with a lock for background workers."""

    def __init__(self):
        """Initialize the task dictionary and lock."""

        self._tasks: Dict[str, DownloadTask] = {}
        self._lock = threading.Lock()

    def create(self, url: str) -> DownloadTask:
        """Create a queued task and return its mutable state."""

        task = DownloadTask(task_id=uuid.uuid4().hex, url=url)
        with self._lock:
            self._tasks[task.task_id] = task
        return task

    def get(self, task_id: str) -> Optional[DownloadTask]:
        """Return a task by id when it exists."""

        with self._lock:
            return self._tasks.get(task_id)

    def update(self, task_id: str, **changes) -> Optional[DownloadTask]:
        """Apply field changes to an existing task."""

        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return None
            for key, value in changes.items():
                if hasattr(task, key):
                    setattr(task, key, value)
            task.updated_at = time.time()
            return task

    def to_response(self, task: DownloadTask) -> TaskResponse:
        """Convert internal task state to a public API response."""

        file_name = Path(task.file_path).name if task.file_path else None
        return TaskResponse(
            task_id=task.task_id,
            url=task.url,
            status=task.status,
            progress=round(task.progress, 2),
            message=task.message,
            title=task.title,
            file_name=file_name,
            error=task.error,
        )


