# 이펙트 레퍼런스 설치: 내장 Python 준비 → AI 프로그램 확인(없으면 Claude Code 설치·로그인) → 바로가기 → 앱 실행.
# 따로 설치할 것 없이 이 스크립트 하나로 끝나게 한다.
$root = Split-Path -Parent $PSScriptRoot
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # 다운로드 진행바가 PowerShell 5 에서 엄청 느리게 만듦
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName PresentationFramework
function Say($m, $icon = "Information") { [System.Windows.MessageBox]::Show($m, "이펙트 레퍼런스 설치", "OK", $icon) | Out-Null }
function Step($m) { Write-Host ""; Write-Host "  ▶ $m" -ForegroundColor Cyan }

try {
    # 1. Python: 앱 폴더 안에 내장 Python 을 받아 둔다 (PC 에 설치하지 않음, 관리자 권한 필요 없음)
    if (-not (Test-Path "$root\python\pythonw.exe")) {
        Step "프로그램 준비 중 (Python, 약 10MB)"
        $zip = Join-Path $env:TEMP "effectref-python.zip"
        Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip" -OutFile $zip
        Expand-Archive $zip "$root\python" -Force
        Remove-Item $zip
    }

    # 2. AI 프로그램: Claude / Codex / Gemini 중 하나. 없으면 Claude Code 를 설치하고 로그인 창을 띄운다.
    $env:PATH = "$env:PATH;$env:USERPROFILE\.local\bin;$env:APPDATA\npm"
    $ai = @("claude", "codex", "gemini") | Where-Object { Get-Command $_ -ErrorAction SilentlyContinue }
    if (-not $ai) {
        Step "AI 프로그램(Claude Code) 설치 중"
        powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://claude.ai/install.ps1 | iex"
        $env:PATH = [Environment]::GetEnvironmentVariable("PATH", "User") + ";" + [Environment]::GetEnvironmentVariable("PATH", "Machine") + ";$env:USERPROFILE\.local\bin"
        if (Get-Command claude -ErrorAction SilentlyContinue) {
            Say "Claude 로그인 창을 열게요.`n`n1. 검은 창에서 Enter 를 몇 번 눌러 진행하고, 브라우저가 열리면 Claude 계정으로 로그인해 주세요.`n2. 로그인이 끝나면 그 검은 창을 닫아 주세요.`n`n창을 닫으면 앱이 바로 열려요."
            Start-Process powershell -ArgumentList "-NoExit", "-Command", "claude" -Wait
        } else {
            Say "Claude Code 를 설치하지 못했어요. 인터넷 연결을 확인하고 다시 실행해 주세요.`n(앱은 설치됐지만 검색하려면 AI 프로그램이 필요해요)" "Warning"
        }
    }

    # 3. 바로가기: 바탕화면 + 시작 메뉴
    Step "바로가기 만드는 중"
    $sh = New-Object -ComObject WScript.Shell
    $places = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs"))
    if ($env:EFFECTREF_TEST) { $places = @() }   # 테스트 설치 때는 바로가기를 만들지 않음
    foreach ($dir in $places) {
        $s = $sh.CreateShortcut((Join-Path $dir "이펙트 레퍼런스.lnk"))
        $s.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
        $s.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$root\app\launch.ps1`""
        $s.WorkingDirectory = $root
        $s.IconLocation = "$root\app\icon.ico"
        $s.WindowStyle = 7
        $s.Save()
    }

    # 4. 앱 실행
    Step "설치 완료! 앱을 여는 중"
    if (-not $env:EFFECTREF_TEST) { Start-Process powershell -ArgumentList "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", "`"$root\app\launch.ps1`"" -WindowStyle Hidden }
} catch {
    Say "설치 중에 문제가 생겼어요. 인터넷 연결을 확인하고 다시 실행해 주세요.`n`n$($_.Exception.Message)" "Error"
    exit 1
}
