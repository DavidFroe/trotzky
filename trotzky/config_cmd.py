"""`trotzky config` — the selector: pick backend model + magic toggles."""

from trotzky import client
from trotzky import config as cfgmod
from trotzky import ui


def run(args) -> int:
    cfg = cfgmod.load()
    ui.banner()

    # Non-interactive overrides first
    if getattr(args, "backend", None):
        cfg["backend_url"] = args.backend
    if getattr(args, "user", None) is not None:
        cfg["auth_user"] = args.user
    if getattr(args, "token", None) is not None:
        cfg["auth_token"] = args.token
    if getattr(args, "port", None):
        cfg["proxy_port"] = args.port
    if getattr(args, "model", None):
        cfg["model"] = args.model
        cfgmod.save(cfg)
        ui.ok(f"model locked in: {ui.c(cfg['model'], ui.C.CYAN, ui.C.BOLD)}")
        return 0

    ui.head("BACKEND")
    cfg["backend_url"] = ui.ask("QuiteQue URL", cfg["backend_url"]).rstrip("/")
    cfg["auth_user"] = ui.ask("QuiteQue user (X-OwlTrail-User, empty = none)", cfg["auth_user"])

    ui.info("interrogating backend for models …")
    models = []
    try:
        models = client.fetch_models(cfg)
    except Exception as e:
        ui.warn(f"backend not reachable: {e}")

    if models:
        ui.ok(f"{len(models)} model(s) surrendered by {cfg['backend_url']}")
        options = [(m, "") for m in models]
        current_base = (cfg.get("model") or "").split(":")[0]
        default = next((i for i, m in enumerate(models) if m == current_base), 0)
        base = models[ui.pick("SELECT YOUR WEAPON", options, default_index=default)]
    else:
        ui.warn("falling back to manual entry — start QuiteQue and re-run for the full menu")
        base = ui.ask("model ID", (cfg.get("model") or "auto").split(":")[0])

    ui.head("MAGIC TOGGLES (handled entirely by the backend)")
    forge = ui.ask_yn("enable Tool Hardening (Forge, ':forge')", ":forge" in (cfg.get("model") or ""))
    cc = ui.ask_yn("enable Context Compression (Claw Compactor, ':cc')", ":cc" in (cfg.get("model") or ""))

    model = base + (":forge" if forge else "") + (":cc" if cc else "")
    cfg["model"] = model
    cfgmod.save(cfg)

    ui.head("LOCKED IN")
    ui.ok(f"model   {ui.c(model, ui.C.CYAN, ui.C.BOLD)}")
    ui.ok(f"backend {cfg['backend_url']}")
    ui.ok(f"config  {cfgmod.CONFIG_FILE}")
    ui.info(f"next: {ui.c('trotzky start', ui.C.BOLD)} — unleash Claude Code on your own iron")
    return 0
