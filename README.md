# 이펙트 레퍼런스

게임 이펙트(VFX) 설명이나 기획서, 스크린샷을 넣으면 유튜브 스킬 영상(LoL SkinSpotlights, 명조·원신·스타레일·젠존제·니케 모음 등)에서 딱 맞는 장면을 찾아 반복 재생으로 보여주는 PC 앱이에요.
내 PC 에 설치된 AI 프로그램(Claude Code / Codex / Gemini CLI)으로 동작해서 API 키가 따로 필요 없어요.

## 설치

### 1. 먼저 준비할 것
- **Python** — https://www.python.org/downloads/ (설치 화면에서 `Add python.exe to PATH` 체크)
- **AI 프로그램 하나** (평소 쓰는 것). 설치 후 한 번 실행해서 로그인까지 해 주세요.
  - Claude Code : PowerShell 에서 `irm https://claude.ai/install.ps1 | iex` → `claude` 실행 후 로그인
  - Codex : `npm install -g @openai/codex` → `codex` 실행 후 로그인
  - Gemini CLI : `npm install -g @google/gemini-cli` → `gemini` 실행 후 로그인
- **Git** (자동 업데이트용, 권장) — https://git-scm.com/download/win 기본 설정 그대로 설치

### 2. 설치 — 둘 중 편한 방법 하나

**방법 A. 한 줄로 설치 (추천)**
시작 메뉴에서 **PowerShell** 을 열고 아래 한 줄을 붙여 넣고 Enter.

```powershell
irm https://raw.githubusercontent.com/tmdrbs1591/effect-reference/main/install.ps1 | iex
```

`내 사용자 폴더\EffectReference` 에 설치되고, 바탕화면에 **이펙트 레퍼런스** 아이콘이 생겨요.

**방법 B. 릴리즈에서 받아 설치**
1. [최신 릴리즈](https://github.com/tmdrbs1591/effect-reference/releases/latest) 에서 **EffectReference.zip** 다운로드
   ([바로 받기](https://github.com/tmdrbs1591/effect-reference/releases/latest/download/EffectReference.zip))
2. 압축을 원하는 곳에 풀기 (다운로드 폴더 안에서 바로 실행하지 말고 꼭 풀어 주세요)
3. 폴더 안의 `SETUP.bat` 더블클릭 → 바탕화면에 아이콘 생성

## 업데이트
따로 할 건 없어요. Git 이 설치돼 있으면 앱을 켤 때마다 최신 버전을 받고,
켜 둔 사이에 새 버전이 나오면 오른쪽 아래 **[지금 업데이트]** 를 누르면 바로 적용돼요.
검색 기록, 저장한 레퍼런스, API 키는 업데이트해도 그대로 남아요.

## 사용법
자세한 사용법은 [사용법.txt](사용법.txt) 를 보세요.
- 이펙트 설명을 적거나 기획서를 붙여 넣고 **[레퍼런스 찾기]**
- 스크린샷·콘셉트 아트로 찾기: **[이미지로 검색]** (Ctrl+V / 끌어다 놓기도 돼요)
- 카드를 누르면 스킬 구간 반복 재생, 한 프레임씩 보기, **[이 이펙트와 비슷한 레퍼런스 찾기]**

영상은 내려받지 않고 유튜브 플레이어로 바로 재생해요.
