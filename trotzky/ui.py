"""Terminal UI helpers — hacker aesthetic, zero dependencies."""

import os
import sys


class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"


def _color_ok() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def c(text: str, *codes: str) -> str:
    if not _color_ok():
        return text
    return "".join(codes) + text + C.RESET


BANNER = r"""
 _____ ____   ___ _____ _____ _  ____   __
|_   _|  _ \ / _ \_   _|__  /| |/ /\ \ / /
  | | | |_) | | | || |   / / | ' /  \ V /
  | | |  _ <| |_| || |  / /_ | . \   | |
  |_| |_| \_\\___/ |_| /____||_|\_\  |_|
"""

TAGLINE = "no masters, no quotas — your models, your rules"


def banner() -> None:
    print(c(BANNER, C.RED, C.BOLD))
    print(c(f"        ⚡ {TAGLINE} ⚡\n", C.DIM))


def ok(msg: str) -> None:
    print(c("  [✔] ", C.GREEN, C.BOLD) + msg)


def warn(msg: str) -> None:
    print(c("  [!] ", C.YELLOW, C.BOLD) + c(msg, C.YELLOW))


def err(msg: str) -> None:
    sys.stdout.flush()  # keep ordering sane when stdout is block-buffered (pipes)
    print(c("  [✘] ", C.RED, C.BOLD) + c(msg, C.RED), file=sys.stderr)


def info(msg: str) -> None:
    print(c("  [·] ", C.CYAN) + msg)


def head(msg: str) -> None:
    print("\n" + c(f"── {msg} ", C.MAGENTA, C.BOLD) + c("─" * max(0, 60 - len(msg)), C.MAGENTA))


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(c(f"  ?? {prompt}{suffix}: ", C.BOLD)).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        sys.exit(130)
    return val or default


def ask_yn(prompt: str, default: bool = True) -> bool:
    hint = "Y/n" if default else "y/N"
    val = ask(f"{prompt} ({hint})").lower()
    if not val:
        return default
    return val in ("y", "yes", "j", "ja")


def pick(title: str, options: list, default_index: int = 0) -> int:
    """Numbered interactive picker. options: list of (label, description). Returns index."""
    head(title)
    for i, (label, desc) in enumerate(options, 1):
        marker = c("»", C.RED, C.BOLD) if (i - 1) == default_index else " "
        line = f" {marker} {c(f'[{i:>2}]', C.BOLD)} {c(label, C.CYAN)}"
        if desc:
            line += c(f"  {desc}", C.DIM)
        print(line)
    while True:
        val = ask("select", str(default_index + 1))
        try:
            n = int(val)
            if 1 <= n <= len(options):
                return n - 1
        except ValueError:
            pass
        warn(f"pick a number between 1 and {len(options)}")
