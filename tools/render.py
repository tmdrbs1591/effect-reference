"""레퍼런스 선택 결과(JSON)를 보기 좋은 HTML 페이지로 만든다.

사용법:
    python tools/render.py results/fire_skill.json      # -> results/fire_skill.html

입력 JSON 형식:
{
  "title": "화염 검사 스킬 이펙트 레퍼런스",
  "brief": "요청/기획서 한 줄 요약",
  "sections": [
    {
      "effect": "Q - 화염 베기",
      "need": "기획서에서 요구하는 느낌 설명",
      "items": [
        {"id": "VIDEO_ID", "t": 53, "label": "R Ability", "why": "추천 이유"}
      ]
    }
  ]
}
"""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")


def titles():
    out = {}
    for f in (ROOT / "data").glob("*.json"):
        for v in json.loads(f.read_text(encoding="utf-8"))["videos"].values():
            out[v["id"]] = v["title"]
    return out


def mmss(t):
    return f"{t // 60}:{t % 60:02d}"


CSS = """
:root{--bg:#0f1115;--card:#181b22;--line:#2a2f3a;--text:#e8eaf0;--sub:#9aa3b2;--acc:#ff8a3d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 'Pretendard','Malgun Gothic',system-ui,sans-serif}
header{padding:32px 40px 8px}h1{margin:0 0 6px;font-size:26px}.brief{color:var(--sub);max-width:900px}
nav{position:sticky;top:0;z-index:5;background:rgba(15,17,21,.92);backdrop-filter:blur(6px);padding:10px 40px;border-bottom:1px solid var(--line);display:flex;gap:8px;flex-wrap:wrap}
nav a{color:var(--text);text-decoration:none;border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:13px}nav a:hover{border-color:var(--acc)}
section{padding:24px 40px}h2{margin:0 0 4px;font-size:20px}.need{color:var(--sub);margin:0 0 16px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;cursor:pointer;transition:transform .12s,border-color .12s}
.card:hover{transform:translateY(-2px);border-color:var(--acc)}
.thumb{position:relative;aspect-ratio:16/9;background:#000}.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.badge{position:absolute;left:8px;bottom:8px;background:var(--acc);color:#111;font-weight:700;font-size:12px;padding:2px 8px;border-radius:6px}
.body{padding:10px 12px 12px}.vt{font-weight:600;font-size:14px}.why{color:var(--sub);font-size:13px;margin-top:4px}
.ext{display:inline-block;margin-top:8px;font-size:12px;color:var(--acc)}
#modal{position:fixed;inset:0;background:rgba(0,0,0,.85);display:none;align-items:center;justify-content:center;z-index:10}
#modal.on{display:flex}#modal .box{width:min(1100px,92vw)}#modal iframe{width:100%;aspect-ratio:16/9;border:0;border-radius:10px}
#modal .cap{color:var(--sub);margin-top:8px;display:flex;justify-content:space-between}#modal a{color:var(--acc)}
"""

JS = """
const m=document.getElementById('modal'),f=m.querySelector('iframe'),cap=m.querySelector('.txt'),ext=m.querySelector('.go');
document.querySelectorAll('.card').forEach(c=>c.addEventListener('click',e=>{
 if(e.target.closest('a'))return;
 const id=c.dataset.id,t=c.dataset.t;
 f.src=`https://www.youtube.com/embed/${id}?start=${t}&autoplay=1&rel=0`;
 cap.textContent=c.dataset.cap;ext.href=`https://youtu.be/${id}?t=${t}`;m.classList.add('on');}));
function close(){m.classList.remove('on');f.src='';}
m.addEventListener('click',e=>{if(e.target===m)close()});document.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
"""


def main():
    src = Path(sys.argv[1])
    spec = json.loads(src.read_text(encoding="utf-8"))
    names = titles()
    e = html.escape
    nav, secs = [], []
    for i, s in enumerate(spec["sections"]):
        nav.append(f'<a href="#s{i}">{e(s["effect"])}</a>')
        cards = []
        for it in s["items"]:
            vid, t = it["id"], int(it.get("t", 0))
            title = names.get(vid, it.get("title", vid))
            label = it.get("label", "")
            badge = f"{label} · {mmss(t)}" if label else mmss(t)
            cap = f"{title} — {badge}"
            cards.append(
                f'<div class="card" data-id="{e(vid)}" data-t="{t}" data-cap="{e(cap)}">'
                f'<div class="thumb"><img loading="lazy" src="https://i.ytimg.com/vi/{e(vid)}/mqdefault.jpg" alt="">'
                f'<span class="badge">{e(badge)}</span></div>'
                f'<div class="body"><div class="vt">{e(title)}</div><div class="why">{e(it.get("why", ""))}</div>'
                f'<a class="ext" href="https://youtu.be/{e(vid)}?t={t}" target="_blank">유튜브에서 열기 ↗</a></div></div>')
        secs.append(f'<section id="s{i}"><h2>{e(s["effect"])}</h2><p class="need">{e(s.get("need", ""))}</p>'
                    f'<div class="grid">{"".join(cards)}</div></section>')
    page = (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(spec["title"])}</title><style>{CSS}</style></head><body>'
            f'<header><h1>{e(spec["title"])}</h1><div class="brief">{e(spec.get("brief", ""))}</div></header>'
            f'<nav>{"".join(nav)}</nav>{"".join(secs)}'
            f'<div id="modal"><div class="box"><iframe allow="autoplay; encrypted-media; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>'
            f'<div class="cap"><span class="txt"></span><a class="go" target="_blank">유튜브에서 열기 ↗</a></div></div></div>'
            f'<script>{JS}</script></body></html>')
    out = src.with_suffix(".html")
    out.write_text(page, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
