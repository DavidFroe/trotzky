# ─────────────────────────────────────────────────────────────────────────────
#  TROTZKY installer — Windows (installs into WSL2)
#
#  One-liner (PowerShell):
#    irm https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.ps1 | iex
#
#  Trotzky targets Linux/WSL2 (it wraps the Linux claude-code CLI), so on
#  Windows it lives inside your WSL distro. This script checks WSL and runs
#  the Linux installer in there.
# ─────────────────────────────────────────────────────────────────────────────
$ErrorActionPreference = "Stop"

$InstallUrl = "https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.sh"

Write-Host ""
Write-Host " _____ ____   ___ _____ _____ _  ____   __ " -ForegroundColor Red
Write-Host "|_   _|  _ \ / _ \_   _|__  /| |/ /\ \ / / " -ForegroundColor Red
Write-Host "  | | | |_) | | | || |   / / | ' /  \ V /  " -ForegroundColor Red
Write-Host "  | | |  _ <| |_| || |  / /_ | . \   | |   " -ForegroundColor Red
Write-Host "  |_| |_| \_\\___/ |_| /____||_|\_\  |_|   " -ForegroundColor Red
Write-Host ""
Write-Host "        installer (Windows -> WSL2)" -ForegroundColor DarkGray
Write-Host ""

function Fail($msg) {
    Write-Host "  [X] $msg" -ForegroundColor Red
    exit 1
}

# 1. WSL present at all?
if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    Write-Host "  [!] WSL is not installed." -ForegroundColor Yellow
    Write-Host "      Run this in an *administrator* PowerShell, reboot, then re-run me:" -ForegroundColor Yellow
    Write-Host "        wsl --install -d Ubuntu" -ForegroundColor Cyan
    exit 1
}

# 2. A default distro that actually boots?
& wsl.exe -e true 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  [!] No working WSL distro found." -ForegroundColor Yellow
    Write-Host "      Install one first (then re-run me):" -ForegroundColor Yellow
    Write-Host "        wsl --install -d Ubuntu" -ForegroundColor Cyan
    exit 1
}
Write-Host "  [OK] WSL distro found" -ForegroundColor Green

# 3. Run the Linux installer inside WSL (curl with wget fallback)
Write-Host "  [..] running Linux installer inside WSL ..." -ForegroundColor DarkGray
$cmd = "set -e; if command -v curl >/dev/null; then curl -fsSL $InstallUrl | bash; " +
       "elif command -v wget >/dev/null; then wget -qO- $InstallUrl | bash; " +
       "else echo 'need curl or wget inside WSL (sudo apt install curl)'; exit 1; fi"
& wsl.exe -e bash -lc $cmd
if ($LASTEXITCODE -ne 0) { Fail "installation inside WSL failed (see output above)" }

Write-Host ""
Write-Host "  [OK] trotzky is installed inside WSL." -ForegroundColor Green
Write-Host ""
Write-Host "  Use it from PowerShell like this:" -ForegroundColor DarkGray
Write-Host "    wsl trotzky init      # one-time setup" -ForegroundColor Cyan
Write-Host "    wsl trotzky config    # pick model (+ :forge / :cc)" -ForegroundColor Cyan
Write-Host "    wsl trotzky start     # launch Claude Code, unchained" -ForegroundColor Cyan
Write-Host ""
Write-Host "  (or open a WSL shell with 'wsl' and use trotzky directly)" -ForegroundColor DarkGray
