"""Runtime helpers for the YouTube PO Token Provider service."""

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_DIR = Path(__file__).resolve().parents[3]
PROVIDER_ROOT = BASE_DIR / ".runtime" / "bgutil-ytdlp-pot-provider" / "server"
DEFAULT_PORT = 4416


_provider_process: Optional[subprocess.Popen] = None


def ensure_provider_running() -> bool:
    """Start the bundled PO Token Provider when available and not already running."""

    if os.environ.get("YT_DLP_YOUTUBE_POT_PROVIDER_AUTOSTART", "1") == "0":
        return active_provider_url() is not None

    if active_provider_url() is not None:
        return True

    entrypoint = PROVIDER_ROOT / "build" / "main.js"
    if not entrypoint.exists():
        return False

    node_path = os.environ.get("YT_DLP_NODE_PATH") or _which_node()
    if not node_path:
        return False

    port = int(os.environ.get("YT_DLP_YOUTUBE_POT_PROVIDER_PORT", DEFAULT_PORT))
    log_dir = BASE_DIR / "runtime-logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    startupinfo = None
    creationflags = 0
    if sys.platform.startswith("win"):
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

    global _provider_process
    with (log_dir / "bgutil-provider.out.log").open("a", encoding="utf-8") as stdout_file:
        with (log_dir / "bgutil-provider.err.log").open("a", encoding="utf-8") as stderr_file:
            _provider_process = subprocess.Popen(
                [node_path, "build/main.js", "--port", str(port)],
                cwd=str(PROVIDER_ROOT),
                stdout=stdout_file,
                stderr=stderr_file,
                startupinfo=startupinfo,
                creationflags=creationflags,
            )

    for _ in range(10):
        time.sleep(0.5)
        if active_provider_url() is not None:
            return True
    return False


def active_provider_url() -> Optional[str]:
    """Return the first reachable PO Token Provider base URL."""

    configured_url = os.environ.get("YT_DLP_YOUTUBE_POT_PROVIDER_URL")
    if configured_url and _url_reachable(configured_url):
        return configured_url.rstrip("/")

    port = int(os.environ.get("YT_DLP_YOUTUBE_POT_PROVIDER_PORT", DEFAULT_PORT))
    for url in ("http://127.0.0.1:%s" % port, "http://[::1]:%s" % port):
        if _url_reachable(url):
            return url
    return None


def provider_configured() -> bool:
    """Return whether a PO Token Provider is reachable or bundled for startup."""

    return active_provider_url() is not None or (PROVIDER_ROOT / "build" / "main.js").exists()


def _url_reachable(url: str) -> bool:
    """Probe a provider URL and treat HTTP responses as reachable service state."""

    try:
        request = Request(url, method="GET")
        with urlopen(request, timeout=1):
            return True
    except HTTPError as exc:
        return exc.code < 500
    except (OSError, URLError, ValueError):
        return False


def _which_node() -> Optional[str]:
    """Return the Node.js executable path from PATH when available."""

    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(folder) / ("node.exe" if sys.platform.startswith("win") else "node")
        if candidate.exists():
            return str(candidate)
    return None
