#!/usr/bin/env python3
"""첫 카드 손익계산서 — GenRank.com API v2 주간 스냅샷 수집기.

하는 일
-------
GenRank.com 공개 API v2(한국어 인덱스)의 '신용카드(services-financial-creditcards)'
카테고리만 고정된 횟수만큼 호출해, 화면에 인라인으로 싣는 주간 스냅샷을 만든다.

    data/week-{week_start}.json   (측정 주 에디션)
    data/week-latest.json         (같은 스냅샷 — 백그라운드 새로고침용)
    data/week-{week_start}.js     (window.__FIRST_CARD_SNAPSHOT__ = ...)
    data/week-latest.js           (같은 스냅샷 — 동기 로드로 0ms 첫 화면)
    data/raw/{week_start}.json    (API 응답 원시본; 키는 저장하지 않음)

지키는 규칙
-----------
* GET 요청만 https://www.genrank.com/api/v2 로 보낸다(페이지 스크래핑 없음).
* API 키는 환경변수 GENRANK_API_KEY 에서만 읽고 저장·출력·해시하지 않는다.
* 요청 간격 기본 2.2초(분당 30회 한도 아래)로 보내고, 429/503 은 Retry-After 만큼 기다렸다
  다시 보낸다. 핵심 호출이 실패하면 이전 스냅샷 파일을 건드리지 않고 비정상 종료한다.
* API 응답의 출처·측정 주를 그대로 보존한다(가공·재가중 없음).
* 주간 갱신 조건(latest week check): 새 스냅샷의 week.week_start 와 본문(fetched_at·quota·integrity
  제외)이 커밋된 data/week-latest.json 과 같으면 파일을 쓰지 않고 "no change" 로 끝낸다 →
  refresh.yml 의 `git diff --cached --quiet` 가 비어 커밋·푸시하지 않는다.

사용
----
    GENRANK_API_KEY=... python3 scripts/fetch_genrank.py --out-dir data
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_BASE = "https://www.genrank.com/api/v2"
USER_AGENT = "first-card-calc/1.0 (GenRank contest 2027; https://github.com/jinrov41-spec/first-card-calc)"
KST = dt.timezone(dt.timedelta(hours=9))
CATEGORY_KEY = "services-financial-creditcards"

# 화면에서 계산기로 다루는 카드(공식 페이지에서 수기 검증한 카드와 1:1).
# GenRank 엔티티 이름과 정확히 같을 때만 '언급'으로 센다.
TRACKED_CARDS = [
    {"id": "shinhan-mr-life", "name": "신한카드 Mr.Life"},
    {"id": "shinhan-deep-oil", "name": "신한카드 Deep Oil"},
    {"id": "samsung-mileage-platinum", "name": "삼성카드 & MILEAGE PLATINUM (스카이패스)"},
    {"id": "hana-travelog", "name": "하나 트래블로그"},
    {"id": "hyundai-zero-ed3-discount", "name": "현대카드 ZERO Edition3 (할인형)"},
    {"id": "shinhan-sol-travel-check", "name": "신한 SOL트래블 체크"},
    {"id": "woori-jeongseok2-super", "name": "우리 카드의정석 2 SUPER"},
    {"id": "nh-bareun-flex", "name": "NH 올바른 FLEX"},
]

# 카드사 공식 도메인(추천 근거가 '카드사 공식 자료'인지 가려낼 때만 쓴다).
ISSUER_OFFICIAL_DOMAINS = {
    "shinhancard.com",
    "card.kbcard.com",
    "bccard.com",
    "samsungcard.com",
    "hyundaicard.com",
    "hanacard.co.kr",
    "wooricard.com",
    "card.nonghyup.com",
    "americanexpress.com",
    "kbanknow.com",
}


class ApiError(RuntimeError):
    """재시도 뒤에도 GenRank API 호출이 실패했다."""


class GenRankClient:
    def __init__(self, key: str, min_interval: float = 2.2, max_attempts: int = 4):
        if not key:
            raise ValueError("GENRANK_API_KEY 가 비어 있습니다")
        self._key = key
        self._min_interval = max(0.5, float(min_interval))
        self._max_attempts = max(1, int(max_attempts))
        self._last_call = 0.0
        self.requests = 0
        self.quota = {}
        self.captures: dict[str, dict] = {}

    def _pace(self) -> None:
        wait = self._last_call + self._min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    def get(self, path: str, **params):
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{API_BASE}/{path.lstrip('/')}" + (f"?{query}" if query else "")
        last_err = None
        for attempt in range(1, self._max_attempts + 1):
            self._pace()
            req = urllib.request.Request(url, headers={
                "Authorization": f"Bearer {self._key}",
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            })
            try:
                with urllib.request.urlopen(req, timeout=45) as res:
                    body = res.read()
                    self._last_call = time.monotonic()
                    self.requests += 1
                    for hk, qk in (("X-RateLimit-Remaining", "rate_remaining"),
                                   ("X-Quota-Remaining", "day_remaining"),
                                   ("X-Quota-Limit", "day_limit"),
                                   ("X-Quota-Month-Remaining", "month_remaining"),
                                   ("X-Quota-Month-Limit", "month_limit")):
                        if res.headers.get(hk) is not None:
                            self.quota[qk] = res.headers.get(hk)
                    data = json.loads(body.decode("utf-8"))
                    self.captures[path + ("?" + query if query else "")] = data
                    return data
            except urllib.error.HTTPError as err:
                self._last_call = time.monotonic()
                self.requests += 1
                body = err.read().decode("utf-8", "replace")
                last_err = ApiError(f"HTTP {err.code} {path}: {body[:300]}")
                if err.code in (429, 503) and attempt < self._max_attempts:
                    retry_after = err.headers.get("Retry-After")
                    try:
                        wait = int(float(retry_after)) if retry_after else 5 * attempt
                    except ValueError:
                        wait = 5 * attempt
                    time.sleep(min(90, max(2, wait)) + 1)
                    continue
                raise last_err from err
            except urllib.error.URLError as err:
                self._last_call = time.monotonic()
                self.requests += 1
                last_err = ApiError(f"network error {path}: {err}")
                if attempt < self._max_attempts:
                    time.sleep(3 * attempt)
                    continue
                raise last_err from err
        raise last_err or ApiError("unknown")


def week_label(week_start: str) -> str:
    """GenRank 주차 표기: 연도-주차 (예: 2026-12-20 → 2026-52).

    해의 1월 1일이나 그 이전에 오는 일요일을 1주차로 센다(2026년은 2025-12-28 이 1주차 시작).
    """
    d = dt.date.fromisoformat(week_start)
    jan1 = dt.date(d.year, 1, 1)
    # 1월 1일 또는 그 이전의 일요일
    days_back = (jan1.weekday() + 1) % 7  # Monday=0 → Sunday=6 → 1월 1일이 일요일이면 0
    base_sunday = jan1 - dt.timedelta(days=days_back)
    if d < base_sunday:
        base_sunday -= dt.timedelta(days=7)
    week_no = ((d - base_sunday).days // 7) + 1
    return f"{d.year}-{week_no:02d}"


def classify_domain(domain: str, source_type: str | None) -> str:
    d = (domain or "").lower()
    if d in ISSUER_OFFICIAL_DOMAINS or any(d.endswith("." + x) for x in ISSUER_OFFICIAL_DOMAINS):
        return "official"
    if (source_type or "") in ("portal", "social", "community"):
        return "portal_community"
    return "comparison"


def aggregate_question(question_obj: dict, result: dict) -> dict:
    """질문 1개: 4주 셀(모델×주)과 이번 주 응답에서 엔티티별 언급을 집계."""
    names = {e["id"]: e["name"] for e in result.get("entities", [])}
    mentions: dict[str, int] = {}
    models: dict[str, set] = {}
    for cell in (result.get("cells_4w") or {}).get("cells", []):
        m = int(cell.get("mentions") or 0)
        if m <= 0:
            continue
        eid = cell.get("entity_id")
        if not eid:
            continue
        mentions[eid] = mentions.get(eid, 0) + m
        models.setdefault(eid, set()).add(cell.get("model_id"))
    first_places: dict[str, int] = {}
    answer_hits: dict[str, int] = {}
    for resp in result.get("responses", []):
        for ent in resp.get("entities") or []:
            nm = ent.get("name")
            if nm:
                answer_hits[nm] = answer_hits.get(nm, 0) + 1
                if ent.get("rank") == 1:
                    first_places[nm] = first_places.get(nm, 0) + 1
    top = []
    for eid, m in sorted(mentions.items(), key=lambda kv: (-kv[1], -len(models.get(kv[0], ())), names.get(kv[0], "")))[:10]:
        nm = names.get(eid, eid)
        top.append({
            "name": nm,
            "mentions_4w": m,
            "models": len(models.get(eid, ())),
            "first_place": first_places.get(nm, 0),
        })
    return {
        "slug": question_obj.get("slug"),
        "text": question_obj.get("text"),
        "intent": question_obj.get("intent"),
        "weeks_measured": question_obj.get("weeks_measured"),
        "week_start": result.get("week_start"),
        "answers_measured": len(result.get("responses", [])),
        "top": top,
    }


def first_choices(questions: list[dict], question_results: dict) -> dict | None:
    """‘사회초년생 첫 신용카드’ 질문에서 AI 6곳이 각각 1순위로 부른 카드를 응답 원문에서 그대로 뽑는다.

    화면의 ‘AI 6곳의 1순위가 몇 갈래’ 발견은 이 값만 쓴다(지어낸 이름 0).
    """
    q = next((x for x in questions if "사회초년생" in (x.get("text") or "")), None)
    if not q:
        return None
    res = question_results.get(q["slug"]) or {}
    model_names = {m["model_id"]: m.get("name") for m in res.get("models", [])}
    by_model = {r.get("model_id"): r for r in res.get("responses", [])}
    surfaces = []
    for m in res.get("models", []):
        resp = by_model.get(m["model_id"]) or {}
        ents = resp.get("entities") or []
        rank1 = next((e for e in ents if e.get("rank") == 1), None)
        ranks = [e.get("rank") for e in ents if isinstance(e.get("rank"), int)]
        surfaces.append({
            "model_id": m["model_id"],
            "name": m.get("name") or model_names.get(m["model_id"], m["model_id"]),
            "first": rank1.get("name") if rank1 else None,
            "first_slug": rank1.get("slug") if rank1 else None,
            "top_rank": min(ranks) if ranks else None,
            "top_name": ents[ranks.index(min(ranks))].get("name") if ranks else None,
            "entities": len(ents),
        })
    distinct = []
    for s in surfaces:
        if s["first"] and s["first"] not in distinct:
            distinct.append(s["first"])
    return {
        "question": q.get("text"),
        "slug": q.get("slug"),
        "surfaces": surfaces,
        "distinct_first": distinct,
    }


def build_snapshot(client: GenRankClient) -> dict:
    generated_at = dt.datetime.now(KST).isoformat(timespec="seconds")

    # 1) 카테고리 (q=신용카드 로 키 재확인 + 상세)
    found = client.get("categories", language="ko", q="신용카드", limit=10)
    cat_key = CATEGORY_KEY
    for c in found.get("categories", []):
        if c.get("key") == CATEGORY_KEY or c.get("name_ko") == "신용카드":
            cat_key = c["key"]
            break
    category = client.get("categories/" + cat_key, language="ko")

    # 2) 질문 목록 + 질문별 결과(활성 질문만, 최대 8개)
    qres = client.get(f"categories/{cat_key}/questions", language="ko", limit=100)
    questions = [q for q in qres.get("questions", []) if q.get("status") == "active"]
    questions.sort(key=lambda q: (-(q.get("rank") or {}).get("score", 0) or 0))
    question_results = {}
    for q in questions[:8]:
        question_results[q["slug"]] = client.get(f"questions/{q['slug']}/results", language="ko")

    # 3) 순위(상위 100) · 전체 순위 수 확인용 2페이지
    rankings_resp = client.get(f"categories/{cat_key}/rankings", language="ko", limit=100, offset=0)
    all_rankings = list(rankings_resp.get("rankings", []))
    total_brands = int(rankings_resp.get("total") or 0)
    if total_brands > 100:
        page2 = client.get(f"categories/{cat_key}/rankings", language="ko", limit=100, offset=100)
        all_rankings.extend(page2.get("rankings", []))

    # 4) 매트릭스 · 인용 출처 · 8주 히스토리 · 실행 상태
    matrix = client.get(f"categories/{cat_key}/matrix", language="ko", limit=15)
    citations = client.get(f"categories/{cat_key}/citations", language="ko", limit=50, urls=2)
    history = client.get(f"categories/{cat_key}/history", language="ko", weeks=8, top=25)
    runs = client.get("runs", language="ko", weeks=4)

    week_start = rankings_resp.get("week_start")
    previous_week = rankings_resp.get("previous_week")

    # ---- 순위 요약(상위 25 + 이동 폭)
    rankings_top = []
    for r in rankings_resp.get("rankings", [])[:25]:
        prev = r.get("previous_rank")
        delta = (prev - r["rank"]) if isinstance(prev, int) else None
        rankings_top.append({
            "rank": r["rank"], "id": r["id"], "slug": r["slug"], "name": r["name"],
            "score": round(float(r["score"]), 4), "previous_rank": prev, "delta": delta,
        })
    movers = []
    for r in rankings_resp.get("rankings", [])[:20]:
        prev = r.get("previous_rank")
        if isinstance(prev, int) and prev != r["rank"]:
            movers.append({
                "name": r["name"], "rank": r["rank"], "previous_rank": prev,
                "delta": prev - r["rank"],
            })
    movers.sort(key=lambda m: (-abs(m["delta"]), m["rank"]))

    # ---- 추적 카드의 종합 순위
    by_name = {r["name"]: r for r in all_rankings}
    tracked_overall = {}
    for t in TRACKED_CARDS:
        r = by_name.get(t["name"])
        if r:
            prev = r.get("previous_rank")
            tracked_overall[t["id"]] = {
                "rank": r["rank"], "score": round(float(r["score"]), 4),
                "previous_rank": prev, "slug": r["slug"], "id": r["id"],
                "delta": (prev - r["rank"]) if isinstance(prev, int) else None,
            }
        else:
            tracked_overall[t["id"]] = None

    # ---- 매트릭스(상위 15) : 6개 표면별 언급/시도
    surfaces = [{"model_id": s["model_id"], "name": s["name"], "weight": s.get("weight")} for s in matrix.get("surfaces", [])]
    matrix_rows = []
    for row in matrix.get("rows", []):
        matrix_rows.append({
            "id": row.get("id"), "slug": row.get("slug"), "name": row.get("name"), "rank": row.get("rank"),
            "total": row.get("total"),
            "cells": [{"model_id": c.get("model_id"), "mentions": c.get("mentions"), "trials": c.get("trials")} for c in row.get("cells", [])],
        })

    # ---- 인용 출처: 도메인별 건수 + 성향(공식/비교/포털·블로그) 분류
    domains = []
    mix = {"official": 0, "comparison": 0, "portal_community": 0}
    for d in citations.get("domains", []):
        grp = classify_domain(d.get("domain"), d.get("type"))
        dom = {
            "domain": d.get("domain"), "type": d.get("type"), "group": grp,
            "responses": d.get("responses"), "questions": d.get("questions"), "models": d.get("models"),
            "urls": [{"url": u.get("url"), "title": u.get("title"), "responses": u.get("responses")} for u in (d.get("urls") or [])[:2]],
        }
        domains.append(dom)
        mix[grp] += int(d.get("responses") or 0)
    citation_total = sum(mix.values())

    # ---- 질문별 집계
    questions_out = []
    for q in questions[:8]:
        res = question_results[q["slug"]]
        questions_out.append(aggregate_question(q, res))
    q_slug_by_text = {q["text"]: q["slug"] for q in questions}

    # ---- 추적 카드별 근거: 8개 활성 질문 × 6개 AI = 48개 이번 주 답변 기준
    q_text_to_slug = {q["slug"]: q["text"] for q in questions}
    evidence = {}
    for t in TRACKED_CARDS:
        mention_answers = 0
        cited_domains: dict[str, int] = {}
        citation_groups = {"official": 0, "comparison": 0, "portal_community": 0}
        cited_total = 0
        per_question_hits = {}
        for slug, res in question_results.items():
            hits = 0
            for resp in res.get("responses", []):
                names = [e.get("name") for e in (resp.get("entities") or [])]
                if t["name"] not in names:
                    continue
                mention_answers += 1
                hits += 1
                for c in resp.get("citations") or []:
                    dom = c.get("domain")
                    if not dom:
                        continue
                    cited_total += 1
                    cited_domains[dom] = cited_domains.get(dom, 0) + 1
                    citation_groups[classify_domain(dom, c.get("type"))] += 1
            if hits:
                per_question_hits[q_text_to_slug.get(slug, slug)] = hits
        mrow = next((row for row in matrix_rows if row["name"] == t["name"]), None)
        evidence[t["id"]] = {
            "name": t["name"],
            "answers_measured": sum(len(r.get("responses", [])) for r in question_results.values()),
            "answers_mentioning": mention_answers,
            "cited_total": cited_total,
            "citation_groups": citation_groups,
            "top_domains": [{"domain": k, "count": v} for k, v in sorted(cited_domains.items(), key=lambda kv: (-kv[1], kv[0]))[:6]],
            "per_question_hits": per_question_hits,
            "matrix": ({"rank": mrow["rank"], "total": mrow["total"], "cells": mrow["cells"]} if mrow else None),
        }

    # ---- 히스토리(상위 25, 8주) : 순위·점수 — 기본 카드 NH 올바른 FLEX(24위)도 8주 추이 포함
    h_weeks = [w["week_start"] for w in history.get("weeks", [])]
    name_by_id = {e["id"]: e["name"] for e in history.get("entities", [])}
    series_map: dict[str, dict[str, dict]] = {}
    for p in history.get("points", []):
        nm = name_by_id.get(p.get("entity_id"))
        if not nm:
            continue
        series_map.setdefault(nm, {})[p["week_start"]] = {"rank": p.get("rank"), "score": round(float(p.get("score") or 0), 4)}
    history_out = {
        "weeks": h_weeks,
        "entities": [
            {"name": e["name"], "current_rank": e.get("current_rank")} for e in history.get("entities", [])
        ],
        "series": [
            {"name": nm, "points": [{"week_start": w, **(series_map[nm].get(w) or {})} for w in h_weeks]}
            for nm in [e["name"] for e in history.get("entities", [])]
        ],
    }

    runs_out = [
        {"week_start": r.get("week_start"), "status": r.get("status"), "questions_total": r.get("questions_total"),
         "questions_completed": r.get("questions_completed"), "completed_at": r.get("completed_at")}
        for r in runs.get("runs", [])
    ]
    first_choices_out = first_choices(questions[:8], question_results)

    snapshot = {
        "schema": "first-card-calc/snapshot@1",
        "source": "GenRank.com",
        "attribution": "Source: GenRank.com",
        "fetched_at": generated_at,
        "api_base": API_BASE,
        "week": {
            "week_start": week_start,
            "week_label": week_label(week_start) if week_start else None,
            "previous_week": previous_week,
            "methodology_version": rankings_resp.get("methodology_version"),
            "generated_at": (rankings_resp.get("meta") or {}).get("generated_at"),
        },
        "category": {
            "key": cat_key,
            "name": (category.get("category") or {}).get("name_ko") or "신용카드",
            "brands": (category.get("category") or {}).get("brands"),
            "questions": (category.get("category") or {}).get("questions"),
            "weeks_measured": (category.get("rollup") or {}).get("weeks_measured"),
        },
        "rankings_top": rankings_top,
        "rankings_total": total_brands,
        "movers": movers[:6],
        "tracked_overall": tracked_overall,
        "matrix": {"window": matrix.get("window"), "surfaces": surfaces, "rows": matrix_rows},
        "citations": {
            "week_start": citations.get("week_start"),
            "weeks": citations.get("weeks", [])[:6],
            "answers": citations.get("answers", []),
            "types": [{"type": t.get("type"), "responses": sum(int(b.get("responses") or 0) for b in t.get("by_model", []))} for t in citations.get("types", [])],
            "domains": domains,
            "source_mix": {
                "total_domain_responses": citation_total,
                **mix,
                "official_share_pct": round(mix["official"] / citation_total * 100, 1) if citation_total else None,
                "non_official_share_pct": round((citation_total - mix["official"]) / citation_total * 100, 1) if citation_total else None,
            },
        },
        "questions": questions_out,
        "first_choices": first_choices_out,
        "evidence": evidence,
        "history": history_out,
        "runs": runs_out,
        "quota": {
            "requests": client.requests,
            "day_remaining": client.quota.get("day_remaining"),
            "month_remaining": client.quota.get("month_remaining"),
        },
    }
    return snapshot


def write_outputs(snapshot: dict, out_dir: Path, raw_captures: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    week_start = snapshot["week"]["week_start"] or "latest"
    payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    snapshot["integrity"] = {"sha256": digest}
    payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))

    def atomic_write(path: Path, text: str) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)

    js = "window.__FIRST_CARD_SNAPSHOT__ = " + payload + ";\n"
    atomic_write(out_dir / f"week-{week_start}.json", payload)
    atomic_write(out_dir / f"week-{week_start}.js", js)
    atomic_write(out_dir / "week-latest.json", payload)
    atomic_write(out_dir / "week-latest.js", js)

    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    atomic_write(raw_dir / f"{week_start}.json", json.dumps(raw_captures, ensure_ascii=False, separators=(",", ":")))

    # 정적 HTML 의 측정 주 문구도 함께 최신화(크롤러가 JS 없이도 읽도록).
    index = out_dir.parent / "index.html"
    if index.exists():
        html = index.read_text(encoding="utf-8")
        label = snapshot["week"]["week_label"]
        ws = snapshot["week"]["week_start"]
        new_text = f"측정 주 {label} ({ws}) · 출처: GenRank.com"
        html2 = re.sub(r'(<span id="issue-week">)(.*?)(</span>)', lambda m: m.group(1) + new_text + m.group(3), html)
        if html2 != html:
            atomic_write(index, html2)


VOLATILE_KEYS = ("fetched_at", "quota", "integrity")


def core_snapshot(snapshot: dict) -> dict:
    """측정 주 비교용 — 실행마다 바뀌는 시각·쿼터·해시만 뺀 스냅샷 본문."""
    return {k: v for k, v in snapshot.items() if k not in VOLATILE_KEYS}


def is_same_measurement(prev: dict, new: dict) -> bool:
    """새 스냅샷의 week.week_start 와 본문이 커밋된 data/week-latest.json 과 같으면 True (갱신 조건)."""
    return core_snapshot(prev) == core_snapshot(new)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="GenRank 신용카드 카테고리 주간 스냅샷 수집")
    ap.add_argument("--out-dir", default="data", help="출력 디렉터리 (기본: data)")
    ap.add_argument("--min-interval", type=float, default=2.2, help="요청 최소 간격(초), 기본 2.2")
    args = ap.parse_args(argv)

    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        print("error: 환경변수 GENRANK_API_KEY 가 필요합니다 (저장소에는 저장하지 않습니다).", file=sys.stderr)
        return 2
    client = GenRankClient(key, min_interval=args.min_interval)
    try:
        snapshot = build_snapshot(client)
    except ApiError as err:
        print(f"error: GenRank 호출 실패 — 이전 스냅샷은 그대로 둡니다.\n  {err}", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir)
    prev_path = out_dir / "week-latest.json"
    if prev_path.exists():
        try:
            prev = json.loads(prev_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prev = None
        if prev and is_same_measurement(prev, snapshot):
            print(
                "no change: latest week",
                f"{snapshot['week']['week_label']} ({snapshot['week']['week_start']})",
                "== committed snapshot — 최신 측정 주가 그대로라 파일을 쓰지 않습니다(커밋 없음).",
            )
            return 0
    write_outputs(snapshot, out_dir, client.captures)
    print(
        "snapshot written:",
        f"week {snapshot['week']['week_label']} ({snapshot['week']['week_start']}),",
        f"{snapshot['rankings_total']} brands,",
        f"{len(snapshot['questions'])} questions,",
        f"{len(snapshot['citations']['domains'])} citation domains,",
        f"requests {snapshot['quota']['requests']},",
        f"day quota left {snapshot['quota']['day_remaining']},",
        f"sha256 {snapshot['integrity']['sha256'][:16]}…",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
