"""이펙트 레퍼런스 앱 - 로컬 서버.

http://127.0.0.1:8765 에서 앱 화면을 제공하고, 검색 요청이 오면
Claude / Codex / Gemini CLI 중 하나를 백그라운드로 실행해 결과 JSON 을 만든다.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
RESULTS = ROOT / "results"
DATA = ROOT / "data"
UPLOADS = ROOT / "uploads"   # 이미지 검색용 임시 파일 (검색이 끝나면 지움)
PORT = 8765
RESULTS.mkdir(exist_ok=True)

JOBS = {}          # id -> {status, slug, error, started, log}
_titles = {}       # video id -> title
_titles_mtime = 0


def titles():
    global _titles, _titles_mtime
    m = max((f.stat().st_mtime for f in DATA.glob("*.json")), default=0)
    if m != _titles_mtime:
        t = {}
        for f in DATA.glob("*.json"):
            for v in json.loads(f.read_text(encoding="utf-8"))["videos"].values():
                t[v["id"]] = v["title"]
        _titles, _titles_mtime = t, m
    return _titles


def data_stats():
    n, ch, chans = 0, 0, []
    for f in DATA.glob("*.json"):
        db = json.loads(f.read_text(encoding="utf-8"))
        vids = db["videos"].values()
        n += len(vids)
        ch += sum(1 for v in vids if v.get("chapters"))
        chans.append({"name": f.stem, "handle": db["channel"], "title": db.get("title", db["channel"]), "videos": len(vids),
                      "manual": bool(db.get("manual")),
                      "updated": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d")})
    return {"videos": n, "with_chapters": ch, "channels": chans}


# ---------------------------------------------------------------------------
# AI 엔진: 도구 실행 없이 "프롬프트 → 텍스트" 만 쓰므로 Claude / Codex / Gemini 모두 같은 방식으로 동작.
# 영상 검색은 서버가 직접 하고, AI 는 (1) 검색어 계획 (2) 후보 중 선별 두 번만 답한다.
# 프롬프트는 stdin 으로 넘긴다 (Windows 에서 명령줄 인자는 첫 줄바꿈에서 잘림).
ENGINES = {
    "claude": {"label": "Claude", "exe": "claude", "cmd": ["claude", "-p", "--output-format", "text"]},
    "codex": {"label": "Codex", "exe": "codex",
              "cmd": ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only", "-"]},
    "gemini": {"label": "Gemini", "exe": "gemini",
               "cmd": ["gemini", "-p", "Follow the instructions given on stdin.", "--output-format", "text"]},
}


def available_engines():
    return [{"id": k, "label": v["label"]} for k, v in ENGINES.items() if shutil.which(v["exe"])]


def ask_ai(engine, prompt, timeout=600, cmd=None, cwd=None):
    e = ENGINES[engine]
    p = subprocess.run(cmd or e["cmd"], cwd=cwd or ROOT, input=prompt, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, shell=(sys.platform == "win32"),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = p.stdout or ""
    m = re.search(r"\{.*\}", out, re.S)  # 답변 안의 JSON 덩어리
    if not m:
        raise RuntimeError(f"{e['label']} 응답에서 결과를 읽지 못했어요.\n" + (out[-600:] + "\n" + (p.stderr or "")[-600:]).strip())
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        raise RuntimeError(f"{e['label']} 응답 형식이 올바르지 않아요.\n" + out[-600:])


SKIP = re.compile(r"Pre-Release|PBE|\(OLD\)|Voice|Chroma Pack|Chromas$|Ability Preview|Patch Preview", re.I)
_vids = []
_vids_mtime = 0


_meta = {}


def _game_of(stem, db, v):
    """영상이 어느 게임 것인지 (결과 화면 필터용). 채널 설명과 제목에서 뽑는다."""
    if stem == "skinspotlights":
        return "TFT" if re.search(r"Little Legend|TFT|Teamfight", v.get("title", ""), re.I) else "리그 오브 레전드"
    m = re.match(r"^\s*\[([^\]]+)\]", v.get("title", ""))
    if m:
        return m.group(1).strip()
    m = re.match(r"^\s*([^(,]+?)\s*\(", db.get("game") or "")
    return m.group(1).strip() if m else ""


def videos():
    global _vids, _vids_mtime, _meta
    m = max((f.stat().st_mtime for f in DATA.glob("*.json")), default=0)
    if m != _vids_mtime:
        _vids, _meta = [], {}
        for f in DATA.glob("*.json"):
            db = json.loads(f.read_text(encoding="utf-8"))
            for v in db["videos"].values():
                _vids.append(v)
                _meta[v["id"]] = {"source": db.get("title") or db.get("channel") or f.stem,
                                  "game": _game_of(f.stem, db, v), "published": (v.get("published") or "")[:10]}
        _vids_mtime = m
    return _vids


FLASHY = re.compile(r"궁극기|필살기|컷신|공명 ?해방|해방|버스트|Ultimate|Legendary|Mythic|Prestige|Exalted|Transcendent|Spirit Blossom|Star Guardian|Battle Academia|Arcana|Inkshadow|Faerie|Cosmic|Dark Star|High Noon|Elderwood", re.I)


def showcase(n=72):
    """첫 화면 배경용: 화려한 스킬·궁극기·스킨 영상 위주로 골고루 뽑은 영상 id 목록."""
    import random
    vids = [v for v in videos() if not SKIP.search(v.get("title", ""))]
    M = _meta  # videos() 가 방금 채워 둔 메타 (영상마다 파일을 다시 확인하지 않게)
    src = lambda v: M.get(v["id"], {}).get("source")
    flashy = [v for v in vids if FLASHY.search(v.get("title", ""))]
    lol = sorted((v for v in flashy if src(v) == "SkinSpotlights" and M.get(v["id"], {}).get("game") != "TFT"),
                 key=lambda v: v.get("published", ""), reverse=True)[:150]
    other = [v for v in flashy if src(v) != "SkinSpotlights"]
    seen = {v["id"] for v in other}
    other += [v for v in vids if src(v) != "SkinSpotlights" and v["id"] not in seen]
    rnd = random.Random()
    pick = rnd.sample(other, min(len(other), n // 2))
    pick += rnd.sample(lol, min(len(lol), n - len(pick)))
    rnd.shuffle(pick)
    return [{"id": v["id"], "game": M.get(v["id"], {}).get("game", "")} for v in pick]


def video_meta(vid):
    videos()
    return _meta.get(vid, {})


def search(query, top=5):
    """제목 + 챕터 이름에서 검색. 모든 단어가 들어 있어야 매칭. (영상, 매칭된 챕터들) 목록."""
    words = query.lower().split()
    out = []
    for v in videos():
        if SKIP.search(v["title"]):
            continue
        title = v["title"].lower()
        chs = v.get("chapters", [])
        text = title + " " + " ".join(c["label"].lower() for c in chs)
        if not all(w in text for w in words):
            continue
        rest = [w for w in words if w not in title]
        matched = [c for c in chs if rest and all(w in c["label"].lower() for w in rest)]
        out.append((v, matched))
    out.sort(key=lambda x: (bool(x[1]), bool(x[0].get("chapters")), x[0].get("published", "")), reverse=True)
    return out[:top]


def sources_text():
    """AI 에게 알려 줄 레퍼런스 출처 설명. LoL 외 채널은 영상 제목 목록까지."""
    parts = []
    for f in sorted(DATA.glob("*.json")):
        db = json.loads(f.read_text(encoding="utf-8"))
        vids = list(db["videos"].values())
        if f.stem == "skinspotlights":
            parts.append(f"- SkinSpotlights ({len(vids)}개): League of Legends 스킨 소개 영상(영어 제목, 예: 'Winterblessed Annie Skin Spotlight')과 "
                         "TFT 리틀 레전드 영상. 챕터는 Q/W/E/R Ability, Recall 등.")
        else:
            titles = "\n    ".join(v["title"] for v in vids[:200])
            parts.append(f"- {db.get('title')} ({len(vids)}개): {db.get('game', '')}\n    {titles}")
    return "\n".join(parts)


def mapping_guide():
    """SKILL.md 의 3단계(후보 매핑) 설명을 프롬프트에 넣는다."""
    try:
        s = (ROOT / ".claude/skills/effect-ref/SKILL.md").read_text(encoding="utf-8")
        m = re.search(r"3\. \*\*후보 매핑\*\*.*?(?=\n4\. )", s, re.S)
        return m.group(0) if m else ""
    except OSError:
        return ""


PLAN_PROMPT = """너는 게임 이펙트(VFX) 레퍼런스 큐레이터다. 파일을 읽거나 명령을 실행하지 말고, 아래 내용만 보고 답한다.
레퍼런스 영상은 아래 유튜브 채널들에서 모은 것이다. 영상 설명란의 챕터(타임스탬프)까지 검색된다.
{sources}

할 일: 요청(기획서)에서 필요한 이펙트를 항목별로 나누고, 항목마다 영상 제목 검색어를 정한다.
{guide}

검색어 규칙:
- 영상 제목 + 챕터 이름에 대한 부분 일치 검색. 한 검색어 안의 단어는 모두 들어 있어야 한다.
- LoL: 챔피언 이름·스킨 라인 이름(영어). 예: "Annie", "Winterblessed Annie", "Little Legends"
- 다른 게임: 위 제목 목록에 보이는 단어나 캐릭터 이름을 쓴다. 예: "명조 카를로타", "원신 궁", "스타레일 필살기", "Carlotta"
- "explosion", "불" 같은 일반 단어는 제목에 거의 없으니 쓰지 않는다.
- 항목마다 검색어 5~10개. 요청이 특정 게임 스타일(애니메 풍, 서브컬처 등)이면 그 게임 영상 검색어를 꼭 넣고, 아니어도 1~2개는 다른 게임 검색어를 섞는다.

아래 JSON 하나만 출력한다. 다른 말은 쓰지 않는다.
{{"title": "한국어 제목", "brief": "요청 한두 줄 요약 (한국어)",
 "sections": [{{"effect": "항목 이름 (한국어)", "need": "필요한 모양·느낌 (한국어)",
   "queries": ["Annie", "Winterblessed Annie"], "ideas": "어떤 챔피언의 어떤 스킬을 노리는지 짧게"}}]}}

=== 요청 / 기획서 ===
{request}
"""

PICK_PROMPT = """너는 게임 이펙트(VFX) 레퍼런스 큐레이터다. 파일을 읽거나 명령을 실행하지 말고, 아래 내용만 보고 답한다.
요청과 항목별 후보 영상 목록이 있다. 후보 줄 형식: 영상id | 제목 | 챕터이름@초, ...
항목마다 후보 중에서 가장 참고할 만한 3~6개를 고른다. 서로 다른 해석(색, 크기, 스타일)이 섞이게 한다.
- id 는 후보 목록에 있는 것만. t 는 그 영상의 챕터 초(가장 관련 있는 스킬 챕터). 챕터가 없으면 0.
- label 은 고른 챕터 이름 (예: "R Ability"). 모음 영상이면 스킨 이름.
- why 는 한국어로 "이 영상의 어떤 부분을 참고하면 되는지" 구체적으로 한두 문장. 연출을 확실히 모르면 끝에 "(확인 필요)".
- 후보가 마땅치 않은 항목은 items 를 적게 둬도 된다.

아래 JSON 하나만 출력한다. 다른 말은 쓰지 않는다.
{{"title": "{title}", "brief": "{brief}",
 "sections": [{{"effect": "...", "need": "...", "items": [{{"id": "...", "t": 0, "label": "...", "why": "..."}}]}}]}}

=== 요청 / 기획서 ===
{request}

=== 항목별 후보 ===
{candidates}
"""


DESCRIBE_PROMPT = """너는 게임 이펙트(VFX) 아티스트다. 첨부된 이미지 파일 {name} 을 보고, 그 안의 이펙트(스킬 연출)를 다른 사람이 레퍼런스를 찾을 수 있게 글로 설명한다.
{how}
이미지 말고 다른 파일은 열지 말고, 명령도 실행하지 않는다.
설명할 것: 이펙트의 종류(투사체·장판·폭발·오라·베기 등), 모양, 색, 질감(불·얼음·번개·마법진 등), 움직임으로 보이는 것, 그림체(실사·애니메·카툰 등), 어떤 게임/캐릭터 느낌인지.
사용자 메모: {note}

아래 JSON 하나만 출력한다. 다른 말은 쓰지 않는다.
{{"summary": "이미지 속 이펙트 한 줄 요약 (한국어)", "effects": ["이펙트 설명 1 (한국어, 모양·색·움직임 포함)", "..."], "style": "그림체·게임 느낌"}}
"""


def image_cmd(engine, path):
    """엔진마다 이미지를 읽히는 방법이 다르다."""
    base = list(ENGINES[engine]["cmd"])
    if engine == "claude":
        return base + ["--allowedTools", "Read"], f"Read 도구로 이미지 파일 {path} 를 먼저 열어 본다."
    if engine == "codex":
        return base[:-1] + ["-i", str(path), "-"], "이미지는 이 메시지에 첨부되어 있다."
    if engine == "gemini":
        return ["gemini", "-p", f"@{path.name} Follow the instructions given on stdin.", "--output-format", "text"], \
            "이미지는 이 메시지에 첨부되어 있다."
    return base, ""


def describe_image(engine, path, note):
    cmd, how = image_cmd(engine, path)
    d = ask_ai(engine, DESCRIBE_PROMPT.format(name=path.name, how=how, note=note or "(없음)"), cmd=cmd, cwd=path.parent)
    effects = [str(x) for x in d.get("effects", []) if str(x).strip()]
    if not effects and not d.get("summary"):
        raise RuntimeError("이미지에서 이펙트를 읽지 못했어요. 다른 이미지로 해 보세요.")
    lines = [f"[이미지로 검색] {d.get('summary', '')}".strip()]
    lines += [f"- {x}" for x in effects]
    if d.get("style"):
        lines.append(f"그림체/느낌: {d['style']}")
    return "\n".join(lines)


def run_job(jid, request, engine, image=None, exclude=None):
    job = JOBS[jid]
    label = ENGINES[engine]["label"]
    note = request
    try:
        if image:
            job["stage"] = f"{label}가 이미지를 보는 중"
            desc = describe_image(engine, image, note)
            request = desc + (f"\n\n사용자 메모: {note}" if note else "")
        job["stage"] = f"{label}가 기획서를 이펙트별로 나누는 중"
        plan = ask_ai(engine, PLAN_PROMPT.format(guide=mapping_guide(), sources=sources_text(), request=request))

        job["stage"] = "영상 목록에서 후보를 찾는 중"
        known, blocks = {}, []
        for sec in plan.get("sections", []):
            seen, lines = set(), []
            for q in sec.get("queries", [])[:10]:
                for v, matched in search(str(q)):
                    if v["id"] in seen or v["id"] in (exclude or ()):
                        continue
                    seen.add(v["id"])
                    known[v["id"]] = v
                    chs = matched + [c for c in v.get("chapters", []) if c not in matched]
                    ch = ", ".join(f'{c["label"]}@{c["t"]}' for c in chs[:24]) or "(챕터 없음)"
                    lines.append(f'{v["id"]} | {v["title"]} | {ch}')
            blocks.append(f'## {sec.get("effect")}\n필요: {sec.get("need")}\n노리는 것: {sec.get("ideas", "")}\n'
                          + ("\n".join(lines[:30]) or "(후보 없음)"))
        if not known:
            raise RuntimeError("맞는 영상을 찾지 못했어요. 요청을 조금 더 구체적으로 적어 주세요.")

        job["stage"] = f"{label}가 후보 중에서 고르는 중"
        spec = ask_ai(engine, PICK_PROMPT.format(title=plan.get("title", "이펙트 레퍼런스"),
                                                 brief=plan.get("brief", ""), request=request,
                                                 candidates="\n\n".join(blocks)))
        # 후보에 없는 영상·잘못된 시간은 걸러낸다
        for sec in spec.get("sections", []):
            good = []
            for it in sec.get("items", []):
                v = known.get(it.get("id"))
                if not v:
                    continue
                try:
                    it["t"] = max(0, int(it.get("t") or 0))
                except (TypeError, ValueError):
                    it["t"] = 0
                good.append(it)
            sec["items"] = good
        spec["sections"] = [s for s in spec.get("sections", []) if s["items"]]
        if not spec["sections"]:
            raise RuntimeError(f"{label}가 고른 영상이 없어요. 다시 시도해 주세요.")
        spec.update(request=request, engine=label, created=datetime.now().strftime("%Y-%m-%d %H:%M"))
        slug = datetime.now().strftime("%Y%m%d-%H%M%S")
        if image:
            spec.update(note=note, image=slug + image.suffix)
            shutil.copyfile(image, RESULTS / (slug + image.suffix))
        (RESULTS / f"{slug}.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        job.update(status="done", slug=slug)
    except subprocess.TimeoutExpired:
        job.update(status="error", error="시간이 너무 오래 걸려 중단했어요.")
    except FileNotFoundError:
        job.update(status="error", error=f"{label} 프로그램을 찾지 못했어요.")
    except Exception as e:
        job.update(status="error", error=str(e))
    finally:
        if image:
            try:
                image.unlink()
            except OSError:
                pass


def run_index(jid):
    job = JOBS[jid]
    env = ROOT / ".env"
    if not (env.exists() and "YOUTUBE_API_KEY=AIza" in env.read_text(encoding="utf-8")):
        job.update(status="error", error="YouTube API 키가 없어서 새 영상을 가져올 수 없어요. 검색은 지금 있는 영상으로 계속 쓸 수 있어요. (사용법.txt 참고)")
        return
    try:
        for f in DATA.glob("*.json"):
            db = json.loads(f.read_text(encoding="utf-8"))
            if db.get("manual"):
                continue
            handle = db["channel"]
            p = subprocess.run([sys.executable, "tools/index_channel.py", handle, "--name", f.stem], cwd=ROOT,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
            if p.returncode:
                raise RuntimeError(p.stdout[-400:] + p.stderr[-400:])
        job.update(status="done")
    except Exception as e:
        job.update(status="error", error=str(e))


def has_key():
    env = ROOT / ".env"
    return env.exists() and "YOUTUBE_API_KEY=AIza" in env.read_text(encoding="utf-8")


def run_add(jid, url, whole):
    job = JOBS[jid]
    if not has_key():
        job.update(status="error", error="링크로 추가하려면 YouTube API 키가 필요해요. (사용법.txt의 '새 영상 가져오기' 참고)")
        return
    args = [sys.executable, "tools/add_link.py", url] + (["--channel"] if whole else [])
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        m = re.search(r"^RESULT (.+)$", p.stdout, re.M)
        if m:
            job.update(status="done", result=json.loads(m.group(1)))
        else:
            job.update(status="error", error=((p.stdout or "") + (p.stderr or "")).strip()[-500:] or "추가하지 못했어요.")
    except Exception as e:
        job.update(status="error", error=str(e))


def list_results():
    out = []
    for f in sorted(RESULTS.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
            out.append({"slug": f.stem, "title": s.get("title", f.stem),
                        "created": s.get("created") or datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                        "count": sum(len(x.get("items", [])) for x in s.get("sections", []))})
        except Exception:
            pass
    return out


SLUG_RE = re.compile(r"^[\w\-]+$")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self.send(200, (APP / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/icon.svg":
            return self.send(200, (APP / "icon.svg").read_bytes(), "image/svg+xml")
        if path == "/api/ping":
            return self.send(200, {"ok": True})
        if path == "/api/showcase":
            return self.send(200, showcase())
        if path == "/api/update":
            if not UPD["busy"] and time.time() - UPD["checked"] > 600:
                UPD["busy"] = True
                threading.Thread(target=check_update, daemon=True).start()
            return self.send(200, {k: UPD[k] for k in ("behind", "log", "enabled")})
        if path == "/api/engines":
            return self.send(200, available_engines())
        if path == "/api/stats":
            return self.send(200, dict(data_stats(), has_key=has_key()))
        if path == "/api/results":
            return self.send(200, list_results())
        m = re.match(r"^/api/result/(.+)$", path)
        if m and SLUG_RE.match(m.group(1)):
            f = RESULTS / f"{m.group(1)}.json"
            if not f.exists():
                return self.send(404, {"error": "없음"})
            spec = json.loads(f.read_text(encoding="utf-8"))
            t = titles()
            byid = {v["id"]: v for v in videos()}
            for s in spec.get("sections", []):
                for it in s.get("items", []):
                    it["title"] = t.get(it["id"], it.get("title", it["id"]))
                    # 반복 재생 구간 끝 = 다음 챕터 시작 (없으면 15초 뒤), 최대 40초
                    start = int(it.get("t") or 0)
                    nxt = [c["t"] for c in byid.get(it["id"], {}).get("chapters", []) if c["t"] > start]
                    it["end"] = min(min(nxt) if nxt else start + 15, start + 40)
                    for k, val in video_meta(it["id"]).items():
                        it.setdefault(k, val)
            return self.send(200, spec)
        m = re.match(r"^/api/image/([\w\-]+\.(png|jpg|webp|gif))$", path)
        if m and (RESULTS / m.group(1)).exists():
            ct = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}[m.group(2)]
            return self.send(200, (RESULTS / m.group(1)).read_bytes(), ct)
        m = re.match(r"^/api/job/(.+)$", path)
        if m and m.group(1) in JOBS:
            j = JOBS[m.group(1)]
            return self.send(200, {k: j.get(k) for k in ("status", "slug", "error", "started", "kind", "stage", "result", "image")})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/search":
            req = (body.get("request") or "").strip()
            img = body.get("image") or ""
            if not req and not img:
                return self.send(400, {"error": "요청 내용이 비어 있어요."})
            engine = body.get("engine") or "claude"
            if engine not in ENGINES or not shutil.which(ENGINES[engine]["exe"]):
                return self.send(400, {"error": "선택한 AI 프로그램이 이 PC에 설치되어 있지 않아요."})
            jid = uuid.uuid4().hex[:8]
            path = None
            if img:
                m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", img, re.S)
                if not m:
                    return self.send(400, {"error": "PNG·JPG·WEBP·GIF 이미지만 쓸 수 있어요."})
                raw = base64.b64decode(m.group(2))
                if len(raw) > 15 * 1024 * 1024:
                    return self.send(400, {"error": "이미지가 너무 커요 (15MB까지)."})
                UPLOADS.mkdir(exist_ok=True)
                path = UPLOADS / f"{jid}.{'jpg' if m.group(1) == 'jpeg' else m.group(1)}"
                path.write_bytes(raw)
            exclude = {str(x) for x in (body.get("exclude") or [])[:20]}
            JOBS[jid] = {"status": "running", "started": time.time(), "kind": "search", "stage": "시작하는 중",
                         "image": bool(path)}
            threading.Thread(target=run_job, args=(jid, req[:20000], engine, path, exclude), daemon=True).start()
            return self.send(200, {"job": jid})
        if self.path == "/api/update":
            if any(j["status"] == "running" for j in JOBS.values()):
                return self.send(400, {"error": "검색이나 영상 받기가 끝난 뒤에 업데이트해 주세요."})
            r = git("pull", "--ff-only", "--autostash", "-q", timeout=120)
            if r.returncode != 0:
                return self.send(400, {"error": "업데이트를 받지 못했어요.\n" + (r.stderr or r.stdout)[-400:]})
            UPD.update(behind=0, log=[])
            self.send(200, {"ok": True})
            # 요청 처리 스레드는 daemon 이라 그대로 두면 새 서버를 띄우기 전에 같이 꺼진다
            threading.Thread(target=restart_server, daemon=False).start()
            return
        if self.path == "/api/reindex":
            jid = uuid.uuid4().hex[:8]
            JOBS[jid] = {"status": "running", "started": time.time(), "kind": "index"}
            threading.Thread(target=run_index, args=(jid,), daemon=True).start()
            return self.send(200, {"job": jid})
        if self.path == "/api/add":
            url = (body.get("url") or "").strip()
            if not url:
                return self.send(400, {"error": "링크가 비어 있어요."})
            jid = uuid.uuid4().hex[:8]
            JOBS[jid] = {"status": "running", "started": time.time(), "kind": "add"}
            threading.Thread(target=run_add, args=(jid, url[:500], bool(body.get("whole"))), daemon=True).start()
            return self.send(200, {"job": jid})
        m = re.match(r"^/api/source/delete/([\w\-]+)$", self.path)
        if m:
            f = DATA / f"{m.group(1)}.json"
            if f.exists():
                f.unlink()
            return self.send(200, {"ok": True})
        m = re.match(r"^/api/delete/(.+)$", self.path)
        if m and SLUG_RE.match(m.group(1)):
            for ext in (".json", ".html", ".png", ".jpg", ".webp", ".gif"):
                f = RESULTS / f"{m.group(1)}{ext}"
                if f.exists():
                    f.unlink()
            return self.send(200, {"ok": True})
        self.send(404, {"error": "not found"})


LAST_SEEN = [time.time()]
IDLE_EXIT = 20 * 60  # 앱 창을 닫고 20분 지나면 서버도 스스로 종료


def watchdog(srv):
    while True:
        time.sleep(30)
        busy = any(j["status"] == "running" for j in JOBS.values())
        if not busy and time.time() - LAST_SEEN[0] > IDLE_EXIT:
            srv.shutdown()
            return


# ---------------------------------------------------------------------------
# 자동 업데이트: GitHub 저장소에 새 버전이 올라오면 앱 화면에 알려 주고, 누르면 받아서 서버를 다시 켠다.
REPO_URL = "https://github.com/tmdrbs1591/effect-reference"
UPD = {"behind": 0, "log": [], "checked": 0, "busy": False, "enabled": False}
SRV = [None]
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def git(*args, timeout=30):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=_NOWIN,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def check_update():
    try:
        if (ROOT / ".git").exists() and shutil.which("git") and git("fetch", "-q", timeout=40).returncode == 0:
            r = git("rev-list", "--count", "HEAD..@{u}")
            UPD["behind"] = int(r.stdout.strip() or 0) if r.returncode == 0 else 0
            UPD["log"] = git("log", "--format=%s", "-n", "5", "HEAD..@{u}").stdout.strip().splitlines() if UPD["behind"] else []
            UPD["enabled"] = True
    except Exception:
        pass
    UPD["checked"] = time.time()
    UPD["busy"] = False


def restart_server():
    time.sleep(0.6)
    srv = SRV[0]
    if srv:
        srv.shutdown()
        srv.server_close()
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | _NOWIN
    subprocess.Popen([sys.executable, str(APP / "server.py")], cwd=ROOT, creationflags=flags, close_fds=True)
    os._exit(0)


_orig_handle = H.handle_one_request


def _touch(self):
    LAST_SEEN[0] = time.time()
    return _orig_handle(self)


H.handle_one_request = _touch

if __name__ == "__main__":
    for _ in range(20):  # 업데이트 직후 재시작이면 이전 서버가 포트를 놓을 때까지 잠깐 기다림
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
            break
        except OSError:
            time.sleep(0.5)
    else:
        sys.exit(1)
    SRV[0] = srv
    threading.Thread(target=watchdog, args=(srv,), daemon=True).start()
    print(f"이펙트 레퍼런스 앱: http://127.0.0.1:{PORT}")
    srv.serve_forever()
