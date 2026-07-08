# ─────────────────────────────────────────────────────────────────────────────
#  TROTZKY installer — Windows (installs into WSL2)
#
#  One-liner (PowerShell):
#    irm https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.ps1 | iex
#
#  Trotzky targets Linux/WSL2 (it wraps the Linux claude-code CLI), so on
#  Windows it lives inside your WSL distro. This script checks WSL and runs
#  the Linux installer in there.
#
#  Safe for `irm | iex`: it never calls `exit` (which would close your
#  console when run via iex) — on failure it prints what to do and returns.
# ─────────────────────────────────────────────────────────────────────────────

function Install-Trotzky {
    [CmdletBinding()]
    param(
        [string]$InstallUrl = "https://raw.githubusercontent.com/DavidFroe/trotzky/main/install.sh"
    )
    # Deliberately NOT "Stop": in Windows PowerShell 5.1 a native command
    # writing to a redirected stderr would otherwise throw NativeCommandError.
    $ErrorActionPreference = "Continue"

    Write-Host ""
    Write-Host " _____ ____   ___ _____ _____ _  ____   __ " -ForegroundColor Red
    Write-Host "|_   _|  _ \ / _ \_   _|__  /| |/ /\ \ / / " -ForegroundColor Red
    Write-Host "  | | | |_) | | | || |   / / | ' /  \ V /  " -ForegroundColor Red
    Write-Host "  | | |  _ <| |_| || |  / /_ | . \   | |   " -ForegroundColor Red
    Write-Host "  |_| |_| \_\___/ |_| /____||_|\_\  |_|    " -ForegroundColor Red
    Write-Host ""
    Write-Host "        installer (Windows -> WSL2)" -ForegroundColor DarkGray
    Write-Host ""

    # ── 1. WSL present at all? ────────────────────────────────────────────
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
        Write-Host "  [!] WSL is not installed." -ForegroundColor Yellow
        Write-Host "      Run this in an *administrator* PowerShell, reboot, then re-run me:" -ForegroundColor Yellow
        Write-Host "        wsl --install -d Ubuntu" -ForegroundColor Cyan
        return
    }
    Write-Host "  [OK] wsl.exe found" -ForegroundColor Green

    # ── 2. Does a default distro actually boot? ───────────────────────────
    $distroOk = $false
    try {
        & wsl.exe --exec /bin/sh -c "true" 2>&1 | Out-Null
        $distroOk = ($LASTEXITCODE -eq 0)
    } catch { $distroOk = $false }
    if (-not $distroOk) {
        # very old WSL builds lack --exec; try the plain form once more
        try {
            & wsl.exe sh -c "true" 2>&1 | Out-Null
            $distroOk = ($LASTEXITCODE -eq 0)
        } catch { $distroOk = $false }
    }
    if (-not $distroOk) {
        Write-Host "  [!] No working WSL distro found (or it failed to start)." -ForegroundColor Yellow
        Write-Host "      Check what's there with:  wsl -l -v" -ForegroundColor Cyan
        Write-Host "      Install one with:         wsl --install -d Ubuntu" -ForegroundColor Cyan
        Write-Host "      …then re-run me." -ForegroundColor Yellow
        return
    }
    Write-Host "  [OK] WSL distro boots" -ForegroundColor Green

    # ── 3. Run the Linux installer inside WSL (curl, wget fallback) ───────
    Write-Host "  [..] running the Linux installer inside WSL ..." -ForegroundColor DarkGray
    Write-Host ""
    $cmd = "set -e; if command -v curl >/dev/null 2>&1; then curl -fsSL $InstallUrl | bash; " +
           "elif command -v wget >/dev/null 2>&1; then wget -qO- $InstallUrl | bash; " +
           "else echo 'ERROR: need curl or wget inside WSL — run: sudo apt install curl'; exit 1; fi"
    & wsl.exe bash -lc $cmd
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "  [X] installation inside WSL failed (see output above)" -ForegroundColor Red
        return
    }

    Write-Host ""
    Write-Host "  [OK] trotzky is installed inside WSL." -ForegroundColor Green
    Write-Host ""
    Write-Host "  Use it from PowerShell like this:" -ForegroundColor DarkGray
    Write-Host "    wsl trotzky init      # one-time setup" -ForegroundColor Cyan
    Write-Host "    wsl trotzky config    # pick model (+ :forge / :cc)" -ForegroundColor Cyan
    Write-Host "    wsl trotzky start     # launch Claude Code, unchained" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  (or open a WSL shell with 'wsl' and use trotzky directly)" -ForegroundColor DarkGray
}

Install-Trotzky
