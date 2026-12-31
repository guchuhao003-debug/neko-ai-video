"""Start the local FastAPI server with file logging for background runs."""

import sys
import traceback
from pathlib import Path

import uvicorn


if __name__ == "__main__":
    log_path = Path(__file__).with_name("server.background.log")
    with log_path.open("a", encoding="utf-8") as log_file:
        sys.stdout = log_file
        sys.stderr = log_file
        print("Starting backend server...", flush=True)

        try:
            uvicorn.run(
                "app.main:app",
                host="127.0.0.1",
                port=8000,
                access_log=True,
            )
        except Exception:
            traceback.print_exc()
            raise