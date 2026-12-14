from __future__ import annotations

import threading
import time
import urllib.error
import urllib.request
import webbrowser

import uvicorn

APP_URL = "http://127.0.0.1:8000"
HEALTH_URL = APP_URL + "/api/health"


def _open_browser_when_ready() -> None:
    """等待本地服务真正可访问后再打开浏览器。"""
    for _ in range(60):
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=1):
                webbrowser.open(APP_URL)
                return
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)


def main() -> None:
    threading.Thread(target=_open_browser_when_ready, daemon=True).start()
    uvicorn.run(
        "src.web_app:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
    )


if __name__ == "__main__":
    main()
