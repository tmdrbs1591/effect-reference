"""YouTube 채널의 모든 영상과 설명란 챕터(타임스탬프)를 공식 YouTube Data API v3 로 수집.

준비:
    프로젝트 폴더의 .env 파일에  YOUTUBE_API_KEY=발급받은키  한 줄을 저장.

사용법:
    python tools/index_channel.py @SkinSpotlights            # 전체 수집 / 갱신
    python tools/index_channel.py @SkinSpotlights --limit 50 # 최근 50개만 (테스트용)
    python tools/index_channel.py UCxxxx --name ktube --include "스킬|필살기" --exclude "스토리" --game "명조, 원신"

할당량: 영상 50개당 1 unit (5,000개 채널 ≈ 100 unit, 무료 한도 하루 10,000).
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
API = "https://www.googleapis.com/youtube/v3/"


def api_key():
    key = os.environ.get("YOUTUBE_API_KEY")
    env = ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("YOUTUBE_API_KEY="):
                key = line.split("=", 1)[1].strip()
    if not key:
        sys.exit(".env 에 YOUTUBE_API_KEY 가 없습니다.")
    return key


def call(endpoint, **params):
    params["key"] = api_key()
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


CHAPTER_RE = re.compile(r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s*[-–:|]?\s*(.+?)\s*$")


def parse_chapters(desc):
    chapters = []
    for line in desc.splitlines():
        m = CHAPTER_RE.match(line)
        if m:
            h, mnt, s, label = m.groups()
            chapters.append({"t": int(h or 0) * 3600 + int(mnt) * 60 + int(s), "label": label})
    return chapters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("handle", help="@채널핸들 또는 채널 ID(UC...)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--include", help="제목이 이 정규식에 맞는 영상만 저장 (다음 갱신 때도 유지)")
    ap.add_argument("--exclude", help="제목이 이 정규식에 맞는 영상은 제외 (다음 갱신 때도 유지)")
    ap.add_argument("--name", help="저장 파일 이름 (기본: 핸들)")
    ap.add_argument("--game", help="이 채널이 다루는 게임 설명 (AI 에게 알려 줌)")
    a = ap.parse_args()

    by_id = a.handle.startswith("UC") and len(a.handle) == 24
    handle = a.handle if by_id or a.handle.startswith("@") else "@" + a.handle
    ch = call("channels", part="contentDetails,snippet", **({"id": handle} if by_id else {"forHandle": handle}))
    if not ch.get("items"):
        sys.exit(f"채널을 찾지 못했습니다: {handle}")
    item = ch["items"][0]
    uploads = item["contentDetails"]["relatedPlaylists"]["uploads"]

    DATA.mkdir(exist_ok=True)
    name = a.name or (handle if by_id else handle[1:]).lower()
    path = DATA / f"{name}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    include = a.include if a.include is not None else old.get("include")
    exclude = a.exclude if a.exclude is not None else old.get("exclude")
    game = a.game if a.game is not None else old.get("game")
    inc = re.compile(include, re.I) if include else None
    exc = re.compile(exclude, re.I) if exclude else None
    db = {"channel": item["id"] if by_id else handle, "title": item["snippet"]["title"], "videos": {}}
    for k, v in (("include", include), ("exclude", exclude), ("game", game)):
        if v:
            db[k] = v

    token, n, kept = None, 0, 0
    while True:
        params = {"part": "snippet", "playlistId": uploads, "maxResults": 50}
        if token:
            params["pageToken"] = token
        res = call("playlistItems", **params)
        for it in res.get("items", []):
            s = it["snippet"]
            n += 1
            if (inc and not inc.search(s["title"])) or (exc and exc.search(s["title"])):
                continue
            vid = s["resourceId"]["videoId"]
            desc = s.get("description", "")
            db["videos"][vid] = {
                "id": vid,
                "title": s["title"],
                "published": s.get("publishedAt", "")[:10],
                "chapters": parse_chapters(desc),
                "description": desc[:400],
            }
            kept += 1
            if a.limit and kept >= a.limit:
                break
        print(f"\r  {n}개 확인, {kept}개 저장", end="", flush=True)
        token = res.get("nextPageToken")
        if not token or (a.limit and kept >= a.limit):
            break
    print()
    path.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"저장: {path}")


if __name__ == "__main__":
    main()
