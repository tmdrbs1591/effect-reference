# Effect Reference one-line installer:
#   irm https://raw.githubusercontent.com/tmdrbs1591/effect-reference/main/install.ps1 | iex
# Installs to %USERPROFILE%\EffectReference (git clone, or ZIP download when Git is missing), then runs SETUP.
$ErrorActionPreference = "Stop"
$repo = "https://github.com/tmdrbs1591/effect-reference"
$dest = if ($env:EFFECTREF_DIR) { $env:EFFECTREF_DIR } else { Join-Path $env:USERPROFILE "EffectReference" }
$env:GIT_TERMINAL_PROMPT = "0"
$git = (Get-Command git -ErrorAction SilentlyContinue).Source

Write-Host "Installing Effect Reference to $dest ..."
if ($git -and (Test-Path "$dest\.git")) {
    & $git -C $dest pull --ff-only --autostash -q
} elseif ($git -and -not (Test-Path $dest)) {
    & $git clone -q "$repo.git" $dest
    if ($LASTEXITCODE -ne 0) { throw "git clone failed" }
} else {
    $zip = Join-Path $env:TEMP "effect-reference.zip"
    $tmp = Join-Path $env:TEMP "effect-reference-unzip"
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -UseBasicParsing "$repo/releases/latest/download/EffectReference.zip" -OutFile $zip
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    Expand-Archive $zip $tmp
    New-Item -ItemType Directory -Force $dest | Out-Null
    Copy-Item -Recurse -Force "$tmp\EffectReference\*" $dest
    Remove-Item -Recurse -Force $tmp, $zip
}
Write-Host "Done. Running setup ..."
if (-not $env:EFFECTREF_NOSETUP) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File "$dest\app\setup.ps1"
}
