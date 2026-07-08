"""Thin HTTP client for talking to the QuiteQue backend and the local proxy."""

import json
import urllib.error
import urllib.request

from trotzky import config as cfgmod


def get_json(url: str, headers: dict = None, timeout: int = 10) -> dict:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def fetch_models(cfg: dict) -> list:
    """GET /v1/models from the backend. Returns list of model IDs (e.g. '120', 'auto')."""
    url = cfg["backend_url"].rstrip("/") + "/v1/models"
    data = get_json(url, headers=cfgmod.auth_headers(cfg))
    models = []
    for entry in data.get("data", []):
        mid = entry.get("id")
        if mid:
            models.append(str(mid))
    return models


def backend_alive(cfg: dict) -> bool:
    try:
        fetch_models(cfg)
        return True
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return False


def proxy_alive(port: int) -> bool:
    try:
        data = get_json(f"http://127.0.0.1:{port}/health", timeout=2)
        return data.get("proxy") == "trotzky-babelfish"
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        return False
