"""이펙트 레퍼런스 자동 업데이트.

- 일반 설치(릴리즈 zip): GitHub 최신 릴리즈 태그를 VERSION 파일과 비교해서, 새 버전이면 zip 을 받아 덮어쓴다.
  검색 기록(results), API 키(.env), 올린 이미지(uploads), 내장 Python(python) 은 건드리지 않는다.
- 개발 폴더(.git 이 있는 곳): git pull 로 받는다.

명령줄: python updater.py apply-if-newer   → 새 버전이면 적용하고 "updated" 출력
"""
import http.client
import io
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REPO = "tmdrbs1591/effect-reference"
ROOT = Path(__file__).resolve().parent.parent
KEEP = {".env", "results", "uploads", "python", ".git"}
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def is_git():
    return (ROOT / ".git").exists() and shutil.which("git") is not None


def _git(*args, timeout=40):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=_NOWIN,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def current_version():
    f = ROOT / "VERSION"
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


def latest_version():
    """releases/latest 가 넘겨 주는 주소에서 태그를 읽는다 (API 호출 제한에 안 걸림)."""
    c = http.client.HTTPSConnection("github.com", timeout=10)
    try:
        c.request("HEAD", f"/{REPO}/releases/latest", headers={"User-Agent": "effect-reference-updater"})
        loc = c.getresponse().getheader("Location") or ""
    finally:
        c.close()
    return loc.rstrip("/").rsplit("/tag/", 1)[1] if "/tag/" in loc else ""


def check():
    """{'behind': 새 버전 수, 'log': [설명]}"""
    if is_git():
        if _git("fetch", "-q").returncode != 0:
            return {"behind": 0, "log": []}
        r = _git("rev-list", "--count", "HEAD..@{u}")
        n = int(r.stdout.strip() or 0) if r.returncode == 0 else 0
        log = _git("log", "--format=%s", "-n", "5", "HEAD..@{u}").stdout.strip().splitlines() if n else []
        return {"behind": n, "log": log}
    tag = latest_version()
    if tag and tag != current_version():
        return {"behind": 1, "log": [f"새 버전 {tag}"]}
    return {"behind": 0, "log": []}


def apply():
    if is_git():
        r = _git("pull", "--ff-only", "--autostash", "-q", timeout=120)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout)[-400:])
        return
    url = f"https://github.com/{REPO}/releases/latest/download/EffectReference.zip"
    req = urllib.request.Request(url, headers={"User-Agent": "effect-reference-updater"})
    data = urllib.request.urlopen(req, timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            parts = Path(info.filename).parts
            if len(parts) < 2 or info.is_dir():   # 맨 위 EffectReference/ 폴더는 벗겨낸다
                continue
            rel = Path(*parts[1:])
            if rel.parts[0] in KEEP:
                continue
            out = ROOT / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(info))


if __name__ == "__main__":
    if sys.argv[1:] == ["apply-if-newer"]:
        try:
            if check()["behind"]:
                apply()
                (ROOT / "app" / ".updated").write_text("1")  # launch.ps1 이 보고 옛 서버를 끈다
                print("updated")
        except Exception as e:  # 인터넷이 안 되면 그냥 지금 버전으로 켠다
            print("skip:", e)
