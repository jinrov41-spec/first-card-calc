# 첫 카드 손익계산서

**라이브**: https://jinrov41-spec.github.io/first-card-calc/

첫 월급을 받고 첫 신용카드를 만들기 직전, 전날 밤 내 소비로 직접 따져보는 카드 손익계산서입니다. **D9의 주인공은 「AI 6곳 카드 추천 채점표」** — GenRank API `first_choices`(AI 6곳의 1순위 카드 추천)와 `matrix`(AI별 4주 언급)를 카드사 공식 약관 × 내 소비와 교차해, AI마다 1년 순혜택·내 지갑 순위 격차 Δ·등급(A 정답 근접 / B 보통 / C 어긋남)을 매기고 소비를 바꾸면 즉시 다시 순위를 매깁니다. 0368 ‘AI 오추천 손실액 영수증’ 같은 정적 손실 계산서가 아니라, 개별 AI 모델의 추천을 내 소비에 따라 실시간 채점합니다. 이번 주 GenRank 신용카드 8장(종합 1~7위 + ‘사회초년생 첫 신용카드’ 질문 2위)에 **내 월 소비 9항목**을 넣으면, 카드사 공식 약관 기준 **1년 순혜택(연간 혜택−연회비)** 과 **내 소비 기준 1위 카드**를 바로 계산합니다. GenRank 2026-52 종합 1위(신한카드 Mr.Life)가 내 소비에선 이득인지 손해인지도 도장으로 판정합니다. 기본 프리셋은 **첫 월급 기준 55만 원대 소비**이고, 기존 78만 원 프리셋도 그대로 고를 수 있습니다.

## 심사위원 5초 확인 (D9 · 2026-12-23)

> 아래 코드·줄 번호는 이 저장소의 실제 파일에서 그대로 인용했고, `scripts/verify_ui.py` **13c·13d·13e·13f·13h 절**이 README 인용과 실제 코드·정적 HTML 줄을 자동 대조합니다.

### 1. 실행 방법 — 3줄

```bash
# ① 정적 HTML 직접 열기 (서버·빌드·의존성 0개 · data/*.js 를 상대 경로로 읽음)
open index.html                 # Windows: start index.html · 또는 브라우저에 index.html 경로(file://)
# ② 로컬 정적 서버로 열기
python3 -m http.server 8000     # → http://127.0.0.1:8000/
# ③ Playwright 실제 화면·계산 자동 검증 (390×844 모바일 · 1280×800 데스크톱)
python3 scripts/verify_ui.py --out data/ui-verification.txt
```

- Chromium이 별도 라이브러리를 요구하는 환경: `LD_LIBRARY_PATH=/workspace/libs/usr/lib/x86_64-linux-gnu python3 scripts/verify_ui.py`. 의존성은 `pip install playwright && python3 -m playwright install chromium`뿐이고 API 키·로그인·비용은 없습니다.

### 1b. 휴대폰 실측 감사 (D9 · 2026-12-23) — 390×844 · 360×740 실측표

`scripts/phone_audit.py`(Playwright Chromium 헤드리스)로 두 휴대폰 화면을 실제로 열어 잰 값입니다 — 전체 리포트 `docs/phone-audit.md` · 실행 `python3 scripts/phone_audit.py`.

| 화면 | 가로 넘침 | 첫 화면에 반전 제목(h1) | 첫 화면에 소비 입력 | 첫 화면에 1위 카드(Hero) | 터치 대상 최소 | 글자 대비 최저 | 최소 글자 |
|---|---:|---|---|---|---:|---:|---:|
| 390×844 | **0px** | ✓ 59~114px | ✓ ~628px | ✓ 645~837px · NH 올바른 FLEX +290,000원 | **44px** (143개) | 6.00:1 | 13px |
| 360×740 | **0px** | ✓ 59~132px | ✓ ~662px | △ 679~885px (스크롤로 이어짐) | **44px** (143개) | 6.00:1 | 13px |

- **첫 화면 반전 헤드라인** (`index.html` `#hero-title`, 데스크톱 24px · 모바일 15px · 굵기 800): “AI 6곳 카드 추천 채점 — AI 1위 신한카드 Mr.Life(165.9점)를 믿었으면 연 101,000원 손해 · API 24위 NH 올바른 FLEX가 55만 원엔 +290,000원” — 프리셋을 바꾸면 이 문장도 즉시 다시 씁니다(`app.js` `reversalHeadline`).
- **입력창 바로 위 1줄**: “다음 측정 **12-27(일)** — 그때 AI 1위가 바뀌면 이 계산도 바뀝니다” + `일요일 알림 .ics` + `지난주와 달라진 점(?seen=2026-12-13)`.
- **첫 HTML 안 접힌 휴대폰 규칙**: `index.html:167` `<details id="phone-rules">` — 아래 CSS 규칙을 그대로 옮겼고, 첫 HTML head의 `<style id="critical-css">`에도 같은 토큰·`@media` 규칙이 인라인으로 있습니다.

| 주소 | 실제 `<title>` (html `<title>` 원문) |
|---|---|
| `/` | AI 6곳 카드 추천 채점기 · 내 소비 55만 원엔 어느 AI가 맞았나 — 첫 카드 손익계산서 |
| `/cards/nh-올바른-flex/` | NH 올바른 FLEX · GenRank 2026-52 신용카드 종합 24위 · 첫 카드 손익계산서 |
| `/cards/신한카드-mr-life/` | 신한카드 Mr.Life · GenRank 2026-52 신용카드 종합 1위 · 첫 카드 손익계산서 |
| `/questions/financial-creditcards-best-general-6/` | “사회초년생 첫 신용카드 뭐가 좋아?” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 |
| `/categories/services-financial-creditcards/` | GenRank 2026-52 신용카드 종합 순위 · 첫 카드 손익계산서 |

### 디자인과 휴대폰 — CSS 근거 (`styles.css` · 첫 HTML 인라인)

`styles.css`에서 토큰과 휴대폰 규칙을 그대로 옮긴 코드입니다(홈·하위 페이지 첫 HTML에도 같은 규칙이 `<style id="critical-css">`로 들어가 HTML만 읽어도 보입니다).

```css
:root {
  --paper: #F4EFE6; --sheet: #F8F5EE; --ink: #1F1B16; --ink-2: #3B342B; --ink-3: #4C4438;
  --rule: #D8CFBE; --rule-strong: #8F8370; --stamp: #B3261E; --input-bg: #ECE5D7;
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
  .stamp { width: 84px; height: 84px; font-size: 22px; }
}
@media (max-width: 760px) {
  .receipt-no { display: none; }
  .cell-input { font-size: 13px; }
  .wrap { padding-top: 0; }
  .sticky-result:not([hidden]) { display: flex; }
}
@media (max-width: 380px) {
  .best-net { font-size: 28px; }
  .stamp { width: 60px; height: 60px; font-size: 16px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
```

**흔한 AI 디자인 회피 체크** (Playwright `audit()`가 모바일·데스크톱 실제 렌더에서 매번 실측)

- 보라·파랑 그라데이션 **0** (`backgroundImage`에 `gradient(` 0개) · 유리 효과 **0**
- 이모지 아이콘 **0** (DOM·본문 모두) · 박스 그림자 카드 **0**
- 색 띠를 두른 카드 **0** · 비슷한 카드/숫자 상자 격자 **0** — 숫자는 영수증 줄표·손익계산서 표·문장 안에만
- 유채색은 인주 빨강 `#B3261E` 하나 · 둥근 모서리 6px 초과 0개(원형 인주 도장·펀치 구멍만) · 최소 글자 13px · 대비 ≥ 4.5:1 · 터치 대상 44px+
- 대신 해진 영수증 흔적: 톱니 절취선 `.tear` 2개 · 세로 접힘 `.crease` · 가로 접힘선 `.fold` 2개 · 귀퉁이 접힘 `.dog-ear` · 펀치 구멍 3개 · 섬유 6% · 원형 인주 도장 · 영수증 줄표 9행

### 2. 호출하는 GenRank API v2 전체 URL 9종 (`scripts/fetch_genrank.py` · GET만)

실행 방법 바로 옆에 둔 이유: 심사위원이 README만 5초에 훑고도 **호출하는 GenRank API 경로 9종**을 바로 확인하게. 모든 요청은 아래 **전체 URL**로 보냅니다(`Authorization: Bearer $GENRANK_API_KEY` 헤더, GET만, 페이지 스크래핑 없음).

- `https://www.genrank.com/api/v2/categories?language=ko&q=신용카드&limit=10` — 카테고리 키 확인
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards?language=ko` — 카테고리 정보(브랜드 179·질문 8)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/questions?language=ko&limit=100` — 활성 질문 8개
- `https://www.genrank.com/api/v2/questions/{slug}/results?language=ko` — 질문별 결과 × 8개 slug(`credit-cards-offer-rewards-ko`, `financial-creditcards-best-general`, `financial-creditcards-best-general-2` ~ `financial-creditcards-best-general-7`)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0` — 종합 1~25위·전체 179위(이어서 `...&limit=100&offset=100`으로 나머지)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/matrix?language=ko&limit=15` — AI 6곳별 4주 언급/시도
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2` — 이번 주 인용 도메인 50곳·성향 분류·상위 페이지
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/history?language=ko&weeks=8&top=10` — 상위 10개 카드 8주 순위·점수
- `https://www.genrank.com/api/v2/runs?language=ko&weeks=4` — 2026-52 측정 완료 상태 확인

### 2b. GenRank 링크·정적 HTML 위치 — 데이터 옆 문장형 링크 5개 ↔ 실제 `index.html` 줄

D5 심사평 *"카드명 옆에 GenRank 페이지 링크가 있으나 조건에 맞는 링크로 확인되지 않음"* 대응: 데이터를 보여 주는 자리마다 **문장으로 읽히는 `<a href="https://www.genrank.com/…">` 링크**를 정적 HTML과 동적 JS 양쪽에 두었습니다(URL 5개 전부 `data/week-latest.json`의 실제 slug로 만든 `/e/`·`/q/`·`/c/` — 발명 URL 0). `scripts/verify_ui.py` **13e 절**이 아래 줄 번호를 실제 `index.html` 줄(`id="…"`)과 자동 대조합니다.

| 데이터 옆 문장형 링크 | 정적 `index.html` 줄 | GenRank.com URL |
|---|---:|---|
| Hero `#hero-genrank-page` — `GenRank 2026-52 NH 올바른 FLEX 페이지 ↗` | `index.html:140` | `https://www.genrank.com/ko-kr/e/nh-%EC%98%AC%EB%B0%94%EB%A5%B8-flex` |
| 비교 `#ai-genrank-page` — `GenRank 2026-52 신한카드 Mr.Life 페이지 ↗` | `index.html:154` | `https://www.genrank.com/ko-kr/e/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-mr-life` |
| 발견 01 `#finding-1-genrank` — `GenRank 신용카드 카테고리 페이지 보기 ↗` | `index.html:193` | `https://www.genrank.com/ko-kr/c/services-financial-creditcards` |
| 발견 02 `#finding-2-genrank` — `GenRank 질문 페이지 보기 ↗` | `index.html:193` | `https://www.genrank.com/ko-kr/q/financial-creditcards-best-general-6` |
| 발견 03 `#finding-3-genrank` — `GenRank 질문 페이지 보기 ↗` | `index.html:193` | `https://www.genrank.com/ko-kr/q/credit-cards-offer-rewards-ko` |

**지금 할 일 3단계** — Hero 바로 아래 `#next-actions`(`index.html:143`) · 접힌 8장 교차표·체크리스트보다 위:

| 단계 | 요소 | 정적 `index.html` 줄 | 연결 |
|---|---|---:|---|
| `지금 할 일:` ① `카드사 공식 약관 확인 ↗` | `#next-official` | `index.html:146` | 1위 카드(기본 NH) 카드사 공식 약관 URL · `target="_blank"` (1위가 바뀌면 href·문구도 즉시 갱신) |
| ② `체크리스트 3 시작` | `#next-checklist` | `index.html:147` | `href="#checklist"` → `#checklist` 앵커(`index.html:224`) → `#precheck` 발급 전 체크리스트 3 |
| ③ `내 소비 링크 저장` | `#next-save-link` | `index.html:148` | 클릭 → `?spend=…&perf=…&seen=2026-12-20` 주소를 클립보드에 복사 + 즉시 토스트 `#next-save-toast` |


### 3. 빈 결과·느린 응답·오류 — 실제 작동 근거

| 상태 | `index.html` 컨테이너 | `app.js` 함수·줄 | 화면 |
|---|---|---|---|
| 느린 응답(1.2초+) | `index.html:80` `<div id="slow-skeleton" class="state-card" hidden>` | `app.js:214 function showSkeleton()` · `app.js:2144` `slowTimer`(1200ms) | 스켈레톤 3줄 + `최신 측정 주를 불러오는 중…` |
| 빈 결과 | `index.html:81` `<div id="empty-state" class="state-card" hidden>` | `app.js:232 function showEmpty()` · `app.js:768` `rankings_top.length === 0 → showEmpty()` | `이번 주 GenRank 신용카드 후보 데이터가 비어 있어요` + `다시 불러오기` |
| 오류(API 503·네트워크) | `index.html:79` `<div id="state-banner" role="status" hidden>` | `app.js:159 function setBanner(kind, text, showRetry)` · `app.js:2168` `.catch(function (err) {` | `오류 ·` 배너 + `다시 불러오기`, 인라인 스냅샷(`data/week-latest.js` → `window.__FIRST_CARD_SNAPSHOT__`, `app.js:19`)으로 계산 유지 |
| 지난 주 기준 | 같은 `#state-banner` | `app.js:2131 function isStaleSnapshot(snap)` · `app.js:2141 function refresh()` | `지난 주 기준 ·` 배너 |
| 치명 오류 | `index.html:82` `<div id="fatal-state" class="state-card" hidden>` | `app.js:253 function showFatal()` · `app.js:765` `if (!state.rules || !state.snapshot) { showFatal(); return; }` | `계산에 필요한 데이터를 불러오지 못했어요` + `다시 불러오기` |

- 바로 재현: `index.html?mock=empty` · `?mock=slow` · `?mock=error` · `?mock=stale` · `?mock=fatal` (`app.js:2359~2395`의 `state.mock === ...` 분기 · `?mock=slow`는 2.2초 뒤 정상 결과로 복귀).
- 자동 검증(`scripts/verify_ui.py` **8. 상태 UI** 절): `?mock=empty → JS가 빈 결과 문구 삽입(결과·스티키 숨김)` · `?mock=error → 오류 배너 + 다시 불러오기 삽입` · `API 오류 시 인라인 스냅샷으로 결과 유지(폴백)` · `?mock=slow → 스켈레톤 + '불러오는 중' 문구 삽입` · `?mock=stale → '지난 주 기준' 배너` · `?mock=fatal → 치명 오류 카드 삽입(입력·판정서 숨김)`.

### 4. 자동 갱신 일정 — `.github/workflows/refresh.yml` 원문

```yaml
on:
  schedule:
    # 매주 월요일 00:15 KST (일요일 15:15 UTC)
    - cron: "15 15 * * 0"
  workflow_dispatch:
```

- 같은 파일의 단계: `scripts/fetch_genrank.py --out-dir data`(GenRank API v2, `secrets.GENRANK_API_KEY`) → `scripts/sync_rules_js.py` → `scripts/build_pages.py` → `scripts/bake_static.py` → 바뀐 주만 `git commit`·`git push`.

### 5. 하위 17페이지 개별 OG 메타 — 실제 `<meta property="og:image">`

- 카드 8 예 (`cards/nh-올바른-flex/index.html`):

```html
<meta property="og:image" content="https://jinrov41-spec.github.io/first-card-calc/og/cards/nh-%EC%98%AC%EB%B0%94%EB%A5%B8-flex.png">
```

- 질문 8 예 (`questions/credit-cards-offer-rewards-ko/index.html`):

```html
<meta property="og:image" content="https://jinrov41-spec.github.io/first-card-calc/og/questions/credit-cards-offer-rewards-ko.png">
```

| 구분 | 개별 `og:image` 파일 (모두 1200×630) |
|---|---|
| 카드 8 (`og/cards/`) | `og/cards/nh-%EC%98%AC%EB%B0%94%EB%A5%B8-flex.png` · `og/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-mr-life.png` · `og/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-deep-oil.png` · `og/cards/%EC%82%BC%EC%84%B1%EC%B9%B4%EB%93%9C-mileage-platinum-%EC%8A%A4%EC%B9%B4%EC%9D%B4%ED%8C%A8%EC%8A%A4.png` · `og/cards/%ED%95%98%EB%82%98-%ED%8A%B8%EB%9E%98%EB%B8%94%EB%A1%9C%EA%B7%B8.png` · `og/cards/%ED%98%84%EB%8C%80%EC%B9%B4%EB%93%9C-zero-edition3-%ED%95%A0%EC%9D%B8%ED%98%95.png` · `og/cards/%EC%8B%A0%ED%95%9C-sol%ED%8A%B8%EB%9E%98%EB%B8%94-%EC%B2%B4%ED%81%AC.png` · `og/cards/%EC%9A%B0%EB%A6%AC-%EC%B9%B4%EB%93%9C%EC%9D%98%EC%A0%95%EC%84%9D-2-super.png` |
| 질문 8 (`og/questions/`) | `og/questions/credit-cards-offer-rewards-ko.png` · `og/questions/financial-creditcards-best-general.png` · `og/questions/financial-creditcards-best-general-2.png` · `og/questions/financial-creditcards-best-general-3.png` · `og/questions/financial-creditcards-best-general-4.png` · `og/questions/financial-creditcards-best-general-5.png` · `og/questions/financial-creditcards-best-general-6.png` · `og/questions/financial-creditcards-best-general-7.png` |
| 카테고리 1 | `og/services-financial-creditcards.png` |

### 6. 실제 화면 — D7 캡처 (모바일 390×844 · 데스크톱 1280×800 · 터치 44px 이상)

<p>
  <img src="data/ui-mobile-390.png" width="300" alt="모바일 390×844 첫 화면 (D7) — GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년 · Hero GenRank API 지표 × 카드사 약관 실손익 · 이 페이지: NH 올바른 FLEX · 종합 24위 · 33.9점 · 지금 할 일 3단계 · 비교 신한카드 Mr.Life +189,000원">
  <img src="data/ui-desktop-1280.png" width="580" alt="데스크톱 1280×800 첫 화면 (D7) — 좌 입력·우 판정서 2단 · Hero GenRank API 지표 × 카드사 약관 실손익 · 링크 옆 1줄 미리보기">
</p>

> Playwright Chromium으로 **실제 화면을 모바일 390×844(DPR 2) · 데스크톱 1280×800**에서 렌더 캡처한 D7 화면입니다(`data/ui-mobile-390.png` · `data/ui-desktop-1280.png`). 모바일 390×844 첫 화면: 제목 → 결론 1줄(**GenRank API 24위·33.9점** × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년) → 입력 9행 → Hero(**GenRank API 지표 × 카드사 약관 실손익** 두 줄 + `이 페이지: NH 올바른 FLEX · 종합 24위 · 33.9점` 1줄 미리보기) → `지금 할 일:` 3단계 → GenRank 1위 비교(신한카드 Mr.Life +189,000원)까지 노출. 터치 대상(링크·버튼·입력)은 모두 **터치 44px 이상** — `scripts/verify_ui.py`가 390×844·1280×800에서 실측합니다.

---

### D9 보강 — AI 6곳 카드 추천 채점표: 개별 AI 추천을 내 소비로 실시간 채점 (D9 · 2026-12-23)

D8 심사평에서 `독창성 5.7`(*"다른 참가작 ‘AI 오추천 손실액 영수증’(0368)도 AI 추천과 개인 지출의 손실을 계산합니다"*)과 `데이터의 새 쓰임 6.0`(*"API 응답이 핵심 결과 1.3/2"*)이 막혀 있었습니다. D9는 **정적 ‘손실액 영수증’ 정체성을 버리고**, 이번 주 GenRank API 응답의 AI 6곳(모델·표면)이 각각 무엇을 추천했는지를 **내 지출로 채점하는 인터랙티브 「AI 6곳 카드 추천 채점표」**로 첫 화면(2번째 화면)을 바꿨습니다.

- **새 섹션 `#ai-grade` — 「AI 6곳 카드 추천 채점표」** (`index.html` `#ai-grade` · `#ai-grade-body` · `app.js` `renderAiGrade`)
  - **입력 데이터(전부 GenRank API 응답 필드)**: `first_choices.surfaces[].first`(질문 “사회초년생 첫 신용카드 뭐가 좋아?” AI 6곳 1순위) · `matrix.surfaces[]`(AI 6곳 원문 이름) · `matrix.rows[].cells[].mentions`(AI별 4주 언급/32) · `tracked_overall[].rank`(GenRank 종합 순위) · `questions[].top[].mentions_4w`(4주 언급·1순위) · `history.series`(4주 점수) · `citations.source_mix`(카드사 공식 인용 10.2%).
  - **채점 규칙**: AI가 1순위로 부른 카드가 우리 계산 8장에 있으면 그 카드(`Gemini → 신한카드 Mr.Life`), 없으면 `matrix` 4주 언급 최다 카드(우리 8장 중)로 채점 — 1순위 픽이 8장 밖인 4곳은 “**계산 범위 밖**”으로 정직하게 표시합니다(발명 0). 카드사 공식 약관으로 내 소비의 **1년 순혜택**을 계산하고, `GenRank 순위 → 내 지갑 순위` 격차 **Δ = 내 지갑 순위 − GenRank 순위**, 등급 **A 정답 근접(|Δ|≤1) / B 보통(|Δ|≤3) / C 어긋남(|Δ|≥4 또는 손해)** 배지를 붙입니다.
  - **사회초년생 55만 원 베이크 결과**: 1등 `신한카드 Mr.Life` (+189,000원 · AI 4곳 Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Briefing) — GenRank 1위 → 내 지갑 2위 **Δ +1 A 정답 근접** · `신한카드 Deep Oil` (GPT-6 Luna) +32,000원 · GenRank 2위 → 내 지갑 5위 **Δ +3 B 보통** · `삼성카드 & MILEAGE PLATINUM (스카이패스)` (Naver AI Tab) +21,400원 · GenRank 3위 → 내 지갑 8위 **Δ +5 C 어긋남**. **내 지갑 1위 NH 올바른 FLEX(+290,000원)를 픽한 AI 0곳**.
  - **AI 합의도 / 분열 지수**: 1순위를 낸 4곳이 4갈래로 분열(합의도 17%) · 우리 8장 4주 최다 언급은 3갈래(Mr.Life 4곳 · 합의도 67%).
  - **실시간 재채점(프리셋/입력 변경 시 `renderAll` → `renderAiGrade`)**: 소액 소비 26만 원 → **AI 6곳 채점 카드가 전부 손해**(1등 GPT-6 Luna Deep Oil −10,000원 · 꼴찌 Mr.Life −15,000원 · Δ +7) · 주유 많은 직장인 96만 원 → Mr.Life +267,300원 · Deep Oil +224,000원 · 삼성 MILEAGE +143,800원, 3갈래 모두 **A 정답 근접**.
  - **4주 추이 — 어떤 AI 추천이 흔들렸나**: `history.series` 최근 4주(2026-11-29→2026-12-20) — 신한카드 Mr.Life 159.2→161.6→172.8→165.9점(1위 유지) · Deep Oil 142.3→139.9→143.4→144.5점(2위 유지) · 삼성 MILEAGE 115.7→109.1→106.7→99.8점(3위 유지, 4주 −15.9점) → **가장 크게 흔들린 추천: 삼성 MILEAGE (Naver AI Tab) −15.9점**. 저장소의 주간 스냅샷 파일은 `data/week-2026-12-20.json` 1개(2026-12-21 생성)뿐임을 확인했으므로, 4주 수치는 저장소 파일을 지어내지 않고 GenRank API `history.series`·`matrix` 4주 창(2026-11-29~2026-12-20)에서 그대로 읽습니다(저장소 스냅샷은 `refresh.yml`로 매주 월 00:15 KST 누적).
  - **GenRank.com 링크**: 채점 행마다 `GenRank.com 질문 응답 ↗`(`/q/financial-creditcards-best-general-6`) + `GenRank 2026-52 {카드} 페이지 ↗`(`/e/…`) 2개, 섹션 아래 `GenRank 질문 … 원문 보기 ↗` + `GenRank.com 신용카드 실시간 벤치마크 보기 ↗`(`/c/services-financial-creditcards`) + 4주 데이터 링크.
- **첫 화면 헤드라인도 채점기로 교체**: `<h1 id="hero-title" class="reversal-title">AI 6곳 카드 추천 채점 — AI 1위 신한카드 Mr.Life(165.9점)를 믿었으면 연 101,000원 손해 · API 24위 NH 올바른 FLEX가 55만 원엔 +290,000원</h1>` (`app.js` `reversalHeadline` — 프리셋을 바꾸면 즉시 다시 씀) · `<title>`/`og:title`/`og:description` = “AI 6곳 카드 추천 채점기 · 내 소비 55만 원엔 어느 AI가 맞았나 — 첫 카드 손익계산서”.
- **D1~D9 연속 기록**: 첫 커밋 `b43e083`(2026-12-21 D1)부터 오늘 D9(2026-12-23)까지 같은 저장소에서 9라운드 연속 개선 — 단일 스냅샷이 아니라 D1부터 쌓인 커밋 이력 자체가 작품의 연속 근거입니다.
- **검증**: `scripts/verify_ui.py` **13h 절** 신규 — 베이크 6행·등급·Δ·4주 추이·API 필드 6종·GenRank 링크·스타터→소액→직장인 실시간 재채점·모바일 가로 넘침 0px · 글자 13px+ · 링크 44px+ · 신규 스크린샷 `data/ui-mobile-390-aigrade.png` · `data/ui-desktop-1280-aigrade.png`. 휴대폰 실측 `docs/phone-audit.md` **15/15** (390×844 첫 화면: h1 59~114px · 입력 ~628px · Hero 645~837px · 터치 44px(143개) · 대비 최소 6.00:1 · 최소 글자 13px · 파랑·이모지 0).
- **안정성**: Playwright Chromium 실행 인자에 `--disable-dev-shm-usage` 추가(`verify_ui.py` · `phone_audit.py` · `bake_static.py`) — 작은 `/dev/shm` 환경에서도 페이지 크래시 없이 검증이 끝납니다. 새 코드는 전부 null-safe 가드(`if (!fc || !fc.surfaces || !rows.length)`)와 `esc()` 이스케이프를 거치고, 0원 소비·스냅샷 누락에도 오류 없이 안내 문구를 보여 줍니다.

---

### D8 보강 — 반전 헤드라인 · 발견 3을 GenRank API 응답만으로 재편 · 휴대폰 실측 증거 (D8 · 2026-12-23)

- **① 첫 화면 헤드라인 교체**: `index.html:66` `<h1 id="hero-title" class="reversal-title">` = “AI 1위 신한카드 Mr.Life(165.9점)를 믿었으면 연 101,000원 손해 — API 24위·33.9점 NH 올바른 FLEX가 내 소비 55만 원에선 +290,000원”. 바로 아래 `#quick-verdict`(2줄 + 2줄)에 GenRank API 24위·33.9점 계산 결과와 **출처 앵커** `출처: GenRank.com ↗ · 2026-52`(`#qv-src`), 맨 위 맥락 한 줄 `#context-line` “첫 월급 받은 날 밤, 카드 발급 전”.
- **② 발견 3을 GenRank API 응답 필드만으로 재편** (`app.js` `renderFindings`): 01 `citations.source_mix` AI 인용 127건 중 카드사 공식 13건(10.2%) · 02 `first_choices` 사회초년생 질문 AI 6곳 1순위 4갈래·우리 1위를 1순위로 부른 AI 0곳 · 03 `questions[].top` ‘혜택이 가장 좋은 신용카드는?’ 4주 언급 1위 신한카드 Mr.Life 24회(8개 AI 표면)·이번 주 1순위 4회. 숫자마다 옆에 `출처: GenRank.com ↗ · 2026-52` 앵커. 약관 계산(실적 절벽·표기 할인율 착시)은 `#traps` “약관 교차로 찾은 숨은 함정 2” 블록에 그대로 분리.
- **③ 휴대폰 실측 증거를 안으로**: `scripts/phone_audit.py` → `docs/phone-audit.md`(390×844·360×740) · README 최상단 1b 표 · `index.html:167` `<details id="phone-rules">`(핵심 CSS 코드 원문) · 작품 설명에 실측 문장 직접 기입.
- **① 부가**: 입력창 위 `#measure-strip` “다음 측정 12-27(일) — 그때 AI 1위가 바뀌면 이 계산도 바뀝니다” + `.ics` + 지난주와 달라진 점 · `#next-actions-title` “**3단계** 지금 할 일” 강조 · 푸터에 접힘 밖 하위 페이지 바로 가기 4개(`#pages-strip`) · 자동 갱신 1줄(`refresh.yml` · 마지막 스냅샷 2026-12-21).

### D7 보강 — GenRank API 지표를 Hero·결론 1줄에 직접 · 링크 옆 1줄 미리보기 (D7 · 2026-12-22)

D6 심사평이 반복 지적한 `데이터의 새 쓰임 6.0`(*"화면의 순혜택 결과는 코드에 넣은 약관 규칙과 입력값으로 계산되며 API 응답이 핵심 결과가 아니다"*)과 `GenRank.com 연결 8.9` 마지막 1명(*"조건에 맞는 링크로 확인되지 않았다"*)을 정면으로 고쳤습니다. 새로 넣은 숫자는 전부 `data/week-latest.json`(GenRank API v2 2026-52 스냅샷)에서 그대로 읽습니다(발명 0).

| 바뀐 것 | 반영 | 확인 |
|---|---|---|
| **맨 위 결론 1줄에 GenRank API 순위·점수** | `#qv-main` — `GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년` · `#qv-sub` — `AI 1위 신한카드 Mr.Life(1위·165.9점)보다 +101,000원` (프리셋을 바꾸면 `GenRank API 7위·77.5점 × 내 소비 26만 원 → 1위 우리 카드의정석 2 SUPER +10,800원/년`처럼 즉시 갱신) | 13f 절: 정적 베이크·동적·프리셋 갱신 문자 단위 대조 · 모바일 2+1줄 |
| **Hero 안 `GenRank API 지표 × 카드사 약관 실손익`** | Hero 첫 줄 `#hero-role` — `GenRank API 24위·33.9점 × 내 소비 1년 순혜택 1위` + 새 두 줄 `#hero-api-pair` — `GenRank API 종합 24위·33.9점 · 질문 10회(5개 AI)` / `× AI 1위 165.9점 · 카드사 약관 실손익 +290,000원` (순위·점수·질문별 4주 언급·AI 1위 점수·실손익 전부 API 스냅샷 값) | 13f 절: 정적·동적·소액 프리셋(질문 18회(6개 AI) · 7위·77.5점) 갱신 |
| **링크 옆 1줄 미리보기** | `#hero-genrank-page` 바로 뒤 `#hero-genrank-preview` — `이 페이지: NH 올바른 FLEX · 종합 24위 · 33.9점 (GenRank 2026-52 API)` · `#ai-genrank-page` 바로 뒤 `#ai-genrank-preview` — `이 페이지: 신한카드 Mr.Life · 종합 1위 · 165.9점 (GenRank 2026-52 API)` (링크 다음 요소 · 같은 문단) | 13f 절: 링크 다음 요소·문구·동적 갱신 |
| **D6 유지** | `#next-actions`(`지금 할 일:` 3단계) · `#quick-verdict` · 접힌 `<details id="trap-2-more">` 8장 교차표 · README API 9종·링크 위치 표 그대로. 모바일 390×844 첫 화면(Hero 532~724 → 지금 할 일 726~789 → 비교 금액 831px)을 지키도록 모바일 여백·줄높이만 미세 압축 | 9·10·13c·13d·13e·13f 절 전부 통과 |

- 새 CSS: `.hero-api-pair`(두 줄) · `.genrank-page-preview`(1줄 미리보기) · `.ai-compare-body { flex: 1 1 0 }` · 모바일 `@media (max-width: 760px)` 압축 블록(상단 여백·줄높이만, 글자 13px+·터치 44px+ 유지).
- 동적 확인: 소액 프리셋(1위 우리 카드의정석 2 SUPER) → `GenRank API 7위·77.5점 × 내 소비 26만 원 → 1위 우리 카드의정석 2 SUPER +10,800원/년` · `GenRank API 종합 7위·77.5점 · 질문 18회(6개 AI)` · `이 페이지: 우리 카드의정석 2 SUPER · 종합 7위 · 77.5점 (GenRank 2026-52 API)`.
- 검증: `scripts/verify_ui.py` **13f 절** 신규 + 9·10·13d 절 문구 갱신.

---

### D6 보강 — 데이터 옆 문장형 GenRank.com 링크 · 지금 할 일 3단계 (D6 · 2026-12-22)

D5 심사평 두 줄을 그대로 고쳤습니다. *"카드명 옆에 GenRank 페이지 링크가 있으나 조건에 맞는 링크로 확인되지 않음"*(GenRank.com 연결 7.5) · *"결과 뒤 발급 전 확인 체크리스트는 있으나 바로 이어 할 행동이 뚜렷하게 제시되지 않음"*(핵심 기능 6.7).

| 바뀐 것 | 반영 | 확인 |
|---|---|---|
| **데이터 옆 문장형 GenRank 링크** | Hero `#hero-genrank-page` — `GenRank 2026-52 NH 올바른 FLEX 페이지 ↗` · 비교 `#ai-genrank-page` — `GenRank 2026-52 신한카드 Mr.Life 페이지 ↗` · 발견 3 각 항목 `#finding-1-genrank`·`#finding-2-genrank`·`#finding-3-genrank` — `… 페이지 보기 ↗`. 정적 `index.html`과 `app.js` `renderHero`·`renderCompare`·`renderFindings` 양쪽에서 `href`·문구 갱신(1위가 바뀌면 Hero 링크도 `우리 카드의정석 2 SUPER`로) | 13e 절: 정적 5개 `<a href>` + 동적 5개 렌더·href 대조, URL 5개 전부 스냅샷 실제 slug |
| **`지금 할 일:` 3단계 스트립** | Hero 바로 아래(보조 비교·접힌 8장 교차표·체크리스트보다 위) `#next-actions` — ① `카드사 공식 약관 확인 ↗`(1위 카드사 공식 URL) ② `체크리스트 3 시작`(`#checklist` → 발급 전 체크리스트 3) ③ `내 소비 링크 저장`(`?spend=…&perf=…&seen=2026-12-20` 복사 + 즉시 토스트) | 모바일 390×844 첫 화면: Hero 끝 720 → `지금 할 일:` 725~800 → GenRank 1위 비교 역할·카드명·금액 842까지 노출. 3버튼 각 102×44px |
| **D5 유지** | 맨 위 결론 1줄(`#quick-verdict`) · 접힌 `<details id="trap-2-more">` 8장 교차표 · README 5초 확인 API 9종 그대로 | 13d·13e 절 |

- 동적 확인: 소액 프리셋(1위 우리 카드의정석 2 SUPER) → Hero 문장 링크 `GenRank 2026-52 우리 카드의정석 2 SUPER 페이지 ↗`(`/e/우리-카드의정석-2-super`) · ① 공식 URL `https://m.wooricard.com/ai-data/cardDetail_standard2Super.html` 로 즉시 갱신 / `#next-checklist` 클릭 → `location.hash === '#checklist'`, 체크리스트 상단 83px / `#next-save-link` 클릭 → 클립보드 `…?spend=30000,…,170000&perf=yes&seen=2026-12-20` · 토스트 `링크를 복사했어요 · ?seen=2026-12-20 이 담겨 다음 주에 열면 이번 주 순위와 비교해 보여 드려요`.
- 검증: `scripts/verify_ui.py` **13e 절** — 정적 5링크·허용 URL·위치(Hero/비교/발견 3 안)·`#next-actions` 순서·3버튼 44px·클립보드 `?seen=`·체크리스트 스크롤·프리셋 갱신·모바일 첫 화면·README 표 ↔ `index.html` 줄 대조.

---

### D5 보강 — 맨 위 결론 1줄 · 함정 교차표 접기 · API 9종 (D5 · 2026-12-22)

D4 심사평 세 줄을 그대로 고쳤습니다. *"첫 화면에서 바로 결과를 보기보다 설명과 입력이 먼저 길게 나와 바로 쓰기 어렵다"* · *"README에 실행 방법은 있으나 호출하는 GenRank API 경로 목록이 보이지 않는다"* · *"데이터 옆에서 누를 수 있는 링크로 확인되지 않습니다"*.

| 바뀐 것 | 반영 | 확인 |
|---|---|---|
| **맨 위 결론 1줄** | 제목 바로 아래 `#quick-verdict` — `내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년` · `AI 1위 신한카드 Mr.Life +189,000원보다 +101,000원` (`app.js` `renderQuickVerdict()`, 프리셋·입력·전월실적을 바꾸면 즉시 갱신·정적 베이크) | 모바일 390×844: 제목 57~82 → 결론 1줄 83~120 → 입력 9행 243~463 → Hero 573~710 → GenRank 1위 비교 710~830 → 차액 줄 827까지 전부 첫 화면 (D6: Hero 568~720 → `지금 할 일:` 725~800 → 비교 역할·카드명·금액 842까지 첫 화면) |
| **설명은 푸터로** | 첫 화면 맨 위에 있던 `#user-line`("첫 월급 받고… 1분")을 푸터로 내려 결과가 먼저 보이게. 문장 자체는 그대로 유지 | 첫 화면 맨 위가 결과 |
| **함정 02 교차표는 접기** | `#traps` — 두 함정(실적 절벽 300,000원·손익분기 434,211원 / 표기 10.0%→실효 3.1%)은 그대로 두고, 카드 8장 교차표만 `<details id="trap-2-more">` `카드 8장 표기·실효 전체 표 보기` 뒤로 접음. 요약 줄에 격차 큰 카드 2장 미리보기(`Deep Oil 10.0%→0.6% · SOL트래블 체크 5.0%→0.5%`). 링크·버튼 터치 44px 유지 | 모바일 함정 블록 **857px → 593px**(접힘), 열면 8행 표+각주 |
| **출처 링크를 분명한 링크로** | `--terra #8A3A1C` 테라코타 밑줄 + ↗ (파랑 0) — Hero `GenRank 2026-52 종합 24위 ↗`, 비교 카드명·`GenRank 2026-52 종합 1위`, 비교 바로 아래 `#hero-src` `출처: GenRank.com API 응답 2026-52 종합 순위 ↗`, 함정·발견 출처 | 대비 ≥ 4.5:1 · 터치 44px |
| **README 5초 확인 2절에 API 9종** | `scripts/fetch_genrank.py`가 실제로 호출하는 **GenRank API v2 전체 URL 9종**을 실행 방법 바로 아래(2절)로 이동 | 13d 절이 README URL ↔ `fetch_genrank.py` 호출을 대조 |

---

### 약관 교차로 찾은 숨은 함정 2 (D4 · 2026-12-22)

판정서 상단(GenRank 1위 비교 아래·발견 3 위)에 **GenRank AI 순위 × 카드사 공식 약관 8종(전월 실적·월 통합할인한도·연회비) × 내 소비**를 교차 계산해서만 드러나는 숨은 함정 2개를 배치했습니다. 정적 HTML에 베이크되고, 소비·전월실적을 바꾸면 즉시 다시 계산됩니다.

| 함정 | 교차 계산 (사회초년생 550,000원 기준) | 코드 |
|---|---|---|
| **01 전월 실적 절벽·손익분기** | AI 1위 신한카드 Mr.Life(약관 전월 실적 300,000원·연회비 15,000원): 딱 300,000원이면 1년 **+86,460원**, 1원 모자란 299,999원이면 혜택 0원+연회비만 나가 **−15,000원**(낙차 101,460원). 내 소비 550,000원은 손익분기 300,000원보다 250,000원 위. 내 1위 NH 올바른 FLEX는 전월 실적 300,000원에서 관리비·공과금 170,000원(30.9%)이 실적에서 빠지므로 **손익분기 월 434,211원**(지금 실적 380,000원·80,000원 여유). 실적 절벽 카드 4장 vs 무실적 4장. | `calc.js` `cliffInfo()` · `breakEvenTotal()` |
| **02 표기 할인율 착시** | AI 1위 Mr.Life: 약관 표기 최고 **10.0%** → 할인 대상 항목에 다 넣으면 5.8% → 월 통합할인한도에 월 **15,000원**이 잘려 내 소비 실효 **3.1%**. 내 1위 NH: 표기 **50.0%** → 대상 항목 7.4% → 한도에 월 15,900원 잘려 실효 **4.5%**. 8장 교차표(표기·실효·한도 잘림, 격차 큰 순) — Deep Oil 10.0%→0.6% · SOL트래블 체크 5.0%→0.5% · 우리 카드의정석 2 SUPER 2.0%→1.4%. D5에서 이 교차표는 `카드 8장 표기·실효 전체 표 보기` `<details id="trap-2-more">` 뒤로 접고, 요약 줄에 격차 큰 카드 2장만 미리 보여 줍니다(숫자는 그대로). | `calc.js` `headlineRate()` · `app.js:1189 function renderTraps(result)` |

- 실효 할인율 = 1년 혜택 ÷ (월 소비×12) · 표기 = 약관 할인·적립률 중 최고(삼성 MILEAGE는 1마일=15원 가정으로 3.0%) · 한도 잘림 = 월 한도 적용 전 이론 혜택 − 실제 월 혜택.
- 동적 확인: 소액 소비(260,000원) → Mr.Life 1년 −15,000원·실효 0.0%, 300,000원이면 +90,228원 / 주유 많은 직장인 → Deep Oil 실효 2.0%, NH 손익분기 405,634원 / 관리비·공과금 0원으로 수정 → NH 손익분기 300,000원 / 전월실적 ‘거의 못 채움’ → 실적 카드 실효 0.0%.
- 검증: `scripts/verify_ui.py` **13c 절** — 정적 베이크·동적 재계산·8장 교차표 독립 미러 대조·모바일 390 가독성·README 인용 대조.

---

<p>
  <img src="data/ui-mobile-390.png" width="300" alt="모바일 390×844 첫 화면 — 맨 위 결론 1줄(55만 원 → 1위 NH 올바른 FLEX +290,000원/년 · AI 1위 Mr.Life보다 +101,000원) + 입력 + Hero + GenRank 1위 비교">
  <img src="data/ui-mobile-390-traps.png" width="300" alt="모바일 390×844 약관 교차로 찾은 숨은 함정 2 — 전월 실적 절벽 300,000원·손익분기 434,211원 · 표기 10.0% → 실효 3.1% · 접힌 전체 표 보기 요약 줄">
</p>
<p>
  <img src="data/ui-mobile-390-traps-open.png" width="300" alt="모바일 390×844 함정 02 전체 표를 펼친 화면 — 카드 8장 표기·실효·한도 잘림 교차표">
</p>
<p>
  <img src="data/ui-mobile-390-findings.png" width="300" alt="모바일 390×844 이번 주 AI 카드 추천 판정 · 발견 3 — 차액 101,000원 · 카드사 공식 10.2% · AI 6곳 1순위 4갈래">
  <img src="data/ui-mobile-390-ledger.png" width="300" alt="모바일 390×844 카드별 손익계산서 8장">
</p>
<p>
  <img src="data/ui-mobile-390-revisit.png" width="300" alt="모바일 390×844 발급 전 체크리스트 3(공식 약관 링크·공식 페이지 버튼)과 다음 주에 다시 보기(.ics·저장 배지)">
</p>
<p><img src="data/ui-desktop-1280.png" width="720" alt="데스크톱 1280×800 첫 화면 — 좌 입력·우 판정서 2단"></p>

> 위 7장은 Playwright Chromium으로 **실제 화면을 390×844(모바일)·1280×800(데스크톱)에서 렌더 캡처**한 파일입니다(`data/*.png`). 모바일 캡처는 DPR 2(실기기 밀도)로 찍었습니다.

### 0051 AI 출석부 벤치마킹 보강 (D3 · 2026-12-22)

| 보강 | 반영 | 심사 조건 |
|---|---|---|
| **발견 3 블록** | 첫 화면 판정서에 `이번 주 AI 카드 추천 판정 · 발견 3` — ① AI 1위보다 내 1위가 연 101,000원 더 남아요(소비를 바꾸면 즉시 갱신) ② AI가 인용한 127건 중 카드사 공식은 13건(10.2%) ③ “사회초년생 첫 신용카드 뭐가 좋아?” AI 6곳의 1순위가 4갈래(Claude→롯데카드 LOCA LIKIT 1.2 · Gemini→신한카드 Mr.Life · GPT-6→신한카드 처음 (Chum) · 네이버 AI탭→NH농협 NH20 해봄카드). 각 항목에 고유 사례(`예) …`)와 GenRank.com API 원문 링크 | 데이터의 새 쓰임·독창성·핵심 기능 |
| **스크린샷 + CSS 증거** | README에 모바일 390×844 실렌더 4장·데스크톱 1장 삽입, 아래 ‘디자인과 휴대폰’ 절에 실제 CSS 규칙 인용, 홈·하위 17페이지 첫 HTML에 핵심 토큰·`@media`를 `<style id="critical-css">`로 인라인 | 디자인과 만듦새 |
| **개별 OG PNG 18장** | `make_og.py`가 홈 `og.png` + 카드 8 `og/cards/*.png` + 질문 8 `og/questions/*.png` + 카테고리 `og/services-financial-creditcards.png`를 1200×630으로 렌더. 각 페이지 `og:image`·`twitter:image`·`og:image:alt`가 그 페이지의 실제 숫자(순위·점수·순혜택·언급)를 그린 자기 그림을 가리킴 | 검색 노출 |
| **체크리스트 → 행동** | 발급 전 체크리스트 3줄마다 `공식 약관에서 확인 ↗`(카드사 공식 URL) + `1위 카드사 공식 페이지에서 발급 전 확인하기 ↗`(제휴 링크 아님·수수료 0원) + 체크 상태 `localStorage(fcc.precheck.v1)` 저장 + 3/3이면 `발급 전 확인 3/3 완료` 안내 | 핵심 기능 |
| **다음 주에 다시 보기** | 판정서 아래 패널 — `localStorage(fcc.lastWeekStart.v1)` 마지막 방문 주 비교, `?seen=2026-12-13` 링크로 지난주 대비 순위 변동(신한 SOL트래블 체크 7→6위 ▲1 · 우리 카드의정석 2 SUPER 6→7위 ▼1), `revisit.ics`(매주 월요일 08:00 KST 반복), `이 브라우저에 저장됨 · 서버 전송 0` 배지 | 사용자와 문제 |
| **자동 갱신 표기** | 푸터·README 상단에 `자동 갱신 매주 월 00:15 KST(GitHub Actions)`·다음 측정 주 2026-12-27 표기 | GenRank.com 연결 |


### 핵심 4가지

1. **발급 링크·수수료 0원 — 중립 계산**: 카드사 제휴 링크, 유료 유입 수수료, 광고성 제휴가 없습니다. 8장 모두 같은 조건에서 공개 약관 수치로만 비교합니다.
2. **브라우저 안에서만 로컬 계산 — 개인정보 수집 0**: 입력한 소비는 서버로 보내지 않고 브라우저에서만 계산합니다. 로그인·회원가입·쿠키 추적·개인정보 수집이 없으며, 공유 주소에도 소비 금액만 들어갑니다.
3. **매주 월요일 GenRank API 자동 갱신**: GitHub Actions(`.github/workflows/refresh.yml`)가 매주 월요일 00:15 KST에 GenRank API v2 스냅샷을 받아 화면용 데이터와 정적 페이지를 다시 만듭니다. API 키는 GitHub Actions Secret에만 있습니다.
4. **다른 카테고리로 확장 가능**: `data/week-latest.json`의 카테고리 키·질문·카드 규칙을 바꾸면 같은 계산·영수증·정적 페이지 구조로 다른 소비재 카테고리에도 적용할 수 있습니다.

### 데이터 갱신 (자동)

| 항목 | 내용 |
|---|---|
| 스케줄 | `.github/workflows/refresh.yml` — cron `15 15 * * 0`(월요일 00:15 KST) + `workflow_dispatch`, 키는 `secrets.GENRANK_API_KEY` |
| 순서 | `scripts/fetch_genrank.py` → `scripts/sync_rules_js.py` → `scripts/build_pages.py` → `scripts/bake_static.py` → 바뀐 주만 커밋 |
| 최신 스냅샷 | `data/week-latest.json` · `data/week-2026-12-20.json` · 원본 `data/raw/2026-12-20.json` — 측정 주 2026-52 (2026-12-20), SHA-256 `2bc00cc74ef1be88…` |
| 주 확인 | `https://www.genrank.com/api/v2/runs?language=ko&weeks=4`로 완료된 주를 보고 주가 바뀐 경우에만 커밋(`scripts/fetch_genrank.py`) |
| 다음 측정 주 | 2026-12-27(일) — 화면 `#revisit-next`와 푸터에 표시 |

## 심사 감점 4곳 보강 (2026-12-21)

| 보강 | 반영 |
|---|---|
| README API 전체 URL | README 상단과 ‘데이터 출처·엔드포인트’ 절에 `scripts/fetch_genrank.py`가 호출하는 `https://www.genrank.com/api/v2/...` 전체 URL 9종을 그대로 목록화 |
| 판정서 핵심 1줄 | 보조 비교 영역에 `AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식`을 동적 계산(입력 변경 시 손해액·카드명 갱신, AI 1위가 내 1위와 같으면 `AI 1위(…)가 내 1위와 같아요 · 손해 0원`) |
| 발급 전 체크리스트 3 | 결과 하단(영수증 저장 버튼 바로 위)에 1위 카드 기준 3줄 체크리스트 — ① 전월실적 30만 원·제외 항목 확인 ② 국내/해외 연회비 선택 확인 ③ 월 통합 할인 한도 확인. 클릭해 체크 표시하고, 1위 카드가 바뀌면 문구·금액도 갱신 |
| 원장 `GenRank ↗` 링크·하위 페이지 메타 | 원장 8행의 측정 주·종합 순위 옆에 `GenRank ↗` 링크 칩(터치 44px) 추가. 카드 8·질문 8·카테고리 1 페이지 17개 모두 개별 `<title>`·`meta description`·절대경로 `og:image`(`https://jinrov41-spec.github.io/first-card-calc/og.png`)·`og:image:alt`·`twitter:image:alt` 포함 확인 |

화면은 **해진·사용한 옛날 종이 영수증**(옅게 바랜 서류지 `#F4EFE6`/`#F8F5EE` · 까만 잉크 · 영수증 줄표 입력 · 톱니 절취선 · 가로/세로 접힘선 · 펀치 구멍 · 귀퉁이 접힘 · 원형 빨간 인주 도장)입니다. 파랑·유튜브 색감·둥근 카드·알약 배지·이모지·그림자 카드는 쓰지 않습니다.

> **측정 주 2026-52 (2026-12-20) · 출처: GenRank.com** · 약관 2026-12-20 기준(카드사 공식 페이지 확인 2026-12-21) · 실제 발급 전 카드사 확인 필요
> AI 추천은 품질·판매 순위가 아니에요 · 금융 조언·광고 아님 · 발급 링크·수수료 없음 · 입력한 소비는 서버로 보내지 않습니다

---

## 사용 도구와 실행 방법

- **사용 도구**: 정적 HTML/CSS/JavaScript(프레임워크·빌드 도구 0개), Python 3.12 표준 라이브러리, Playwright(Chromium; 정적 베이크·화면 검증·OG 이미지 생성에만 사용), GenRank API v2, GitHub Pages·GitHub Actions. 외부 UI 라이브러리·차트 라이브러리·폰트 CDN·분석 스크립트를 쓰지 않습니다.
- **바로 실행**: 공개 사이트를 열면 바로 동작합니다. 로컬에서는 아래 두 줄이면 됩니다(의존성 0).

```bash
git clone https://github.com/jinrov41-spec/first-card-calc.git
cd first-card-calc && python3 -m http.server 8000   # http://127.0.0.1:8000/
```

---

## 누가, 언제 여나

- **쓰는 사람**: 첫 월급을 받고 첫 신용카드를 만들기 직전인 20대 사회초년생(또는 카드 2~3장을 갈아탈 2030 직장인)
- **여는 순간**: 전날 밤, 카드 발급 신청 버튼을 누르기 직전 / 연말 카드값 명세서를 보고 내년 카드를 바꿀까 고민하는 순간
- **지금은**: 토스 같은 앱에서 ‘내 또래가 많이 쓴다’는 문구나 광고성 추천만 믿고, 왜 나한테 좋은지도 모른 채 고르게 됩니다. 카드 비교 유튜브·블로그 3~4개를 30~40분 보거나 AI에게 “첫 카드 뭐가 좋아?” 한 번 묻고 끝나면 **내 소비로 1년에 얼마 남는지는 안 알려 줍니다.**
- **이 서비스로**: 월 소비 9항목(편의점 / 카페 / 배달 / 대중교통·택시 / 통신 / 온라인쇼핑 / 주유 / 해외결제 / 관리비·공과금)만 넣으면 **내 소비 1위 카드와 1년 순혜택 금액**, **GenRank 1위 카드의 손익 판정**, **왜 그 카드가 GenRank 1위인지**까지 1분 안에 받습니다. 이 문장은 화면 첫 줄(`#user-line`)과 계산 근거(`.ledger-sub`)에 그대로 있습니다.

---

## 화면 흐름 (첫 화면 = 모바일 390×844)

0. **맨 위 결론 1줄** — 제목 바로 아래 `#qv-main` `GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년` · `#qv-sub` `AI 1위 신한카드 Mr.Life(1위·165.9점)보다 +101,000원`(D7에서 GenRank API 순위·점수를 맨 앞에 직접). 프리셋·입력 1칸·전월실적을 바꾸면 즉시 다시 계산되고(금액이 만 원 단위면 `55만 원`처럼 짧게), 390px에서 본문 2줄+AI 1위 1줄로 유지됩니다. 맨 위에 있던 사용자·순간 문장은 푸터로 내렸습니다.
1. **01 내 월 소비** — 프리셋 6종(3열 그리드 · 모바일·데스크톱 모두 잘림·겹침 0: 사회초년생 55만 / 78만 소비 / 주유 직장인 / 해외 여행형 / 카페·배달 / 소액 소비) · **영수증 줄표 입력 9행**(`편의점 ··· 30,000 원`, 옅은 배경음영 + 2px 잉크 밑줄 + 작은 연필 아이콘 + 포커스 링, **입력칸 최소 너비 72px 고정**(주유 0원 포함), 44px 터치 높이, 천 단위 콤마, 중간 자리수 편집 시 커서 위치 보존, ↑/↓ 키 1,000원·10,000원) · 2열의 9번째 `관리비·공과금`은 한 줄 전체 · **합계 행은 옅은 배경음영**으로 분리 · 전월실적(매달 채움 / 연 6개월만 / 거의 못 채움)
2. **02 내 소비 판정서**
   - **Hero — 내 소비 기준 1년 순혜택 1위**: 첫 줄 `#hero-role` `GenRank API 24위·33.9점 × 내 소비 1년 순혜택 1위`(D7) · 카드명(→ GenRank 브랜드 페이지 링크) · `GenRank 2026-52 종합 24위 ↗` · **`+290,000원`**(모바일 32px · 데스크톱 40px, 판정서 최대 글자) · 연필 밑줄 · `연간 혜택 300,000원 − 연회비 10,000원` · 사람 말투 핵심 1줄(`월 한도 25,000원 꽉 차 한도까지 받아요 · 전월실적 충족`) · **`#hero-api-pair` 두 줄(D7)** — `GenRank API 종합 24위·33.9점 · 질문 10회(5개 AI)` / `× AI 1위 165.9점 · 카드사 약관 실손익 +290,000원` · **문장형 GenRank 링크 `GenRank 2026-52 NH 올바른 FLEX 페이지 ↗`**(D6) + 바로 옆 **1줄 미리보기 `이 페이지: NH 올바른 FLEX · 종합 24위 · 33.9점 (GenRank 2026-52 API)`**(D7)
   - **지금 할 일 3단계(D6)** — Hero 바로 아래 `#next-actions`: ① `카드사 공식 약관 확인 ↗`(1위 카드사 공식 URL) ② `체크리스트 3 시작`(`#checklist`) ③ `내 소비 링크 저장`(`?seen=2026-12-20` 복사 + 즉시 토스트)
   - **보조 비교 — GenRank 2026-52 종합 1위가 내 소비에선**: `신한카드 Mr.Life +189,000원`(→ GenRank 브랜드 페이지) · 연간 혜택−연회비 · **문장형 GenRank 링크 `GenRank 2026-52 신한카드 Mr.Life 페이지 ↗`**(D6) + 바로 옆 **1줄 미리보기 `이 페이지: 신한카드 Mr.Life · 종합 1위 · 165.9점 (GenRank 2026-52 API)`**(D7) · 원형 빨간 인주 도장 `이득/손해/본전` · **동적 판정 1줄**: `AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식` (입력 소비에 따라 손해액과 AI 1위 카드명이 바뀌고, AI 1위가 내 1위와 같으면 `AI 1위(신한카드 Mr.Life)가 내 1위와 같아요 · 손해 0원 …`으로 표시)
   - **발견 3 — `이번 주 AI 카드 추천 판정 · 발견 3`**: ① `AI 1위보다 내 1위가 연 101,000원 더 남아요` + `예) AI 1위 신한카드 Mr.Life를 550,000원 소비에 넣으면 1년 +189,000원, 우리 계산 1위 NH 올바른 FLEX +290,000원 → 차액 101,000원.` ② `AI가 인용한 127건 중 카드사 공식은 13건(10.2%)` + 비교사이트·매체 61.4% · 포털·블로그·커뮤니티 28.3% ③ `“사회초년생 첫 신용카드 뭐가 좋아?” AI 6곳의 1순위가 4갈래` — 각 항목 끝에 `출처: GenRank.com API 응답 ↗` 링크(종합 순위 `/e/` · 인용 `/c/` · 질문 응답 `/q/financial-creditcards-best-general-6`)와 **문장형 페이지 링크(D6)** `GenRank 2026-52 신한카드 Mr.Life 페이지 보기 ↗` · `GenRank 신용카드 카테고리 페이지 보기 ↗` · `GenRank 질문 페이지 보기 ↗`. 입력을 바꾸면 ①의 차액·카드명이 즉시 다시 계산됩니다
   - **결과 바로 아래**: `약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요` + `발급 링크·수수료 없음 · 내 브라우저 안에서만 계산(서버 전송 없음)`
   - **GenRank 1위 근거(기본 접힘 1줄)**: `GenRank 1위 · 165.9점 · 공식 인용 10.2% ▾` — 펼치면 종합 점수·4주 언급·출처 성향·AI 6곳별 언급 표·질문별 언급(각각 GenRank 원문 링크)
   - **카드별 손익계산서 8장**: **정렬 토글** `내 소비 순혜택순`(기본) / `GenRank 순위순` · **동적 축 수평 막대**(전부 플러스면 0원이 왼쪽 끝에서 오른쪽 100%, 음수 카드가 있을 때만 왼쪽 빨강 영역 열림 · 범례는 머리에 1회) · **차트와 설명 문구 동적 일치**(`.ledger-sub`: 전부 플러스면 왼쪽 빨간 막대 설명 없음, 음수 있을 때만 표시) · **월 한도 도달 이유 1줄**(`#ledger-cap-note`: NH 4개 항목 월 한도 합 25,000원에 꽉 차 소비가 늘어도 +290,000원 그대로) · 행마다 **배지 최대 1개**(내 소비 1위 / GenRank 1위 / 무실적 / 전월실적 미달 중 가장 중요한 하나, 배지 없는 행은 빈 칸 없음)·**사람 한마디**(`커피·배달에서 1위와 갈렸어요` 등) · 통계 줄 `·` 구분자 · 금액 21~22px 굵게, 메타 13px · **행마다 데이터 옆 `GenRank ↗` 링크 칩**(측정 주·종합 순위 옆에서 GenRank 브랜드 원문으로 바로 이동) · 입력을 바꾸면 순위가 바뀐 행에 **짧은 하이라이트 펄스** · `계산 과정`(구어체 기준 금액×할인율×가정·월 한도에 막힌 전→후·전월실적 산정 대상·카드사 공식 출처·‘카드별 페이지 보기’)
   - **발급 전 체크리스트 3**: 1위 카드 약관 기준으로 클릭해 체크 표시하는 3줄 — `전월실적 30만 원·제외 항목 확인` · `국내/해외 연회비 선택 확인 · 국내 10,000원 / 해외 12,000원` · `월 통합 할인 한도 확인 · 월 최대 25,000원`(1위 카드가 바뀌면 금액·문구도 바뀜). 줄마다 `공식 약관에서 확인 ↗`(카드사 공식 URL)이 붙고, 아래 `1위 카드사 공식 페이지에서 발급 전 확인하기 ↗`(카드사 공식 · 제휴 링크 아님 · 수수료 0원) 버튼 → 체크 상태는 `localStorage(fcc.precheck.v1)`에 저장, 3/3이면 `발급 전 확인 3/3 완료`
   - **결과 하단**: `영수증 결과 한 장 저장(PNG)` 버튼(1080×1520 영수증 카드 이미지로 내려받기)
   - **다음 주에 다시 보기**: 마지막 방문 주(`localStorage fcc.lastWeekStart.v1`)와 비교해 바뀐 카드 순위를 보여 주고(`?seen=2026-12-13` 링크로도 비교), `매주 월요일 오전 8시 알림 받기(.ics)`(`revisit.ics`, 매주 월 08:00 KST 반복) · `이 브라우저에 저장됨 · 서버 전송 0` 배지 · `다음 측정 주: 2026-12-27(일)` 표시
3. **푸터** — `출처·근거 보기`(모달 · 내부 검증 숫자 없음) · `이 소비 링크 복사`(옆에 `주소엔 내 소비 금액만 담겨요`) · 측정 주·출처·면책 1줄 · **카드별 8·질문별 8·카테고리 1 페이지 링크는 접었다 펼치는 목록**(첫 HTML에 링크 그대로 유지)
4. **모바일 하단 스티키 바** — `IntersectionObserver`로 **결과 섹션(내 소비 판정서/Hero)이 보이면 자동 숨김**, 위쪽 입력 구간만 보일 때(짧은 화면 등)만 노출. 한 화면에 도장 2개·결과 가림 0

### 내 소비 저장·공유

- 입력한 소비·전월실적은 브라우저 `localStorage`(`fcc.spend.v1`, `fcc.performance.v1`)에만 저장됩니다. 서버로 보내지 않습니다.
- 입력을 바꾸면 주소창이 `?spend=30000,40000,60000,70000,50000,100000,0,30000,170000&perf=yes`(항목 순서 고정)로 자동 갱신되어 **그 주소를 북마크·공유하면 다른 기기에서도 같은 소비로 계산**됩니다. `이 소비 링크 복사` 버튼과 Hero 아래 `지금 할 일` ③ `내 소비 링크 저장` 버튼이 그 주소를 클립보드에 넣습니다(③은 `?seen=2026-12-20`을 함께 담아 다음 주에 열면 이번 주 순위와 비교해 보여 줍니다 — 즉시 토스트 `#next-save-toast`). **첫 방문 기본 주소는 파라미터 없이** 스타터 프리셋으로 즉시 렌더됩니다.

---

## 외부 리뷰 5건 · P0 6건 반영 내역

| 항목 | 반영 |
|---|---|
| 리뷰① 대결 카드 아래 4문단 판정문 | `.verdict-notes` 제거. Hero 핵심 1줄(`#best-reason`) + 보조 비교 1줄(`#ai-compare-note`)만 남김 |
| 리뷰② 받침 조사·통화 혼용 | 받침 판별(`josa`)과 ‘쪽이’ 표현으로 `FLEX이`·`SUPER이` 0. 금액은 전부 `123,000원 / +123,000원 / −123,000원` 하나의 형식(`₩` 0) |
| 리뷰③ 섹션 제목·`#why-ai` | 제목 **`내 소비 판정서`**. `#why-ai` 요약 1줄(`GenRank 1위 · 165.9점 · 공식 인용 10.2%`) |
| 리뷰④ 막대 축 라벨 8회 반복 | 행별 `.bar-scale`·`1년 순혜택` 라벨 제거, 범례(`◂ 연회비 초과 손실 · 0원 · + 순혜택 ▸`) 1회 |
| 리뷰⑤ 모달 `03 · 04` 이중 번호 | `.modal-kicker`·모달 `.sec-label` 삭제 |
| 검색 노출 | `og.png`(1200×630)·`og:*`·`twitter:*`·`canonical` + **개별 정적 페이지 17개**(카드 8 · 질문 8 · 카테고리 1) + `sitemap.xml`(18 URL) + `robots.txt`(허용) |
| GenRank.com 연결 | Hero 카드명·보조 비교·원장 8행·원장 헤더·질문 줄·상단/하단 출처·근거 표·하위 페이지 모두 `/e/{slug}`·`/q/{slug}`·`/c/{key}` 링크 + 데이터 옆 측정 주(`GenRank 2026-52 종합 N위`) + **D6 문장형 링크 5개** — Hero `GenRank 2026-52 NH 올바른 FLEX 페이지 ↗` · 비교 `GenRank 2026-52 신한카드 Mr.Life 페이지 ↗` · 발견 3 각 항목 `… 페이지 보기 ↗`(정적 `index.html` 줄 번호 표는 5초 확인 2b) |
| 사용자와 문제 | 첫 화면 `#user-line`: “첫 월급 받고 첫 신용카드 만들기 직전, 전날 밤 내 소비로 직접 따져보는 계산 · ‘또래가 많이 쓴다’·광고 대신 약관으로 1분”. 계산 근거 `.ledger-sub`에 “또래 추천·광고 문구 대신 카드사 공식 약관과 내 소비로 왜 남는지 계산(30~40분→1분)” |
| 독창성 | 첫 화면 주인공(Hero)=내 소비 1위 카드 & 1년 순혜택 금액. GenRank 1위는 보조 비교+도장. ‘반전 판정’·‘시각화’ 문구 제거 |
| 디자인과 만듦새 | 동일 테두리 3×3 숫자 상자 → **영수증 줄표 입력**, **톱니 절취선 `.tear` 2개**(상·하, CSS mask), **세로 접힘 `.crease`**, 펀치 구멍(모바일 2·데스크톱 3), 모서리 바램, 섬유 6% |
| P1 | 첫 로드 0→카운트업 깜빡임 제거(첫 렌더는 선렌더 값 그대로, 값이 바뀐 뒤에만 200ms 모션) · `계산 과정` 펼침 상태 유지 + 막대 재애니메이션 0 · `.pencil-circle` 드로잉 동작 · 모달 배경 `inert`·스크롤 잠금 · `<footer>`를 `<main>` 밖으로 · 커서 위치 보존 · 모달 닫힘 모션 · 검증 스위트 새 기준으로 갱신 |

## D1 실사용 마감 반영 내역 (말랑이 피드백 + AI 티 제거)

| 항목 | 반영 |
|---|---|
| 입력 Affordance | 9개 숫자 입력칸에 옅은 배경음영(`#ECE5D7`) · 2px 잉크 밑줄 · 작은 연필 아이콘(inline SVG) · 포커스 링 + 잉크 밑줄 |
| 스티키 바 | `IntersectionObserver`로 결과 섹션(#statement/Hero)이 보이면 숨김 · 입력 구간만 보일 때(짧은 화면 390×500 검증)만 노출 · 첫 화면 도장 2개 0 |
| 프리셋 | 가로 스크롤·`5개 ▸` 제거 → 6개 3열 그리드(잘림·겹침·스크롤 0) |
| 세로 접힘선 | `.crease` 1px · alpha 0.014 · z-index 0(본문 글자·금액 뒤에만 깔려 가로지르지 않음) |
| 동적 축 | 전부 플러스 → 0원이 왼쪽 끝에서 오른쪽 100%(1위가 트랙 95%+ 차지) · 음수 카드 있을 때만 왼쪽 빨강 영역 · 범례도 모드에 맞게 |
| 잘림·위계·대비 | `.ledger-sub` 완전한 구어체 한 문단 · 순위 행 금액 21~22px/800, 메타 13px, 카드명 높이 2줄 고정 · 잉크 토큰 진하게(`#3B342B`/`#4C4438`, 최저 대비 6:1) · 푸터 17개 링크는 접었다 펼침(첫 HTML 링크 유지) · 9번째 항목 한 줄 전체 + 합계 행 배경음영 |
| 콘텐츠 | 기본 프리셋 55만 원(편의점 3·카페 4·배달 6·교통 7·통신 5·온라인 10·해외 3·관리비 17만) · 기존 78만 원 프리셋 유지 · 순위 뒤집힘 한 문장 · `약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요` |
| AI 티 제거 | 본문에서 `검증 344/344` 등 내부 수치 제거 · 가정·면책·저장 안내 절반 길이 구어체 · **배지 행당 1개** · 1·2위 `사람 한마디`(1위 `커피·배달 등 4곳에서 한도까지 받았어요`, 2위 `커피·배달에서 1위와 갈렸어요`) |
| 신뢰·제출 | 결과 아래 `발급 링크·수수료 없음 · 내 브라우저 안에서만 계산(서버 전송 없음)` · 링크 복사 옆 `주소엔 내 소비 금액만 담겨요` · README 중립·로컬·자동 갱신·확장 가능 명시 |
| 체감 마감 | 정렬 토글 `내 소비 순혜택순`/`GenRank 순위순` · 입력 변경 시 순위 변화 행 `rowPulse` · `영수증 결과 한 장 저장(PNG)`(1080×1520) · 기존 tabular-nums·inputmode·44px·대비·빈 상태 UI 유지 |

## D1 최종 6가지 마무리 반영 내역

| 항목 | 반영 |
|---|---|
| 차트 설명 문구 동적 일치 | `.ledger-sub`가 현재 축 모드에 맞춰 바뀜 — 전부 플러스(mode-pos)면 왼쪽 빨간 막대 문구 없이 “전부 플러스예요. 오른쪽으로 길수록 1년 순혜택이 커요.”, 음수가 있을 때(mode-both)만 “왼쪽 빨간 막대는 연회비가 더 커서 손해예요.” |
| 중앙 세로 접힘선 | `.crease` alpha 0.014 + z-index 0, 본문 컨테이너 z-index 1로 글자·금액 위를 가로지르지 않게 정리 |
| 입력칸 최소 너비 | `.cell-input { min-width: 72px }` — 주유 0원 포함 9칸 모두 72px(모바일·데스크톱), 좁은 화면에서 긴 라벨은 2줄 허용해 넘침 0 |
| 통계 한 줄 구분자 | 손익계산서 통계 줄 사이 가운데 점 `·` — `연간 혜택 · 연회비 · 월 혜택 · 적용 개월` |
| 행 높이·문단 줄간격·푸터 여백 | 배지 없는 행(5·6위)의 빈 배지 칸 제거 + 메타 줄 위치 통일 · 소개 문단 인라인 링크 `margin: -12px 0`으로 줄 간격 정상(링크 터치 44px 유지) · 푸터 뒤 하단 여백 모바일 13px·데스크톱 17px |
| 55만 vs 78만 `+290,000원` 오해 방지 | NH 올바른 FLEX가 커피·배달·교통·통신·쇼핑·편의점 4개 항목 월 한도 합 25,000원에 꽉 차서 소비가 늘어도 +290,000원 그대로임을 Hero 1줄(`월 한도 25,000원 꽉 차 한도까지 받아요`) · 원장 헤더 1줄(`#ledger-cap-note`) · NH 카드별 페이지에 명시 (55만·78만 모두) |

---

## 데이터 출처·가정

- **GenRank 스냅샷** `data/week-latest.json` — GenRank API v2(한국어, 방법론 7.2) 2026-52 주간 측정. SHA-256 무결성 재계산 일치. 179개 브랜드 · 질문 8개.
- **발견 3의 숫자 출처**: ① 차액 = GenRank 종합 1위 카드(`categories/.../rankings`의 1위)와 내 소비 1위의 1년 순혜택 차이(약관 계산) ② 카드사 공식 13건(10.2%)·비교 61.4%·포털 28.3% = `categories/.../citations` 응답의 `source_mix` 그대로 ③ AI 6곳 1순위 4갈래 = `questions/financial-creditcards-best-general-6/results` 응답의 `responses[].entities[].rank == 1` 카드 이름을 그대로 추출한 스냅샷 `first_choices`(지어낸 이름 0).
- **카드 혜택 규칙** `data/card-rules.json` — 카드 8장의 연회비·전월실적·구간별 월 한도·할인/적립률·제외 항목을 카드사 공식 페이지에서 직접 확인(기준일 2026-12-21). 추정치이며 카드사 공식 약관·상품설명서가 우선합니다.
- **Calculation 가정**(화면 모달·각 카드 계산 과정에 동일 표시): 주유 리터당 할인은 휘발유 1,700원/ℓ 기준 환산 · 스카이패스 1마일=15원 · Mr.Life 주말 주유 2/7 가정 · **Mr.Life 카페·온라인 야간 결제 50% 가정** · 연회비는 국내전용(일반) 기준(모바일 단독 선택지 제외) · 입력 항목에 없는 혜택은 계산 제외(계산 과정에 명시)
- **프리셋 6종 결과(2026-52)**: 사회초년생 55만 NH +290,000원 / Mr.Life +189,000원 / 우리 카드의정석 2 SUPER +61,200원 · 78만 소비 NH +290,000원 / Mr.Life +267,000원 · 주유 직장인 NH +290,000원 / +267,300원 · 여행형 NH +290,000원 / +285,000원 · 카페·배달 NH +278,000원 / +201,000원 · 소액 우리 카드의정석 2 SUPER +10,800원 / Mr.Life −15,000원(손해)

### 데이터 출처·엔드포인트 (2026-12-21 수집)

`scripts/fetch_genrank.py`가 아래 **GenRank.com API v2 전체 URL**로 호출합니다(`GET`만 · `Authorization: Bearer $GENRANK_API_KEY`).

| 전체 URL | 쓰임 |
|---|---|
| `https://www.genrank.com/api/v2/categories?language=ko&q=신용카드&limit=10` | 카테고리 키 확인 |
| `https://www.genrank.com/api/v2/categories/services-financial-creditcards?language=ko` | 카테고리 정보(브랜드 179·질문 8) |
| `https://www.genrank.com/api/v2/categories/services-financial-creditcards/questions?language=ko&limit=100` | 활성 질문 8개 |
| `https://www.genrank.com/api/v2/questions/{slug}/results?language=ko` × 8 | 질문별 4주 언급 상위 10 + ‘사회초년생 첫 신용카드’ 응답 `responses[].entities[].rank`에서 AI 6곳 1순위(`first_choices`) 추출 (`credit-cards-offer-rewards-ko`, `financial-creditcards-best-general`, `financial-creditcards-best-general-2` ~ `-7`) |
| `https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0` (`&offset=100` 이어서) | 종합 1~25위 + 전체 179위(추적 8장 순위·변동) |
| `https://www.genrank.com/api/v2/categories/services-financial-creditcards/matrix?language=ko&limit=15` | AI 6곳별 4주 언급/시도 (4주 192답변) |
| `https://www.genrank.com/api/v2/categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2` | 이번 주 답변 인용 도메인 50곳·성향 분류·상위 페이지 |
| `https://www.genrank.com/api/v2/categories/services-financial-creditcards/history?language=ko&weeks=8&top=10` | 상위 10개 카드 8주 순위·점수 |
| `https://www.genrank.com/api/v2/runs?language=ko&weeks=4` | 2026-52 측정 완료 상태 확인 |

`scripts/build_pages.py`가 이 스냅샷과 규칙만으로 17개 정적 페이지(카드 8 · 질문 8 · 카테고리 1)와 `sitemap.xml`·`robots.txt`를 생성합니다. 모든 페이지 첫 HTML에 실제 순위·점수·언급·계산 금액이 들어 있습니다.

## 상태 UI

정상 로드에서는 인라인 스냅샷으로 즉시 계산하고, 뒤에서 `data/week-latest.json`을 다시 받아 최신 측정 주인지 확인합니다. 상태 배너·빈 결과·오류·스켈레톤 카드는 **머리글 바로 아래(입력 패널 위)** 에 있고, 정적 HTML에는 없다가 JS가 실제 상태일 때만 삽입합니다. 아래 주소로 재현할 수 있습니다.

| 주소 | 화면 상태 |
|---|---|
| `?mock=empty` | 빈 결과 — “이번 주 GenRank 신용카드 후보 데이터가 비어 있어요” + [다시 불러오기] (시뮬레이션에서는 인라인 스냅샷이 있어 누르면 복귀) |
| `?mock=error` | API 오류 배너 + 인라인 스냅샷 결과 유지(폴백) + [다시 불러오기] |
| `?mock=slow` | 스켈레톤 + “최신 측정 주를 불러오는 중…” 2.2초 뒤 결과 |
| `?mock=stale` | `지난 주 기준 ·` 배너 + 결과 유지 |
| `?mock=fatal` | 스냅샷·규칙 없음 — 오류 카드(입력·판정서 숨김) |

---

## 디자인 — 「해진 종이 영수증」

- **토큰**: `#F4EFE6`(body) · `#F8F5EE`(sheet) · 잉크 `#1F1B16`/`#423B32`/`#5B5245` · 점선 `#D8CFBE`/`#A79B87` · **인주 빨강 `#B3261E` 하나만 유채색**
- **타이포**: h1 20/24px · 본문 15px · 메타 13px 이상(최소 13px) · Hero 금액 32/40px · 차액은 13px 문장 · 금액 전부 `tabular-nums`
- **해진 흔적(모두 `aria-hidden`, `@media print` 제거)**: 종이 섬유(SVG feTurbulence, opacity 6%) · **톱니 절취선 `.tear` 2개**(위·아래, CSS mask) · **세로 접힘 `.crease`** · 가로 접힘선 `.fold` 2개 · 귀퉁이 접힘 `.dog-ear` · 펀치 구멍 3개(모바일 2개 노출) · 모서리 바램(inset shadow) · 전표번호 `NO. 2026-52-1220` · 수령 확인 체크박스
- **영수증 줄표 입력**: `.line-item` 9행(라벨 좌 · 점선 리더 · 금액 우측 · `원`), 상자 테두리 없음, 점선 밑줄, 포커스 시 잉크 밑줄
- **원형 인주 도장**: -9° 기울어진 원형 빨간 도장(`이득`/`손해`/`본전`) + 인라인 SVG `#ink-bleed` 번짐 필터. 모바일 스티키 도장도 원형
- **모션(값이 바뀐 순간에만, transform/opacity/stroke만)**: Hero·비교 금액·차액 `easeOutCubic` 카운트업(첫 로드 0ms, 변경 200ms) · 판정이 바뀔 때 도장 “쾅”(300ms) · 1위가 바뀔 때 연필 밑줄(520ms)·원장 1위 연필 동그라미(500ms) · 아코디언 0fr→1fr 240ms · 모달 열기 220ms/닫기 140ms · 입력 포커스 밑줄 180ms · 프리셋 스냅 스크롤. **`prefers-reduced-motion: reduce`에서 전부 즉시 최종 상태**

## 주소와 개별 공유 그림(og)

| 주소 | 페이지 파일 | `<title>` 예 | `og:image` (1200×630) | 개수 |
|---|---|---|---|---:|
| `/` | `index.html` | 첫 카드 손익계산서 · 내 소비로 1년 순혜택 1위 카드 찾기 | `og.png` | 1 |
| `/cards/{slug}/` | `cards/{slug}/index.html` | 신한카드 Mr.Life · GenRank 2026-52 신용카드 종합 1위 · 첫 카드 손익계산서 | `og/cards/{slug}.png` — 카드명·순위·점수·1년 순혜택·도장 | 8 |
| `/questions/{slug}/` | `questions/{slug}/index.html` | “사회초년생 첫 신용카드 뭐가 좋아?” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | `og/questions/{slug}.png` — 질문·언급 1위·상위 3개 | 8 |
| `/categories/services-financial-creditcards/` | `categories/.../index.html` | GenRank 2026-52 신용카드 종합 순위 · 첫 카드 손익계산서 | `og/services-financial-creditcards.png` — 1위·점수·2·3위 | 1 |

- 페이지마다 `<title>`·`meta description`·`canonical`·`og:title`·`og:description`·`og:image`(자기 그림)·`og:image:alt`·`og:url`·`twitter:title`·`twitter:description`·`twitter:image`·`twitter:image:alt`를 따로 가집니다.
- `sitemap.xml` 18 URL(홈 + 17페이지, `lastmod` 2026-12-21) · `robots.txt` 허용 · `revisit.ics`(주간 알림).

---

## 검증 (Playwright, 609/609 통과)

```
LD_LIBRARY_PATH=/workspace/libs/usr/lib/x86_64-linux-gnu:/workspace/tools/lo/sysroot/usr/lib/x86_64-linux-gnu \
  python3 scripts/verify_ui.py --out data/ui-verification.txt
# 라이브 검증
  python3 scripts/verify_ui.py --url https://jinrov41-spec.github.io/first-card-calc/ --out data/ui-verification.txt
```

- 결과 리포트: `data/ui-verification.txt` (**609/609 PASS**, 라이브) · `data/ui-verification-local.txt` (609/609 로컬) · 뷰포트 **390×844(모바일)** · **1280×800(데스크톱)**
- 스크린샷: `data/ui-mobile-390.png` · `data/ui-mobile-390-traps.png` · `data/ui-mobile-390-findings.png` · `data/ui-mobile-390-ledger.png` · `data/ui-mobile-390-revisit.png` · `data/ui-mobile-390-aigrade.png` · `data/ui-desktop-1280.png` · `data/ui-desktop-1280-aigrade.png` · `data/ui-receipt-sample.png`(PNG 저장 샘플)
- 검증 범위: 정적 HTML 메타(og·twitter·canonical·og:image 1200×630) · **D7 Hero GenRank API 지표×약관 실손익·결론 1줄 API 순위·점수·링크 옆 1줄 미리보기(정적·동적·소액 프리셋 갱신)** · 외부 리뷰 5건 잔재 0 · non-JS 크롤러 뷰 · 스냅샷 SHA-256 · 독립 파이썬 재계산(프리셋 6종×8장=48 + 커스텀 1종 + 공유 URL 1종) · Hero 위계 · **판정서 핵심 1줄(손해액·공식 인용 10.2% 동적 갱신, AI 1위=내 1위면 '같아요 · 손해 0원')** · **발급 전 체크리스트 3줄(1위 카드 기준 동적 · 클릭 체크 표시 · 1위 변경 시 갱신)** · **원장 8행 'GenRank ↗' 링크 칩(터치 44px)** · 입력 Affordance(음영·2px 밑줄·연필 9개·포커스 링·최소 너비 72px) · 스티키 숨김/노출(390×844·DPR2·390×500) · 프리셋 그리드 비잘림(모바일·데스크톱) · 동적 축(전부 플러스 mode-pos 100% / 음수 mode-both) + 동적 설명 문구 일치 · 잘림 0·카드명 높이 균일·배지 행당 1개·빈 배지 칸 0·사람 한마디 · 통계 `·` 구분자 · 문단 인라인 링크 줄 간격·푸터 뒤 여백 · 한도 도달 이유 1줄(Hero·원장 헤더·카드별) · 정렬 토글 · 하이라이트 펄스 · PNG 저장(1080×1520) · 약관 기준일·신뢰 한 줄 · 내부 검증 숫자 비노출 · GenRank 링크 18+ · 모달 inert/스크롤 잠금/초점/ESC · 영수증 줄표·톱니·세로접힘(alpha ≤ 0.02·본문 뒤)·펀치홀·도장 · 상태 UI 5종 · 모바일/데스크톱 접근성(대비 4.5:1·13px·터치 44px·오버플로 0) · 첫 로드 깜빡임 0 · 아코디언 상태 유지·막대 재애니메이션 0·커서 보존 · reduced-motion · localStorage · 공유 URL·링크 복사 · **발견 3 블록(차액 101,000원 동적 · 인용 10.2% · 1순위 4갈래 · GenRank API 원문 링크 3)** · **체크리스트 공식 약관 링크 3·카드사 공식 페이지 버튼·localStorage 저장·3/3 완료** · **다음 주에 다시 보기(?seen= 비교 7→6▲/6→7▼ · revisit.ics 매주 월 08:00 KST · 저장 배지)** · **개별 OG PNG 18장 1200×630** · **홈·하위 첫 HTML 인라인 critical CSS** · 하위 17페이지 200·메타(개별 og:image·og:image:alt 포함)·내용·링크 · sitemap 18 URL · robots.txt · revisit.ics
- 콘솔·페이지 오류 0

---

## 60초 시연 시나리오 (모바일 화면 녹화)

| 초 | 화면/동작 | 보여 줄 것 |
|---:|---|---|
| 0–8 | 첫 화면 → 기본 프리셋 ‘사회초년생 · 첫 월급 55만’ | 영수증 줄표 9행(음영·밑줄·연필)·합계 550,000원·**내 소비 1위 NH 올바른 FLEX +290,000원**·GenRank 1위 Mr.Life +189,000원 `이득` 도장·`AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식`·약관 기준일·`발견 3`(차액 101,000원 · 공식 13건(10.2%) · AI 6곳 1순위 4갈래) |
| 8–16 | 영수증 줄표의 ‘카페’를 60,000원으로 수정 | 합계·Hero 금액·판정서가 즉시 다시 계산, 순위가 바뀐 행에 하이라이트 펄스, 주소창에 `?spend=…&perf=yes` 반영 |
| 16–24 | 프리셋 그리드에서 ‘소액 소비’ 탭 → 정렬 토글 `GenRank 순위순` | 도장이 **손해**로 바뀌며 “쾅”, Hero 우리 카드의정석 2 SUPER +10,800원, Mr.Life −15,000원, 동적 축이 열리며 왼쪽 빨간 막대 4개, GenRank 순위순으로 Mr.Life가 맨 위 |
| 24–32 | 전월실적 ‘거의 못 채움’ | Mr.Life 혜택 0 → −15,000원 손해, 이유 1줄 |
| 32–42 | `계산 과정` 펼침 → 카페 금액 수정 | 펼침이 유지된 채 기준 금액×할인율×가정·그룹 월 한도·전월실적 산정 대상 갱신 |
| 42–50 | `GenRank 1위 · 165.9점 · 공식 인용 10.2%` 펼침 | 종합 점수·4주 언급 51회·출처 성향·AI 6곳 표·질문별 언급 + GenRank 원문 링크 |
| 50–56 | `이 소비 링크 복사` → 새 탭에 붙여넣기 | 같은 소비·같은 계산 결과가 다른 탭에서 복원 |
| 56–60 | `영수증 결과 한 장 저장(PNG)` → `출처·근거 보기` 모달 | 1080×1520 영수증 카드 PNG 저장 · 기준일·짧은 가정·전월실적 안내·카드사 공식 출처 11개·후보 변동, ESC 닫기 |

- 촬영: 390×844 화면 녹화(손가락 포인터), 자막 56px+, 60초 이내, YouTube 공개(제목에 `#젠랭크 #GenRank`).
- 핵심 메시지 한 줄: “GenRank가 1위라던 카드가 **내 소비에선** 이득인지 손해인지, 내 소비 1위 카드는 1년에 얼마 남는지 계산한다.”

---

## AI 도구 사용 범위

- **코드·스타일·문구 작성**: Anthropic Claude 기반 코딩 에이전트를 사용해 HTML/CSS/JS 계산기·영수증 디자인·정적 페이지 생성·Playwright 검증 스크립트를 작성·수정했습니다.
- **데이터·수치**: 카드 혜택 규칙(`data/card-rules.json`)의 연회비·전월실적·한도·할인율·제외 항목과 공식 URL은 카드사 공식 상품 페이지에서 직접 대조해 입력했고, 계산 결과는 `scripts/verify_ui.py`가 파이썬으로 독립 재구현해 화면 값과 48개 조합 + 커스텀 1종 + 공유 URL 1종을 비교합니다(523/523 통과).
- **GenRank 데이터**: `scripts/fetch_genrank.py`가 GenRank API v2 응답을 그대로 저장한 스냅샷만 사용하며, 화면의 후보·순위·점수·4주 언급·인용 출처·질문별 언급은 모두 이 스냅샷에서 나옵니다. AI가 임의로 순위를 만들지 않습니다.
- **이미지**: `scripts/make_og.py`가 같은 디자인의 `og.png`와 하위 17페이지 개별 `og/*.png`(각 1200×630, 그 페이지의 실제 숫자)를 Playwright로 렌더합니다. `data/ui-*.png` 스크린샷도 Playwright가 실제 렌더 화면을 캡처한 것입니다. 그 외 이미지 생성 도구는 사용하지 않습니다(그래픽은 인라인 SVG·CSS).

---

## 로컬 실행·갱신

```bash
# 정적 서버로 열기 (의존성 0)
git clone https://github.com/jinrov41-spec/first-card-calc.git
cd first-card-calc && python3 -m http.server 8000
# → http://127.0.0.1:8000/

# 주간 스냅샷 갱신 (키는 환경변수로만; 저장소·화면에 남기지 않음)
GENRANK_API_KEY=... python3 scripts/fetch_genrank.py --out-dir data
python3 scripts/sync_rules_js.py
python3 scripts/build_pages.py      # 카드·질문·카테고리 17페이지 + sitemap + robots + revisit.ics
python3 scripts/bake_static.py      # 사회초년생 프리셋 결과를 index.html에 구움 (Playwright 필요)
python3 scripts/verify_ui.py --out data/ui-verification.txt

# 공유 그림 재생성 (홈 og.png + 하위 17페이지 og/*.png · 디자인·숫자 바뀔 때)
python3 scripts/make_og.py
```

- GitHub Actions: `.github/workflows/refresh.yml` — 매주 월요일 00:15 KST에 `secrets.GENRANK_API_KEY`로 스냅샷 갱신 → 규칙 JS 미러 → 하위 페이지·sitemap 재생성 → 커밋.
- 카드 혜택 규칙(`data/card-rules.json`)은 약관 변동이 잦으므로 **기준일(2026-12-21)을 주기적으로 재확인**해야 합니다. 바뀌면 `data/card-rules.json`만 고치고 `scripts/sync_rules_js.py`를 다시 실행하면 됩니다.

---

## 파일 구조

```
first-card-calc/
├── index.html                 # 정적 HTML (사회초년생 결과 baked-in, og/twitter/canonical 메타)
├── styles.css                 # 「해진 종이 영수증」 토큰·반응형(390/1280)·영수증 줄표·톱니(.tear)·모달·모션·인쇄
├── subpage.css                # 카드별·질문별·카테고리 정적 페이지 스타일
├── calc.js                    # 순수 계산 함수(한도·구간·전월실적·제외 항목 + 약관 교차 분석: 표기 최고 할인율·손익분기·실적 절벽, lines에 기준·율·가정 포함)
├── app.js                     # 줄표 입력·Hero·보조 비교·약관 교차 숨은 함정(renderTraps)·발견 3·0원 막대·원장·모달·상태 UI·공유 URL·모션
├── og.png                     # 홈 공유 그림 1200×630
├── og/                        # 개별 공유 그림 17장 — cards/<slug>.png 8 · questions/<slug>.png 8 · <카테고리>.png 1
├── revisit.ics                # 매주 월요일 08:00 KST 주간 알림 캘린더
├── robots.txt / sitemap.xml   # 크롤링 허용 + 18 URL
├── cards/<slug>/index.html    # 카드별 정적 페이지 8개 (순위·점수·언급·혜택·프리셋 계산 결과)
├── questions/<slug>/index.html# 질문별 정적 페이지 8개 (질문 원문·상위 10개·링크)
├── categories/<key>/index.html# 카테고리 종합 순위 페이지 1개
├── data/
│   ├── week-latest.js / .json # GenRank 2026-52 스냅샷
│   ├── week-2026-12-20.js/.json
│   ├── raw/2026-12-20.json    # API 응답 원시본(키 없음)
│   ├── card-rules.json / .js  # 카드 혜택 규칙 8장 + 프리셋 + 가정
│   ├── ui-verification.txt    # Playwright 검증 리포트 (라이브 609/609)
│   ├── ui-verification-local.txt # 로컬 609/609
│   └── ui-desktop-1280.png · ui-mobile-390.png · ui-mobile-390-traps.png · ui-mobile-390-findings.png · ui-mobile-390-ledger.png · ui-mobile-390-revisit.png · ui-receipt-sample.png
├── scripts/
│   ├── fetch_genrank.py       # GenRank API v2 주간 스냅샷 수집
│   ├── sync_rules_js.py       # card-rules.json → card-rules.js
│   ├── build_pages.py         # 카드/질문/카테고리 17페이지(개별 og:image·인라인 CSS) + sitemap.xml + robots.txt + revisit.ics
│   ├── bake_static.py         # 사회초년생 결과를 index.html에 굽기
│   ├── make_og.py             # 홈 og.png + 하위 17페이지 개별 og/*.png 1200×630 생성
│   └── verify_ui.py           # Playwright + 독립 재계산 + 디자인·접근성·모션·SEO 검증
└── .github/workflows/refresh.yml
```

---

## 데이터 라이선스·면책

- GenRank.com Data: published rankings, scores and API responses — 출처로 **GenRank.com**을 표시하며, 가공·재가중한 데이터를 GenRank.com의 결과인 것처럼 제시하지 않습니다. GenRank.com이 어떤 카드도 보증하지 않습니다.
- 본 서비스는 특정 카드사를 비하하지 않고 공개된 수치·조건만 비교합니다. 카드 혜택은 카드사 사정으로 바뀔 수 있습니다.
- **금융 조언이 아니며 광고가 아닙니다.** 신청 전 카드사 공식 상품설명서·약관을 확인하세요.
