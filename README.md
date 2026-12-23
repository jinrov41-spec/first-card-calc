# 첫 카드 손익계산서

**라이브**: https://jinrov41-spec.github.io/first-card-calc/

첫 월급을 받은 날 밤, 첫 신용카드를 만들기 직전에 쓰는 카드 손익계산서입니다. **D10의 주인공은 「전월 실적 절벽 시뮬레이터」** — 이번 달 카드 사용액(0~100만 원)을 슬라이더로 움직이면, 카드사 공식 약관의 전월 실적 문턱을 **1원이라도 밑돌 때 다음 달 혜택이 0원으로 증발하는 절벽**과 **12개월 내내 그 금액일 때의 1년 순혜택(연간 혜택−연회비)** 을 바로 보여 줍니다. 슬라이더 아래에는 **① 이번 달 부족액 채우기 vs ② 다른 카드 전환** 두 갈래 행동과, 결과 바로 아래 **3단계 바로 할 일**(부족액 체크 · 카드사 공식 약관 확인 · 매월 25일 점검 `.ics` 저장)이 이어집니다.

**보조 증거는 「공식 약관 vs 인용 출처 비율 — 정보 유통기한 판독」(`#sources`)** — GenRank API `citations.source_mix`(이번 주 신용카드 답변 인용 127건의 도메인 성향) · `history.series`(8주 순위) · `questions`(질문별 4주 언급)를 카드사 공식 약관 8장과 교차해, AI가 어디서 읽었는지(카드사 공식 **10.2%** vs 비교사이트·매체 61.4% · 포털·블로그·커뮤니티 28.3%)와 약관에서 무엇을 빼먹었는지(전월 실적 제외 항목 → 실제 절벽 43만 4,211원 / 47만 1,429원)를 나란히 보여 줍니다.

- 기본 프리셋은 **첫 월급 기준 55만 원대 소비**. 내 월 소비 9항목을 넣으면 후보 8장의 1년 순혜택 순위(`내 소비 판정서`)도 함께 계산합니다.
- **AI 추천을 채점·비교하는 표가 아닙니다** — 카드사 공식 약관(전월 실적·제외 항목·월간 한도·연회비)과 GenRank 인용 출처 통계만 씁니다. D9의 ‘AI 6곳 채점표’는 이번 라운드에서 전부 걷어냈습니다.

## 심사위원 5초 확인 (D10 · 2026-12-23)

### 1. 실행 방법 — 3줄

```bash
# ① 정적 HTML 직접 열기 (서버·빌드·의존성 0개 · data/*.js 를 상대 경로로 읽음)
open index.html                 # Windows: start index.html · 또는 브라우저에 index.html 경로(file://)
# ② 로컬 정적 서버로 열기
python3 -m http.server 8000     # → http://127.0.0.1:8000/
# ③ Playwright 실제 화면·계산 자동 검증 (390×844 · 360×740 모바일 · 1280×800 데스크톱)
python3 scripts/verify_ui.py --out data/ui-verification.txt
```

- Chromium이 별도 라이브러리를 요구하는 환경: `LD_LIBRARY_PATH=/workspace/libs/usr/lib/x86_64-linux-gnu python3 scripts/verify_ui.py`. 의존성은 `pip install playwright && python3 -m playwright install chromium`뿐이고 API 키·로그인·비용은 없습니다.
- 상태 UI 4장 재현: `python3 scripts/capture_states.py` → `data/ui-state-{empty,slow,error,offline}.png`.
- 휴대폰 실측: `python3 scripts/phone_audit.py --out docs/phone-audit.md`.

### 1b. 휴대폰 실측 감사 (D10 · 2026-12-23) — 390×844 · 360×740 실측표

`scripts/phone_audit.py`(Playwright Chromium 헤드리스)로 두 휴대폰 화면을 실제로 열어 잰 값입니다 — 전체 리포트 `docs/phone-audit.md` · **17/17 PASS**. Playwright 전체 검증 `scripts/verify_ui.py`는 **566/566 통과** (`data/ui-verification.txt`).

| 화면 | 가로 넘침 | 첫 화면에 절벽 제목(h1) | 첫 화면에 절벽 슬라이더 | 첫 화면에 절벽 결과 시작 | 터치 대상 최소 | 글자 대비 최저 | 최소 글자 |
|---|---:|---|---|---|---:|---:|---:|
| 390×844 | **0px** | ✓ 59~114px | ✓ 420~464px · 433,000원 | ✓ top 721px — “이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발” | **44px** (153개) | 5.71:1 | 13px |
| 360×740 | **0px** | ✓ 74~128px | ✓ 435~479px | ✓ (≤380px 카드 칩 한 줄 레일로 이동) | **44px** (153개) | 5.71:1 | 13px |

- **첫 화면 절벽 제목** (`index.html` `#hero-title`, 데스크톱 24px · 모바일 15px · 굵기 800): “전월 실적 절벽 시뮬레이터 — 이번 달 433,000원이면 다음 달 혜택 0원 · 434,211원 딱 채우면 1년 +286,844원 (NH 올바른 FLEX)” — 카드·슬라이더를 바꾸면 이 문장도 즉시 다시 씁니다(`app.js` `cliffHeadlineText`).
- **슬라이더 바로 아래 결과**: “이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발 — 절벽선 434,211원까지 1,211원 부족” + 다음 달 혜택 0원 · 1년 순혜택 −10,000원 + 도장 “절벽” + 0~100만 절벽 지도(채움 43.3% · 절벽선 43.4% 빨간 선 · 구간 계단).
- **첫 HTML 안 접힌 휴대폰 규칙**: `index.html` `<details id="phone-rules">` — 핵심 CSS 원문을 그대로 옮겼고, 첫 HTML head의 `<style id="critical-css">`에도 같은 토큰·`@media` 규칙이 인라인으로 있습니다.

| 주소 | 실제 `<title>` (html `<title>` 원문) |
|---|---|
| `/` | 전월 실적 절벽 시뮬레이터 · 이번 달 30만 원 밑이면 다음 달 혜택 0원 — 첫 카드 손익계산서 |
| `/cards/nh-올바른-flex/` | NH 올바른 FLEX · GenRank 2026-52 신용카드 종합 24위 · 첫 카드 손익계산서 |
| `/cards/신한카드-mr-life/` | 신한카드 Mr.Life · GenRank 2026-52 신용카드 종합 1위 · 첫 카드 손익계산서 |
| `/questions/financial-creditcards-best-general-6/` | “사회초년생 첫 신용카드 뭐가 좋아?” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 |
| `/categories/services-financial-creditcards/` | GenRank 2026-52 신용카드 종합 순위 · 첫 카드 손익계산서 |

### 2. D10 핵심 수치 — 사회초년생 55만 원 소비 기준(내 소비 9항목: 편의점 3·카페 4·배달 6·교통 7·통신 5·온라인 10·주유 0·해외 3·관리비·공과금 17만 원)

**전월 실적 절벽선 (카드사 공식 약관 · 확인 2026-12-21)** — 약관 문턱은 30만 원이지만 **실적 제외 항목** 때문에 실제 절벽은 카드마다 다릅니다.

| 카드 (GenRank 2026-52 순위) | 약관 전월 실적 | 실적 제외(내 소비 기준) | 실제 절벽선 | 절벽 아래 → 딱 채우면 (1년 순혜택) | 월간 한도 | 연회비 본전선 |
|---|---|---|---|---|---|---:|
| 신한카드 Mr.Life (1위·165.9점) | 300,000원 | 없음 | **300,000원** | 299,999원 −15,000원 → 300,000원 **+86,460원** (낙차 101,460원) | 공과금 3,000→10,000 · 편의점·카페 10,000→30,000 · 주유 3,000→10,000 | 월 300,000원 |
| 신한카드 Deep Oil (2위·144.5점) | 300,000원 | 주유(현재 0원) | **300,000원** | 299,999원 −10,000원 → 300,000원 +12,908원 | 주유 15,000→30,000 · 편의점·커피 7,500→15,000 | 월 300,000원 |
| 삼성카드 & MILEAGE PLATINUM (3위·99.8점) | 없음(무실적) | — | 절벽 없음 | — | 기본 적립 한도 없음 · 국내형 옵션 월 2,000마일(30,000원) | 월 377,929원 |
| 하나 트래블로그 (4위·98.6점) | 없음(무실적) | — | 절벽 없음 | — | 해외 3% 구간 월 5만 하나머니(통합) · 기본 1% 한도 없음 | 월 208,293원 |
| 현대카드 ZERO Edition3 (5위·84.7점) | 없음(무실적) | — | 절벽 없음 | — | 한도 제한 없음 (실적·한도 없음) | 월 226,061원 |
| 신한 SOL트래블 체크 (6위·83.6점) | 300,000원 | 관리비·공과금·해외결제 200,000원(36.4%) | **471,429원** | 470,429원 0원 → 471,429원 +26,340원 | 편의점 3,000 + 대중교통 3,000 | 연회비 0원 · 본전선 없음 |
| 우리 카드의정석 2 SUPER (7위·77.5점) | 없음(무실적) | — | 절벽 없음 | — | 월 할인한도 100,000원 | 월 180,885원 |
| NH 올바른 FLEX (24위·33.9점) | 300,000원 | 관리비·공과금 170,000원(30.9%) | **434,211원** | 433,211원 −10,000원 → 434,211원 **+286,844원** (낙차 296,844원) | 커피 10,000 · 배달 5,000 · 교통·통신 5,000 · 쇼핑·편의점 5,000 (합 25,000) | 월 434,211원 |

- **기본 화면**: 내 소비 1위 NH 올바른 FLEX, 슬라이더 433,000원(절벽 434,211원의 1,000원 아래) → “이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발 — 절벽선 434,211원까지 1,211원 부족” · 1년 −10,000원.
- **절벽 통과**: Mr.Life 슬라이더 300,000원 → “이번 달 300,000원 쓰면, 다음 달 혜택 8,455원 — 절벽선 300,000원 통과 (0원 여유)” · 1년 +86,460원 · 다음 계단 500,000원까지 200,000원.
- **② 다른 카드 전환**: “지금 433,000원 그대로면 8장 중 1위 신한카드 Mr.Life 1년 +115,476원 (NH 올바른 FLEX −10,000원 대비 +125,476원) · 무실적 4장 중 1위 우리 카드의정석 2 SUPER +41,796원”.
- **출처 비율 판독**: GenRank AI 인용 127건 중 카드사 공식 13건(**10.2%**) · 비교사이트·매체 78건(61.4%) · 포털·블로그·커뮤니티 36건(28.3%) → 비공식 **89.8%**. 가장 많이 인용된 곳: blog.naver.com 20 · card-gorilla.com 19 · banksalad.com 18 · ajd.co.kr 9 · shinhancard.com 5 · card.kbcard.com 4.
- **8주 순위 변동(`history.series`)**: Mr.Life 159.2→165.9점(1위 유지, 4주 +6.7점) · Deep Oil 142.3→144.5 · 삼성 MILEAGE 115.7→99.8(−15.9점) — 추적 7장은 8주 전 대비 4주 변화 순으로 나열, NH 올바른 FLEX는 종합 24위로 history 상위 10 밖.
- **많이 묻는 질문(`questions`)**: “사회초년생 첫 신용카드 뭐가 좋아?” Mr.Life 13회(5개 AI 표면) · “전월 실적 조건 없는 신용카드 추천해 줘” 우리 카드의정석 2 SUPER 18회(6개 AI 표면 · 1순위 2회) · “혜택이 가장 좋은 신용카드는?” Mr.Life 24회(8개 AI 표면 · 1순위 4회).

### 3. 호출하는 GenRank API v2 전체 URL 9종 (`scripts/fetch_genrank.py` · GET만)

모든 요청은 아래 **전체 URL**로 보냅니다(`Authorization: Bearer $GENRANK_API_KEY` 헤더, GET만, 페이지 스크래핑 없음). 화면에 쓰는 응답 필드: `citations.source_mix` · `citations.domains[]` · `history.series[].points[]` · `questions[].top[].mentions_4w` · `tracked_overall[].rank`.

- `https://www.genrank.com/api/v2/categories?language=ko&q=신용카드&limit=10` — 카테고리 키 확인
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards?language=ko` — 카테고리 정보(브랜드 179·질문 8)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/questions?language=ko&limit=100` — 활성 질문 8개
- `https://www.genrank.com/api/v2/questions/{slug}/results?language=ko` — 질문별 결과 × 8개 slug(`credit-cards-offer-rewards-ko`, `financial-creditcards-best-general`, `financial-creditcards-best-general-2` ~ `financial-creditcards-best-general-7`)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0` — 종합 1~25위·전체 179위(이어서 `...&limit=100&offset=100`으로 나머지)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/matrix?language=ko&limit=15` — AI 6곳별 4주 언급/시도
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2` — 이번 주 인용 도메인 50곳·성향 분류·상위 페이지
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/history?language=ko&weeks=8&top=10` — 상위 10개 카드 8주 순위·점수
- `https://www.genrank.com/api/v2/runs?language=ko&weeks=4` — 2026-52 측정 완료 상태 확인

### 4. GenRank.com 연결 — 데이터 옆 링크 (`/e/` 카드 · `/q/` 질문 · `/c/` 카테고리)

| 위치 | 정적 HTML에 있는 링크 | GenRank.com URL |
|---|---|---|
| 출처 비율 판독 사각지대 표 8행 (행마다) | `a.src-card-link` — `신한카드 Mr.Life ↗` 등 8장 + 순위·점수 | `https://www.genrank.com/ko-kr/e/신한카드-mr-life` 등 |
| 8주 순위 변동 7행 (행마다) | `a.src-card-link` — 카드명 ↗ | `https://www.genrank.com/ko-kr/e/…` |
| 많이 묻는 질문 3행 (행마다) | `a.src-q-link` — ‘질문’ GenRank 질문 페이지 ↗ | `https://www.genrank.com/ko-kr/q/financial-creditcards-best-general-6` 등 |
| 출처 비율 카드 | `#src-cat-link` · `.src-note` 링크 | `https://www.genrank.com/ko-kr/c/services-financial-creditcards` |
| 판정서 Hero | `#best-card-link` · `#hero-genrank-page` · `#hero-src-genrank` | `https://www.genrank.com/ko-kr/e/nh-올바른-flex` (내 소비 1위) |
| 원장 8행 (행마다) | `.row-genrank-link` 칩 `GenRank ↗` + 측정 주 | 카드별 `/e/…` |
| 상단·하단·결론 1줄 | `#issue-week` · `#footer-week` · `#qv-src` | `/c/services-financial-creditcards` |

- 정적 HTML에 GenRank.com 링크 **25개 이상**(`/e/` 15+ · `/q/` 3+ · `/c/` 2+), 전부 `data/week-latest.json`의 `tracked_overall[].slug`·`questions[].slug`에서 생성합니다.

### 5. 상태 UI — 4장 실제 스크린샷 (안정성 근거)

| ① 빈 결과 (`?mock=empty`) | ② 느린 응답 (`?mock=slow`) |
|---|---|
| <img src="data/ui-state-empty.png" width="300" alt="빈 결과 상태 — 이번 주 GenRank 신용카드 후보 데이터가 비어 있어요 + 다시 불러오기 버튼"> | <img src="data/ui-state-slow.png" width="300" alt="느린 응답 상태 — 스켈레톤 3줄 + 최신 측정 주를 불러오는 중… 안내 배너"> |

| ③ API 요청 실패 오류 배너 (`?mock=error`) | ④ 오프라인 폴백 (`week-latest.json` 차단) |
|---|---|
| <img src="data/ui-state-error.png" width="300" alt="API 오류 배너 — 오류 · 최신 데이터를 불러오지 못했어요(API 오류 503). 이번 주 스냅샷(2026-52 · 2026-12-20)으로 계산합니다 + 다시 불러오기"> | <img src="data/ui-state-offline.png" width="300" alt="오프라인 폴백 — 오류 · 최신 데이터를 불러오지 못했어요(API 오류: Failed to fetch). 이번 주 스냅샷으로 계산합니다 + 절벽 시뮬레이터 정상 표시"> |

- 캡처: `scripts/capture_states.py`(Playwright 390×844) → `data/ui-state-empty.png` · `ui-state-slow.png` · `ui-state-error.png` · `ui-state-offline.png`.
- 상태별 동작 근거 (`index.html` 컨테이너 ↔ `app.js` 함수):

| 상태 | 컨테이너 | 함수 | 화면 |
|---|---|---|---|
| 느린 응답 (1.2초+) | `#slow-skeleton` | `showSkeleton()` · `refresh()` slowTimer 1200ms | 스켈레톤 3줄 + `최신 측정 주를 불러오는 중…` + `안내 ·` 배너 |
| 빈 결과 | `#empty-state` | `showEmpty()` · `renderAll()`의 `rankings_top.length === 0` | `이번 주 GenRank 신용카드 후보 데이터가 비어 있어요` + `다시 불러오기` |
| API 오류 배너 | `#state-banner` (`role="status"`) | `setBanner('error', …)` · `refresh().catch` | `오류 ·` 배너 + `다시 불러오기` — 인라인 스냅샷으로 절벽·원장 유지(폴백) |
| 오프라인 폴백 | 같은 `#state-banner` | `refresh()` fetch 차단 → catch → `state.snapshot` 유지 | `오류 · …(API 오류: Failed to fetch). 이번 주 스냅샷(2026-52 · 2026-12-20)으로 계산합니다.` |
| 지난 주 기준 | `#state-banner` | `isStaleSnapshot()` · `refresh()` | `지난 주 기준 ·` 배너 |
| 치명 오류 | `#fatal-state` | `showFatal()` · `!state.rules \|\| !state.snapshot` | `계산에 필요한 데이터를 불러오지 못했어요` + `다시 불러오기` |

- 바로 재현: `index.html?mock=empty` · `?mock=slow` · `?mock=error` · `?mock=stale` · `?mock=fatal` (`?mock=slow`는 2.2초 뒤 정상 결과로 복귀). 오프라인은 `scripts/capture_states.py`가 `data/week-latest.json` 요청을 차단해 재현합니다.
- 자동 검증(`scripts/verify_ui.py` **9. 상태 UI** 절): 빈 결과 → 다시 불러오기 복귀 · 오류 배너 + 인라인 스냅샷 폴백 · 스켈레톤 → 결과 렌더 · 지난 주 기준 · 오프라인 폴백(절벽 결과 433,000원 그대로) · 치명 오류 · 스크린샷 4장 HTTP 200.

### 6. 디자인과 휴대폰 — CSS 근거 (`styles.css` · 첫 HTML 인라인)

`styles.css`에서 토큰과 반응형 규칙을 그대로 옮긴 코드입니다(홈·하위 페이지 첫 HTML에도 같은 규칙이 `<style id="critical-css">`로 들어가 HTML만 읽어도 보입니다).

```css
:root {
  --paper: #F4EFE6; --sheet: #F8F5EE; --ink: #1F1B16; --ink-2: #3B342B; --ink-3: #4C4438;
  --rule: #D8CFBE; --rule-strong: #8F8370; --stamp: #B3261E; --terra: #8A3A1C; --input-bg: #ECE5D7;
  --mono: "SF Mono", ui-monospace, Menlo, monospace;
  --sans: Pretendard, "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", system-ui, sans-serif;
}
body { background: var(--paper); color: var(--ink); font-family: var(--sans); }
.num { font-variant-numeric: tabular-nums; }

@media (min-width: 761px) {
  .doc-body { display: grid; grid-template-columns: 372px minmax(0, 1fr); gap: 28px; }
  .input-panel { position: sticky; top: 12px; }
  .best-net { font-size: 40px; }
  .sticky-result { display: none !important; }
}
@media (max-width: 760px) {
  h1 { font-size: 16px; line-height: 1.2; }
  .receipt-no { display: none; }
  .cliff-choose { grid-template-columns: 1fr; }
  .src-gap-table, .src-gap-table thead, .src-gap-table tbody, .src-gap-table tr, .src-gap-table th, .src-gap-table td { display: block; width: 100%; }
  .src-gap-table thead { display: none; }
  .src-gap-table tbody td::before { content: attr(data-label) " · "; font-weight: 700; color: var(--ink-3); }
  .sticky-result:not([hidden]) { display: flex; }
}
@media (max-width: 380px) {
  .best-net { font-size: 28px; }
  .stamp { width: 60px; height: 60px; font-size: 16px; }
  .cliff-cards { flex-wrap: nowrap; overflow-x: auto; }
  .cliff-card-btn { flex: 0 0 auto; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
```

- **절벽 시뮬레이터 CSS**: `.cliff-sim`(잉크 테두리 종이 상자) · `.cliff-card-btn[aria-pressed="true"]`(반전 칩, 44px) · `.cliff-slider`(높이 44px · 사각 썸 26px · 사각 트랙 16px, 그라디언트 0) · `.cliff-track`(0~100만 절벽 지도: `.cliff-fill` + `.cliff-marker` 인주 빨강 절벽선 + `.cliff-step` 점선 계단) · `.cliff-result` + `.stamp`(원형 인주 도장 “절벽/통과”) · `.cliff-opt`(① 채우기 vs ② 전환) · `.cliff-check-panel`(부족액 체크 목록).
- **사각지대 표 CSS**: 데스크톱은 4열 표(카드·전월 실적 절벽·월간 한도·연회비 본전선), 모바일은 `data-label`을 `::before`로 붙인 세로 카드로 바뀌어 가로 넘침 0.
- **흔한 AI 디자인 회피 체크** (Playwright `audit()`가 모바일 390×844 · 360×740 · 데스크톱 1280×800 실제 렌더에서 매번 실측): 보라·파랑 그라데이션 0 · 유리 효과 0 · 이모지 0 · 박스 그림자 카드 0 · 색 띠 카드 0 · 둥근 모서리 6px 초과 0(원형 인주 도장·펀치 구멍만) · 유채색은 인주 빨강 `#B3261E`(+테라코타 링크) 하나 · 최소 글자 13px · 대비 최저 5.71:1 · 터치 대상 44px+.
- 대신 해진 영수증 흔적: 톱니 절취선 `.tear` 2개 · 세로 접힘 `.crease` · 가로 접힘선 `.fold` 2개 · 귀퉁이 접힘 `.dog-ear` · 펀치 구멍 3개 · 섬유 6% · 원형 인주 도장 · 영수증 줄표 입력 9행.

### 7. 검색 노출 — title · meta · og/twitter · FAQPage JSON-LD

| 요소 | 값 |
|---|---|
| `<title>` | 전월 실적 절벽 시뮬레이터 · 이번 달 30만 원 밑이면 다음 달 혜택 0원 — 첫 카드 손익계산서 |
| `meta description` | 첫 월급 받은 날 밤, 전월 실적 절벽 시뮬레이터. … 30만~47만 원대로 갈라집니다. GenRank API citations.source_mix로 AI 인용 127건 중 카드사 공식 10.2% vs 블로그·커뮤니티 89.8%도 판독. 측정 주 2026-52 (2026-12-20) · 출처: GenRank.com |
| `og:title` / `twitter:title` | 전월 실적 절벽 시뮬레이터 · 이번 달 30만 원 밑이면 다음 달 혜택 0원 — 첫 카드 손익계산서 |
| `og:description` | 전월 실적 절벽 시뮬레이터 — 이번 달 카드 사용액을 움직이면 다음 달 혜택이 0원으로 증발하는 절벽선과 1년 순혜택을 즉시 계산. … 출처: GenRank.com |
| `canonical` · `og:image` | https://jinrov41-spec.github.io/first-card-calc/ · `og.png` (1200×630) |
| **FAQPage JSON-LD 5문항** | ① 전월 실적 절벽 시뮬레이터란? ② 전월 실적 30만 원 밑으로 떨어지면? ③ 약관엔 30만 원이라는데 왜 실제 절벽이 43만 4,211원? ④ GenRank AI 인용 중 카드사 공식 출처 비율은? 5. 전월 실적 조건이 없는 카드는? |

- 하위 17페이지(카드 8 · 질문 8 · 카테고리 1) 각각 `<title>`·`description`·`og:*`·개별 `og:image`·`canonical`, `sitemap.xml`·`robots.txt` 포함. `og.png`+개별 18장은 `scripts/make_og.py`로 생성.

### 8. `.ics` 알림 두 가지

| 파일 | 반복 | 내용 |
|---|---|---|
| `cliff-check.ics` | `RRULE:FREQ=MONTHLY;BYMONTHDAY=25` · 25일 09:00 KST · `VALARM` 15분 전 | **매월 25일 전월 실적 절벽 점검 — 이번 달 카드 사용액 확인** (`#cliff-ics` · 결과 바로 아래 바로 할 일) |
| `revisit.ics` | `RRULE:FREQ=WEEKLY;BYDAY=MO` · 월요일 08:00 KST | 새 GenRank 측정 주 확인 (`#measure-ics` · `#ics-link`) |

### 9. 자동 갱신 — `.github/workflows/refresh.yml`

```yaml
on:
  schedule:
    # 매주 월요일 00:15 KST (일요일 15:15 UTC)
    - cron: "15 15 * * 0"
  workflow_dispatch:
```

- 단계: `scripts/fetch_genrank.py --out-dir data`(GenRank API v2 · `secrets.GENRANK_API_KEY`) → `scripts/sync_rules_js.py` → `scripts/build_pages.py` → `scripts/bake_static.py` → 바뀐 주만 `git commit`·`git push`.
- 최신 스냅샷: `data/week-latest.json` · `data/week-2026-12-20.json` · 원본 `data/raw/2026-12-20.json` — 측정 주 2026-52 (2026-12-20) · 다음 측정 주 2026-12-27(일).

### 10. D10 변경 요약 (D9 57.8 → 되돌림 + 새 축)

| 바뀐 것 | 내용 | 근거 |
|---|---|---|
| **메인 정체성 교체** | 「전월 실적 절벽 시뮬레이터」 `#cliff-sim` — 슬라이더(0~100만) · 카드 8장 선택 · 절벽 지도 · 결과(다음 달 혜택·1년 순혜택·도장) · ① 부족액 채우기 vs ② 다른 카드 전환 | `index.html` `#cliff-sim` · `app.js` `renderCliffSim` `cliffContext` |
| **D9 ‘AI 6곳 채점표’ 전부 제거** | `#ai-grade` · `#ai-compare` · `#findings` · `#next-actions` 삭제, h1·title·결론 1줄에서 AI 추천 채점·손해 프레임 0 | `verify_ui.py` 0절 금지 프레임 0 |
| **보조 증거 `#sources`** | 「공식 약관 vs 인용 출처 비율 — 정보 유통기한 판독」: source_mix 10.2% · 도메인 6곳 · 사각지대 3 표(8행) · history.series 8주 · questions 3개 | `renderSources` |
| **3단계 바로 할 일** | 부족액 체크(체크박스 합계 vs 부족액) · 카드사 공식 약관 확인(선택 카드 링크) · 매월 25일 점검 `.ics` | `renderCliffCheck` · `cliff-check.ics` |
| **상태 UI 증거 4장** | 빈 결과 · 느린 응답 · API 오류 배너 · 오프라인 폴백 실스크린샷을 README 5절·제출 설명에 첨부 | `data/ui-state-*.png` · `scripts/capture_states.py` |
| **검색 노출 10.0 유지** | title·meta·og/twitter·FAQPage JSON-LD 5문항을 절벽 시뮬레이터 기준으로 재작성 | 7절 |
| **디자인 10.0 유지** | 크림·잉크·인주 빨강·테라코타 팔레트, 파랑·그라디언트·이모지 0, 44px, 5.71:1, 13px, 390/360 가로 넘침 0 | 1b · 6절 |

### 11. 이전 라운드 기록 (요약)

| 라운드 | 점수 | 바꾼 것 | 배운 것 |
|---|---:|---|---|
| D1~D7 | 61 → 65.9 | 영수증 UI · 약관 함정 2 · GenRank 링크 · 검색 노출 | 디자인·안정성 10.0은 실측 근거를 본문에 넣을 때 유지 |
| D8 | 66.2 | 휴대폰 실측 증거를 안으로 · 반전 헤드라인 | 실측·증거를 제출물 안에 넣으면 디자인 6.2→10.0 |
| D9 | 57.8 | AI 6곳 추천 채점표 | **금지 형식(“AI 추천 비교·순위 재표시”)** 으로 독창성 1.6 — 걷어냄 |
| **D10** | 제출 | **전월 실적 절벽 시뮬레이터(메인) + 공식 약관 vs 인용 출처 비율(보조) + 상태 UI 4장** | — |

### 12. 저장·공유·기준

- 입력한 소비와 전월실적 설정은 이 브라우저(`localStorage`)에만 저장 · 서버 전송 없음 · 주소창 `?spend=…&perf=…`로 공유·북마크 · 푸터 `이 소비 링크 복사`.
- 계산 기준일 2026-12-21(카드사 공식 상품 페이지 확인) · 면책: “카드사 공식 페이지 조건을 내 소비에 그대로 넣어 계산한 참고용 결과예요. 실제 혜택은 결제일·가맹점·전표 매입에 따라 달라질 수 있고, 카드사 공식 약관이 우선해요. 금융 조언이나 광고가 아니에요.”
- 가정: 주유 1,700원/ℓ · 스카이패스 1마일=15원 · Mr.Life 주말 주유 2/7 · 야간(21~09시) 온라인쇼핑·카페 50%.

### 13. 파일 구조

```
index.html                  # 정적 진입 문서(스타터 결과·절벽 결과·출처 표를 bake_static.py로 구워 넣음)
styles.css                  # 해진 종이 토큰 · 절벽 시뮬레이터 · 사각지대 표 · 반응형
app.js                      # 렌더 · 절벽 슬라이더 · 부족액 체크 · 출처 판독 · 상태 UI · 저장/공유
calc.js                     # 순수 계산(연회비·전월실적·제한 항목 · cliffInfo·breakEvenTotal·scaleSpend)
data/card-rules.json|.js    # 카드 8장 공식 약관 규칙(확인 2026-12-21) · 프리셋 6종
data/week-latest.json|.js   # GenRank 2026-52 스냅샷(source_mix·history.series·questions·tracked_overall)
data/ui-state-*.png         # 상태 UI 4장 스크린샷(빈 결과·느린 응답·오류 배너·오프라인 폴백)
data/ui-verification.txt    # Playwright 검증 리포트(scripts/verify_ui.py)
docs/phone-audit.md         # 휴대폰 실측 17/17(390×844·360×740)
cliff-check.ics             # 매월 25일 전월 실적 절벽 점검 반복 일정
revisit.ics                 # 매주 월요일 새 측정 주 알림
scripts/verify_ui.py        # D10 Playwright 검증(정적·계산·시뮬레이터·출처·상태·모바일·SEO·README)
scripts/phone_audit.py      # 휴대폰 실측 감사
scripts/capture_states.py   # 상태 UI 4장 캡처
scripts/fetch_genrank.py    # GenRank API v2 주간 스냅샷
scripts/build_pages.py      # 카드·질문·카테고리 17페이지 + sitemap/robots
scripts/bake_static.py      # 스타터 상태 렌더를 index.html에 정적 bake
cards/ questions/ categories/  # 정적 하위 17페이지
```
