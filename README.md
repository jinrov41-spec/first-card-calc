# 첫 카드 손익계산서

**라이브**: https://jinrov41-spec.github.io/first-card-calc/

첫 월급을 받고 첫 신용카드를 만들기 직전, 전날 밤 내 소비로 직접 따져보는 카드 손익계산서입니다. 이번 주 GenRank 신용카드 8장(종합 1~7위 + ‘사회초년생 첫 신용카드’ 질문 2위)에 **내 월 소비 9항목**을 넣으면, 카드사 공식 약관 기준 **1년 순혜택(연간 혜택−연회비)** 과 **내 소비 기준 1위 카드**를 바로 계산합니다. GenRank 2026-52 종합 1위(신한카드 Mr.Life)가 내 소비에선 이득인지 손해인지도 도장으로 판정합니다. 기본 프리셋은 **첫 월급 기준 55만 원대 소비**이고, 기존 78만 원 프리셋도 그대로 고를 수 있습니다.

### 호출하는 GenRank API v2 전체 URL (`scripts/fetch_genrank.py` · GET만)

모든 요청은 아래 **전체 URL**로 보냅니다(`Authorization: Bearer $GENRANK_API_KEY` 헤더, GET만, 페이지 스크래핑 없음).

- `https://www.genrank.com/api/v2/categories?language=ko&q=신용카드&limit=10` — 카테고리 키 확인
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards?language=ko` — 카테고리 정보(브랜드 179·질문 8)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/questions?language=ko&limit=100` — 활성 질문 8개
- `https://www.genrank.com/api/v2/questions/{slug}/results?language=ko` — 질문별 결과 × 8개 slug(`credit-cards-offer-rewards-ko`, `financial-creditcards-best-general`, `financial-creditcards-best-general-2` ~ `financial-creditcards-best-general-7`)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0` — 종합 1~25위·전체 179위(이어서 `...&limit=100&offset=100`으로 나머지)
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/matrix?language=ko&limit=15` — AI 6곳별 4주 언급/시도
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2` — 이번 주 인용 도메인 50곳·성향 분류·상위 페이지
- `https://www.genrank.com/api/v2/categories/services-financial-creditcards/history?language=ko&weeks=8&top=10` — 상위 10개 카드 8주 순위·점수
- `https://www.genrank.com/api/v2/runs?language=ko&weeks=4` — 2026-52 측정 완료 상태 확인

### 핵심 4가지

1. **발급 링크·수수료 0원 — 중립 계산**: 카드사 제휴 링크, 유료 유입 수수료, 광고성 제휴가 없습니다. 8장 모두 같은 조건에서 공개 약관 수치로만 비교합니다.
2. **브라우저 안에서만 로컬 계산 — 개인정보 수집 0**: 입력한 소비는 서버로 보내지 않고 브라우저에서만 계산합니다. 로그인·회원가입·쿠키 추적·개인정보 수집이 없으며, 공유 주소에도 소비 금액만 들어갑니다.
3. **매주 월요일 GenRank API 자동 갱신**: GitHub Actions(`.github/workflows/refresh.yml`)가 매주 월요일 00:15 KST에 GenRank API v2 스냅샷을 받아 화면용 데이터와 정적 페이지를 다시 만듭니다. API 키는 GitHub Actions Secret에만 있습니다.
4. **다른 카테고리로 확장 가능**: `data/week-latest.json`의 카테고리 키·질문·카드 규칙을 바꾸면 같은 계산·영수증·정적 페이지 구조로 다른 소비재 카테고리에도 적용할 수 있습니다.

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

1. **01 내 월 소비** — 프리셋 6종(3열 그리드 · 모바일·데스크톱 모두 잘림·겹침 0: 사회초년생 55만 / 78만 소비 / 주유 직장인 / 해외 여행형 / 카페·배달 / 소액 소비) · **영수증 줄표 입력 9행**(`편의점 ··· 30,000 원`, 옅은 배경음영 + 2px 잉크 밑줄 + 작은 연필 아이콘 + 포커스 링, **입력칸 최소 너비 72px 고정**(주유 0원 포함), 44px 터치 높이, 천 단위 콤마, 중간 자리수 편집 시 커서 위치 보존, ↑/↓ 키 1,000원·10,000원) · 2열의 9번째 `관리비·공과금`은 한 줄 전체 · **합계 행은 옅은 배경음영**으로 분리 · 전월실적(매달 채움 / 연 6개월만 / 거의 못 채움)
2. **02 내 소비 판정서**
   - **Hero — 내 소비 기준 1년 순혜택 1위**: 카드명(→ GenRank 브랜드 페이지 링크) · `GenRank 2026-52 종합 24위 ↗` · **`+290,000원`**(모바일 32px · 데스크톱 40px, 판정서 최대 글자) · 연필 밑줄 · `연간 혜택 300,000원 − 연회비 10,000원` · 사람 말투 핵심 1줄(`월 한도 25,000원 꽉 차 한도까지 받아요 · 전월실적 충족`)
   - **보조 비교 — GenRank 2026-52 종합 1위가 내 소비에선**: `신한카드 Mr.Life +189,000원`(→ GenRank 브랜드 페이지) · 연간 혜택−연회비 · 원형 빨간 인주 도장 `이득/손해/본전` · **동적 판정 1줄**: `AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식` (입력 소비에 따라 손해액과 AI 1위 카드명이 바뀌고, AI 1위가 내 1위와 같으면 `AI 1위(신한카드 Mr.Life)가 내 1위와 같아요 · 손해 0원 …`으로 표시)
   - **결과 바로 아래**: `약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요` + `발급 링크·수수료 없음 · 내 브라우저 안에서만 계산(서버 전송 없음)`
   - **GenRank 1위 근거(기본 접힘 1줄)**: `GenRank 1위 · 165.9점 · 공식 인용 10.2% ▾` — 펼치면 종합 점수·4주 언급·출처 성향·AI 6곳별 언급 표·질문별 언급(각각 GenRank 원문 링크)
   - **카드별 손익계산서 8장**: **정렬 토글** `내 소비 순혜택순`(기본) / `GenRank 순위순` · **동적 축 수평 막대**(전부 플러스면 0원이 왼쪽 끝에서 오른쪽 100%, 음수 카드가 있을 때만 왼쪽 빨강 영역 열림 · 범례는 머리에 1회) · **차트와 설명 문구 동적 일치**(`.ledger-sub`: 전부 플러스면 왼쪽 빨간 막대 설명 없음, 음수 있을 때만 표시) · **월 한도 도달 이유 1줄**(`#ledger-cap-note`: NH 4개 항목 월 한도 합 25,000원에 꽉 차 소비가 늘어도 +290,000원 그대로) · 행마다 **배지 최대 1개**(내 소비 1위 / GenRank 1위 / 무실적 / 전월실적 미달 중 가장 중요한 하나, 배지 없는 행은 빈 칸 없음)·**사람 한마디**(`커피·배달에서 1위와 갈렸어요` 등) · 통계 줄 `·` 구분자 · 금액 21~22px 굵게, 메타 13px · **행마다 데이터 옆 `GenRank ↗` 링크 칩**(측정 주·종합 순위 옆에서 GenRank 브랜드 원문으로 바로 이동) · 입력을 바꾸면 순위가 바뀐 행에 **짧은 하이라이트 펄스** · `계산 과정`(구어체 기준 금액×할인율×가정·월 한도에 막힌 전→후·전월실적 산정 대상·카드사 공식 출처·‘카드별 페이지 보기’)
   - **발급 전 체크리스트 3**: 1위 카드 약관 기준으로 클릭해 체크 표시하는 3줄 — `전월실적 30만 원·제외 항목 확인` · `국내/해외 연회비 선택 확인 · 국내 10,000원 / 해외 12,000원` · `월 통합 할인 한도 확인 · 월 최대 25,000원`(1위 카드가 바뀌면 금액·문구도 바뀜)
   - **결과 하단**: `영수증 결과 한 장 저장(PNG)` 버튼(1080×1520 영수증 카드 이미지로 내려받기)
3. **푸터** — `출처·근거 보기`(모달 · 내부 검증 숫자 없음) · `이 소비 링크 복사`(옆에 `주소엔 내 소비 금액만 담겨요`) · 측정 주·출처·면책 1줄 · **카드별 8·질문별 8·카테고리 1 페이지 링크는 접었다 펼치는 목록**(첫 HTML에 링크 그대로 유지)
4. **모바일 하단 스티키 바** — `IntersectionObserver`로 **결과 섹션(내 소비 판정서/Hero)이 보이면 자동 숨김**, 위쪽 입력 구간만 보일 때(짧은 화면 등)만 노출. 한 화면에 도장 2개·결과 가림 0

### 내 소비 저장·공유

- 입력한 소비·전월실적은 브라우저 `localStorage`(`fcc.spend.v1`, `fcc.performance.v1`)에만 저장됩니다. 서버로 보내지 않습니다.
- 입력을 바꾸면 주소창이 `?spend=30000,40000,60000,70000,50000,100000,0,30000,170000&perf=yes`(항목 순서 고정)로 자동 갱신되어 **그 주소를 북마크·공유하면 다른 기기에서도 같은 소비로 계산**됩니다. `이 소비 링크 복사` 버튼은 그 주소를 클립보드에 넣습니다. **첫 방문 기본 주소는 파라미터 없이** 스타터 프리셋으로 즉시 렌더됩니다.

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
| GenRank.com 연결 | Hero 카드명·보조 비교·원장 8행·원장 헤더·질문 줄·상단/하단 출처·근거 표·하위 페이지 모두 `/e/{slug}`·`/q/{slug}`·`/c/{key}` 링크 + 데이터 옆 측정 주(`GenRank 2026-52 종합 N위`) |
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
| `https://www.genrank.com/api/v2/questions/{slug}/results?language=ko` × 8 | 질문별 4주 언급 상위 10 (`credit-cards-offer-rewards-ko`, `financial-creditcards-best-general`, `financial-creditcards-best-general-2` ~ `-7`) |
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

---

## 검증 (Playwright, 423/423 통과)

```
LD_LIBRARY_PATH=/workspace/libs/usr/lib/x86_64-linux-gnu:/workspace/tools/lo/sysroot/usr/lib/x86_64-linux-gnu \
  python3 scripts/verify_ui.py --out data/ui-verification.txt
# 라이브 검증
  python3 scripts/verify_ui.py --url https://jinrov41-spec.github.io/first-card-calc/ --out data/ui-verification.txt
```

- 결과 리포트: `data/ui-verification.txt` (**423/423 PASS**, 라이브) · `data/ui-verification-local.txt` (423/423 로컬) · 뷰포트 **390×844(모바일)** · **1280×800(데스크톱)**
- 스크린샷: `data/ui-mobile-390.png` · `data/ui-mobile-390-ledger.png` · `data/ui-desktop-1280.png` · `data/ui-receipt-sample.png`(PNG 저장 샘플)
- 검증 범위: 정적 HTML 메타(og·twitter·canonical·og:image 1200×630) · 외부 리뷰 5건 잔재 0 · non-JS 크롤러 뷰 · 스냅샷 SHA-256 · 독립 파이썬 재계산(프리셋 6종×8장=48 + 커스텀 1종 + 공유 URL 1종) · Hero 위계 · **판정서 핵심 1줄(손해액·공식 인용 10.2% 동적 갱신, AI 1위=내 1위면 '같아요 · 손해 0원')** · **발급 전 체크리스트 3줄(1위 카드 기준 동적 · 클릭 체크 표시 · 1위 변경 시 갱신)** · **원장 8행 'GenRank ↗' 링크 칩(터치 44px)** · 입력 Affordance(음영·2px 밑줄·연필 9개·포커스 링·최소 너비 72px) · 스티키 숨김/노출(390×844·DPR2·390×500) · 프리셋 그리드 비잘림(모바일·데스크톱) · 동적 축(전부 플러스 mode-pos 100% / 음수 mode-both) + 동적 설명 문구 일치 · 잘림 0·카드명 높이 균일·배지 행당 1개·빈 배지 칸 0·사람 한마디 · 통계 `·` 구분자 · 문단 인라인 링크 줄 간격·푸터 뒤 여백 · 한도 도달 이유 1줄(Hero·원장 헤더·카드별) · 정렬 토글 · 하이라이트 펄스 · PNG 저장(1080×1520) · 약관 기준일·신뢰 한 줄 · 내부 검증 숫자 비노출 · GenRank 링크 18+ · 모달 inert/스크롤 잠금/초점/ESC · 영수증 줄표·톱니·세로접힘(alpha ≤ 0.02·본문 뒤)·펀치홀·도장 · 상태 UI 5종 · 모바일/데스크톱 접근성(대비 4.5:1·13px·터치 44px·오버플로 0) · 첫 로드 깜빡임 0 · 아코디언 상태 유지·막대 재애니메이션 0·커서 보존 · reduced-motion · localStorage · 공유 URL·링크 복사 · 하위 17페이지 200·메타(og:image:alt 포함)·내용·링크 · sitemap 18 URL · robots.txt
- 콘솔·페이지 오류 0

---

## 60초 시연 시나리오 (모바일 화면 녹화)

| 초 | 화면/동작 | 보여 줄 것 |
|---:|---|---|
| 0–8 | 첫 화면 → 기본 프리셋 ‘사회초년생 · 첫 월급 55만’ | 영수증 줄표 9행(음영·밑줄·연필)·합계 550,000원·**내 소비 1위 NH 올바른 FLEX +290,000원**·GenRank 1위 Mr.Life +189,000원 `이득` 도장·`AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식`·약관 기준일 |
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
- **데이터·수치**: 카드 혜택 규칙(`data/card-rules.json`)의 연회비·전월실적·한도·할인율·제외 항목과 공식 URL은 카드사 공식 상품 페이지에서 직접 대조해 입력했고, 계산 결과는 `scripts/verify_ui.py`가 파이썬으로 독립 재구현해 화면 값과 48개 조합 + 커스텀 1종 + 공유 URL 1종을 비교합니다(423/423 통과).
- **GenRank 데이터**: `scripts/fetch_genrank.py`가 GenRank API v2 응답을 그대로 저장한 스냅샷만 사용하며, 화면의 후보·순위·점수·4주 언급·인용 출처·질문별 언급은 모두 이 스냅샷에서 나옵니다. AI가 임의로 순위를 만들지 않습니다.
- **이미지**: `scripts/make_og.py`가 같은 디자인의 `og.png`(1200×630)를 Playwright로 렌더합니다. 그 외 이미지 생성 도구는 사용하지 않습니다(그래픽은 인라인 SVG·CSS).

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
python3 scripts/build_pages.py      # 카드·질문·카테고리 17페이지 + sitemap + robots
python3 scripts/bake_static.py      # 사회초년생 프리셋 결과를 index.html에 구움 (Playwright 필요)
python3 scripts/verify_ui.py --out data/ui-verification.txt

# 공유 그림 재생성 (디자인 바뀔 때만)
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
├── calc.js                    # 순수 계산 함수(한도·구간·전월실적·제외 항목, lines에 기준·율·가정 포함)
├── app.js                     # 줄표 입력·Hero·보조 비교·0원 막대·근거(1줄)·원장·모달·상태 UI·공유 URL·모션
├── og.png                     # 공유 그림 1200×630
├── robots.txt / sitemap.xml   # 크롤링 허용 + 18 URL
├── cards/<slug>/index.html    # 카드별 정적 페이지 8개 (순위·점수·언급·혜택·프리셋 계산 결과)
├── questions/<slug>/index.html# 질문별 정적 페이지 8개 (질문 원문·상위 10개·링크)
├── categories/<key>/index.html# 카테고리 종합 순위 페이지 1개
├── data/
│   ├── week-latest.js / .json # GenRank 2026-52 스냅샷
│   ├── week-2026-12-20.js/.json
│   ├── raw/2026-12-20.json    # API 응답 원시본(키 없음)
│   ├── card-rules.json / .js  # 카드 혜택 규칙 8장 + 프리셋 + 가정
│   ├── ui-verification.txt    # Playwright 검증 리포트 (라이브 423/423)
│   ├── ui-verification-local.txt # 로컬 423/423
│   └── ui-desktop-1280.png · ui-mobile-390.png · ui-mobile-390-ledger.png · ui-receipt-sample.png
├── scripts/
│   ├── fetch_genrank.py       # GenRank API v2 주간 스냅샷 수집
│   ├── sync_rules_js.py       # card-rules.json → card-rules.js
│   ├── build_pages.py         # 카드/질문/카테고리 17페이지 + sitemap.xml + robots.txt
│   ├── bake_static.py         # 사회초년생 결과를 index.html에 굽기
│   ├── make_og.py             # og.png 1200×630 생성
│   └── verify_ui.py           # Playwright + 독립 재계산 + 디자인·접근성·모션·SEO 검증
└── .github/workflows/refresh.yml
```

---

## 데이터 라이선스·면책

- GenRank.com Data: published rankings, scores and API responses — 출처로 **GenRank.com**을 표시하며, 가공·재가중한 데이터를 GenRank.com의 결과인 것처럼 제시하지 않습니다. GenRank.com이 어떤 카드도 보증하지 않습니다.
- 본 서비스는 특정 카드사를 비하하지 않고 공개된 수치·조건만 비교합니다. 카드 혜택은 카드사 사정으로 바뀔 수 있습니다.
- **금융 조언이 아니며 광고가 아닙니다.** 신청 전 카드사 공식 상품설명서·약관을 확인하세요.
