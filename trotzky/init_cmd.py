"""`trotzky init` — the setup wizard."""

import getpass
import os
import shutil
import subprocess

from trotzky import config as cfgmod
from trotzky import ui

BACKEND_REPOS = {
    "QuiteQue": "https://github.com/DavidFroe/QuiteQue.git",
    "owlAPI": "https://github.com/DavidFroe/owlAPI.git",
}

KEY_PROMPTS = [
    ("OPENAI_API_KEY", "OpenAI API key"),
    ("DEEPSEEK_API_KEY", "DeepSeek API key"),
    ("OPENROUTER_API_KEY", "OpenRouter API key"),
]


def _have(binary: str) -> bool:
    return shutil.which(binary) is not None


def _npm_install(package: str) -> bool:
    ui.info(f"npm install -g {package} …")
    res = subprocess.run(["npm", "install", "-g", package])
    if res.returncode != 0:
        ui.warn(f"global install failed — try: sudo npm install -g {package}")
        return False
    return True


def run(args) -> int:
    ui.banner()
    ui.head("ENVIRONMENT CHECK")
    required = {"python3": True, "git": True, "node": False, "npm": False}
    missing_hard = []
    for binary, hard in required.items():
        if _have(binary):
            ui.ok(f"{binary:<8} found")
        elif hard:
            ui.err(f"{binary:<8} MISSING (required)")
            missing_hard.append(binary)
        else:
            ui.warn(f"{binary:<8} missing (needed to install claude-code/opencode)")
    if missing_hard:
        ui.err("install the missing requirements and re-run `trotzky init`")
        return 1

    ui.head("FRONTLINE TOOLS")
    for binary, package in (("claude", "@anthropic-ai/claude-code"), ("opencode", "opencode")):
        if _have(binary):
            ui.ok(f"{binary} already installed")
        elif _have("npm") and ui.ask_yn(f"install {package} globally via npm"):
            if _npm_install(package) and _have(binary):
                ui.ok(f"{binary} installed")
        else:
            ui.warn(f"{binary} not installed — `trotzky start` needs it" if binary == "claude"
                    else f"{binary} not installed — `trotzky export` won't launch it")

    cfg = cfgmod.load()

    ui.head("BACKEND (QuiteQue)")
    backend_cloned = False
    if ui.ask_yn(f"clone & manage the QuiteQue backend locally in {cfgmod.BACKEND_DIR}", default=False):
        cfgmod.BACKEND_DIR.mkdir(parents=True, exist_ok=True)
        for name, url in BACKEND_REPOS.items():
            dest = cfgmod.BACKEND_DIR / name
            if dest.exists():
                ui.ok(f"{name} already cloned — pulling")
                subprocess.run(["git", "-C", str(dest), "pull", "--ff-only"])
            else:
                ui.info(f"cloning {url} …")
                if subprocess.run(["git", "clone", url, str(dest)]).returncode != 0:
                    ui.warn(f"clone of {name} failed — is the repo public / are your SSH keys set?")
                    continue
            backend_cloned = True
    else:
        ui.info("assuming a QuiteQue instance is (or will be) running elsewhere")

    cfg["backend_url"] = ui.ask("QuiteQue base URL", cfg["backend_url"]).rstrip("/")
    cfg["auth_user"] = ui.ask("QuiteQue user (X-OwlTrail-User, empty = none)", cfg["auth_user"])
    token = getpass.getpass("  ?? QuiteQue bearer token (optional, hidden): ").strip()
    if token:
        cfg["auth_token"] = token

    ui.head("PROVIDER API KEYS (stored for QuiteQue, never sent by trotzky itself)")
    keys = {}
    for env_name, label in KEY_PROMPTS:
        val = getpass.getpass(f"  ?? {label} (empty = skip, hidden): ").strip()
        if val:
            keys[env_name] = val
    if keys:
        target_dir = (cfgmod.BACKEND_DIR / "QuiteQue") if backend_cloned else cfgmod.TROTZKY_HOME
        target_dir.mkdir(parents=True, exist_ok=True)
        keyfile = target_dir / "trotzky_keys.env"
        keyfile.write_text("".join(f"{k}={v}\n" for k, v in keys.items()))
        os.chmod(keyfile, 0o600)
        ui.ok(f"keys written to {keyfile} (chmod 600)")
        ui.info("point QuiteQue's provider config at this env file")

    cfgmod.save(cfg)
    ui.head("READY")
    ui.ok(f"config written to {cfgmod.CONFIG_FILE}")
    ui.info(f"next: {ui.c('trotzky config', ui.C.BOLD)} to pick a model, "
            f"then {ui.c('trotzky start', ui.C.BOLD)} to break the chains")
    return 0
