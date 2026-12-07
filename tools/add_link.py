"""유튜브 링크로 레퍼런스 추가.

사용법:
    python tools/add_link.py <링크> [<링크> ...]           # 영상만 추가 (data/added.json)
    python tools/add_link.py <링크> --channel              # 그 영상의 채널 전체 (이펙트 관련 영상만)

링크: youtu.be/ID, youtube.com/watch?v=ID, youtube.com/shorts/ID, youtube.com/@핸들, youtube.com/channel/UC...
마지막 줄에  RESULT {json}  을 출력한다.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from index_channel import DATA, ROOT, call, parse_chapters  # noqa: E402

DEFAULT_INCLUDE = (r"이펙트|스킬|필살기|궁극기|궁\b|공명 ?해방|버스트|컷신|모션|평타|기술|"
                   r"VFX|Effect|Skill|Ultimate|Ability|Abilities|Spotlight|Burst|Moveset|Showcase")
DEFAULT_EXCLUDE = r"스토리|메세지|메시지|추억|음성|생일|신뢰도|동행|Voice Lines?|Story"


def parse(url):
    url = url.strip()
    for pat in (r"youtu\.be/([\w-]{11})", r"[?&]v=([\w-]{11})", r"/shorts/([\w-]{11})", r"/live/([\w-]{11})", r"/embed/([\w-]{11})"):
        m = re.search(pat, url)
        if m:
            return "video", m.group(1)
    m = re.search(r"/channel/(UC[\w-]{22})", url)
    if m:
        return "channel", m.group(1)
    m = re.search(r"youtube\.com/(@[^/?#\s]+)", url)
    if m:
        return "channel", urllib_unquote(m.group(1))
    if re.fullmatch(r"[\w-]{11}", url):
        return "video", url
    raise SystemExit(f"유튜브 링크로 보이지 않아요: {url}")


def urllib_unquote(s):
    import urllib.parse
    return urllib.parse.unquote(s)


def result(**kw):
    print("RESULT " + json.dumps(kw, ensure_ascii=False))


def add_videos(ids):
    path = DATA / "added.json"
    db = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "channel": "added", "title": "직접 추가한 영상", "manual": True, "videos": {}}
    added = []
    for i in range(0, len(ids), 50):
        res = call("videos", part="snippet", id=",".join(ids[i:i + 50]))
        for it in res.get("items", []):
            s = it["snippet"]
            desc = s.get("description", "")
            db["videos"][it["id"]] = {"id": it["id"], "title": s["title"], "published": s.get("publishedAt", "")[:10],
                                      "chapters": parse_chapters(desc), "description": desc[:400],
                                      "from": s.get("channelTitle", "")}
            added.append({"title": s["title"], "chapters": len(parse_chapters(desc))})
    if not added:
        raise SystemExit("영상을 찾지 못했어요. 비공개이거나 삭제된 영상일 수 있어요.")
    DATA.mkdir(exist_ok=True)
    path.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    return added


def add_channel(kind, ref):
    if kind == "video":
        it = call("videos", part="snippet", id=ref).get("items")
        if not it:
            raise SystemExit("영상을 찾지 못했어요.")
        ref = it[0]["snippet"]["channelId"]
    if ref.startswith("@"):
        ch = call("channels", part="snippet", forHandle=ref).get("items")
    else:
        ch = call("channels", part="snippet", id=ref).get("items")
    if not ch:
        raise SystemExit("채널을 찾지 못했어요.")
    cid, title = ch[0]["id"], ch[0]["snippet"]["title"]
    for f in DATA.glob("*.json"):  # 이미 있는 채널이면 그 파일을 갱신
        db = json.loads(f.read_text(encoding="utf-8"))
        if db.get("channel") in (cid, ref) or (db.get("channel", "").lower() == (ch[0]["snippet"].get("customUrl") or "").lower()):
            name = f.stem
            break
    else:
        name = "ch_" + cid[2:12].lower()
    args = [sys.executable, str(ROOT / "tools/index_channel.py"), cid, "--name", name]
    if not (DATA / f"{name}.json").exists():
        args += ["--include", DEFAULT_INCLUDE, "--exclude", DEFAULT_EXCLUDE]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise SystemExit((p.stdout + p.stderr)[-500:])
    db = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
    return title, len(db["videos"]), sum(1 for v in db["videos"].values() if v["chapters"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("links", nargs="+")
    ap.add_argument("--channel", action="store_true", help="링크의 채널 전체(이펙트 관련 영상만)를 추가")
    a = ap.parse_args()
    parsed = [parse(u) for u in a.links]
    if a.channel or any(k == "channel" for k, _ in parsed):
        out = []
        for k, ref in parsed:
            title, n, nch = add_channel(k, ref)
            out.append({"channel": title, "videos": n, "with_chapters": nch})
        result(kind="channel", items=out)
    else:
        added = add_videos([ref for _, ref in parsed])
        result(kind="video", items=added)


if __name__ == "__main__":
    main()
