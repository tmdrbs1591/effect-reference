# Effect Reference app launcher: update if a new version is out, start the local server, open the app window.
$root = Split-Path -Parent $PSScriptRoot
$url = "http://127.0.0.1:8765"
$env:PATH = "$env:PATH;$env:USERPROFILE\.local\bin;$env:APPDATA\npm"

function Test-Server {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 "$url/api/ping" | Out-Null; return $true } catch { return $false }
}
function Find-Python($exe) {
    if (Test-Path "$root\python\$exe") { return "$root\python\$exe" }   # built-in Python (normal install)
    $c = Get-Command $exe -ErrorAction SilentlyContinue | Where-Object { $_.Source -notmatch "WindowsApps" } | Select-Object -First 1
    if ($c) { return $c.Source }
    return $null
}
$py = Find-Python "python.exe"
$pyw = Find-Python "pythonw.exe"
if (-not $pyw) { $pyw = $py }
if (-not $py) { Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show("Python not found. Run SETUP.bat again."); exit 1 }

# Auto-update (20s max; skipped silently when offline).
$mark = "$root\app\.updated"
Remove-Item $mark -ErrorAction SilentlyContinue
$p = Start-Process -FilePath $py -ArgumentList "`"$root\app\updater.py`" apply-if-newer" -WorkingDirectory $root -WindowStyle Hidden -PassThru
if (-not $p.WaitForExit(20000)) { try { $p.Kill() } catch {} }
if ((Test-Path $mark) -and (Test-Server)) {
    # New version: stop the old server so the new code is used.
    $old = (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue).OwningProcess
    if ($old) { Stop-Process -Id $old -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500 }
}

if (-not (Test-Server)) {
    Start-Process -FilePath $pyw -ArgumentList "`"$root\app\server.py`"" -WorkingDirectory $root -WindowStyle Hidden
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
