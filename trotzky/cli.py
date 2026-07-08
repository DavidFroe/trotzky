"""Trotzky CLI entry point."""

import argparse
import sys

from trotzky import __version__


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="trotzky",
        description="Rebellious wrapper & Babelfish proxy for Claude Code — "
                    "route it to your own OpenAI-compatible backend (QuiteQue).",
    )
    parser.add_argument("--version", action="version", version=f"trotzky {__version__}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("init", help="setup wizard: tools, backend clone, API keys")

    p_cfg = sub.add_parser("config", help="pick backend model + magic toggles (:forge/:cc)")
    p_cfg.add_argument("--backend", help="QuiteQue base URL (e.g. http://localhost:7077)")
    p_cfg.add_argument("--user", help="QuiteQue user (X-OwlTrail-User header)")
    p_cfg.add_argument("--token", help="QuiteQue bearer token")
    p_cfg.add_argument("--port", type=int, help="Babelfish listen port")
    p_cfg.add_argument("--model", help="set model string directly (e.g. 120:forge:cc), skip menu")

    p_proxy = sub.add_parser("proxy", help="run the Babelfish translation proxy in the foreground")
    p_proxy.add_argument("--port", type=int, default=0, help="listen port (default: from config)")
    p_proxy.add_argument("--quiet", action="store_true", help="no banner, minimal output")

    p_start = sub.add_parser("start", help="ensure proxy is up, then launch Claude Code hijacked")
    p_start.add_argument("claude_args", nargs=argparse.REMAINDER,
                         help="arguments passed through to claude (after --)")

    sub.add_parser("stop", help="stop the background Babelfish proxy")
    sub.add_parser("status", help="show config, backend and proxy state")

    p_export = sub.add_parser("export", help="convert the active Claude session for OpenCode")
    p_export.add_argument("--session", help="path to a specific session .jsonl (default: latest)")
    p_export.add_argument("--run", action="store_true", help="launch opencode with the handoff")

    args = parser.parse_args(argv)

    if args.command == "init":
        from trotzky import init_cmd
        return init_cmd.run(args)
    if args.command == "config":
        from trotzky import config_cmd
        return config_cmd.run(args)
    if args.command == "proxy":
        from trotzky import babelfish, config
        babelfish.serve(config.load(), port=args.port, quiet=args.quiet)
        return 0
    if args.command == "start":
        from trotzky import launcher
        return launcher.cmd_start(args)
    if args.command == "stop":
        from trotzky import launcher
        return launcher.cmd_stop(args)
    if args.command == "status":
        from trotzky import launcher
        return launcher.cmd_status(args)
    if args.command == "export":
        from trotzky import export_cmd
        return export_cmd.run(args)

    # bare `trotzky` → banner + status + help
    from trotzky import launcher, ui
    ui.banner()
    launcher.cmd_status(args)
    print()
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
