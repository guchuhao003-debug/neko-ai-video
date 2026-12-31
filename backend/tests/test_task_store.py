"""Tests for the in-memory task store."""

from app.services.task_store import TaskStore


def test_task_store_creates_and_updates_task():
    """TaskStore should create, update, and serialize a task."""

    store = TaskStore()
    task = store.create("https://example.com/video")

    store.update(task.task_id, status="running", progress=42.4, message="downloading")
    response = store.to_response(store.get(task.task_id))

    assert response.task_id == task.task_id
    assert response.status == "running"
    assert response.progress == 42.4
    assert response.message == "downloading"
