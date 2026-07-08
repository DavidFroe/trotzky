#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
#  TROTZKY installer — Linux (Debian/Ubuntu) & WSL2
#
#  One-liner:
#    curl -fsSL https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.sh | bash
#
#  Options / env:
#    --local <dir>     install from a local checkout instead of GitHub
#    --uninstall       remove app + venv + launcher (config in ~/.trotzky stays)
#    TROTZKY_REPO      git URL to clone           (default: DavidFroe/trotzky)
#    TROTZKY_REF       branch/tag to install      (default: main)
#    TROTZKY_HOME      install root               (default: ~/.trotzky)
#    TROTZKY_BIN       launcher directory         (default: ~/.local/bin)
#
#  Everything lands under $TROTZKY_HOME (app/ + venv/) plus one symlink in
#  $TROTZKY_BIN — nothing else touches your system.
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

REPO_URL="${TROTZKY_REPO:-https://github.com/DavidFroe/trotzky.git}"
TARBALL_URL="${TROTZKY_TARBALL:-https://github.com/DavidFroe/trotzky/archive/refs/heads/main.tar.gz}"
REF="${TROTZKY_REF:-main}"
TROTZKY_HOME="${TROTZKY_HOME:-$HOME/.trotzky}"
APP_DIR="$TROTZKY_HOME/app"
VENV_DIR="$TROTZKY_HOME/venv"
BIN_DIR="${TROTZKY_BIN:-$HOME/.local/bin}"

if [ -t 1 ]; then
    RED=$'\033[1;31m'; GRN=$'\033[1;32m'; YLW=$'\033[1;33m'; CYN=$'\033[1;36m'; DIM=$'\033[2m'; RST=$'\033[0m'
else
    RED=""; GRN=""; YLW=""; CYN=""; DIM=""; RST=""
fi
say()  { printf '%s\n' "  ${GRN}[✔]${RST} $*"; }
info() { printf '%s\n' "  ${DIM}[·]${RST} $*"; }
warn() { printf '%s\n' "  ${YLW}[!]${RST} $*"; }
die()  { printf '%s\n' "  ${RED}[✘]${RST} $*" >&2; exit 1; }

printf '%s\n' "${RED}"
cat <<'BANNER'
 _____ ____   ___ _____ _____ _  ____   __
|_   _|  _ \ / _ \_   _|__  /| |/ /\ \ / /
  | | | |_) | | | || |   / / | ' /  \ V /
  | | |  _ <| |_| || |  / /_ | . \   | |
  |_| |_| \_\\___/ |_| /____||_|\_\  |_|
BANNER
printf '%s\n\n' "${RST}${DIM}        ⚡ installer — no masters, no quotas ⚡${RST}"

LOCAL_SRC=""
MODE="install"
while [ $# -gt 0 ]; do
    case "$1" in
        --local)     LOCAL_SRC="${2:?--local needs a directory}"; shift 2 ;;
        --uninstall) MODE="uninstall"; shift ;;
        *)           die "unknown option: $1" ;;
    esac
done

if [ "$MODE" = "uninstall" ]; then
    rm -rf "$APP_DIR" "$VENV_DIR"
    rm -f "$BIN_DIR/trotzky"
    say "trotzky removed (config in $TROTZKY_HOME is kept — delete it yourself if you want)"
    exit 0
fi

# ── preflight ────────────────────────────────────────────────────────────────
command -v python3 >/dev/null 2>&1 || die "python3 not found — sudo apt install python3 python3-venv"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' \
    || die "Python >= 3.9 required (found: $(python3 --version 2>&1))"
python3 -c 'import venv' 2>/dev/null || die "python3-venv missing — sudo apt install python3-venv"
say "python3 $(python3 -c 'import platform; print(platform.python_version())') found"

# ── fetch source ─────────────────────────────────────────────────────────────
mkdir -p "$TROTZKY_HOME"
if [ -n "$LOCAL_SRC" ]; then
    [ -f "$LOCAL_SRC/pyproject.toml" ] || die "$LOCAL_SRC does not look like a trotzky checkout"
    info "installing from local source: $LOCAL_SRC"
    rm -rf "$APP_DIR"
    mkdir -p "$APP_DIR"
    (cd "$LOCAL_SRC" && tar -cf - --exclude=.git --exclude=__pycache__ .) | tar -xf - -C "$APP_DIR"
elif command -v git >/dev/null 2>&1; then
    if [ -d "$APP_DIR/.git" ]; then
        info "updating existing clone ($REF) …"
        git -C "$APP_DIR" fetch --quiet origin "$REF"
        git -C "$APP_DIR" checkout --quiet "$REF"
        git -C "$APP_DIR" reset --quiet --hard "origin/$REF"
    else
        info "cloning $REPO_URL ($REF) …"
        rm -rf "$APP_DIR"
        git clone --quiet --depth 1 --branch "$REF" "$REPO_URL" "$APP_DIR"
    fi
elif command -v curl >/dev/null 2>&1; then
    info "git not found — downloading tarball …"
    rm -rf "$APP_DIR"
    mkdir -p "$APP_DIR"
    curl -fsSL "$TARBALL_URL" | tar -xz -C "$APP_DIR" --strip-components=1
else
    die "need either git or curl to fetch trotzky"
fi
say "source ready in $APP_DIR"

# ── venv + install ───────────────────────────────────────────────────────────
[ -x "$VENV_DIR/bin/pip" ] || python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --quiet --upgrade --force-reinstall "$APP_DIR" \
    || die "pip install failed"
say "installed into isolated venv $VENV_DIR"

mkdir -p "$BIN_DIR"
ln -sf "$VENV_DIR/bin/trotzky" "$BIN_DIR/trotzky"
say "launcher: $BIN_DIR/trotzky"

"$BIN_DIR/trotzky" --version >/dev/null 2>&1 || die "self-test failed — $BIN_DIR/trotzky --version broke"
say "self-test passed: $("$BIN_DIR/trotzky" --version)"

case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) warn "$BIN_DIR is not in your PATH — add this to ~/.bashrc:"
       printf '%s\n' "      ${CYN}export PATH=\"$BIN_DIR:\$PATH\"${RST}" ;;
esac

printf '\n'
say "done. next steps:"
info "${CYN}trotzky init${RST}    — install claude-code, wire up the QuiteQue backend"
info "${CYN}trotzky config${RST}  — pick your model (+ :forge / :cc toggles)"
info "${CYN}trotzky start${RST}   — break the chains"
