"""Trotzky configuration — ~/.trotzky/config.json."""

import json
import os
from pathlib import Path

TROTZKY_HOME = Path(os.environ.get("TROTZKY_HOME", str(Path.home() / ".trotzky")))
CONFIG_FILE = TROTZKY_HOME / "config.json"
PID_FILE = TROTZKY_HOME / "proxy.pid"
LOG_FILE = TROTZKY_HOME / "proxy.log"
BACKEND_DIR = TROTZKY_HOME / "backend"
EXPORT_DIR = TROTZKY_HOME / "exports"

DEFAULTS = {
    # QuiteQue (or any OpenAI-compatible backend)
    "backend_url": "http://localhost:7077",
    # QuiteQue auth: either a user name (X-OwlTrail-User header) …
    "auth_user": "opencode",
    # … or a bearer token ("OWL-<nonce>-<sha256>" — sent as Authorization: Bearer)
    "auth_token": "",
    # Babelfish listen port
    "proxy_port": 8080,
    # Active model string, incl. optional QuiteQue suffixes (e.g. "120:forge:cc")
    "model": "auto",
    # Upstream request timeout in seconds (slow local models need patience)
    "timeout": 600,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text()))
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def save(cfg: dict) -> None:
    TROTZKY_HOME.mkdir(parents=True, exist_ok=True)
    known = {k: cfg.get(k, v) for k, v in DEFAULTS.items()}
    CONFIG_FILE.write_text(json.dumps(known, indent=2) + "\n")


def auth_headers(cfg: dict) -> dict:
    """HTTP headers for talking to the QuiteQue backend."""
    headers = {"Content-Type": "application/json"}
    token = (cfg.get("auth_token") or "").strip()
    if token:
        headers["Authorization"] = token if token.lower().startswith("bearer ") else f"Bearer {token}"
    user = (cfg.get("auth_user") or "").strip()
    if user:
        headers["X-OwlTrail-User"] = user
    return headers
