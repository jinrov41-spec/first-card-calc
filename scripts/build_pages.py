#!/usr/bin/env python3
"""개별 정적 HTML 페이지(브랜드 8 · 질문 8 · 카테고리 1) + sitemap.xml + robots.txt 를 만든다.

GenRank 스냅샷(data/week-latest.json)과 카드 규칙(data/card-rules.json)만으로
검색엔진·AI 검색이 인용할 수 있는 실제 내용(순위·점수·언급·계산 결과)이 담긴
정적 페이지를 생성한다. 외부 요청·로그인·비용 없음.

    python3 scripts/build_pages.py
"""
from __future__ import annotations

import html
import json
import math
import pathlib
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://jinrov41-spec.github.io/first-card-calc/"
GENRANK = "https://www.genrank.com/ko-kr"


def q(slug: str) -> str:
    return urllib.parse.quote(slug, safe="")


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# ── 독립 재계산 (calc.js와 같은 규칙) ──────────────────────────────
def js_round(x: float) -> int:
    return int(math.floor(float(x) + 0.5))


def sum_cat(spend: dict, cats: list[str]) -> float:
    return float(sum(float(spend.get(c, 0) or 0) for c in cats))


def tier_cap(tiers, eligible: float):
    if not tiers:
        return None
    for t in tiers:
        mx = t.get("max")
        if eligible >= t["min"] and (mx is None or eligible <= mx):
            return float(t["cap"])
    return 0.0


def compute_card(card: dict, spend: dict, mode: str, assumptions: dict) -> dict:
    perf = card.get("performance", {})
    threshold = float(perf.get("threshold", 0) or 0)
    excluded = perf.get("excluded_categories", [])
    total = float(sum(float(v or 0) for v in spend.values()))
    excluded_spend = sum_cat(spend, excluded)
    eligible = total - excluded_spend
    enough = threshold == 0 or eligible >= threshold
    if threshold == 0:
        months = 12
    elif not enough:
        months = 0
    elif mode == "no":
        months = 0
    elif mode == "half":
        months = 6
    else:
        months = 12
    met = True if threshold == 0 else (enough and mode != "no")
    monthly = 0
    for group in card.get("groups", []):
        raw = 0.0
        for rule in group.get("rules", []):
            base = sum_cat(spend, rule.get("categories", []))
            share = float(rule.get("assumed_share", 1))
            kind = rule.get("kind", "percent")
            if kind == "per_liter":
                price = float(rule.get("assumed_price_per_liter") or assumptions.get("fuel_price_per_liter", 1700))
                amount = (base * share) / price * float(rule.get("won_per_liter", 0))
            elif kind == "tiered_benefit":
                fr, fc, tr = float(rule["first_rate"]), float(rule["first_cap"]), float(rule["then_rate"])
                cap_at = fc / fr if fr else 0.0
                amount = min(base * fr, fc) + max(0.0, base - cap_at) * tr
            else:
                amount = base * float(rule.get("rate", 0)) * share
            rc = rule.get("monthly_cap")
            if rc is not None:
                amount = min(amount, float(rc))
            raw += amount
        cap = None
        if group.get("cap_tiers"):
            cap = tier_cap(group["cap_tiers"], eligible)
        elif group.get("monthly_cap") is not None:
            cap = float(group["monthly_cap"])
        after = raw if cap is None else min(raw, cap)
        gated = group.get("gated", True) is not False
        paid = (not gated) or met
        monthly += js_round(after) if paid else 0
    monthly = js_round(monthly)
    annual = monthly * months
    fee = int(card.get("annual_fee", 0) or 0)
    return {"id": card["id"], "monthly": monthly, "annual": annual, "fee": fee, "net": annual - fee, "months": months}


def cap_note_line(card: dict, spend: dict, mode: str, assumptions: dict) -> str:
    """추적 카드가 이 프리셋에서 모든 혜택 항목의 월 한도에 꽉 찼으면 그 이유를 한 줄로 돌려준다."""
    perf = card.get("performance", {})
    threshold = float(perf.get("threshold", 0) or 0)
    excluded = perf.get("excluded_categories", [])
    total = float(sum(float(v or 0) for v in spend.values()))
    eligible = total - sum_cat(spend, excluded)
    enough = threshold == 0 or eligible >= threshold
    met = True if threshold == 0 else (enough and mode != "no")
    if not met:
        return ""
    paid = []
    for group in card.get("groups", []):
        raw = 0.0
        for rule in group.get("rules", []):
            base = sum_cat(spend, rule.get("categories", []))
            share = float(rule.get("assumed_share", 1))
            kind = rule.get("kind", "percent")
            if kind == "per_liter":
                price = float(rule.get("assumed_price_per_liter") or assumptions.get("fuel_price_per_liter", 1700))
                amount = (base * share) / price * float(rule.get("won_per_liter", 0))
            elif kind == "tiered_benefit":
                fr, fc, tr = float(rule["first_rate"]), float(rule["first_cap"]), float(rule["then_rate"])
                cap_at = fc / fr if fr else 0.0
                amount = min(base * fr, fc) + max(0.0, base - cap_at) * tr
            else:
                amount = base * float(rule.get("rate", 0)) * share
            rc = rule.get("monthly_cap")
            if rc is not None:
                amount = min(amount, float(rc))
            raw += amount
        cap = None
        if group.get("cap_tiers"):
            cap = tier_cap(group["cap_tiers"], eligible)
        elif group.get("monthly_cap") is not None:
            cap = float(group["monthly_cap"])
        amount = js_round(min(raw, cap)) if cap is not None else js_round(raw)
        paid.append({"amount": amount, "capApplied": cap is not None and raw > cap})
    capped = [p for p in paid if p["capApplied"]]
    if len(paid) >= 2 and len(capped) == len(paid):
        monthly = sum(p["amount"] for p in paid)
        net = monthly * 12 - int(card.get("annual_fee", 0) or 0)
        return f"{len(paid)}개 항목의 월 한도 합 {won(monthly)}에 꽉 차서, 소비가 늘어도 1년 순혜택은 {signed(net)} 그대로예요."
    return ""


def won(n: int) -> str:
    return f"{int(round(n)):,}원"


def signed(n: int) -> str:
    v = int(round(n))
    if v > 0:
        return "+" + f"{v:,}원"
    if v < 0:
        return "−" + f"{abs(v):,}원"
    return "0원"


HEAD_COMMON = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#F4EFE6">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{ogtype}">
<meta property="og:site_name" content="첫 카드 손익계산서">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{title}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{og}">
<meta name="twitter:image:alt" content="{title}">
<style id="critical-css">{critical}</style>
<link rel="stylesheet" href="{up}styles.css">
<link rel="stylesheet" href="{up}subpage.css">
</head>
"""

# HTML만 읽는 심사위원·크롤러도 토큰과 휴대폰 규칙을 볼 수 있게 styles.css의 핵심 규칙을 그대로 인라인한다.
CRITICAL_CSS = (
    ":root{--paper:#F4EFE6;--sheet:#F8F5EE;--ink:#1F1B16;--ink-2:#3B342B;--ink-3:#4C4438;--rule:#D8CFBE;--rule-strong:#8F8370;--stamp:#B3261E;"
    "--input-bg:#ECE5D7;--mono:\"SF Mono\",ui-monospace,Menlo,monospace;--sans:Pretendard,\"Apple SD Gothic Neo\",\"Noto Sans KR\",\"Malgun Gothic\",system-ui,sans-serif}"
    "body{background:var(--paper);color:var(--ink);font-family:var(--sans)}"
    ".num{font-variant-numeric:tabular-nums}"
    "@media (min-width:761px){.doc-body{display:grid;grid-template-columns:372px minmax(0,1fr);gap:28px}.input-panel{position:sticky;top:12px}"
    ".best-net{font-size:40px}.sticky-result{display:none !important}.stamp{width:84px;height:84px;font-size:22px}}"
    "@media (max-width:760px){.receipt-no{display:none}.cell-input{font-size:13px}.wrap{padding-top:0}.sticky-result:not([hidden]){display:flex}}"
    "@media (max-width:380px){.best-net{font-size:28px}.stamp{width:60px;height:60px;font-size:16px}}"
    "@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none !important;transition:none !important}}"
)


def page_shell(*, title, desc, canonical, ogtype, up, og, body):
    head = HEAD_COMMON.format(title=esc(title), desc=esc(desc), canonical=esc(canonical), ogtype=ogtype, base=BASE, up=up, og=esc(og), critical=CRITICAL_CSS)
    return (
        head
        + '<body class="subpage">\n'
        + '<header class="topbar"><div class="topbar-inner"><a class="brand-name" href="'
        + up
        + '">첫 카드 손익계산서</a><span class="topbar-meta"><span class="receipt-no">NO. 2026-52-1220</span>'
        + '<span class="issue-week">2026-52주 · 출처: <a class="genrank-link" href="'
        + esc(f"{GENRANK}/c/{q('services-financial-creditcards')}")
        + '" target="_blank" rel="noopener">GenRank.com</a></span></span></div></header>\n'
        + '<div class="wrap"><div class="tear tear-top" aria-hidden="true"></div>\n'
        + '<main class="sheet sub-sheet">\n'
        + body
        + "\n</main>\n<div class=\"tear tear-bottom\" aria-hidden=\"true\"></div>\n"
        + '<footer class="footer"><p class="footer-line">측정 주 2026-52 (2026-12-20) · 출처: <a class="genrank-link" href="'
        + esc(f"{GENRANK}/c/{q('services-financial-creditcards')}")
        + '" target="_blank" rel="noopener">GenRank.com</a> · AI 추천은 품질·판매 순위가 아니에요 · 금융 조언·광고 아님 · 카드 혜택 기준일 2026-12-21 · 자동 갱신 매주 월 00:15 KST(GitHub Actions)</p></footer>\n'
        + "</div>\n</body>\n</html>\n"
    )


def main() -> int:
    snap = json.loads((ROOT / "data" / "week-latest.json").read_text(encoding="utf-8"))
    rules = json.loads((ROOT / "data" / "card-rules.json").read_text(encoding="utf-8"))
    week = snap["week"]
    label, start = week["week_label"], week["week_start"]
    cat_key = snap["category"]["key"]
    cat_name = snap["category"]["name"]
    cat_url = f"{GENRANK}/c/{q(cat_key)}"
    cards = rules["cards"]
    by_id = {c["id"]: c for c in cards}
    by_name = {c["name"]: c for c in cards}
    tracked = snap["tracked_overall"]
    assumptions = dict(rules["meta"].get("assumptions", {}))
    presets = rules["presets"]
    questions = snap["questions"]
    matrix_rows = {r["name"]: r for r in snap.get("matrix", {}).get("rows", [])}
    surfaces = snap.get("matrix", {}).get("surfaces", [])
    rank_top = {r["name"]: r for r in snap.get("rankings_top", [])}
    fq = next((x for x in questions if "사회초년생" in x["text"]), questions[0])

    # 프리셋별 8장 순위
    preset_results = {}
    for p in presets:
        res = {c["id"]: compute_card(c, p["spend"], p.get("performance", "yes"), assumptions) for c in cards}
        order = sorted(res.values(), key=lambda r: (-r["net"], -r["annual"], tracked.get(r["id"], {}).get("rank", 999)))
        for i, r in enumerate(order):
            r["order"] = i + 1
        preset_results[p["id"]] = res

    urls = [BASE]
    written = []

    def write_page(path: pathlib.Path, html_text: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html_text, encoding="utf-8")
        written.append(str(path.relative_to(ROOT)))

    # ── 브랜드(카드) 페이지 8 ──────────────────────────────────────
    for cid, card in by_id.items():
        tr = tracked.get(cid)
        if not tr or not tr.get("slug"):
            continue
        slug = tr["slug"]
        name = card["name"]
        e_url = f"{GENRANK}/e/{q(slug)}"
        canonical = BASE + "cards/" + q(slug) + "/"
        row = matrix_rows.get(name)
        ev = snap.get("evidence", {}).get(cid)
        starter = preset_results["starter"][cid]
        desc = (
            f"{name}({card.get('issuer','')} {card.get('kind','')}) GenRank {label} {cat_name} 종합 {tr['rank']}위·{float(tr['score']):.1f}점. "
            f"{presets[0]['label']} 프리셋에서 1년 순혜택 {signed(starter['net'])}. 연회비 {won(card.get('annual_fee',0))}·전월실적 {won(card.get('performance',{}).get('threshold',0)) if card.get('performance',{}).get('threshold') else '없음'}. 내 소비로 직접 계산. 출처: GenRank.com"
        )
        title = f"{name} · GenRank {label} {cat_name} 종합 {tr['rank']}위 · 첫 카드 손익계산서"
        stats = [
            ("GenRank 종합 순위", f"{tr['rank']}위"),
            ("종합 점수", f"{float(tr['score']):.1f}점"),
            ("전주 대비", ("▲" if tr.get("delta", 0) > 0 else "▼" if tr.get("delta", 0) < 0 else "변동 없음") + (f" {abs(tr.get('delta', 0))} · {tr.get('previous_rank')}→{tr['rank']}" if tr.get("delta", 0) else "")),
            ("4주 언급", f"{row['total']['mentions']}회 / {row['total']['trials']}답변" if row else "언급 데이터 없음"),
            ("사회초년생 1년 순혜택", signed(starter["net"])),
        ]
        stats_html = "".join(f'<div class="sub-stat"><b>{esc(k)}</b><span class="num">{esc(v)}</span></div>' for k, v in stats)

        model_rows = ""
        if row and row.get("total"):
            for i, s in enumerate(surfaces):
                cell = (row.get("cells") or [])[i] or {}
                model_rows += f'<tr><th scope="row">{esc(s.get("name"))}</th><td class="num">{cell.get("mentions", 0)} / {cell.get("trials", 0)}</td></tr>'

        ev_html = ""
        if ev:
            cg = ev.get("citation_groups", {})
            per_q = ev.get("per_question_hits") or {}
            per_q_txt = " · ".join(f"{esc(k)} {v}회" for k, v in per_q.items()) or "없음"
            ev_html = (
                f'<p>GenRank {label} 측정에서 ‘{esc(name)}’ 관련 이번 주 답변 {ev.get("answers_mentioning")}건(전체 {ev.get("answers_measured")}건)이 인용한 {ev.get("cited_total")}건 중 '
                f'카드사 공식 {cg.get("official",0)}건 · 비교사이트·매체 {cg.get("comparison",0)}건 · 포털·블로그·커뮤니티 {cg.get("portal_community",0)}건. 질문별 등장: {per_q_txt}.</p>'
            )

        groups_html = ""
        for g in card.get("groups", []):
            rule_list = "".join(f'<li>{esc(r.get("label",""))}{" (" + str(round(float(r.get("rate",0))*100,2)).rstrip("0").rstrip(".") + "%)" if r.get("rate") is not None and r.get("kind","percent") == "percent" else ""}</li>' for r in g.get("rules", []))
            groups_html += f'<li><b>{esc(g.get("label",""))}</b><ul class="sub-list">{rule_list}</ul></li>'

        perf = card.get("performance", {})
        threshold = perf.get("threshold", 0) or 0
        preset_rows = ""
        for p in presets:
            r = preset_results[p["id"]][cid]
            cls = ' class="is-tracked"' if p["id"] == "starter" else ""
            preset_rows += (
                f'<tr{cls}><td>{esc(p["label"])}</td><td class="num">{won(r["annual"])}</td><td class="num">{won(r["fee"])}</td>'
                f'<td class="num {"neg" if r["net"] < 0 else "pos"}">{signed(r["net"])}</td><td class="num">{r["order"]}위</td></tr>'
            )

        cap_line = cap_note_line(card, presets[0]["spend"], presets[0].get("performance", "yes"), assumptions)
        cap_html = f'\n  <p class="note">{esc(cap_line)}</p>' if cap_line else ""
        related_q = [x for x in questions if any(t["name"] == name for t in x.get("top", []))]
        rel_html = f'<li><a href="{esc(e_url)}" target="_blank" rel="noopener">GenRank.com에서 {esc(name)} 페이지 보기 ↗</a></li>'
        rel_html += f'<li><a href="{esc(cat_url)}" target="_blank" rel="noopener">GenRank.com {cat_name} 카테고리에서 직접 보기 ↗</a></li>'
        rel_html += f'<li><a href="{BASE}categories/{q(cat_key)}/">GenRank {label} {cat_name} 종합 순위 페이지 (이 사이트)</a></li>'
        seen_q = set()
        for qq in related_q:
            if qq["slug"] in seen_q:
                continue
            seen_q.add(qq["slug"])
            rel_html += f'<li><a href="{BASE}questions/{q(qq["slug"])}/">질문별 페이지: “{esc(qq["text"])}”</a> · <a href="{GENRANK}/q/{q(qq["slug"])}" target="_blank" rel="noopener">GenRank 질문 ↗</a></li>'
        rel_html += f'<li><a href="{BASE}">첫 카드 손익계산서 — 내 소비로 직접 계산하기</a></li>'

        body = f"""
<nav class="crumbs" aria-label="위치"><a href="{BASE}">첫 카드 손익계산서</a> <span aria-hidden="true">›</span> <span>카드별</span></nav>
<p class="sub-kicker">카드별 페이지 · GenRank {label} ({start}) 측정</p>
<h1>{esc(name)}</h1>
<p class="sub-lede">{esc(card.get('issuer',''))} · {esc(card.get('kind',''))} · <a class="genrank-link" href="{esc(e_url)}" target="_blank" rel="noopener">GenRank {label} {cat_name} 종합 {tr['rank']}위 ({float(tr['score']):.1f}점) ↗</a></p>
<div class="sub-stats">{stats_html}</div>
<section>
  <h2>GenRank {label} 측정 내용 (출처: GenRank.com)</h2>
  <p>측정 주 {label} ({start}) · 방법론 v{esc(week.get('methodology_version',''))} · {esc(cat_name)} 카테고리 {snap.get('category',{}).get('brands','')}개 브랜드 중 {tr['rank']}위 · {float(tr['score']):.1f}점{(' · 전주 ' + str(tr.get('previous_rank')) + '위') if tr.get('previous_rank') is not None else ''}.</p>
  {'<table class="sub-table"><caption class="sr-only">GenRank 4주 언급 AI 6곳별</caption><tbody>' + model_rows + '</tbody></table>' if model_rows else ''}
  {ev_html}
</section>
<section>
  <h2>카드 혜택 규칙 (기준일 {esc(rules['meta'].get('basis_date',''))}, 카드사 공식 페이지 확인)</h2>
  <p>연회비 {won(card.get('annual_fee', 0))}{(' · ' + esc(card.get('annual_fee_basis'))) if card.get('annual_fee_basis') else ''} · 전월실적 {won(threshold) if threshold else '조건 없음'}{(' · ' + esc(perf.get('note'))) if perf.get('note') else ''}</p>
  <ul class="sub-list">{groups_html}</ul>
  <p class="sub-note">추정치이며 카드사 공식 약관·상품설명서가 우선합니다.</p>
</section>
<section>
  <h2>프리셋 {len(presets)}종에서 {esc(name)}의 1년 순혜택</h2>
  <table class="sub-table">
    <thead><tr><th>소비 유형</th><th class="num">연간 혜택</th><th class="num">연회비</th><th class="num">1년 순혜택</th><th class="num">8장 중 순위</th></tr></thead>
    <tbody>{preset_rows}</tbody>
  </table>
  <p class="note">‘{esc(presets[0]['label'])}’ 프리셋에서 {esc(name)}의 1년 순혜택은 <b class="num">{signed(starter['net'])}</b>입니다. 다른 소비는 계산기에서 직접 넣어볼 수 있습니다.</p>{cap_html}
  <p><a class="cta" href="{BASE}">내 소비로 직접 계산하기 →</a></p>
</section>
<section>
  <h2>관련 페이지</h2>
  <ul class="sub-links">{rel_html}</ul>
</section>
"""
        card_og = BASE + "og/cards/" + q(slug) + ".png"
        write_page(ROOT / "cards" / slug / "index.html", page_shell(title=title, desc=desc, canonical=canonical, ogtype="article", up="../../", og=card_og, body=body))
        urls.append(canonical)

    # ── 질문 페이지 8 ──────────────────────────────────────────────
    for qq in questions:
        slug = qq["slug"]
        text = qq["text"]
        canonical = BASE + "questions/" + q(slug) + "/"
        top = qq.get("top", [])
        q_url = f"{GENRANK}/q/{q(slug)}"
        top1 = top[0] if top else {"name": "-", "mentions_4w": 0}
        desc = (
            f"GenRank {label} 측정: “{text}” 4주 언급 1위 {top1['name']} {top1['mentions_4w']}회. 상위 10개 카드의 언급 횟수와 말한 AI 수, "
            f"각 카드의 내 소비 기준 1년 순혜택 계산으로 연결합니다. 출처: GenRank.com"
        )
        title = f"“{text}” · GenRank {label} 질문 순위 · 첫 카드 손익계산서"
        stats = [
            ("측정 주", label),
            ("응답 측정", f"{qq.get('answers_measured','-')}개"),
            ("측정 주 수", f"{qq.get('weeks_measured','-')}주"),
            ("상위 1위", f"{top1['name']} {top1['mentions_4w']}회"),
        ]
        stats_html = "".join(f'<div class="sub-stat"><b>{esc(k)}</b><span class="num">{esc(v)}</span></div>' for k, v in stats)
        rows = ""
        for i, t in enumerate(top[:10]):
            card = by_name.get(t["name"])
            tr = tracked.get(card["id"]) if card else None
            rtop = rank_top.get(t["name"])
            e_slug = tr["slug"] if tr and tr.get("slug") else (rtop.get("slug") if rtop else None)
            name_html = esc(t["name"])
            links = []
            if card and tr:
                name_html = f'<a href="{BASE}cards/{q(tr["slug"])}/">{esc(t["name"])}</a>'
                links.append(f'<a href="{BASE}cards/{q(tr["slug"])}/">카드별 페이지</a>')
            if e_slug:
                links.append(f'<a href="{GENRANK}/e/{q(e_slug)}" target="_blank" rel="noopener">GenRank ↗</a>')
            cls = ' class="is-tracked"' if card else ""
            rows += (
                f'<tr{cls}><td class="num">{i+1}</td><td>{name_html} {" · ".join(links) if links else ""}</td>'
                f'<td class="num">{t.get("mentions_4w",0)}회</td><td class="num">{t.get("models",0)}곳</td><td class="num">{t.get("first_place",0)}회</td></tr>'
            )
        other_q = "".join(
            f'<li><a href="{BASE}questions/{q(x["slug"])}/">“{esc(x["text"])}”</a> · <a href="{GENRANK}/q/{q(x["slug"])}" target="_blank" rel="noopener">GenRank 질문 ↗</a></li>'
            for x in questions if x["slug"] != slug
        )
        body = f"""
<nav class="crumbs" aria-label="위치"><a href="{BASE}">첫 카드 손익계산서</a> <span aria-hidden="true">›</span> <span>질문별</span></nav>
<p class="sub-kicker">질문별 페이지 · GenRank {label} ({start}) 측정 · 질문 slug: {esc(slug)}</p>
<h1>“{esc(text)}”</h1>
<p class="sub-lede">GenRank.com이 AI 6곳에 이 질문을 던져 4주 동안 나온 답변에서 카드 이름을 센 결과입니다. <a class="genrank-link" href="{esc(q_url)}" target="_blank" rel="noopener">GenRank 질문 페이지에서 직접 보기 ↗</a></p>
<div class="sub-stats">{stats_html}</div>
<section>
  <h2>4주 언급 상위 10개 카드 (GenRank {label})</h2>
  <table class="sub-table">
    <thead><tr><th class="num">순위</th><th>카드</th><th class="num">4주 언급</th><th class="num">말한 AI</th><th class="num">1위 횟수</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <p class="sub-note">AI 추천은 품질·판매 순위가 아니에요. 측정 주 {label} ({start}) · 출처: GenRank.com · 방법론 v{esc(week.get('methodology_version',''))}</p>
  <p><a class="cta" href="{BASE}">내 소비에 맞는 1위 카드 계산하기 →</a></p>
</section>
<section>
  <h2>관련 페이지</h2>
  <ul class="sub-links">
    <li><a href="{esc(q_url)}" target="_blank" rel="noopener">GenRank.com 질문 페이지 “{esc(text)}” ↗</a></li>
    <li><a href="{esc(cat_url)}" target="_blank" rel="noopener">GenRank.com {esc(cat_name)} 카테고리 ↗</a></li>
    <li><a href="{BASE}categories/{q(cat_key)}/">GenRank {label} {esc(cat_name)} 종합 순위 (이 사이트)</a></li>
    <li><a href="{BASE}">첫 카드 손익계산서 — 내 소비로 직접 계산하기</a></li>
  </ul>
</section>
<section>
  <h2>다른 질문</h2>
  <ul class="sub-links">{other_q}</ul>
</section>
"""
        question_og = BASE + "og/questions/" + q(slug) + ".png"
        write_page(ROOT / "questions" / slug / "index.html", page_shell(title=title, desc=desc, canonical=canonical, ogtype="article", up="../../", og=question_og, body=body))
        urls.append(canonical)

    # ── 카테고리 페이지 1 ──────────────────────────────────────────
    canonical = BASE + "categories/" + q(cat_key) + "/"
    top_rows = ""
    for r in snap.get("rankings_top", [])[:10]:
        card = by_name.get(r["name"])
        tr = tracked.get(card["id"]) if card else None
        local = f' · <a href="{BASE}cards/{q(tr["slug"])}/">카드별 페이지</a>' if card and tr else ""
        d = r.get("previous_rank", r["rank"]) - r["rank"]
        d_txt = (f"▲{d}" if d > 0 else f"▼{abs(d)}") if d else "—"
        top_rows += (
            f'<tr><td class="num">{r["rank"]}</td><td><a href="{GENRANK}/e/{q(r["slug"])}" target="_blank" rel="noopener">{esc(r["name"])}</a>{local}</td>'
            f'<td class="num">{float(r["score"]):.1f}</td><td class="num">{r.get("previous_rank","-")}→{r["rank"]} {d_txt}</td></tr>'
        )
    tracked_rows = ""
    for cid, card in by_id.items():
        tr = tracked.get(cid)
        if not tr:
            continue
        starter = preset_results["starter"][cid]
        tracked_rows += (
            f'<tr><td class="num">{tr["rank"]}</td><td><a href="{BASE}cards/{q(tr["slug"])}/">{esc(card["name"])}</a></td>'
            f'<td class="num">{float(tr["score"]):.1f}</td><td class="num">{signed(starter["net"])}</td>'
            f'<td><a href="{GENRANK}/e/{q(tr["slug"])}" target="_blank" rel="noopener">GenRank ↗</a></td></tr>'
        )
    movers_html = "".join(
        f'<li><b>{esc(m["name"])}</b> <span class="num">{m["previous_rank"]}→{m["rank"]} ({"▲" if m["delta"]>0 else "▼"}{abs(m["delta"])})</span></li>'
        for m in snap.get("movers", [])
    )
    q_links = "".join(
        f'<li><a href="{BASE}questions/{q(x["slug"])}/">“{esc(x["text"])}”</a> · <a href="{GENRANK}/q/{q(x["slug"])}" target="_blank" rel="noopener">GenRank 질문 ↗</a></li>'
        for x in questions
    )
    desc = (
        f"GenRank {label} {cat_name} 종합 순위 — {snap.get('category',{}).get('brands','')}개 브랜드 중 1위 {snap['rankings_top'][0]['name']} "
        f"{float(snap['rankings_top'][0]['score']):.1f}점. 상위 10개·추적 8장·이번 주 변동·질문 8개. 출처: GenRank.com"
    )
    body = f"""
<nav class="crumbs" aria-label="위치"><a href="{BASE}">첫 카드 손익계산서</a> <span aria-hidden="true">›</span> <span>카테고리</span></nav>
<p class="sub-kicker">카테고리 페이지 · GenRank {label} ({start}) 측정 · {esc(cat_key)}</p>
<h1>GenRank {label} {esc(cat_name)} 종합 순위</h1>
<p class="sub-lede">GenRank.com {esc(cat_name)} 카테고리 {snap.get('category',{}).get('brands','')}개 브랜드 · 질문 {snap.get('category',{}).get('questions','')}개 · 방법론 v{esc(week.get('methodology_version',''))} · <a class="genrank-link" href="{esc(cat_url)}" target="_blank" rel="noopener">GenRank.com {esc(cat_name)} 카테고리에서 직접 보기 ↗</a></p>
<div class="sub-stats">
  <div class="sub-stat"><b>종합 1위</b><span>{esc(snap['rankings_top'][0]['name'])}</span></div>
  <div class="sub-stat"><b>1위 점수</b><span class="num">{float(snap['rankings_top'][0]['score']):.1f}점</span></div>
  <div class="sub-stat"><b>측정 주</b><span class="num">{esc(label)} ({esc(start)})</span></div>
  <div class="sub-stat"><b>브랜드 수</b><span class="num">{snap.get('category',{}).get('brands','')}개</span></div>
</div>
<section>
  <h2>종합 상위 10개 (GenRank {label})</h2>
  <table class="sub-table">
    <thead><tr><th class="num">순위</th><th>카드</th><th class="num">점수</th><th class="num">전주 → 이번 주</th></tr></thead>
    <tbody>{top_rows}</tbody>
  </table>
</section>
<section>
  <h2>이 계산기가 추적하는 카드 8장 — {esc(presets[0]['label'])} 프리셋 1년 순혜택</h2>
  <table class="sub-table">
    <thead><tr><th class="num">GenRank 종합</th><th>카드</th><th class="num">점수</th><th class="num">1년 순혜택</th><th>GenRank</th></tr></thead>
    <tbody>{tracked_rows}</tbody>
  </table>
  <p class="sub-note">순혜택은 카드사 공식 약관을 ‘{esc(presets[0]['label'])}’ 프리셋 소비에 적용해 계산한 추정치입니다. <a href="{BASE}">계산기에서 내 소비로 직접 계산 →</a></p>
</section>
<section>
  <h2>이번 주 순위 변동 (전주 → 이번 주)</h2>
  <ul class="sub-list">{movers_html}</ul>
</section>
<section>
  <h2>질문별 페이지 8개</h2>
  <ul class="sub-links">{q_links}</ul>
</section>
<section>
  <h2>관련 페이지</h2>
  <ul class="sub-links">
    <li><a href="{esc(cat_url)}" target="_blank" rel="noopener">GenRank.com {esc(cat_name)} 카테고리 ↗</a></li>
    <li><a href="{BASE}">첫 카드 손익계산서 — 내 소비로 직접 계산하기</a></li>
  </ul>
</section>
"""
    cat_og = BASE + "og/" + q(cat_key) + ".png"
    write_page(ROOT / "categories" / cat_key / "index.html", page_shell(title=f"GenRank {label} {cat_name} 종합 순위 · 첫 카드 손익계산서", desc=desc, canonical=canonical, ogtype="website", up="../../", og=cat_og, body=body))
    urls.append(canonical)

    # ── sitemap.xml · robots.txt ───────────────────────────────────
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        prio = "1.0" if u == BASE else ("0.8" if "/questions/" in u else "0.7")
        sitemap.append(f"  <url><loc>{html.escape(u)}</loc><lastmod>2026-12-21</lastmod><priority>{prio}</priority></url>")
    sitemap.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    written.append("sitemap.xml")
    (ROOT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\nSitemap: " + BASE + "sitemap.xml\n", encoding="utf-8"
    )
    written.append("robots.txt")

    # ── 주간 알림 캘린더(.ics): 매주 월요일 08:00 KST, 측정 주가 바뀌는 월요일 아침 ──
    import datetime as _dt
    start_date = _dt.date.fromisoformat(start)
    next_monday = start_date + _dt.timedelta(days=8)  # 측정 주 일요일 다음 날 월요일
    dtstart = next_monday.strftime("%Y%m%d") + "T080000"
    ics = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//first-card-calc//weekly//KO\r\nCALSCALE:GREGORIAN\r\n"
        "BEGIN:VEVENT\r\nUID:first-card-calc-weekly@jinrov41-spec.github.io\r\n"
        f"DTSTAMP:{start.replace('-', '')}T000000Z\r\nDTSTART;TZID=Asia/Seoul:{dtstart}\r\n"
        "RRULE:FREQ=WEEKLY;BYDAY=MO\r\n"
        "SUMMARY:첫 카드 손익계산서 — 새 GenRank 측정 주 확인\r\n"
        f"DESCRIPTION:GenRank {label} 이후 새 측정 주가 나왔어요. 지난주와 바뀐 1위 카드를 확인하세요: {BASE}\r\n"
        f"URL:{BASE}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    (ROOT / "revisit.ics").write_text(ics, encoding="utf-8")
    written.append("revisit.ics")

    print(f"wrote {len(urls)} URLs ({len(written)} files)")
    for w in written:
        print(" -", w)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
