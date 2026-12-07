---
name: effect-ref
description: 기획서나 요청("얼음 장판 이펙트 레퍼런스 찾아줘")을 받아, 수집해 둔 유튜브 채널(SkinSpotlights 등)에서 맞는 이펙트 레퍼런스를 스킬 구간 타임스탬프와 함께 골라 결과 페이지로 보여준다. 이펙트/VFX 레퍼런스, 스킬 연출 참고, 기획서 이펙트 리스트업 요청에 사용.
---

# 이펙트 레퍼런스 찾기

데이터: `data/*.json` (채널별 영상 제목, 날짜, 설명란 챕터 `{t: 초, label}`)
도구: `tools/search.py`(검색), `tools/render.py`(결과 페이지), `tools/index_channel.py`(채널 수집/갱신)

## 절차

1. **요청 읽기**: 기획서 파일, 붙여 넣은 텍스트, 링크 등을 읽는다.

2. **이펙트 항목 쪼개기**: 기획서에 나오는 스킬/연출마다 항목을 만들고, 각각 시각 요소를 정리한다.
   - 형태: 투사체 / 장판 / 빔 / 돌진 궤적 / 폭발 / 버프 오라 / 소환 / 변신 / 피격 / 낙하 …
   - 속성·소재: 불, 얼음, 물, 번개, 독, 빛, 어둠, 우주, 기계, 종이, 꽃 …
   - 색감, 무드(귀여움/묵직함/날카로움), 타이밍(차징, 지속, 순간)

3. **후보 매핑** (LoL 지식 활용):
   - **형태는 챔피언 기본 스킬이 결정한다.** 예: 해일 → 나미 R, 얼음 장판 → 리산드라 W/R·애니비아 R, 하늘에서 낙하 → 판테온 R·갈리오 R, 레이저 → 럭스 R·벨코즈 R, 돌진 베기 → 야스오 E·이렐리아 Q.
   - **색·소재는 스킨 라인이 결정한다.** 예: Winterblessed/Winter Wonder/Freljord → 얼음·눈, Infernal/Blackfire → 불, Ocean Song/Pool Party → 물, PROJECT/Battlecast → 기계, Spirit Blossom → 몽환·꽃잎, Star Guardian → 반짝이·마법소녀, Porcelain/Papercraft → 도자기·종이.
   - 둘을 조합해서 "이 형태 + 이 소재" 영상을 찾는다. 기억이 확실하지 않은 스킨 연출은 추천 이유에 "확인 필요"라고 적는다.

4. **검색**: `python tools/search.py "Lissandra" "Winterblessed" --top 10`
   - 여러 쿼리는 OR, 한 쿼리 안의 여러 단어는 AND.
   - `--chapter R`로 특정 스킬 챕터만 볼 수 있다. 챕터가 없는 옛 영상은 t=0으로 둔다.
   - "All X Skins" 모음 영상은 챕터가 스킨별이므로, 여러 스킨을 비교할 때 쓴다.
   - 기본으로 PBE/구버전/음성 영상은 제외된다. 필요하면 `--all`을 쓴다.

5. **선별**: 항목당 3~6개. 서로 다른 해석(색, 크기, 스타일)이 섞이도록 고른다. 각 레퍼런스에 **어떤 부분을 참고하면 되는지** 한국어로 짧게 쓴다(예: "착지 순간 균열 퍼지는 타이밍", "투사체 꼬리 잔상").

6. **결과 페이지 만들기**: `results/<영문-슬러그>.json`을 `tools/render.py` 머리말 형식대로 쓰고, 다음을 실행한다.
   `python tools/render.py results/<슬러그>.json`
   Browser pane으로 연다: 미리보기 서버 `effect-ref`(launch.json, 포트 8765)를 `preview_start`로 켜고 `http://localhost:8765/<슬러그>.html (results 폴더만 서비스)`로 이동한다. 카드를 클릭하면 해당 구간부터 재생된다.

7. **답변**: 항목별 추천 1~2개만 요약하고, 결과 페이지 경로를 링크한다.

## 채널 추가 / 갱신
- 갱신: `python tools/index_channel.py @SkinSpotlights` (API 키는 `.env`의 YOUTUBE_API_KEY)
- 다른 채널 추가: 같은 명령에 다른 @핸들을 쓴다. 검색은 `data/` 안의 모든 채널을 대상으로 한다. LoL이 아닌 채널이면 3번 매핑 대신 제목·챕터 키워드로 찾는다.
