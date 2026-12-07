"""수집된 채널 데이터에서 영상 검색.

사용법 (여러 단어는 모두 포함해야 매칭, 여러 번 주면 OR):
    python tools/search.py "Nami"                       # 나미가 나오는 모든 영상
    python tools/search.py "Nami" "Nautilus" --top 5     # 나미 또는 노틸러스, 각각 최대 5개
    python tools/search.py "Winter" --chapter R          # 제목에 Winter, R 챕터 시간 함께 출력
    python tools/search.py "Star Guardian" --all         # PBE/구버전/음성 영상도 포함

출력: 한 줄에 한 영상  id | 날짜 | 제목 | 챕터들(초)
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")

SKIP = re.compile(r"Pre-Release|PBE|\(OLD\)|Voice|Chroma Pack|Chromas$|Ability Preview|Patch Preview", re.I)


def load():
    vids = []
    for f in (ROOT / "data").glob("*.json"):
        db = json.loads(f.read_text(encoding="utf-8"))
        for v in db["videos"].values():
            v["channel"] = db["channel"]
            vids.append(v)
    return vids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries", nargs="+")
    ap.add_argument("--top", type=int, default=8, help="쿼리당 최대 개수")
    ap.add_argument("--chapter", help="이 단어가 들어간 챕터만 표시 (예: R, Q, Recall)")
    ap.add_argument("--all", action="store_true", help="PBE/구버전 등도 포함")
    a = ap.parse_args()

    vids = load()
    for q in a.queries:
        words = q.lower().split()
        hits = [v for v in vids if all(w in v["title"].lower() for w in words)]
        if not a.all:
            hits = [v for v in hits if not SKIP.search(v["title"])]
        # 챕터 있는 것 우선, 그 다음 최신순
        hits.sort(key=lambda v: (bool(v.get("chapters")), v.get("published", "")), reverse=True)
        print(f"## {q}  ({len(hits)}개 중 {min(len(hits), a.top)}개)")
        for v in hits[: a.top]:
            chs = v.get("chapters", [])
            if a.chapter:
                key = a.chapter.lower()
                chs = [c for c in chs if re.search(r"\b" + re.escape(key) + r"\b", c["label"].lower())]
            ch = ", ".join(f'{c["label"]}@{c["t"]}' for c in chs) or "(챕터 없음)"
            print(f'{v["id"]} | {v.get("published","")} | {v["title"]} | {ch}')


if __name__ == "__main__":
    main()
