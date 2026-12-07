# Effect Reference app launcher: start the local server if needed, then open an app window.
$root = Split-Path -Parent $PSScriptRoot
$url = "http://127.0.0.1:8765"

function Test-Server {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 "$url/api/ping" | Out-Null; return $true } catch { return $false }
}

# Auto-update: pull the latest version from GitHub (15s max; skipped silently when offline or git is missing).
$git = (Get-Command git -ErrorAction SilentlyContinue).Source
if ($git -and (Test-Path "$root\.git")) {
    $env:GIT_TERMINAL_PROMPT = "0"
    $before = & $git -C $root rev-parse HEAD 2>$null
    $p = Start-Process -FilePath $git -ArgumentList "-C `"$root`" pull --ff-only --autostash -q" -WindowStyle Hidden -PassThru
    if (-not $p.WaitForExit(15000)) { try { $p.Kill() } catch {} }
    $after = & $git -C $root rev-parse HEAD 2>$null
    if ($before -ne $after -and (Test-Server)) {
        # New version: stop the old server so the new code is used.
        $old = (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue).OwningProcess
        if ($old) { Stop-Process -Id $old -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500 }
    }
}

if (-not (Test-Server)) {
    $py = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
    if (-not $py) { $py = (Get-Command python -ErrorAction SilentlyContinue).Source }
    if (-not $py) { Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show("Python not found."); exit 1 }
    Start-Process -FilePath $py -ArgumentList "`"$root\app\server.py`"" -WorkingDirectory $root -WindowStyle Hidden
    for ($i = 0; $i -lt 40; $i++) { if (Test-Server) { break }; Start-Sleep -Milliseconds 250 }
}

$browsers = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$b = $browsers | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($b) { Start-Process -FilePath $b -ArgumentList "--app=$url", "--window-size=1400,900" }
else { Start-Process $url }
