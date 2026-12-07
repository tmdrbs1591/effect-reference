# 이펙트 레퍼런스 설치: 필요한 프로그램을 확인하고 바탕화면 아이콘을 만든다.
$root = Split-Path -Parent $PSScriptRoot
Add-Type -AssemblyName PresentationFramework
function Say($m, $icon = "Information") { [System.Windows.MessageBox]::Show($m, "이펙트 레퍼런스 설치", "OK", $icon) | Out-Null }

$problems = @()
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    $problems += "- Python 이 없어요. https://www.python.org/downloads/ 에서 설치하고, 설치 화면의 'Add python.exe to PATH' 를 꼭 체크해 주세요."
}
$ai = @("claude", "codex", "gemini") | Where-Object { Get-Command $_ -ErrorAction SilentlyContinue }
if (-not $ai) {
    $problems += "- AI 프로그램이 없어요. 아래 중 평소 쓰는 것 하나를 설치하고, 한 번 실행해서 로그인해 주세요.`n    Claude Code : irm https://claude.ai/install.ps1 | iex`n    Codex       : npm install -g @openai/codex`n    Gemini CLI  : npm install -g @google/gemini-cli"
}
if ($problems.Count) {
    Say ("설치 전에 아래 항목을 먼저 준비해 주세요. 준비한 뒤 SETUP.bat 을 다시 실행하면 돼요.`n`n" + ($problems -join "`n`n")) "Warning"
    exit 1
}

# 자동 업데이트: 압축으로 받은 폴더를 GitHub 저장소와 연결해서, 앱을 켤 때마다 최신 버전을 받게 한다.
$repo = "https://github.com/tmdrbs1591/effect-reference.git"
$updNote = ""
$git = (Get-Command git -ErrorAction SilentlyContinue).Source
if (-not $git) {
    $updNote = "`n`n※ Git 이 없어서 자동 업데이트는 꺼져 있어요. https://git-scm.com/download/win 에서 설치한 뒤 SETUP.bat 을 다시 실행하면 켜져요."
} elseif (-not (Test-Path "$root\.git")) {
    $env:GIT_TERMINAL_PROMPT = "0"
    & $git -C $root init -q -b main
    & $git -C $root remote add origin $repo
    & $git -C $root fetch -q origin main
    if ($LASTEXITCODE -eq 0) {
        & $git -C $root checkout -q -f -B main origin/main
        $updNote = "`n`n자동 업데이트를 켰어요. 앱을 켤 때마다 최신 버전을 받아요."
    } else {
        Remove-Item -Recurse -Force "$root\.git"
        $updNote = "`n`n※ 인터넷 연결 문제로 자동 업데이트를 켜지 못했어요. 나중에 SETUP.bat 을 다시 실행해 주세요."
    }
}

$lnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "이펙트 레퍼런스.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$s.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$root\app\launch.ps1`""
$s.WorkingDirectory = $root
$s.IconLocation = "$root\app\icon.ico"
$s.WindowStyle = 7
$s.Save()
Say "설치가 끝났어요. 사용할 수 있는 AI: $($ai -join ', ')`n`n바탕화면의 '이펙트 레퍼런스' 아이콘으로 실행하세요.`n`n이 폴더는 지우거나 옮기지 마세요. 옮겼다면 SETUP.bat 을 다시 실행하면 돼요.$updNote"
