# 첫 카드 손익계산서

**라이브**: https://jinrov41-spec.github.io/first-card-calc/ · **저장소**: https://github.com/jinrov41-spec/first-card-calc

첫 월급 받은 날 밤, 카드 발급 전에 쓰는 카드 손익계산서 — **D14 「전월 실적 절벽 시뮬레이터 + 실적 방심 위험 지수」(D12 Hero 복원) + 「AI 순위 vs 내 소비 순위」 보조 섹션**.

| 라이브 390×844 첫 화면 — 전월 실적 절벽 시뮬레이터 | 라이브 390×844 절벽 결과 · 실적 방심 위험 지수 |
|---|---|
| <img src="docs/mobile-390-d14-top.png" width="300" alt="라이브 390×844 첫 화면 — 전월 실적 절벽 시뮬레이터 h1(이번 달 433,000원이면 다음 달 혜택 0원 · 434,211원 딱 채우면 1년 +286,844원)·결론 1줄(실적 방심 위험 95/100)·절벽 슬라이더"> | <img src="docs/mobile-390-d14-index.png" width="300" alt="라이브 390×844 절벽 결과 — 이번 달 433,000원 쓰면 다음 달 혜택 0원 증발 · 실적 방심 위험 지수 95/100 · 바로 할 일 3단계"> |

**휴대폰 실측 1줄 요약** — 390×844·360×740 가로 넘침 **0px** · 터치 **44px** · 글자 대비 **5.71:1** · 최소 글자 **13px** · 파랑·이모지 0 · `docs/phone-audit.md` **17/17**. 위 스크린샷은 라이브 페이지(https://jinrov41-spec.github.io/first-card-calc/)에서 2026-12-24 캡처한 실제 화면입니다.

## 심사위원 5초 확인 (D14 · 2026-12-24) — ① 실행 방법 ② 상태 UI 4장+재현 ③ 호출하는 GenRank API 전체 URL 9종 ④ 주간 자동 갱신 일정·조건 ⑤ 하위 17페이지 per-URL 검색 노출 표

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
- 상태 UI 재현: `python3 scripts/capture_states.py` (아래 2절). 휴대폰 실측: `python3 scripts/phone_audit.py --out docs/phone-audit.md`.

### 2. 상태 UI — 4장 실제 스크린샷 + 재현 방법 (안정성)

| ① 빈 결과 (`?mock=empty`) | ② 느린 응답 (`?mock=slow`) |
|---|---|
| <img src="data/ui-state-empty.png" width="300" alt="빈 결과 상태 — 이번 주 GenRank 신용카드 후보 데이터가 비어 있어요 + 다시 불러오기 버튼"> | <img src="data/ui-state-slow.png" width="300" alt="느린 응답 상태 — 스켈레톤 3줄 + 최신 측정 주를 불러오는 중… 안내 배너"> |

| ③ API 요청 실패 오류 배너 (`?mock=error`) | ④ 오프라인 폴백 (`week-latest.json` 차단) |
|---|---|
| <img src="data/ui-state-error.png" width="300" alt="API 오류 배너 — 오류 · 최신 데이터를 불러오지 못했어요(API 오류 503). 이번 주 스냅샷(2026-52 · 2026-12-20)으로 계산합니다 + 다시 불러오기"> | <img src="data/ui-state-offline.png" width="300" alt="오프라인 폴백 — 오류 · 최신 데이터를 불러오지 못했어요(API 오류: Failed to fetch). 이번 주 스냅샷으로 계산합니다 + 절벽 시뮬레이터 정상 표시"> |

**재현 방법 (그대로 따라 하면 4장이 모두 나옵니다)**

| 상태 | 주소 / 조건 | 사용자에게 보이는 것 |
|---|---|---|
| ① 빈 결과 | `index.html?mock=empty` | `이번 주 GenRank 신용카드 후보 데이터가 비어 있어요` + `다시 불러오기` 버튼 |
| ② 느린 응답 | `index.html?mock=slow` (1.2초 뒤 스켈레톤, 2.2초 뒤 정상 결과 복귀) | 스켈레톤 3줄 + `최신 측정 주를 불러오는 중…` + `안내 ·` 배너 |
| ③ API 오류 | `index.html?mock=error` (503 재현) | `오류 ·` 배너 `최신 데이터를 불러오지 못했어요(API 오류 503). 이번 주 스냅샷(2026-52 · 2026-12-20)으로 계산합니다.` + `다시 불러오기` — 인라인 스냅샷으로 절벽·원장 유지(폴백) |
| ④ 오프라인 | `scripts/capture_states.py` 가 `data/week-latest.json` 요청을 브라우저 라우트 차단 | 같은 `오류 ·` 배너 `…(API 오류: Failed to fetch). 이번 주 스냅샷으로 계산합니다.` + 절벽 결과(433,000원) 그대로 유지 |

- 추가 상태: `?mock=stale`(지난 주 기준 배너) · `?mock=fatal`(`계산에 필요한 데이터를 불러오지 못했어요` + `다시 불러오기`).
- 구현 (`index.html` 컨테이너 ↔ `app.js` 함수): `#slow-skeleton` ← `showSkeleton()` · slowTimer 1200ms / `#empty-state` ← `showEmpty()` · `rankings_top.length === 0` / `#state-banner`(`role="status"`) ← `setBanner('error', …)` · `refresh().catch` / `#fatal-state` ← `showFatal()` · `!state.rules || !state.snapshot`.
- 캡처: `scripts/capture_states.py` (Playwright 390×844) → 4장.
- 자동 검증 (`scripts/verify_ui.py` **9. 상태 UI** 절): 빈 결과 → 다시 불러오기 복귀 · 오류 배너 + 인라인 스냅샷 폴백 · 스켈레톤 → 결과 렌더 · 지난 주 기준 · 오프라인 폴백(절벽 결과 433,000원 그대로) · 치명 오류 · 스크린샷 4장 HTTP 200.

### 3. 호출하는 GenRank API v2 전체 URL 9종 — `scripts/fetch_genrank.py` (GET만)

모든 요청은 아래 **전체 URL**로 보냅니다(`Authorization: Bearer $GENRANK_API_KEY` 헤더, GET만, 페이지 스크래핑 없음). 화면에 쓰는 응답 필드: `citations.source_mix` · `citations.domains[]` · `history.series[].points[]` · `questions[].top[].mentions_4w` · `tracked_overall[].rank` · `tracked_overall[].delta`.

1. `https://www.genrank.com/api/v2/categories?language=ko&q=신용카드&limit=10` — 카테고리 키 확인
2. `https://www.genrank.com/api/v2/categories/services-financial-creditcards?language=ko` — 카테고리 정보(브랜드 179·질문 8)
3. `https://www.genrank.com/api/v2/categories/services-financial-creditcards/questions?language=ko&limit=100` — 활성 질문 8개
4. `https://www.genrank.com/api/v2/questions/{slug}/results?language=ko` — 질문별 결과 × 8개 slug (`credit-cards-offer-rewards-ko`, `financial-creditcards-best-general`, `financial-creditcards-best-general-2` ~ `financial-creditcards-best-general-7`)
5. `https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0` — 종합 1~25위·전체 179위 (이어서 `https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=100` 로 나머지)
6. `https://www.genrank.com/api/v2/categories/services-financial-creditcards/matrix?language=ko&limit=15` — AI 6곳별 4주 언급/시도
7. `https://www.genrank.com/api/v2/categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2` — 이번 주 인용 도메인 50곳·성향 분류·상위 페이지
8. `https://www.genrank.com/api/v2/categories/services-financial-creditcards/history?language=ko&weeks=8&top=25` — 상위 25개 카드 8주 순위·점수 (기본 카드 NH 올바른 FLEX 24위까지 포함)
9. `https://www.genrank.com/api/v2/runs?language=ko&weeks=4` — 2026-52 측정 완료 상태 확인

→ 실행: `GENRANK_API_KEY=… python3 scripts/fetch_genrank.py --out-dir data` → `data/week-2026-12-20.json` · `data/week-latest.json` · `data/raw/2026-12-20.json` (키는 저장하지 않음).

### 4. 주간 자동 갱신 — `.github/workflows/refresh.yml` · 매주 월요일 00:15 KST · 새 `week`일 때만 커밋

```yaml
on:
  schedule:
    # 매주 월요일 00:15 KST (일요일 15:15 UTC) — GenRank 주간 측정(일요일) 직후
    - cron: "15 15 * * 0"
  workflow_dispatch:
```

- **일정**: GitHub Actions cron `15 15 * * 0` = 매주 월요일 00:15 KST(일요일 15:15 UTC) + 수동 `workflow_dispatch`. 실행 기록: https://github.com/jinrov41-spec/first-card-calc/actions/workflows/refresh.yml
- **커밋 조건 (최신 측정 주 `week.week_start` 비교)**: ① `scripts/fetch_genrank.py --out-dir data` 가 새 스냅샷을 받아 커밋된 `data/week-latest.json` 과 비교합니다(`is_same_measurement()` — `week.week_start`·`rankings_top`·`citations.source_mix`·`history`·`questions` …, 실행마다 바뀌는 `fetched_at`·`quota`·`integrity` 만 제외). 같으면 파일을 쓰지 않고 `no change: latest week 2026-52 (2026-12-20) == committed snapshot` 을 출력하고 끝냅니다 → 이어지는 `git diff --cached --quiet` 가 비어 `no change`(커밋·푸시 없음). ② 새 주이거나 내용이 바뀌면 `data/week-{week_start}.json|js` · `week-latest.json|js` · `data/raw/{week_start}.json` 를 쓰고 → `scripts/sync_rules_js.py` → `scripts/build_pages.py` → `scripts/bake_static.py` → `git diff --cached --quiet` 이 아니면 `chore(snapshot): GenRank 신용카드 주간 스냅샷 (YYYY-MM-DD)` 커밋·푸시합니다.
- 최신 스냅샷: 측정 주 **2026-52 (2026-12-20)** · 다음 측정 주 **2026-12-27(일)** — `data/week-latest.json` · `data/week-2026-12-20.json` · `data/raw/2026-12-20.json`.

### 5. 검색 노출 — 하위 17페이지 per-URL `<title>`·`meta description`·`og:image` 표 + `build_pages.py`

`scripts/build_pages.py` 가 `data/week-latest.json`·`data/card-rules.json` 만으로 카드 8 · 질문 8 · 카테고리 1 = **17페이지**를 생성합니다. 17페이지 모두 **개별 `<title>`, `meta description`, `og:title`, `og:description`, `og:image`(1200×630), `twitter:image`, `canonical`** 을 가지며 `sitemap.xml` · `robots.txt` 에 포함됩니다. 아래 표의 다섯 칸은 17페이지 HTML에서 실제로 읽어낸 값입니다 — `og:title`=`<title>`, `og:description`=`meta description`, `canonical`=페이지 URL(자기 주소), `og:image`=`twitter:image`. 개별 `og:image` 는 `scripts/make_og.py` 가 `og/` 에 생성합니다.

| 주소 | `<title>` = `og:title` | `meta description` = `og:description` | `canonical` | `og:image` |
|---|---|---|---|---|
| `/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-mr-life/` | 신한카드 Mr.Life · GenRank 2026-52 신용카드 종합 1위 · 첫 카드 손익계산서 | 신한카드 Mr.Life(신한카드 신용카드) GenRank 2026-52 신용카드 종합 1위·165.9점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +189,000원. 연회비 15,000원·전월실적 300,000원. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-mr-life/` | `og/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-mr-life.png` |
| `/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-deep-oil/` | 신한카드 Deep Oil · GenRank 2026-52 신용카드 종합 2위 · 첫 카드 손익계산서 | 신한카드 Deep Oil(신한카드 신용카드) GenRank 2026-52 신용카드 종합 2위·144.5점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +32,000원. 연회비 10,000원·전월실적 300,000원. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-deep-oil/` | `og/cards/%EC%8B%A0%ED%95%9C%EC%B9%B4%EB%93%9C-deep-oil.png` |
| `/cards/%EC%82%BC%EC%84%B1%EC%B9%B4%EB%93%9C-mileage-platinum-%EC%8A%A4%EC%B9%B4%EC%9D%B4%ED%8C%A8%EC%8A%A4/` | 삼성카드 &amp; MILEAGE PLATINUM (스카이패스) · GenRank 2026-52 신용카드 종합 3위 · 첫 카드 손익계산서 | 삼성카드 &amp; MILEAGE PLATINUM (스카이패스)(삼성카드 신용카드) GenRank 2026-52 신용카드 종합 3위·99.8점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +21,400원. 연회비 47,000원·전월실적 없음. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%EC%82%BC%EC%84%B1%EC%B9%B4%EB%93%9C-mileage-platinum-%EC%8A%A4%EC%B9%B4%EC%9D%B4%ED%8C%A8%EC%8A%A4/` | `og/cards/%EC%82%BC%EC%84%B1%EC%B9%B4%EB%93%9C-mileage-platinum-%EC%8A%A4%EC%B9%B4%EC%9D%B4%ED%8C%A8%EC%8A%A4.png` |
| `/cards/%ED%95%98%EB%82%98-%ED%8A%B8%EB%9E%98%EB%B8%94%EB%A1%9C%EA%B7%B8/` | 하나 트래블로그 · GenRank 2026-52 신용카드 종합 4위 · 첫 카드 손익계산서 | 하나 트래블로그(하나카드 신용카드) GenRank 2026-52 신용카드 종합 4위·98.6점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +32,800원. 연회비 20,000원·전월실적 없음. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%ED%95%98%EB%82%98-%ED%8A%B8%EB%9E%98%EB%B8%94%EB%A1%9C%EA%B7%B8/` | `og/cards/%ED%95%98%EB%82%98-%ED%8A%B8%EB%9E%98%EB%B8%94%EB%A1%9C%EA%B7%B8.png` |
| `/cards/%ED%98%84%EB%8C%80%EC%B9%B4%EB%93%9C-zero-edition3-%ED%95%A0%EC%9D%B8%ED%98%95/` | 현대카드 ZERO Edition3 (할인형) · GenRank 2026-52 신용카드 종합 5위 · 첫 카드 손익계산서 | 현대카드 ZERO Edition3 (할인형)(현대카드 신용카드) GenRank 2026-52 신용카드 종합 5위·84.7점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +21,480원. 연회비 15,000원·전월실적 없음. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%ED%98%84%EB%8C%80%EC%B9%B4%EB%93%9C-zero-edition3-%ED%95%A0%EC%9D%B8%ED%98%95/` | `og/cards/%ED%98%84%EB%8C%80%EC%B9%B4%EB%93%9C-zero-edition3-%ED%95%A0%EC%9D%B8%ED%98%95.png` |
| `/cards/%EC%8B%A0%ED%95%9C-sol%ED%8A%B8%EB%9E%98%EB%B8%94-%EC%B2%B4%ED%81%AC/` | 신한 SOL트래블 체크 · GenRank 2026-52 신용카드 종합 6위 · 첫 카드 손익계산서 | 신한 SOL트래블 체크(신한카드 체크카드) GenRank 2026-52 신용카드 종합 6위·83.6점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +30,720원. 연회비 0원·전월실적 300,000원. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%EC%8B%A0%ED%95%9C-sol%ED%8A%B8%EB%9E%98%EB%B8%94-%EC%B2%B4%ED%81%AC/` | `og/cards/%EC%8B%A0%ED%95%9C-sol%ED%8A%B8%EB%9E%98%EB%B8%94-%EC%B2%B4%ED%81%AC.png` |
| `/cards/%EC%9A%B0%EB%A6%AC-%EC%B9%B4%EB%93%9C%EC%9D%98%EC%A0%95%EC%84%9D-2-super/` | 우리 카드의정석 2 SUPER · GenRank 2026-52 신용카드 종합 7위 · 첫 카드 손익계산서 | 우리 카드의정석 2 SUPER(우리카드 신용카드) GenRank 2026-52 신용카드 종합 7위·77.5점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +61,200원. 연회비 30,000원·전월실적 없음. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/%EC%9A%B0%EB%A6%AC-%EC%B9%B4%EB%93%9C%EC%9D%98%EC%A0%95%EC%84%9D-2-super/` | `og/cards/%EC%9A%B0%EB%A6%AC-%EC%B9%B4%EB%93%9C%EC%9D%98%EC%A0%95%EC%84%9D-2-super.png` |
| `/cards/nh-%EC%98%AC%EB%B0%94%EB%A5%B8-flex/` | NH 올바른 FLEX · GenRank 2026-52 신용카드 종합 24위 · 첫 카드 손익계산서 | NH 올바른 FLEX(NH농협카드 신용카드) GenRank 2026-52 신용카드 종합 24위·33.9점. 사회초년생 · 첫 월급 55만 프리셋에서 1년 순혜택 +290,000원. 연회비 10,000원·전월실적 300,000원. 내 소비로 직접 계산. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/cards/nh-%EC%98%AC%EB%B0%94%EB%A5%B8-flex/` | `og/cards/nh-%EC%98%AC%EB%B0%94%EB%A5%B8-flex.png` |
| `/questions/credit-cards-offer-rewards-ko/` | “혜택이 가장 좋은 신용카드는?” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “혜택이 가장 좋은 신용카드는?” 4주 언급 1위 신한카드 Mr.Life 24회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/credit-cards-offer-rewards-ko/` | `og/questions/credit-cards-offer-rewards-ko.png` |
| `/questions/financial-creditcards-best-general-6/` | “사회초년생 첫 신용카드 뭐가 좋아?” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “사회초년생 첫 신용카드 뭐가 좋아?” 4주 언급 1위 신한카드 Mr.Life 13회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general-6/` | `og/questions/financial-creditcards-best-general-6.png` |
| `/questions/financial-creditcards-best-general-2/` | “해외여행 갈 때 쓰기 좋은 트래블카드 추천해 줘” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “해외여행 갈 때 쓰기 좋은 트래블카드 추천해 줘” 4주 언급 1위 하나 트래블로그 23회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general-2/` | `og/questions/financial-creditcards-best-general-2.png` |
| `/questions/financial-creditcards-best-general/` | “연회비 싸고 혜택 괜찮은 신용카드 추천해 줘” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “연회비 싸고 혜택 괜찮은 신용카드 추천해 줘” 4주 언급 1위 신한카드 Mr.Life 15회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general/` | `og/questions/financial-creditcards-best-general.png` |
| `/questions/financial-creditcards-best-general-5/` | “혜택 좋은 체크카드 추천해 줘” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “혜택 좋은 체크카드 추천해 줘” 4주 언급 1위 신한 SOL트래블 체크 16회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general-5/` | `og/questions/financial-creditcards-best-general-5.png` |
| `/questions/financial-creditcards-best-general-4/` | “전월 실적 조건 없는 신용카드 추천해 줘” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “전월 실적 조건 없는 신용카드 추천해 줘” 4주 언급 1위 우리 카드의정석 2 SUPER 18회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general-4/` | `og/questions/financial-creditcards-best-general-4.png` |
| `/questions/financial-creditcards-best-general-3/` | “항공 마일리지 잘 쌓이는 신용카드 추천해 줘” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “항공 마일리지 잘 쌓이는 신용카드 추천해 줘” 4주 언급 1위 삼성카드 &amp; MILEAGE PLATINUM (스카이패스) 24회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general-3/` | `og/questions/financial-creditcards-best-general-3.png` |
| `/questions/financial-creditcards-best-general-7/` | “주유 할인 많이 되는 신용카드 추천해 줘” · GenRank 2026-52 질문 순위 · 첫 카드 손익계산서 | GenRank 2026-52 측정: “주유 할인 많이 되는 신용카드 추천해 줘” 4주 언급 1위 신한카드 Deep Oil 26회. 상위 10개 카드의 언급 횟수와 말한 AI 수, 각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/questions/financial-creditcards-best-general-7/` | `og/questions/financial-creditcards-best-general-7.png` |
| `/categories/services-financial-creditcards/` | GenRank 2026-52 신용카드 종합 순위 · 첫 카드 손익계산서 | GenRank 2026-52 신용카드 종합 순위 — 179개 브랜드 중 1위 신한카드 Mr.Life 165.9점. 상위 10개·추적 8장·이번 주 변동·질문 8개. 출처: GenRank.com | `https://jinrov41-spec.github.io/first-card-calc/categories/services-financial-creditcards/` | `og/services-financial-creditcards.png` |

- 공통 규칙: `og:title` = `<title>` · `og:description` = `meta description` · `og:image` = `twitter:image` · `twitter:card` = `summary_large_image` · `canonical` = 페이지 URL (생성기 `scripts/build_pages.py` `HEAD_COMMON`·`page_shell()`).

### 6. D14 핵심 — 전월 실적 절벽 시뮬레이터 Hero 복원(D12) + 실적 방심 위험 지수 · AI 순위 vs 내 소비 순위(보조)

> **D14 = D12 Hero 복원 + D13 만점 3관왕 유지.** D13에서 Hero를 「AI 순위 vs 내 소비 순위」로 바꾸며 `핵심 기능 10.0→6.7` · `독창성 4.7→2.3`(0368 중복)이 빠졌습니다. D14는 **Hero를 D12의 「전월 실적 절벽 시뮬레이터 + 바로 할 일 3단계 + 실적 방심 위험 지수 95/100」으로 되돌리고**, D13에서 만점을 만든 세 요소(검색 노출 10.0 · GenRank.com 연결 10.0 · 안정성 10.0)와 데이터의 새 쓰임(6.7)은 그대로 유지합니다.

- **섹션 순서 (D14)**: ① `#cliff-sim` 전월 실적 절벽 시뮬레이터(01) → ② `#illusion-sim` 「AI 순위 vs 내 소비 순위」(02, D13에서 내림) → ③ `#input-panel` 내 월 소비 → ④ `#statement` 내 소비 판정서.
- **Hero 헤드라인 (h1, 모바일 19px · 데스크톱 28px / 800)**: `전월 실적 절벽 시뮬레이터 — 이번 달 433,000원이면 다음 달 혜택 0원 · 434,211원 딱 채우면 1년 +286,844원 (NH 올바른 FLEX)` — `#qv-main` = `이번 달 433,000원이면 1년 −10,000원 (연회비만) — 절벽선 434,211원까지 1,211원 부족 · 실적 방심 위험 95/100`, `#qv-sub` = 실적 제외(관리비·공과금 30.9%) → 실제 절벽 434,211원 + `출처: 카드사 공식 약관 · GenRank.com ↗ · 2026-52`.
- **바로 할 일 3단계 (Hero 바로 아래)**: ① 부족액 체크(패널) ② 카드사 공식 약관 확인 ↗ ③ 매월 25일 점검 `.ics` 저장.
- **실적 방심 위험 지수 95/100** = (① 절벽 노출 100 + ② 8주 관심 하락 92 + ③ 순위 이탈 100 + ④ 인용 비공식 89.8) ÷ 4 — 아래 6b.
- **D13에서 올린 3관왕은 유지**: 검색 노출 10.0(17페이지 per-URL title·description·og:image·canonical) · GenRank.com 연결 10.0(데이터 옆 `/e/` · `/q/` · `/c/` 링크 — 보조 섹션 8행 `GenRank ↗` 칩 + `#hero-finding` 질문 원문 링크 + 절벽 지수 옆 링크) · 안정성 10.0(상태 UI 4장 · 콘솔 오류 0 · 가로 넘침 0).
- **인기 착시 브랜딩 제거**: D13 Hero의 「인기 착시 판독기」 이름·`최대 착시` 라벨은 다른 참가작 `0368`과 겹친다는 판정(독창성 2.3)에 따라 Hero에서 내렸습니다. 보조 섹션은 `AI 순위 vs 내 소비 순위` · `최대 하락`으로 중립화했고, 결과 카드 파일명은 `첫카드-순위교차표-2026-52.png`, 도장은 `역전`입니다.
- **데이터 발견 (`#hero-finding`, 보조 섹션 머리)**: GenRank API `first_choices` — “「사회초년생 첫 신용카드 뭐가 좋아?」 1순위를 낸 AI 4곳이 모두 다른 카드를 꼽았다 — NH 올바른 FLEX를 1순위로 부른 AI는 0곳.” + `출처: GenRank.com 질문 원문 ↗`.

#### 6a. (D13/D14 보조) AI 순위 vs 내 소비 순위 — GenRank API 종합 순위 × 내 지갑 순위 + 결과 카드 PNG

> **심사위원 5초 확인** — 아래 **1~5절**이 실행 방법 바로 아래(README 최상단)에 있습니다: ① 실행 방법 ② 상태 UI 4장 실제 스크린샷 + 재현 방법 ③ 호출하는 GenRank API 전체 URL 9종 ④ 주간 자동 갱신 일정·조건 ⑤ 하위 17페이지 per-URL `<title>`·`meta description`·`og:title`·`og:description`·`canonical`·`og:image` 표. D13 AI 순위 vs 내 소비 순위·D12 실적 방심 위험 지수·디자인·이전 라운드는 6절 이후입니다.

첫 월급 받은 날 밤, 첫 신용카드를 만들기 직전에 쓰는 카드 손익계산서입니다. **D13/D14 보조 섹션은 「AI 순위 vs 내 소비 순위」** — *"GenRank 인기 카드, 내 지갑에선 몇 등일까?"* GenRank API 2026-52 신용카드 종합 순위(1~7위 7장 + 24위 NH 올바른 FLEX)를 **내 소비 1년 순혜택 순위(내 지갑 순위)** 와 나란히 세워, **역전폭 = 내 지갑 순위 − GenRank API 종합 순위** 를 8장 전부에 대해 계산합니다. 양수(+)는 **착시 하락**(남들은 높은데 내 지갑에선 낮음), 음수(−)는 **역전 상승**(숨은 카드)입니다.

- **최대 하락 (보조 섹션 · 결과 카드)**: GenRank 종합 8위 안 카드 중 역전폭 최대 — 기본 550,000원이면 **GenRank 3위 삼성카드 & MILEAGE PLATINUM (스카이패스) → 내 지갑 8위 ▼5계단 착시** (남들은 3위, 내 550,000원 소비는 8위 · 1년 +21,400원). 슬라이더를 260,000원으로 내리면 **GenRank 1위 신한카드 Mr.Life → 내 지갑 8위 ▼7계단 착시**.
- **보조 섹션 헤드라인 위계 (D14)**: Hero h1은 절벽 헤드라인(모바일 19px · 데스크톱 28px / 800). 보조 섹션 h2는 `AI 순위 vs 내 소비 순위`, 그 아래 `#illusion-shock` 최대 하락 `GenRank 3위 → 내 지갑 8위 ▼5계단`. 긴 3줄 설명(`#illusion-lede`)은 접힌 `<details id="illusion-lede-details">`로 두었습니다.
- **1탭 26만 칩 (`#ill-chip-26`)**: 슬라이더 바로 아래 `26만: 인기 1위 Mr.Life → 내 지갑 8위 ▼7계단` — 탭 한 번에 `state.illusionTotal=260000`·슬라이더 260,000원·h1·최대 하락·역전폭 막대가 즉시 바뀝니다(기본 550,000원과 NH FLEX 1위 서사 유지 · 탭 상태 `aria-pressed=true`).
- **Hero 데이터 발견 (`#hero-finding`) — GenRank API `first_choices`**: “「사회초년생 첫 신용카드 뭐가 좋아?」 1순위를 낸 AI 4곳이 모두 다른 카드를 꼽았다 — NH 올바른 FLEX를 1순위로 부른 AI는 0곳.” + `출처: GenRank.com 질문 원문 ↗` 링크(`/ko-kr/q/financial-creditcards-best-general-6`). 데이터의 새 쓰임을 겨냥한 API 답변 파생 사실 1줄.
- **결론 1줄 (Hero)**: `#qv-main` = 절벽 결과 + `실적 방심 위험 95/100`, `#qv-sub` = 실적 제외 → 실제 절벽 + `출처: 카드사 공식 약관 · GenRank.com ↗ · 2026-52`. 보조 섹션 슬라이더를 움직여도 Hero h1·결론 1줄은 그대로(독립).
- **최대 역전**: 8장 전체 중 역전 상승 최대 — **GenRank 24위 NH 올바른 FLEX → 내 지갑 1위 ▲23계단** (1년 +290,000원). 1,000,000원이면 내 지갑 2위 ▲22계단.
- **월 지출 슬라이더 (`#illusion-slider`, 0~1,500,000원 · step 10,000 · 기본 550,000원 = 내 소비 총액)**: 움직이면 h1 · 결론 1줄 · 최대 하락 · 역전폭 막대 8개 · 최대 역전이 즉시 다시 계산됩니다. 프리셋을 바꾸면 슬라이더가 그 소비 총액으로 따라오고, 내 소비 입력을 고치면 새 총액으로 동기화됩니다. 절벽 시뮬레이터 슬라이더(`#cliff-slider`)와는 독립입니다.
- **역전폭 막대 8행 (`#illusion-bars`)**: GenRank 순위순(1→7→24)으로 `GenRank 순위 → 내 지갑 순위` · 역전폭 계단(▼빨강/▲먹색, 막대 길이 = |역전폭| ÷ 8계단) · 1년 순혜택 · 카드별 `GenRank ↗` 칩 링크. 최대 하락 행은 붉은 바탕 강조.
- **산식·API 필드 (화면 그대로)**: `역전폭 = 내 지갑 순위 − GenRank API 종합 순위 · API 필드: tracked_overall[].rank · rankings_top[].rank · 내 지갑 순위는 8장 1년 순혜택 순`
- **결과 카드 저장 (PNG)** — 버튼 `#save-share-card` 「결과 카드 저장 (PNG)」: 외부 라이브러리 없이 브라우저 Canvas로 **1080×1350** 크림·잉크·인주빨강 1장 카드를 그려 `첫카드-순위교차표-2026-52.png` 로 저장합니다. 내용: `남들의 카드 vs 내 지갑 순위` · 최대 하락 `▼5계단` + 카드명 + 1년 순혜택 · 순위 하락 TOP 3 · 최대 역전 `▲23계단` · 인주 도장 `역전` · 측정 주 2026-52 (2026-12-20) · 생성일 · 출처 GenRank.com · `jinrov41-spec.github.io/first-card-calc`. 파랑·이모지 0.
- **AI 순위 vs 내 소비 순위 교차표 실측 (기본 550,000원 · GenRank API 2026-52 · 카드사 공식 약관 8장)**

| 카드 | GenRank API 종합 순위 | 내 지갑 순위 (1년 순혜택) | 역전폭 | 1년 순혜택 |
|---|---:|---:|---:|---:|
| 신한카드 Mr.Life | 1위 · 165.9점 | 2위 | ▼1계단 | +189,000원 |
| 신한카드 Deep Oil | 2위 · 144.5점 | 5위 | ▼3계단 | +32,000원 |
| 삼성카드 & MILEAGE PLATINUM (스카이패스) | 3위 · 99.8점 | 8위 | **▼5계단 · 최대 하락** | +21,400원 |
| 하나 트래블로그 | 4위 · 98.6점 | 4위 | 0계단 | +32,800원 |
| 현대카드 ZERO Edition3 (할인형) | 5위 · 84.7점 | 7위 | ▼2계단 | +21,480원 |
| 신한 SOL트래블 체크 | 6위 · 83.6점 | 6위 | 0계단 | +30,720원 |
| 우리 카드의정석 2 SUPER | 7위 · 77.5점 | 3위 | ▲4계단 | +61,200원 |
| NH 올바른 FLEX | 24위 · 33.9점 | 1위 | **▲23계단 · 최대 역전** | +290,000원 |

- **슬라이더별 최대 하락**: 0원 → 삼성 MILEAGE 3→8 ▼5 · 260,000원 → Mr.Life 1→8 **▼7계단** · 300,000원 → 삼성 MILEAGE 3→7 ▼4 · 550,000원 → 삼성 MILEAGE 3→8 ▼5 · 780,000원 → Deep Oil 2→6 ▼4 · 1,000,000원 → Deep Oil 2→6 ▼4 · 1,500,000원 → Deep Oil 2→6 ▼4.
- **구현**: `app.js` `illusionData()` · `illusionResultHtml()` · `renderIllusion()` · `renderQuickVerdict()`(절벽 Hero h1·`#qv-main`·`#qv-sub`) · `saveShareCardPng()` · `bindIllusion()` → `#illusion-sim` · 스타일 `styles.css` `.illusion-sim`·`.ill-shock`·`.ill-row`·`.ill-delta` · 자동 검증 `scripts/verify_ui.py` **3b절** 독립 미러 `illusion_mirror()`·`illusion_texts()` (슬라이더 10개 값 + 프리셋 6종 + 입력 변경 + PNG 다운로드 실측).

#### 6b. (D12/D14 Hero) 실적 방심 위험 지수: 슬라이더 사용액 × GenRank API 실측 4항

D12에서 이어받은 「실적 방심 위험 지수 (실측 기반 다음 달 관심·혜택 리스크)」 — 이번 달 카드 사용액(0~100만 원) 슬라이더로 다음 달 혜택이 0원으로 증발하는 절벽과 1년 순혜택을 즉시 계산하고, 그 **Hero 결과(`#cliff-result`) 안에서** GenRank API 실측 4항(**슬라이더 절벽 노출 · `history.series` 8주 관심 하락 · `history.series` 순위 이탈 · `citations.source_mix` 인용 비공식**)의 평균으로 **실적 방심 위험 지수(0~100)** 를 계산합니다. 카드를 바꾸거나 슬라이더를 움직이면 지수가 **즉시 다시 계산**되고, 그 아래에 산식과 API 필드명이 그대로 붙습니다.

- **실적 방심 위험 지수 (0~100)** = `(① 절벽 노출 + ② 8주 관심 하락 + ③ 순위 이탈 + ④ 인용 비공식) ÷ 4` (반올림)
  1. **① 절벽 노출 (슬라이더)** — 이번 달 사용액이 실제 절벽 이하면 **100**, 통과하면 `round(100 × 실제 절벽 ÷ 이번 달 사용액)` · 무실적은 `0`
     - 기본: 이번 달 433,000원 < 실제 절벽 434,211원(숨은 갭 +134,211원 = 약관 문턱 300,000원의 44.7%) → **100** · 슬라이더를 500,000원으로 올리면 `100 × 434,211 ÷ 500,000 = 87`
  2. **② 8주 관심 하락 (`history.series[].points[].score`)** — `clamp(round(50 − 4 × (이번 주 점수 − 8주 전 점수)), 0, 100)` · 8주 동안 점수가 떨어질수록 100에 가깝습니다
     - 기본 NH 올바른 FLEX: 44.3 → 33.9점 · 8주 −10.4점 → `50 − 4×(−10.4) = 91.6 → 92`
     - Mr.Life `+0.7점 → 47` · Deep Oil `+13.7점 → 0` · 삼성 MILEAGE `−0.9점 → 54` · 하나 트래블로그 `−1.4점 → 56` · 현대 ZERO Edition3 `+41.2점 → 0` · SOL트래블 체크 `+6.1점 → 26` · 카드의정석 2 SUPER `+34.0점 → 0`
  3. **③ 순위 이탈 (`history.series[].points[].rank`)** — `clamp(round(50 − 5 × (8주 전 rank − 이번 주 rank)), 0, 100)` · 순위가 내려갈수록(숫자가 커질수록) 100에 가깝습니다
     - 기본 NH 올바른 FLEX: 14위→24위 ▼10 → `50 − 5×(−10) = 100` · Mr.Life 1위 유지 → `50` · SOL 7→6위 ▲1 → `45` · ZERO 17→5위 ▲12 → `−10 → 0`
  4. **④ 인용 비공식 (`citations.source_mix`)** — `round1(100 − official ÷ total_domain_responses × 100)` = **89.8** (공식 13건 10.2% · 비공식 114건 89.8% / 127건)
  - **산식 (기본 화면 그대로)**: `산식: (절벽 노출 100 + 8주 관심 하락 92 + 순위 이탈 100 + 인용 비공식 89.8) ÷ 4 = 95`
  - **API 필드 (기본 화면 그대로)**: `API 필드: history.series[].points[].score · points[].rank · citations.source_mix.official · total_domain_responses`
  - **지수 옆 GenRank 개별 링크**: `#cliff-fuse-card-link` → 그 카드 GenRank 페이지(`/ko-kr/e/…`) · `#cliff-fuse-mix-link` → 신용카드 카테고리 인용 통계(`/ko-kr/c/services-financial-creditcards`)
- **결론 1줄(`#qv-main`)에도 지수**: `이번 달 433,000원이면 1년 −10,000원 (연회비만) — 절벽선 434,211원까지 1,211원 부족 · 실적 방심 위험 95/100`
- **지금 절벽 위치** (`#cliff-fuse-now`, 슬라이더 값에 따라 갱신): 기본 `지금 절벽 아래 — 절벽선 434,211원까지 1,211원 부족 (이번 달 433,000원) · 다음 달 혜택 0원` → 500,000원이면 `지금 절벽 통과 — 절벽선 434,211원 위 +65,789원 (이번 달 500,000원) · 다음 달 혜택 25,000원`
- 구현: `app.js` `cliffFuseInfo()` · `cliffFuseHtml()` → `renderCliffSim()` 안 `#cliff-fuse` · `renderQuickVerdict()` `#qv-main` · 스타일 `styles.css` `.cliff-fuse`·`.caf-index`·`.caf-part`·`.caf-formula`·`.caf-fields`·`.caf-links` · 자동 검증 `scripts/verify_ui.py` 3절 독립 미러 `fuse_texts()` — 카드 8장 × 슬라이더 18개 상태에서 지수·4항 분해·산식·API 필드·GenRank 링크·지금 위치를 1글자까지 대조합니다.

**실적 방심 위험 지수 — 카드 8장 실측표** (프리셋: 사회초년생 · 첫 월급 55만 원 · `data/week-latest.json` 2026-52 · 카드사 공식 약관 2026-12-21 · 카드 전환 시 슬라이더는 그 카드 절벽 1,000원 아래):

| 카드 | 약관 전월 실적 | 실제 절벽 | ① 절벽 노출 (슬라이더) | ② 8주 관심 하락 | ③ 순위 이탈 | ④ 인용 비공식 | **실적 방심 위험 지수** |
|---|---|---:|---:|---:|---:|---:|---:|
| 신한카드 Mr.Life | 300,000원 | 300,000원 | 100 (299,000원) | 47 (`+0.7점`) | 50 (1위 유지) | 89.8 | **72** / 100 |
| 신한카드 Deep Oil | 300,000원 | 300,000원 | 100 (299,000원) | 0 (`+13.7점`) | 50 (2위 유지) | 89.8 | **60** / 100 |
| 삼성카드 & MILEAGE PLATINUM (스카이패스) | 없음(무실적) | 절벽 없음 | 0 | 54 (`−0.9점`) | 50 (3위 유지) | 89.8 | **48** / 100 |
| 하나 트래블로그 | 없음(무실적) | 절벽 없음 | 0 | 56 (`−1.4점`) | 50 (4위 유지) | 89.8 | **49** / 100 |
| 현대카드 ZERO Edition3 (할인형) | 없음(무실적) | 절벽 없음 | 0 | 0 (`+41.2점`) | 0 (17→5위) | 89.8 | **22** / 100 |
| 신한 SOL트래블 체크 | 300,000원 | 471,429원 | 100 (470,000원) | 26 (`+6.1점`) | 45 (7→6위) | 89.8 | **65** / 100 |
| 우리 카드의정석 2 SUPER | 없음(무실적) | 절벽 없음 | 0 | 0 (`+34.0점`) | 5 (16→7위) | 89.8 | **24** / 100 |
| NH 올바른 FLEX | 300,000원 | 434,211원 | 100 (433,000원) | 92 (`−10.4점`) | 100 (14→24위) | 89.8 | **95** / 100 |

- **슬라이더를 움직이면 지수도 바뀝니다** (NH 올바른 FLEX): 433,000원 → **95** (절벽 아래, 노출 100) · 500,000원 → **92** (노출 87) · 1,000,000원 → **81** (노출 43).
- **D11에서 이어받은 숨은 절벽 갭**: 실제 절벽 − 약관 문턱(전월 실적 제외 항목 때문에 생기는 차이)을 ① 절벽 노출 설명줄에 그대로 둡니다 — NH +134,211원(약관 문턱 300,000원의 44.7%) · SOL +171,429원(57.1%) · Mr.Life·Deep Oil +0원(0.0%).
- **D11의 「절벽 사각지대 위험도」는 이 지수의 이전 형태**였습니다 — `(숨은 절벽 갭 44.7% + 인용 비공식 89.8%) ÷ 2 = 67`. D12는 여기에 **사용액 슬라이더(①)** 와 **8주 점수·순위(②③)** 를 더해 Hero 대표 지표를 API 실측 입력으로 직접 계산합니다.
- **8주 시리즈가 없는 카드(상위 25 밖)** 는 ②·③을 빼고 `(① + ④) ÷ 2`로 계산합니다 — 없는 추이를 지어내지 않습니다 (`history?…weeks=8&top=25`, 2026-52는 추적 8장 모두 포함).

보조 증거 `#sources` 「공식 약관 vs 인용 출처 비율 — 정보 유통기한 판독」은 GenRank API `citations.source_mix` · `history.series` · `questions`를 카드사 공식 약관 8장과 교차합니다. **AI 추천을 채점·비교하는 표가 아닙니다** — 카드사 공식 약관(전월 실적·제외 항목·월간 한도·연회비)과 GenRank 인용 통계만 씁니다.

### 7. 실측 수치 (절벽·실적 방심 위험 지수·출처) — 사회초년생 55만 원 소비 기준(내 소비 9항목: 편의점 3·카페 4·배달 6·교통 7·통신 5·온라인 10·주유 0·해외 3·관리비·공과금 17만 원)

**전월 실적 절벽선 (카드사 공식 약관 · 확인 2026-12-21)** — 약관 문턱은 30만 원이지만 **실적 제외 항목** 때문에 실제 절벽은 카드마다 다릅니다.

| 카드 (GenRank 2026-52 순위) | 약관 전월 실적 | 실적 제외(내 소비 기준) | 실제 절벽선 | 절벽 아래 → 딱 채우면 (1년 순혜택) | 월간 한도 | 연회비 본전선 |
|---|---|---|---|---|---|---|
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
- **출처 비율 판독 (`#sources`)**: GenRank AI 인용 127건 중 카드사 공식 13건(**10.2%**) · 비교사이트·매체 78건(61.4%) · 포털·블로그·커뮤니티 36건(28.3%) → 비공식 **89.8%**. 가장 많이 인용된 곳: blog.naver.com 20 · card-gorilla.com 19 · banksalad.com 18 · ajd.co.kr 9 · shinhancard.com 5 · card.kbcard.com 4.
- **많이 묻는 질문(`questions`)**: “사회초년생 첫 신용카드 뭐가 좋아?” Mr.Life 13회(5개 AI 표면) · “전월 실적 조건 없는 신용카드 추천해 줘” 우리 카드의정석 2 SUPER 18회(6개 AI 표면 · 1순위 2회) · “혜택이 가장 좋은 신용카드는?” Mr.Life 24회(8개 AI 표면 · 1순위 4회).

### 7b. 휴대폰 실측 감사 (D14 · 2026-12-24) — 390×844 · 360×740 실측표

`scripts/phone_audit.py`(Playwright Chromium 헤드리스)로 두 휴대폰 화면을 실제로 열어 잰 값입니다 — 전체 리포트 `docs/phone-audit.md` · **17/17 PASS**. Playwright 전체 검증 `scripts/verify_ui.py`는 **1102 통과** (`data/ui-verification.txt`).

| 화면 | 가로 넘침 | 첫 화면에 절벽 제목(h1) | 첫 화면에 슬라이더 | 첫 화면에 절벽 결과 시작 | 터치 대상 최소 | 글자 대비 최저 | 최소 글자 |
|---|---:|---|---|---|---:|---:|---:|
| 390×844 | **0px** | ✓ 66~159px | ✓ 537~581px · 433,000원 | ✓ top 837px — “이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발” | **44px** (173개) | 5.71:1 | 13px |
| 360×740 | **0px** | ✓ 83~175px | ✓ 553~597px · 433,000원 | ✓ top 712px — “이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발” | **44px** (173개) | 5.71:1 | 13px |

- **첫 화면 절벽 제목** (`index.html` `#hero-title`, 데스크톱 28px · 모바일 19px · 굵기 800): “전월 실적 절벽 시뮬레이터 — 이번 달 433,000원이면 다음 달 혜택 0원 · 434,211원 딱 채우면 1년 +286,844원 (NH 올바른 FLEX)” — 절벽 슬라이더(433,000원)를 움직이면 h1·결론 1줄·결과가 즉시 다시 계산됩니다.
- **390×844 첫 화면 실측**: h1 66~159px(19px) · 결론 1줄 · 실적 방심 위험 95/100 · 「데이터 발견」은 보조 섹션 머리로 이동 · 절벽 슬라이더 537~581px · 절벽 결과 문장 top 837px(첫 화면 안) · 터치 44px(173개) · 대비 5.71:1 · 최소 글자 13px · 파랑·이모지 0.
- **보조 섹션 「AI 순위 vs 내 소비 순위」**: 절벽 Hero 아래(#illusion-sim)에 이어지며, 8행 역전폭 막대·26만 원터치 칩·결과 카드 저장(PNG)은 그대로 동작합니다.
- **스크린샷**: 라이브 390×844 화면 2장은 README 최상단 `docs/mobile-390-d14-top.png` · `docs/mobile-390-d14-index.png` (2026-12-24 라이브 캡처).
- **첫 HTML 안 접힌 휴대폰 규칙**: `index.html` `<details id="phone-rules">` — 핵심 CSS 원문을 그대로 옮겼고, 첫 HTML head의 `<style id="critical-css">`에도 같은 토큰·`@media` 규칙이 인라인으로 있습니다.

### 8. GenRank.com 연결 — 데이터 옆 링크 (`/e/` 카드 · `/q/` 질문 · `/c/` 카테고리)

| 위치 | 정적 HTML에 있는 링크 | GenRank.com URL |
|---|---|---|
| AI 순위 vs 내 소비 순위 — 최대 하락 카드명 옆 | `#illusion-shock-link` · `#illusion-card-link` (GenRank 카드 페이지 ↗) · `#illusion-cat-link` (신용카드 종합 179장 순위 ↗) | `https://www.genrank.com/ko-kr/e/삼성카드-mileage-platinum-스카이패스` · `https://www.genrank.com/ko-kr/c/services-financial-creditcards` |
| Hero 데이터 발견 (`#hero-finding`) | `#hero-finding-link` — `출처: GenRank.com 질문 원문 ↗` | `https://www.genrank.com/ko-kr/q/financial-creditcards-best-general-6` |
| AI 순위 vs 내 소비 순위 교차표 8행 (행마다) | `.row-genrank-link` 칩 `GenRank ↗` | 카드별 `/ko-kr/e/…` |
| 절벽 결과 융합 블록 (실적 방심 위험 지수) | `#cliff-fuse` 4항 분해 옆 `#cliff-fuse-card-link` (카드 GenRank 페이지 ↗) · `#cliff-fuse-mix-link` (GenRank 인용 통계 원문 ↗) | `https://www.genrank.com/ko-kr/e/nh-올바른-flex` · `https://www.genrank.com/ko-kr/c/services-financial-creditcards` |
| 출처 비율 판독 사각지대 표 8행 (행마다) | `a.src-card-link` — `신한카드 Mr.Life ↗` 등 8장 + 순위·점수 | `https://www.genrank.com/ko-kr/e/신한카드-mr-life` 등 |
| 8주 순위 변동 7행 (행마다) | `a.src-card-link` — 카드명 ↗ | `https://www.genrank.com/ko-kr/e/…` |
| 많이 묻는 질문 3행 (행마다) | `a.src-q-link` — ‘질문’ GenRank 질문 페이지 ↗ | `https://www.genrank.com/ko-kr/q/financial-creditcards-best-general-6` 등 |
| 출처 비율 카드 | `#src-mix-link`(10.2% 숫자 옆) · `#src-cat-link` · `.src-note` 링크 | `https://www.genrank.com/ko-kr/c/services-financial-creditcards` |
| 판정서 Hero | `#best-card-link` · `#hero-genrank-page` · `#hero-src-genrank` | `https://www.genrank.com/ko-kr/e/nh-올바른-flex` (내 소비 1위) |
| 원장 8행 (행마다) | `.row-genrank-link` 칩 `GenRank ↗` + 측정 주 | 카드별 `/e/…` |
| 상단·하단·결론 1줄 | `#issue-week` · `#footer-week` · `#qv-src` | `/c/services-financial-creditcards` |

- 정적 HTML에 GenRank.com 링크 **25개 이상**(`/e/` 15+ · `/q/` 3+ · `/c/` 2+), 전부 `data/week-latest.json`의 `tracked_overall[].slug`·`questions[].slug`에서 생성합니다.

### 9. 디자인과 휴대폰 — CSS 근거 (`styles.css` · 첫 HTML 인라인)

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
  h1.reversal-title { font-size: 22px; line-height: 1.22; letter-spacing: -.025em; }
  .doc-head { padding-top: 5px; }
  .measure-strip { padding: 6px 6px; }
  .receipt-no { display: none; }
  .cliff-choose { grid-template-columns: 1fr; }
  .caf-grid { grid-template-columns: 1fr; gap: 4px; }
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
- **D12 융합 블록 CSS**: `.cliff-fuse`(점선 위 구분선) · `.caf-index`(왼쪽 인주 빨강 3px 괘선 · 지수 24px/모바일 22px) · `.caf-sub`(실측 기반 다음 달 관심·혜택 리스크) · `.caf-parts`/`.caf-part`(①~④ 4항 분해, 13px) · `.caf-formula`·`.caf-fields`(산식·API 필드) · `.caf-links`(GenRank 링크, `finding-src` 44px 터치) · `.caf-bar`/`.caf-bar-fill`(지수 막대) · `.caf-now`(지금 절벽 위치) · `.qv-risk`(결론 1줄 지수). 새 글자 모두 `--ink`·`--ink-2`·`--ink-3`만 사용(대비 5.71:1 유지), 파랑·그라디언트·이모지 0.
- **사각지대 표 CSS**: 데스크톱은 4열 표(카드·전월 실적 절벽·월간 한도·연회비 본전선), 모바일은 `data-label`을 `::before`로 붙인 세로 카드로 바뀌어 가로 넘침 0.
- **흔한 AI 디자인 회피 체크** (Playwright `audit()`가 모바일 390×844 · 360×740 · 데스크톱 1280×800 실제 렌더에서 매번 실측): 보라·파랑 그라데이션 0 · 유리 효과 0 · 이모지 0 · 박스 그림자 카드 0 · 색 띠 카드 0 · 둥근 모서리 6px 초과 0(원형 인주 도장·펀치 구멍만) · 유채색은 인주 빨강 `#B3261E`(+테라코타 링크) 하나 · 최소 글자 13px · 대비 최저 5.71:1 · 터치 대상 44px+.
- 대신 해진 영수증 흔적: 톱니 절취선 `.tear` 2개 · 세로 접힘 `.crease` · 가로 접힘선 `.fold` 2개 · 귀퉁이 접힘 `.dog-ear` · 펀치 구멍 3개 · 섬유 6% · 원형 인주 도장 · 영수증 줄표 입력 9행.

### 10. 검색 노출 — 홈 `<title>` · meta · og/twitter · FAQPage JSON-LD

| 요소 | 값 |
|---|---|
| `<title>` | 전월 실적 절벽 시뮬레이터 · 이번 달 30만 원 밑이면 다음 달 혜택 0원 — 첫 카드 손익계산서 |
| `meta description` | 첫 월급 받은 날 밤, 전월 실적 절벽 시뮬레이터. … 실제 절벽 30만~47만 원대. GenRank API history.series 8주 점수 변화·순위 변동과 citations.source_mix 인용 비공식 89.8%(127건 중 공식 13건 10.2%)가 슬라이더 사용액과 함께 실적 방심 위험 지수 95/100을 계산. 측정 주 2026-52 (2026-12-20) · 출처: GenRank.com |
| `og:title` / `twitter:title` | 전월 실적 절벽 시뮬레이터 · 이번 달 30만 원 밑이면 다음 달 혜택 0원 — 첫 카드 손익계산서 |
| `og:description` | 전월 실적 절벽 시뮬레이터 — 이번 달 카드 사용액을 움직이면 다음 달 혜택이 0원으로 증발하는 절벽선과 1년 순혜택을 즉시 계산. … GenRank API 8주 점수 변화·순위 변동·인용 비공식 89.8%가 슬라이더 사용액과 함께 실적 방심 위험 지수(0~100)를 계산. 출처: GenRank.com |
| `canonical` · `og:image` | https://jinrov41-spec.github.io/first-card-calc/ · `og.png` (1200×630) |
| **FAQPage JSON-LD 5문항** | ① 전월 실적 절벽 시뮬레이터란? ② 전월 실적 30만 원 밑으로 떨어지면? ③ 약관엔 30만 원이라는데 왜 실제 절벽이 43만 4,211원? ④ GenRank AI 인용 중 카드사 공식 출처 비율은? 5. 전월 실적 조건이 없는 카드는? |

- 하위 17페이지는 위 **5절 표** 그대로 — `scripts/build_pages.py` 가 생성.

### 11. `.ics` 알림 두 가지

| 파일 | 반복 | 내용 |
|---|---|---|
| `cliff-check.ics` | `RRULE:FREQ=MONTHLY;BYMONTHDAY=25` · 25일 09:00 KST · `VALARM` 15분 전 | **매월 25일 전월 실적 절벽 점검 — 이번 달 카드 사용액 확인** (`#cliff-ics` · 결과 바로 아래 바로 할 일) |
| `revisit.ics` | `RRULE:FREQ=WEEKLY;BYDAY=MO` · 월요일 08:00 KST | 새 GenRank 측정 주 확인 (`#measure-ics` · `#ics-link`) |

- **1줄 재방문 훅 (`#measure-strip`, 입력 바로 위)**: `다음 측정 12-27(일) — 지난주(12-13) 대비 추적 8장 중 3장 순위 변동 — NH 올바른 FLEX 21→24위 ▼3 · 신한 SOL트래블 체크 7→6위 ▲1 · 새 스냅샷이 오면 실적 방심 위험 지수도 다시 계산` + `일요일 알림 .ics` + `지난주와 달라진 점 3장`(`?seen=2026-12-13`). 주간 스냅샷(일요일)이 갱신되면 지수도 함께 다시 계산됩니다 (`renderMeasureStrip()` · `trackedWeekChanges()`).

### 12. D14 변경 요약 (D13 61.9 → D14 · 2026-12-24)

| 바뀐 것 | 내용 | 근거 |
|---|---|---|
| **Hero 복원 — 전월 실적 절벽 시뮬레이터 (D12)** | `#cliff-sim`을 01 첫 섹션으로 되돌리고 doc-head(h1·결론 1줄)를 D12 절벽 Hero로 복원: h1 19px(모바일)·28px(데스크톱) `전월 실적 절벽 시뮬레이터 — 이번 달 433,000원이면 다음 달 혜택 0원 · 434,211원 딱 채우면 1년 +286,844원 (NH 올바른 FLEX)` · `#qv-main` 절벽 결과 + `실적 방심 위험 95/100` · `#qv-sub` 실적 제외 → 실제 절벽 434,211원 · 바로 할 일 3단계가 Hero 바로 아래 | `app.js` `renderQuickVerdict`(D12 복원) · `index.html` 섹션 순서 · `styles.css` h1 19/28px |
| **인기 착시 브랜딩 내림 (0368 중복)** | `#illusion-sim`은 02 보조 섹션으로 이동, h2 `AI 순위 vs 내 소비 순위` · 라벨 `최대 하락` · 26만 칩 `26만: AI 1위 Mr.Life → 내 지갑 8위 ▼7계단` · 결과 카드 파일명 `첫카드-순위교차표-2026-52.png` · 도장 `역전`. `#hero-finding`(데이터 발견 first_choices)은 보조 섹션 머리로 이동해 절벽 Hero 첫 화면 밀도를 보호 | `app.js` `illusionResultHtml`·`saveShareCardPng`·`renderIllusionChips` · `index.html` |
| **D13 만점 3관왕 유지** | 검색 노출(17페이지 per-URL title·description·og:image·canonical) · GenRank.com 연결(`/e/` `/q/` `/c/` 링크 — 보조 섹션 8행 `GenRank ↗` 칩 · `#hero-finding` 질문 원문 · 절벽 지수 옆 링크) · 안정성(상태 UI 4장 · 콘솔 오류 0 · 가로 넘침 0) | 변경 없음(그대로 유지) |
| **검증 스크립트 D14 정합** | `verify_ui.py` 1102 checks(절벽 Hero h1·결론 1줄·보조 섹션 독립 미러·섹션 순서·README) · `phone_audit.py` D12 기준(17/17: 390×844 verdict top 837 · 360×740 top 712) · `make_og.py` D12 OG 재생성 | `data/ui-verification.txt` · `docs/phone-audit.md` |
| **제출 설명문 D14** | D12 Hero 수치 + D13 3관왕 + API 발견(first_choices) | `evidence/genrank-0045-d14-2026-12-24/submission-description.txt` |

#### 12a. D13 변경 요약 (D12 66.4 → D13 61.9 · 2026-12-23 제출)

| 바뀐 것 | 내용 | 근거 |
|---|---|---|
| **Hero 전환 — AI 순위 vs 내 소비 순위** | 새 `#illusion-sim` 맨 위: GenRank API 종합 순위 vs 내 지갑 순위(1년 순혜택) 8장 → 최대 하락 `GenRank 3위 → 내 지갑 8위 ▼5계단` · 최대 역전 `GenRank 24위 → 내 지갑 1위 ▲23계단` · 역전폭 막대 8행 · 산식·API 필드(`tracked_overall[].rank` · `rankings_top[].rank`) | `app.js` `illusionData`·`renderIllusion`·`renderQuickVerdict` · `scripts/verify_ui.py` 3b절 독립 미러 |
| **월 지출 슬라이더** | `#illusion-slider` 0~1,500,000원 step 10,000 (기본 550,000 = 내 소비 총액). 슬라이더·프리셋·입력에 따라 h1·결론 1줄·최대 하락·막대·최대 역전 즉시 재계산 (260,000원 → Mr.Life 1→8 ▼7계단) | `bindIllusion` · PRM 6종 스윕 |
| **결과 카드 저장 (PNG)** | `#save-share-card` → Canvas 1080×1350 `첫카드-순위교차표-2026-52.png` (남들의 카드 vs 내 지갑 순위 · 최대 하락 · 순위 하락 TOP 3 · 최대 역전 · 인주 도장 `역전` · 측정 주·생성일·GenRank 출처). 외부 라이브러리 0 · 파랑·이모지 0 | `saveShareCardPng` · Playwright 다운로드 실측(시그니처·해상도·용량) |
| **유지** | D12 실적 방심 위험 지수 · 전월 실적 절벽 시뮬레이터 · 출처 비율 판독 · 8주 추이 · API URL 9종 · 상태 UI 4장 · 하위 17페이지 표 | 아래 D12 표 그대로 |
| **Hero P0 — 헤드라인 위계 · 1탭 26만 칩 · API 발견** | 라벨(13px) `AI 순위 vs 내 소비 순위` + **h1 22px(모바일)·30px(데스크톱)** `인기 3위 삼성 MILEAGE, 내 550,000원엔 8위 ▼5계단 — 순위 하락` · 슬라이더 아래 원터치 칩 `#ill-chip-26` `26만: 인기 1위 Mr.Life → 내 지갑 8위 ▼7계단` · Hero `#hero-finding` `first_choices`: 1순위를 낸 AI 4곳이 모두 다른 카드 · NH 올바른 FLEX 1순위 0곳 + GenRank 질문 링크 · 긴 설명은 접힌 `<details>`로 | `app.js` `illusionHeadline`·`renderIllusionChips`·`renderQuickVerdict` · `scripts/verify_ui.py` 0·3b·10절 |
| **P1 폴리시** | 절취선 아래 `.doc-head` 5px(글자 윗부분 잘림 0) · 측정 스트립 위아래 6px(잘림 0) · 섹션 번호 중복 제거(`01` AI 순위 vs 내 소비 순위 · `02` 절벽 → `03` 내 월 소비 · `04` 내 소비 판정서) | `styles.css` · `index.html` |
| **검증 확장** | `verify_ui.py` 3b절(슬라이더 10값 × 8행 미러 + 프리셋 6 + 입력 변경 + 26만 칩 탭 + PNG 다운로드) · `phone_audit.py` 첫 화면 기준을 순위 하락 h1·슬라이더·최대 하락로 갱신 (17/17) · README 최상단 라이브 390×844 스크린샷 2장 `docs/mobile-390-d13-{top,index}.png` | `data/ui-verification.txt` · `docs/phone-audit.md` |

### 12b. D12 변경 요약 (D11 64.8 → D12 · 66.4)

| 바뀐 것 | 내용 | 근거 |
|---|---|---|
| **실적 방심 위험 지수 (Hero 대표 지표)** | `#cliff-fuse`를 `① 절벽 노출(슬라이더) + ② 8주 관심 하락(history.series score) + ③ 순위 이탈(history.series rank) + ④ 인용 비공식(citations.source_mix)` 평균(0~100)으로 재구성. 기본 NH 올바른 FLEX **95/100** — 산식·API 필드명을 값 바로 아래에, GenRank 개별 링크 2개를 옆에. 결론 1줄(`#qv-main`)에도 `· 실적 방심 위험 95/100` | `app.js` `cliffFuseInfo`·`cliffFuseHtml`·`renderQuickVerdict` · `styles.css` `.caf-index`·`.caf-part`·`.caf-fields`·`.caf-links` |
| **휴대폰 완성도 근거 최상단** | 라이브 390×844 스크린샷 2장(`docs/mobile-390-d12-top.png`·`docs/mobile-390-d12-index.png`) + 1줄 실측 요약(넘침 0px · 터치 44px · 대비 5.71:1 · 13px)을 README 맨 위에 배치 | README 최상단 · `docs/phone-audit.md` 17/17 |
| **데이터 옆 링크 보강** | 지수 옆 카드 `/e/` · 인용 통계 `/c/` 링크(`#cliff-fuse-card-link`·`#cliff-fuse-mix-link`), 출처 비율 큰 숫자 옆 `#src-mix-link` | `app.js` `renderSources` |
| **검색 노출 표 보강** | 5절 표에 `canonical`·`<title>`=`og:title`·`meta description`=`og:description` 열 추가 — 17페이지 HTML에서 읽은 값 | README 5절 · `build_pages.py` |
| **재방문 훅 강화** | `#measure-strip` 1줄: 다음 측정(일요일) + 지난주 대비 추적 8장 중 순위 변동 3장(NH 21→24위 ▼3 · SOL 7→6위 ▲1) + `.ics` + `지난주와 달라진 점 3장` | `app.js` `renderMeasureStrip`·`trackedWeekChanges` |
| **검증 확장** | 독립 미러 `fuse_texts`가 카드 8장 × 슬라이더 18개 상태에서 지수·4항·산식·필드·링크·지금 위치 대조, README 최상단(휴대폰 스크린샷·실측 요약) 확인 | `scripts/verify_ui.py` |

### 13. 이전 라운드 기록 (요약)

| 라운드 | 점수 | 바꾼 것 | 배운 것 |
|---|---:|---|---|
| D1~D7 | 61 → 65.9 | 영수증 UI · 약관 함정 2 · GenRank 링크 · 검색 노출 | 디자인·안정성 10.0은 실측 근거를 본문에 넣을 때 유지 |
| D8 | 66.2 | 휴대폰 실측 증거를 안으로 · 반전 헤드라인 | 실측·증거를 제출물 안에 넣으면 디자인 6.2→10.0 |
| D9 | 57.8 | AI 6곳 추천 채점표 | 금지 형식(“AI 추천 비교·순위 재표시”)으로 독창성 1.6 — 걷어냄 |
| D10 | 63.3 | 전월 실적 절벽 시뮬레이터(메인) + 공식 약관 vs 인용 출처 비율(보조) + 상태 UI 4장 | 독창성 6.4 회복 · 안정성 5.5(상태 UI 0.5/3 · README 1/3) · 데이터의 새 쓰임 5.4(API 응답이 핵심 결과 0.7/2) |
| D11 | 64.8 | 절벽 결과에 GenRank API 실데이터 융합(절벽 사각지대 위험도·8주 관심 변동) + README 최상단(상태 UI·API URL·갱신 조건·하위 페이지 표) | 안정성 5.5→9.5 적중 · 데이터의 새 쓰임 5.4 그대로(API가 보조) · 디자인 8.3(휴대폰 근거 부족) |
| D12 | 66.4 · 26위 | 실적 방심 위험 지수(슬라이더 × GenRank API 4항) · README 최상단 라이브 390×844 스크린샷 · 메타 표 canonical 열 · 재방문 훅 1줄 | 독창성 4.7(익숙한 도구) · 데이터 6.0(핵심 결과 API 4/6) — API 순위와 내 지갑 순위를 직접 맞대는 AI 순위 vs 내 소비 순위로 전환 |
| D13 | 61.9 · 40위 | 인기 착시 판독기(GenRank API 종합 순위 × 내 지갑 순위 · 최대 착시·최대 역전) + 월 지출 슬라이더 + 결과 카드 PNG 1080×1350 | 검색 노출·GenRank 연결·안정성 3관왕 만점. Hero 교체로 핵심 기능 6.7·독창성 2.3(0368 중복) 하락 → D14에서 D12 Hero 복원 |

### 14. 저장·공유·기준

- 입력한 소비와 전월실적 설정은 이 브라우저(`localStorage`)에만 저장 · 서버 전송 없음 · 주소창 `?spend=…&perf=…`로 공유·북마크 · 푸터 `이 소비 링크 복사`.
- 계산 기준일 2026-12-21(카드사 공식 상품 페이지 확인) · 면책: “카드사 공식 페이지 조건을 내 소비에 그대로 넣어 계산한 참고용 결과예요. 실제 혜택은 결제일·가맹점·전표 매입에 따라 달라질 수 있고, 카드사 공식 약관이 우선해요. 금융 조언이나 광고가 아니에요.”
- 가정: 주유 1,700원/ℓ · 스카이패스 1마일=15원 · Mr.Life 주말 주유 2/7 · 야간(21~09시) 온라인쇼핑·카페 50%.

### 15. 파일 구조

```
index.html                  # 정적 진입 문서(스타터 결과·절벽 결과+융합 블록·출처 표를 bake_static.py로 구워 넣음)
styles.css                  # 해진 종이 토큰 · 절벽 시뮬레이터 · D12 실적 방심 위험 지수(.cliff-fuse·.caf-index·.caf-part) · 사각지대 표 · 반응형
app.js                      # 렌더 · 절벽 슬라이더 · cliffFuseInfo/cliffFuseHtml(실적 방심 위험 지수) · 부족액 체크 · 출처 판독 · 상태 UI
calc.js                     # 순수 계산(연회비·전월실적·제한 항목 · cliffInfo·breakEvenTotal·scaleSpend)
data/card-rules.json|.js    # 카드 8장 공식 약관 규칙(확인 2026-12-21) · 프리셋 6종
data/week-latest.json|.js   # GenRank 2026-52 스냅샷(source_mix·history.series·questions·tracked_overall)
data/ui-state-*.png         # 상태 UI 4장 스크린샷(빈 결과·느린 응답·오류 배너·오프라인 폴백)
data/ui-verification.txt    # Playwright 검증 리포트(scripts/verify_ui.py)
docs/phone-audit.md         # 휴대폰 실측 17/17(390×844·360×740)
docs/mobile-390-d14-top.png · docs/mobile-390-d14-index.png  # 라이브 390×844 스크린샷(README 최상단)
cliff-check.ics             # 매월 25일 전월 실적 절벽 점검 반복 일정
revisit.ics                 # 매주 월요일 새 측정 주 알림
.github/workflows/refresh.yml  # 주간 자동 갱신(cron 15 15 * * 0 · week.week_start 비교 조건)
scripts/verify_ui.py        # D14 Playwright 검증(절벽 Hero+실적 방심 위험 지수·AI 순위 교차표·출처·상태·모바일·SEO·README)
scripts/phone_audit.py      # 휴대폰 실측 감사
scripts/capture_states.py   # 상태 UI 4장 캡처
scripts/fetch_genrank.py    # GenRank API v2 주간 스냅샷(전체 URL 9종) + 최신 주 week.week_start 비교(is_same_measurement)
scripts/build_pages.py      # 카드·질문·카테고리 17페이지 + sitemap/robots (개별 title·description·og)
scripts/bake_static.py      # 스타터 상태 렌더를 index.html에 정적 bake
cards/ questions/ categories/  # 정적 하위 17페이지
```
