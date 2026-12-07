# 이펙트 레퍼런스 한 번에 설치:
#   irm https://raw.githubusercontent.com/tmdrbs1591/effect-reference/main/install.ps1 | iex
# 최신 릴리즈를 %LOCALAPPDATA%\EffectReference 에 받고, 설치(setup.ps1)까지 이어서 한다.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$repo = "https://github.com/tmdrbs1591/effect-reference"
$dest = if ($env:EFFECTREF_DIR) { $env:EFFECTREF_DIR } else { Join-Path $env:LOCALAPPDATA "EffectReference" }

Write-Host ""
Write-Host "  이펙트 레퍼런스 설치를 시작해요. 1~2분 걸려요. 이 창은 닫지 말아 주세요." -ForegroundColor Magenta
Write-Host ""
Write-Host "  ▶ 앱 내려받는 중" -ForegroundColor Cyan
$zip = Join-Path $env:TEMP "effect-reference.zip"
$tmp = Join-Path $env:TEMP "effect-reference-unzip"
Invoke-WebRequest -UseBasicParsing "$repo/releases/latest/download/EffectReference.zip" -OutFile $zip
if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
Expand-Archive $zip $tmp
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item -Recurse -Force "$tmp\EffectReference\*" $dest
Remove-Item -Recurse -Force $tmp, $zip

if (-not $env:EFFECTREF_NOSETUP) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File "$dest\app\setup.ps1"
}
