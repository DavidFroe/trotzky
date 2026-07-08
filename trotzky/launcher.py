"""`trotzky start` / `stop` / `status` — proxy lifecycle + Claude Code hijack."""

import os
import shutil
import signal
import subprocess
import sys
import time

from trotzky import client
from trotzky import config as cfgmod
from trotzky import ui


def _read_pid() -> int:
    try:
        return int(cfgmod.PID_FILE.read_text().strip())
    except (OSError, ValueError):
        return 0


def _pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def ensure_proxy(cfg: dict) -> bool:
    """Make sure the Babelfish is listening. Spawns it detached if needed."""
    port = int(cfg.get("proxy_port", 8080))
    if client.proxy_alive(port):
        return True

    cfgmod.TROTZKY_HOME.mkdir(parents=True, exist_ok=True)
    log = open(cfgmod.LOG_FILE, "ab")
    proc = subprocess.Popen(
        [sys.executable, "-m", "trotzky", "proxy", "--quiet"],
        stdout=log, stderr=log, stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    cfgmod.PID_FILE.write_text(str(proc.pid))
    for _ in range(20):
        if client.proxy_alive(port):
            return True
        if proc.poll() is not None:
            break
        time.sleep(0.25)
    return client.proxy_alive(port)


def cmd_start(args) -> int:
    cfg = cfgmod.load()
    port = int(cfg.get("proxy_port", 8080))
    model = cfg.get("model") or "auto"

    ui.banner()
    ui.info(f"model    {ui.c(model, ui.C.CYAN, ui.C.BOLD)}")
    ui.info(f"backend  {cfg['backend_url']}")

    if not client.backend_alive(cfg):
        ui.warn(f"QuiteQue at {cfg['backend_url']} is not answering — requests will fail until it's up")

    if not ensure_proxy(cfg):
        ui.err("could not raise the Babelfish — check " + str(cfgmod.LOG_FILE))
        return 1
    ui.ok(f"babelfish listening on http://127.0.0.1:{port}")

    claude_bin = shutil.which("claude")
    if not claude_bin:
        ui.err("`claude` not found — run `trotzky init` first")
        return 1

    env = dict(os.environ)
    env["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{port}"
    env["ANTHROPIC_API_KEY"] = "trotzky-babelfish"      # dummy — auth happens proxy→backend
    env["ANTHROPIC_MODEL"] = model                       # babelfish passes non-claude names through
    env["ANTHROPIC_SMALL_FAST_MODEL"] = model            # background calls hit the same backend
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"

    extra = [a for a in (args.claude_args or []) if a != "--"]
    ui.ok("hijacking Claude Code — all traffic now belongs to you\n")
    os.execvpe(claude_bin, ["claude", *extra], env)
    return 0  # unreachable


def cmd_stop(args) -> int:
    cfg = cfgmod.load()
    pid = _read_pid()
    if _pid_running(pid):
        os.kill(pid, signal.SIGTERM)
        ui.ok(f"babelfish (pid {pid}) terminated")
    elif client.proxy_alive(int(cfg.get("proxy_port", 8080))):
        ui.warn("a proxy is listening but not under trotzky's pidfile — kill it yourself")
        return 1
    else:
        ui.info("nothing to stop — the fish was already dead")
    try:
        cfgmod.PID_FILE.unlink()
    except OSError:
        pass
    return 0


def cmd_status(args) -> int:
    cfg = cfgmod.load()
    port = int(cfg.get("proxy_port", 8080))
    ui.head("TROTZKY STATUS")
    ui.info(f"config   {cfgmod.CONFIG_FILE}")
    ui.info(f"model    {ui.c(cfg.get('model') or '(unset)', ui.C.CYAN, ui.C.BOLD)}")
    if client.backend_alive(cfg):
        ui.ok(f"backend  {cfg['backend_url']} — alive")
    else:
        ui.err(f"backend  {cfg['backend_url']} — unreachable")
    if client.proxy_alive(port):
        ui.ok(f"proxy    http://127.0.0.1:{port} — babelfish swimming")
    else:
        ui.warn(f"proxy    port {port} — not running (starts automatically with `trotzky start`)")
    return 0
