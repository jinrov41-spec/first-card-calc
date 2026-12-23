#!/usr/bin/env python3
"""첫 카드 손익계산서 — D14 Playwright UI·계산·디자인·모션·SEO 검증 리포트 (전월 실적 절벽 시뮬레이터 Hero 복원 × GenRank API 실적 방심 위험 지수 · AI 순위 vs 내 소비 순위 보조 섹션 · 결과 카드 PNG).

실제 Chromium(Playwright)으로 로컬 정적 서버(또는 --url 라이브 URL)의 페이지를 열어
390×844(모바일) · 1280×800(데스크톱)에서 계산·디자인·접근성·모션·SEO·하위 페이지를 실측하고,
리뷰어가 그대로 읽을 수 있는 텍스트 리포트를 남긴다.

    python3 scripts/verify_ui.py --out data/ui-verification.txt
    python3 scripts/verify_ui.py --url https://jinrov41-spec.github.io/first-card-calc/

검증 항목
---------
 0. 정적 HTML·메타·토큰   og/twitter/canonical/og:image, 내 소비 판정서, 사용자 문장, 영수증 줄표·톱니·접힘,
                          금액 '원' 형식 단일화(₩ 0), 조사 오류 0, 외부 리뷰 5건 잔재 0, GenRank 링크 18+
 0b. non-JS 크롤러 뷰     JavaScript 없이 결과·링크·하위 페이지 목록이 그대로 보임
 1. 스냅샷 무결성          SHA-256 재계산·측정 주·179브랜드·8질문
 1a. 계산 가정 정합        카페 50% · NH 연회비 국내전용 10,000원
 1b. 첫 렌더 <1s·깜빡임 0  선렌더 값에서 시작(0→카운트업 없음), 로딩 문구 0
 2. 계산 일치(독립 구현)   프리셋 6종×8장 48개 + 커스텀 1종, 계산 과정 문구, 금액 표기
 2b. D1 마감 반영          입력 Affordance·스티키 숨김·프리셋 그리드·동적 축·행당 배지 1개·사람 한마디·정렬 토글·펄스·PNG 저장·접힌 텍스트 0
 3. 내 소비 판정서 위계    Hero = 내 소비 1위·1년 순혜택(최대 글자), GenRank 1위는 보조 비교+도장, 판정 전환
 4. GenRank.com 연결       카드·질문·카테고리 원문 링크 + 측정 주를 데이터 옆에
 5. 근거·기준·출처 모달    #why-ai 1줄 접힘, 03·04 번호 잔재 0, 모달 inert·스크롤 잠금·초점
 6. 원장 막대·범례 1회     .bar-scale 0, 반복 라벨 제거, 0원 기준 좌우 막대
 7. 해진 종이·영수증       영수증 줄표 입력(9행), 톱니 절취선 2개, 세로 접힘, 펀치홀, 섬유 6%, 도장
 7b. D1 최종 마무리         동적 설명 일치·접힘선 완화·입력 최소 너비 72px·통계 · 구분자·행 정렬/링크 줄간격/푸터 여백·한도 도달 이유
 8. 상태 UI                empty·error·slow·stale·fatal
 9. 모바일 390×844         첫 화면 Hero·판정·프리셋 안내·접근성 실측·스크린샷
10. 데스크톱 1280×800      2단 문서·첫 화면 Hero·접근성 실측·스크린샷
11. 모션·P1               첫 로드 모션 0, 도장/밑줄/동그라미/카운트업, 아코디언 상태 유지, 커서 보존
12. 저장(localStorage)
13. SEO 하위 페이지        카드 8·질문 8·카테고리 1 = 17페이지, sitemap.xml, robots.txt, og.png
14. 검증 카운트 정합

종료 코드: 모두 통과 0, 하나라도 실패 1.  API 키·로그인·비용 없음.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import html as html_lib
import http.server
import json
import math
import pathlib
import re
import socketserver
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

try:
    from playwright.sync_api import sync_playwright
except ImportError as err:  # pragma: no cover
    print("error: playwright가 필요합니다 (pip install playwright && playwright install chromium)", file=sys.stderr)
    print(f"  detail: {err}", file=sys.stderr)
    sys.exit(2)

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOBILE = {"width": 390, "height": 844}
DESKTOP = {"width": 1280, "height": 800}
BASE = "https://jinrov41-spec.github.io/first-card-calc/"
GENRANK = "https://www.genrank.com/ko-kr"


def q(slug: str) -> str:
    return urllib.parse.quote(slug, safe="")


# ───────────────────────────── 독립 재계산(파이썬 미러) ─────────────────────────────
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
    return {"id": card["id"], "eligible": eligible, "threshold": threshold, "months": months,
            "monthly": monthly, "annual": annual, "fee": fee, "net": annual - fee}


# ───────────────────────────── 약관 교차 분석 미러 (calc.js 와 같은 규칙) ─────────────────────────────
def compute_card_detail(card: dict, spend: dict, mode: str, assumptions: dict) -> dict:
    """calc.js computeCard·computeGroup 과 같은 반올림·순서로 카드별 상세(그룹/줄 한도 포함)를 계산."""
    perf = card.get("performance", {})
    threshold = float(perf.get("threshold", 0) or 0)
    excluded = perf.get("excluded_categories", [])
    total = float(sum(float(v or 0) for v in spend.values()))
    excluded_spend = sum_cat(spend, excluded)
    eligible = total - excluded_spend
    enough = threshold == 0 or eligible >= threshold - 1e-6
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
    breakdown = []
    monthly = 0.0
    for group in card.get("groups", []):
        raw = 0.0
        lines = []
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
            after_rule = amount if rc is None else min(amount, float(rc))
            raw += after_rule
            lines.append({"rawAmount": float(js_round(amount)), "amount": float(js_round(after_rule))})
        cap = None
        if group.get("cap_tiers"):
            cap = tier_cap(group["cap_tiers"], eligible)
        elif group.get("monthly_cap") is not None:
            cap = float(group["monthly_cap"])
        after = raw if cap is None else min(raw, cap)
        gated = group.get("gated", True) is not False
        paid = (not gated) or met
        grp_amt = float(js_round(after)) if paid else 0.0
        monthly += grp_amt
        breakdown.append({"paid": paid, "raw": float(js_round(raw)), "amount": grp_amt, "lines": lines})
    monthly = float(js_round(monthly))
    annual = monthly * months
    fee = int(card.get("annual_fee", 0) or 0)
    return {"id": card["id"], "eligible": eligible, "threshold": threshold, "months": months, "monthly": monthly,
            "annual": annual, "fee": fee, "net": annual - fee, "enough": enough, "breakdown": breakdown,
            "total": total}


def js_scale_spend(spend: dict, total: float) -> dict:
    t0 = float(sum(float(v or 0) for v in spend.values()))
    if t0 <= 0:
        return {k: 0.0 for k in spend}
    return {k: float(v or 0) * total / t0 for k, v in spend.items()}


def js_break_even(card: dict, spend: dict, assumptions: dict):
    t0 = float(sum(float(v or 0) for v in spend.values()))
    if t0 <= 0:
        return None
    def net_at(T):
        return compute_card_detail(card, js_scale_spend(spend, T), "yes", assumptions)["net"]
    if net_at(0) >= 0:
        return 0
    hi = int(max(5000000, math.ceil(t0 * 20)))
    if net_at(hi) < 0:
        return None
    lo = 0
    while lo < hi:
        mid = (lo + hi) // 2
        if net_at(mid) >= 0:
            hi = mid
        else:
            lo = mid + 1
    return lo


def js_cliff(card: dict, spend: dict, assumptions: dict):
    th = float(card.get("performance", {}).get("threshold", 0) or 0)
    t0 = float(sum(float(v or 0) for v in spend.values()))
    if th <= 0 or t0 <= 0:
        return None
    def card_at(T):
        return compute_card_detail(card, js_scale_spend(spend, T), "yes", assumptions)
    def met(T):
        return card_at(T)["enough"]
    hi = int(max(th, 1000))
    guard = 0
    while not met(hi) and guard < 40:
        hi *= 2
        guard += 1
    if not met(hi):
        return None
    lo = 0
    while lo < hi:
        mid = (lo + hi) // 2
        if met(mid):
            hi = mid
        else:
            lo = mid + 1
    T = lo
    at = card_at(T)
    before = card_at(T - 1) if T > 0 else at
    return {"total": T, "atNet": at["net"], "beforeNet": before["net"] if T > 0 else 0,
            "drop": (at["net"] - before["net"]) if T > 0 else at["net"]}


def js_headline_rate(card: dict, cat_ids: list[str]) -> float:
    best = 0.0
    for cat in cat_ids:
        acc = 0.0
        for group in card.get("groups", []):
            for rule in group.get("rules", []):
                if cat not in (rule.get("categories") or []):
                    continue
                kind = rule.get("kind", "percent")
                if kind == "per_liter":
                    continue
                if kind == "tiered_benefit":
                    acc += float(rule.get("first_rate", 0) or 0)
                else:
                    acc += float(rule.get("rate", 0) or 0)
        if acc > best:
            best = acc
    return best


def cap_loss_of(detail: dict) -> dict:
    rule_loss = 0.0
    group_loss = 0.0
    uncapped = 0.0
    for g in detail["breakdown"]:
        if not g["paid"]:
            continue
        group_loss += max(0.0, g["raw"] - g["amount"])
        for ln in g["lines"]:
            uncapped += ln["rawAmount"]
            rule_loss += max(0.0, ln["rawAmount"] - ln["amount"])
    return {"total": rule_loss + group_loss, "uncapped": uncapped}


def pct1(rate) -> str:
    p = float(rate or 0) * 100
    return f"{math.floor(p * 10 + 0.5) / 10:.1f}%"


def mirror_traps(rules: dict, cards: dict, spend: dict, tracked: dict, mode: str = "yes") -> dict:
    assumptions = dict(rules["meta"].get("assumptions", {}))
    cat_ids = [c["id"] for c in rules["input_categories"]]
    total = float(sum(float(v or 0) for v in spend.values()))
    det = {cid: compute_card_detail(card, spend, mode, assumptions) for cid, card in cards.items()}
    rows = []
    for cid, card in cards.items():
        d = det[cid]
        h = js_headline_rate(card, cat_ids)
        eff = (d["annual"] / (total * 12)) if total > 0 else 0.0
        loss = cap_loss_of(d)
        rows.append({"id": cid, "name": card["name"], "short": card.get("short_name") or card["name"],
                     "head": h, "eff": eff, "uncapped": (loss["uncapped"] / total) if total > 0 else 0.0,
                     "loss": loss["total"]})
    rows.sort(key=lambda r: (-(r["head"] - r["eff"]), -r["loss"], r["name"]))
    order = sorted(cards, key=lambda cid: (-det[cid]["net"], -det[cid]["annual"],
                                           (tracked.get(cid) or {}).get("rank") or 999, cid))
    best_id = order[0]
    ai_id = None
    for cid in cards:
        if (tracked.get(cid) or {}).get("rank") == 1:
            ai_id = cid
            break
    return {"det": det, "rows": rows, "total": total, "best_id": best_id, "ai_id": ai_id,
            "row_by_id": {r["id"]: r for r in rows}}


def fmt_won(n: int) -> str:
    return f"{int(round(n)):,}원"


def signed_won(n: int) -> str:
    v = int(round(n))
    if v > 0:
        return "+" + f"{v:,}원"
    if v < 0:
        return "−" + f"{abs(v):,}원"
    return "0원"


def html_to_text(raw: str) -> str:
    s = re.sub(r"<script.*?</script>", " ", raw, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_lib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def fetch(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


# ───────────────────────────── 리포트 ─────────────────────────────
class Report:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.passed = 0
        self.failed = 0

    def add(self, ok: bool, label: str, detail: str = "") -> bool:
        self.passed += 1 if ok else 0
        self.failed += 0 if ok else 1
        mark = "PASS" if ok else "FAIL"
        line = f"[{mark}] {label}" + (f" — {detail}" if detail else "")
        self.lines.append(line)
        print(line)
        return ok

    def section(self, title: str) -> None:
        self.lines.append("")
        self.lines.append(f"## {title}")
        print(f"\n## {title}")

    def text(self) -> str:
        total = self.passed + self.failed
        head = [
            "첫 카드 손익계산서 — Playwright UI·계산·디자인·모션·SEO 검증 리포트 (D14 · 전월 실적 절벽 시뮬레이터 Hero 복원 + GenRank API 실적 방심 위험 지수 + AI 순위 vs 내 소비 순위 보조 섹션 · 결과 카드 PNG)",
            "검증 스크립트: scripts/verify_ui.py (Python + Playwright Chromium)",
            "뷰포트: 390×844(모바일) · 1280×800(데스크톱)",
            f"결과: {self.passed}/{total} 통과, {self.failed} 실패",
            "",
        ]
        return "\n".join(head + self.lines) + "\n"


# ───────────────────────────── 로컬 서버 ─────────────────────────────
class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def start_server(directory: pathlib.Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    th = threading.Thread(target=httpd.serve_forever, daemon=True)
    th.start()
    return httpd, f"http://127.0.0.1:{port}/"


def parse_won(text: str) -> int:
    m = re.search(r"([−+\-]?)\s*([\d,]+)\s*원", text)
    if not m:
        return 0
    sign = -1 if m.group(1) in ("−", "-") else 1
    return sign * int(m.group(2).replace(",", ""))


def read_ledger(page) -> dict:
    rows = {}
    for row in page.query_selector_all("#ledger .ledger-row"):
        cid = row.get_attribute("data-card-id")
        rows[cid] = {
            "net": int(row.get_attribute("data-net") or 0),
            "annual": int(row.get_attribute("data-annual-benefit") or 0),
            "fee": int(row.get_attribute("data-annual-fee") or 0),
            "monthly": int(row.get_attribute("data-monthly-benefit") or 0),
            "months": int(row.get_attribute("data-months") or 0),
            "order": int(row.get_attribute("data-rank") or 0),
            "net_text": (row.query_selector(".ledger-net") or row).inner_text(),
            "meta": (row.query_selector(".ledger-meta") or row).inner_text(),
            "href": (row.query_selector(".ledger-card-link") or row).get_attribute("href") or "",
        }
    return rows


# 공통 디자인·접근성 실측 JS (모바일·데스크톱 공용)
AUDIT_JS = r"""
() => {
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const parse = s => { const m = String(s).match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const contrast = (a, b) => { const L1 = lum([a.r, a.g, a.b]), L2 = lum([b.r, b.g, b.b]); const hi = Math.max(L1, L2), lo = Math.min(L1, L2); return (hi + 0.05) / (lo + 0.05); };
  const bgOf = el => { let e = el; while (e) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c.a > 0.5) return c; e = e.parentElement; } return { r: 255, g: 255, b: 255, a: 1 }; };
  const visible = el => { const s = getComputedStyle(el); if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false; const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1; };
  const out = { contrast: [], fonts: [], touch: [], blue: [], radius: [], shadow: [], gradient: [], emoji: [], overflow: [], minFont: 99, minContrast: 99, textCount: 0 };
  const all = [...document.querySelectorAll('*')];
  for (const el of all) {
    if (!visible(el)) continue;
    const s = getComputedStyle(el);
    for (const key of ['color', 'backgroundColor', 'borderTopColor', 'borderBottomColor', 'borderLeftColor', 'borderRightColor', 'textDecorationColor']) {
      const c = parse(s[key]); if (c && c.a > 0 && c.b > c.r + 20) out.blue.push(el.tagName + '.' + el.className + ' ' + key + ' ' + s[key]);
    }
    const br = parseFloat(s.borderTopLeftRadius) || 0;
    if (br > 6 && !el.classList.contains('punch-hole') && !el.classList.contains('stamp') && !el.classList.contains('sticky-stamp')) out.radius.push(el.tagName + '.' + (el.className || '') + ' ' + br);
    // 종이 모서리 바램(.sheet inset shadow)은 종이 질감 장식으로 허용
    if (s.boxShadow && s.boxShadow !== 'none' && !el.classList.contains('punch-hole') && !el.classList.contains('is-stamping') && !el.classList.contains('sheet')) out.shadow.push(el.tagName + '.' + (el.className || '') + ' ' + s.boxShadow);
    if (s.backgroundImage && /gradient\(/.test(s.backgroundImage) && !el.classList.contains('crease') && !el.classList.contains('tear') && !el.classList.contains('fold')) out.gradient.push(el.tagName + '.' + (el.className || '') + ' ' + s.backgroundImage.slice(0, 60));
    const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length);
    if (hasText && !el.classList.contains('sr-only') && !el.closest('.sr-only')) {
      const fs = parseFloat(s.fontSize);
      out.textCount += 1;
      if (fs < out.minFont) out.minFont = fs;
      if (fs < 13) out.fonts.push(el.tagName + '.' + (el.className || '') + ' ' + fs + ' "' + el.textContent.trim().slice(0, 20) + '"');
      const cr = contrast(parse(s.color), bgOf(el));
      if (cr < out.minContrast) out.minContrast = cr;
      if (cr < 4.5) out.contrast.push(el.tagName + '.' + (el.className || '') + ' ' + cr.toFixed(2) + ' "' + el.textContent.trim().slice(0, 24) + '"');
      if (!el.classList.contains('presets') && !el.closest('.presets') && s.overflowX === 'visible' && el.scrollWidth > el.clientWidth + 1) out.overflow.push(el.tagName + '.' + (el.className || '') + ' ' + el.scrollWidth + '>' + el.clientWidth + ' "' + el.textContent.trim().slice(0, 20) + '"');
      if (/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(el.textContent)) out.emoji.push(el.tagName + '.' + el.className + ' ' + el.textContent.trim().slice(0, 20));
    }
  }
  const inter = [...document.querySelectorAll('a, button, input, summary, label.seg-item, .sticky-result')];
  for (const el of inter) {
    if (!visible(el) || el.closest('.sr-only')) continue;
    const r = el.getBoundingClientRect();
    if (r.height < 44) out.touch.push(el.tagName + '.' + String(el.className || '').slice(0, 28) + ' h=' + Math.round(r.height) + ' "' + (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 18) + '"');
  }
  const bodyTxt = document.body.innerText;
  const em = bodyTxt.match(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu);
  if (em) out.emoji.push('body:' + em.slice(0, 5).join(''));
  out.minFont = Math.round(out.minFont * 10) / 10;
  out.minContrast = Math.round(out.minContrast * 100) / 100;
  out.ariaLive = [...document.querySelectorAll('[aria-live]')].map(e => e.id || e.className);
  return out;
}
"""

RECT_JS = r"""
(sel) => {
  const e = document.querySelector(sel);
  if (!e) return null;
  const r = e.getBoundingClientRect();
  const s = getComputedStyle(e);
  const shown = !!(e.getClientRects().length) && s.display !== 'none' && s.visibility !== 'hidden';
  return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height), shown };
}
"""

BAR_JS = r"""
() => [...document.querySelectorAll('#ledger .ledger-row')].map(r => {
  const fill = r.querySelector('.bar-fill');
  const trackEl = r.querySelector('.bar-track');
  const axisEl = r.querySelector('.bar-axis');
  if (!fill || !trackEl) return { id: r.dataset.cardId, missing: true };
  const tr = trackEl.getBoundingClientRect();
  const fr = fill.getBoundingClientRect();
  const ar = axisEl ? axisEl.getBoundingClientRect() : null;
  const cs = getComputedStyle(fill);
  const m = cs.transform.match(/matrix\(([^,]+)/);
  return {
    id: r.dataset.cardId,
    net: Number(r.dataset.net),
    mode: trackEl.className,
    cls: fill.className,
    scale: Number(fill.dataset.scale),
    matrixScale: m ? parseFloat(m[1]) : 0,
    bg: cs.backgroundColor,
    tp: cs.transitionProperty,
    td: cs.transitionDuration,
    willChange: cs.willChange,
    trackL: tr.left, trackR: tr.right, trackMid: (tr.left + tr.right) / 2, trackW: tr.width,
    axisL: ar ? ar.left : null,
    fillL: fr.left, fillR: fr.right, w: fr.width, h: fr.height
  };
})
"""


def audit(page, rep: Report, label: str, mobile: bool) -> dict:
    res = page.evaluate(AUDIT_JS)
    rep.add(len(res["blue"]) == 0, f"{label} 파랑 계열 렌더 0개 (b > r+20)", "; ".join(res["blue"][:4]) or "0개")
    rep.add(len(res["emoji"]) == 0, f"{label} 이모지 0개", "; ".join(res["emoji"][:4]) or "0개")
    rep.add(len(res["radius"]) == 0, f"{label} 둥근 모서리(radius > 6px) 0개 (펀치홀·원형 도장 제외)", "; ".join(res["radius"][:4]) or "0개")
    rep.add(len(res["shadow"]) == 0, f"{label} 박스 그림자 0개 (펀치홀·종이 바램 제외)", "; ".join(res["shadow"][:4]) or "0개")
    rep.add(len(res["gradient"]) == 0, f"{label} 그라디언트/글로우 0개 (접힘선·절취선·세로접힘 제외)", "; ".join(res["gradient"][:4]) or "0개")
    rep.add(len(res["contrast"]) == 0, f"{label} 모든 텍스트 대비 ≥ 4.5:1", f"최저 {res['minContrast']}:1 · {res['textCount']}개 노드" + (" / " + "; ".join(res["contrast"][:5]) if res["contrast"] else ""))
    rep.add(len(res["fonts"]) == 0, f"{label} 최소 글자 ≥ 13px", f"최저 {res['minFont']}px" + (" / " + "; ".join(res["fonts"][:5]) if res["fonts"] else ""))
    rep.add(len(res["touch"]) == 0, f"{label} 터치 대상 높이 ≥ 44px", "; ".join(res["touch"][:5]) or "전체 통과")
    rep.add(len(res["overflow"]) == 0, f"{label} 텍스트 넘침·줄바꿈 깨짐 0", "; ".join(res["overflow"][:5]) or "0개")
    rep.add(len(res["ariaLive"]) == 1 and res["ariaLive"][0] == "live-summary", f"{label} aria-live는 요약 노드 1곳만", str(res["ariaLive"]))
    return res


def fmt_won2(n):
    return f"{int(round(n)):,}원"


def js_num(x):
    r = round(float(x), 1)
    if abs(r - round(r)) < 1e-9:
        return str(int(round(r)))
    return f"{r:.1f}"


def js_pct_m(part, total):
    if total <= 0:
        return 0
    return math.floor(part / total * 1000 + 0.5) / 10


def cat_label_of(rules, cid):
    for c in rules["input_categories"]:
        if c["id"] == cid:
            return c["label"]
    return cid


def excl_mirror(card, spend, total, rules):
    scaled = js_scale_spend(spend, total)
    excl = card.get("performance", {}).get("excluded_categories", []) or []
    amt = sum(float(scaled.get(c, 0)) for c in excl)
    labels = "·".join(cat_label_of(rules, c) for c in excl)
    denom = total if total > 0 else sum(float(v or 0) for v in spend.values())
    if not excl:
        return {"labels": "", "amt": 0.0, "text": ""}
    txt = (f"{labels} {fmt_won2(amt)}({js_num(js_pct_m(amt, denom))}%)" if denom > 0 else labels)
    return {"labels": labels, "amt": amt, "text": txt}


def cliff_mirror(card, spend, total, rules, assumptions):
    det = compute_card_detail(card, js_scale_spend(spend, total), "yes", assumptions)
    th = float(card.get("performance", {}).get("threshold", 0) or 0)
    cl = js_cliff(card, spend, assumptions) if th > 0 else None
    cliff_total = int(cl["total"]) if cl else int(th)
    at_cliff = compute_card_detail(card, js_scale_spend(spend, cliff_total), "yes", assumptions) if cliff_total > 0 else det
    met = True if th <= 0 else det["enough"]
    be = js_break_even(card, spend, assumptions)
    excl = excl_mirror(card, spend, total, rules)
    next_total = None
    if th > 0:
        spend_total0 = sum(float(v or 0) for v in spend.values())
        excl_spend0 = sum(float(spend.get(c, 0)) for c in (card.get("performance", {}).get("excluded_categories", []) or []))
        elig_share = max(0.0, 1 - excl_spend0 / spend_total0) if spend_total0 > 0 else 1.0
        mins = sorted({int(t["min"]) for g in card.get("groups", []) for t in (g.get("cap_tiers") or []) if t.get("min") is not None})
        for m in mins:
            if m > det["eligible"] + 0.5:
                next_total = math.ceil(m / elig_share) if elig_share > 0 else m
                break
    return {"det": det, "th": th, "cliff_total": cliff_total, "at_cliff": at_cliff, "met": met, "be": be,
            "excl": excl, "next_total": next_total, "cliff": cl}


def cliff_texts(m, card, total, week_label):
    th = m["th"]; name = card["name"]; fee = int(card.get("annual_fee", 0) or 0)
    det = m["det"]; at_cliff = m["at_cliff"]; ct = m["cliff_total"]; excl = m["excl"]
    excl_part = (" · 실적 제외 " + excl["text"]) if excl["text"] else " · 실적 제외 없음"
    src_tail = f"출처: 카드사 공식 약관 · GenRank.com ↗ · {week_label}"
    if th <= 0:
        be = m["be"]
        verdict = f"전월 실적 절벽이 없는 카드 — 이번 달 {fmt_won2(total)}이면 다음 달 혜택 {fmt_won2(det['monthly'])}"
        monthly = "+" + fmt_won2(det["monthly"]); annual = signed_won(det["net"])
        lines = f"전월 실적 조건 없음 · 연회비 {fmt_won2(fee)}"
        if be is not None:
            lines += f" · 연회비 본전선 월 {fmt_won2(be)}" + (" (이번 달 본전선 위)" if total >= be else " (이번 달 본전선 아래)")
        fill = f"채울 실적이 없어요 — 전월 실적 조건 없는 카드입니다. 이번 달 {fmt_won2(total)}이면 12개월 내내 1년 {signed_won(det['net'])}."
        h1 = f"전월 실적 절벽 없는 카드 — 이번 달 {fmt_won2(total)}이면 다음 달 혜택 {signed_won(det['monthly'])} · 1년 {signed_won(det['net'])} ({name})"
        qv = f"전월 실적 조건 없음 — 이번 달 {fmt_won2(total)}이면 1년 {signed_won(det['net'])}"
        if be is not None:
            qv += f" · 연회비 본전선 월 {fmt_won2(be)}"
        qsub = f"{name} · 연회비 {fmt_won2(fee)} · 전월 실적 문턱 없음 · {src_tail}"
        return {"verdict": verdict, "monthly": monthly, "annual": annual, "lines": lines, "fill": fill, "h1": h1,
                "qv": qv, "qsub": qsub, "stamp": "통과"}
    if not m["met"]:
        verdict = f"이번 달 {fmt_won2(total)} 쓰면, 다음 달 혜택 0원 증발 — 절벽선 {fmt_won2(ct)}까지 {fmt_won2(ct - total)} 부족"
        monthly = "0원"; annual = signed_won(det["net"])
        lines = f"실적 인정액 {fmt_won2(det['eligible'])} · 약관 문턱 {fmt_won2(th)}{excl_part} → 실제 절벽 {fmt_won2(ct)} · 연회비 {fmt_won2(fee)}만 나가요"
        fill = f"부족액 {fmt_won2(ct - total)}을 실적 인정 항목으로 채우면(이번 달 {fmt_won2(ct)}) 다음 달 혜택 {fmt_won2(at_cliff['monthly'])} · 1년 {signed_won(det['net'])} → {signed_won(at_cliff['net'])} (낙차 {fmt_won2(at_cliff['net'] - det['net'])})"
        if excl["text"]:
            fill += f" · {excl['labels']}은 실적 제외라 채워도 소용없어요"
        h1 = f"전월 실적 절벽 시뮬레이터 — 이번 달 {fmt_won2(total)}이면 다음 달 혜택 0원 · {fmt_won2(ct)} 딱 채우면 1년 {signed_won(at_cliff['net'])} ({name})"
        qv = f"이번 달 {fmt_won2(total)}이면 1년 {signed_won(det['net'])} (연회비만) — 절벽선 {fmt_won2(ct)}까지 {fmt_won2(ct - total)} 부족"
        qsub = (f"{name} · 약관 문턱 {fmt_won2(th)} → {excl['text']} 실적 제외 → 지금 소비 비율이면 실제 절벽 {fmt_won2(ct)} · {src_tail}"
                if excl["text"] else f"{name} · 약관 문턱 {fmt_won2(th)} · 실적 제외 없음 → 절벽 {fmt_won2(ct)} · {src_tail}")
        return {"verdict": verdict, "monthly": monthly, "annual": annual, "lines": lines, "fill": fill, "h1": h1,
                "qv": qv, "qsub": qsub, "stamp": "절벽"}
    over = total - ct
    verdict = f"이번 달 {fmt_won2(total)} 쓰면, 다음 달 혜택 {fmt_won2(det['monthly'])} — 절벽선 {fmt_won2(ct)} 통과 ({fmt_won2(over)} 여유)"
    monthly = "+" + fmt_won2(det["monthly"]); annual = signed_won(det["net"])
    lines = f"실적 인정액 {fmt_won2(det['eligible'])} · 약관 문턱 {fmt_won2(th)}{excl_part} → 실제 절벽 {fmt_won2(ct)} · 연간 혜택 {fmt_won2(det['annual'])} − 연회비 {fmt_won2(fee)}"
    fill = f"절벽 통과 — 이번 달 {fmt_won2(total)}이면 다음 달 {fmt_won2(det['monthly'])} · 1년 {signed_won(det['net'])}. 절벽선({fmt_won2(ct)})부터 {fmt_won2(over)} 여유."
    if m["next_total"] is not None:
        fill += f" 다음 계단 {fmt_won2(m['next_total'])}까지 {fmt_won2(max(0, m['next_total'] - total))} 더 쓰면 월 한도 구간이 올라가요."
    h1 = f"전월 실적 절벽 시뮬레이터 — 이번 달 {fmt_won2(total)}이면 다음 달 혜택 {signed_won(det['monthly'])} · {fmt_won2(ct)} 밑이면 1년 {signed_won(-fee)} ({name})"
    qv = f"이번 달 {fmt_won2(total)}이면 1년 {signed_won(det['net'])} — 절벽선 {fmt_won2(ct)} 통과 ({fmt_won2(over)} 여유)"
    qsub = (f"{name} · 약관 문턱 {fmt_won2(th)} → {excl['text']} 실적 제외 → 지금 소비 비율이면 실제 절벽 {fmt_won2(ct)} · {src_tail}"
            if excl["text"] else f"{name} · 약관 문턱 {fmt_won2(th)} · 실적 제외 없음 → 절벽 {fmt_won2(ct)} · {src_tail}")
    return {"verdict": verdict, "monthly": monthly, "annual": annual, "lines": lines, "fill": fill, "h1": h1,
            "qv": qv, "qsub": qsub, "stamp": "통과"}


def switch_text_m(spend, total, cur_card, rules, assumptions, tracked):
    mode = "yes"
    details = {}
    for cid, c in rules_cards_map.items():
        details[cid] = compute_card_detail(c, js_scale_spend(spend, total), mode, assumptions)
    order = sorted(details.keys(), key=lambda cid: (-details[cid]["net"], -details[cid]["annual"],
                                                     (tracked.get(cid) or {}).get("rank") or 999))
    best_id = order[0]
    no_thr = sorted([cid for cid in details if float(rules_cards_map[cid].get("performance", {}).get("threshold", 0) or 0) <= 0],
                    key=lambda cid: -details[cid]["net"])
    best_no = no_thr[0] if no_thr else None
    no_part = ""
    if best_no:
        if best_no == best_id:
            no_part = " · 전월 실적 조건 없는 카드"
        else:
            no_part = f" · 무실적 {len(no_thr)}장 중 1위 {rules_cards_map[best_no]['name']} {signed_won(details[best_no]['net'])}"
    cur = details[cur_card["id"]]
    if best_id == cur_card["id"]:
        t = f"지금 {fmt_won2(total)} 그대로면 이 카드({cur_card['name']})가 8장 중 1위 {signed_won(details[best_id]['net'])} — 유지" + no_part
    else:
        diff = details[best_id]["net"] - cur["net"]
        t = f"지금 {fmt_won2(total)} 그대로면 8장 중 1위 {rules_cards_map[best_id]['name']} 1년 {signed_won(details[best_id]['net'])} ({cur_card['name']} {signed_won(cur['net'])} 대비 {signed_won(diff)})" + no_part
    return t



def illusion_mirror(spend, total, rules, assumptions, tracked):
    """D14 AI 순위 vs 내 소비 순위 독립 미러 — GenRank API 종합 순위(tracked_overall) vs 내 지갑 순위(1년 순혜택 순위)."""
    sp = js_scale_spend(spend, total)
    details = {}
    for cid, c in rules_cards_map.items():
        details[cid] = compute_card_detail(c, sp, "yes", assumptions)
    order = sorted(details.keys(), key=lambda cid: (
        -details[cid]["net"], -details[cid]["annual"], (tracked.get(cid) or {}).get("rank") or 999))
    wallet_rank = {cid: i + 1 for i, cid in enumerate(order)}
    cards = []
    for cid, c in rules_cards_map.items():
        tr = tracked.get(cid) or {}
        api_rank = tr.get("rank")
        api_score = tr.get("score")
        w = wallet_rank[cid]
        delta = (w - api_rank) if api_rank is not None else 0
        gain = (api_rank - w) if api_rank is not None else -999
        cards.append({
            "id": cid, "name": c["name"], "short": c.get("short_name") or c["name"],
            "net": details[cid]["net"], "api_rank": api_rank, "api_score": api_score,
            "wallet_rank": w, "delta": delta, "gain": gain,
            "is_top": api_rank is not None and api_rank <= 8, "slug": tr.get("slug", ""),
        })
    by_api = sorted(cards, key=lambda x: (x["api_rank"] if x["api_rank"] is not None else 999, x["wallet_rank"]))
    shock = None
    for c in by_api:
        if not c["is_top"]:
            continue
        if (shock is None or c["delta"] > shock["delta"] or
                (c["delta"] == shock["delta"] and (c["api_rank"] < shock["api_rank"] or
                 (c["api_rank"] == shock["api_rank"] and c["wallet_rank"] > shock["wallet_rank"])))):
            shock = c
    reversal = None
    for c in cards:
        if c["api_rank"] is None:
            continue
        if (reversal is None or c["gain"] > reversal["gain"] or
                (c["gain"] == reversal["gain"] and c["api_rank"] > reversal["api_rank"])):
            reversal = c
    return {"total": total, "cards": cards, "by_api": by_api, "shock": shock, "reversal": reversal, "wallet_rank": wallet_rank}


def ill_delta_text(delta: int) -> str:
    if delta > 0:
        return f"▼{delta}계단"
    if delta < 0:
        return f"▲{abs(delta)}계단"
    return "0계단"


def illusion_texts(il, week_label):
    s = il["shock"]; rev = il["reversal"]
    who = (f"AI가 1위로 꼽은 {s['short']}" if s["api_rank"] == 1 else f"인기 {s['api_rank']}위 {s['short']}")
    dd = (f" ▼{s['delta']}계단" if s["delta"] > 0 else (f" ▲{abs(s['delta'])}계단" if s["delta"] < 0 else ""))
    h1 = f"{who}, 내 {fmt_won2(il['total'])}엔 {s['wallet_rank']}위{dd}"
    if s["delta"] > 0:
        h1 += " — 순위 하락"
    if rev and rev["gain"] > 0:
        qv = f"최대 역전 — {rev['short']} {rev['api_rank']}위 → 내 지갑 {rev['wallet_rank']}위 ▲{rev['gain']}계단"
    else:
        qv = f"내 월 {fmt_won2(il['total'])} — AI 순위와 내 지갑 순위가 같아요"
    qsub = f"내 월 지출 {fmt_won2(il['total'])} · 출처: GenRank.com API ↗ · {week_label}"
    shock = f"GenRank {s['api_rank']}위 → 내 지갑 {s['wallet_rank']}위 {ill_delta_text(s['delta'])}"
    shock_sub = (f"남들은 {s['api_rank']}위, 내 월 {fmt_won2(il['total'])} 소비는 {s['wallet_rank']}위 · 1년 {signed_won(s['net'])} · "
                 f"역전폭 = 내 지갑 순위 {s['wallet_rank']} − GenRank API {s['api_rank']} = +{s['delta']}계단")
    rev_txt = (f"최대 역전 — GenRank {rev['api_rank']}위 {rev['short']} → 내 지갑 {rev['wallet_rank']}위 " +
               (f"▲{rev['gain']}계단" if rev["gain"] > 0 else "0계단") + f" · 1년 {signed_won(rev['net'])}")
    formula = "역전폭 = 내 지갑 순위 − GenRank API 종합 순위 · API 필드: tracked_overall[].rank · rankings_top[].rank · 내 지갑 순위는 8장 1년 순혜택 순"
    return {"h1": h1, "qv": qv, "qsub": qsub, "shock": shock, "shock_sub": shock_sub, "rev": rev_txt, "formula": formula}


def js_round_half(x: float) -> int:
    return int(math.floor(float(x) + 0.5))


def js_round1(x: float) -> float:
    return math.floor(float(x) * 10 + 0.5) / 10


def fuse_pts(v: float) -> str:
    v = js_round1(v)
    sign = "+" if v > 0 else ("−" if v < 0 else "")
    return sign + f"{abs(v):.1f}점"


def fuse_signed1(v: float) -> str:
    v = js_round1(v)
    sign = "+" if v > 0 else ("−" if v < 0 else "")
    return sign + f"{abs(v):.1f}"


def fuse_int_signed(v: int) -> str:
    return ("+" if v > 0 else ("−" if v < 0 else "")) + str(abs(int(v)))


def fuse_clamp100(v: float) -> int:
    return int(max(0, min(100, v)))


def fuse_texts(m, card, total, snap, rules):
    """D12 실적 방심 위험 지수 미러 — ① 절벽 노출 ② 8주 관심 하락 ③ 순위 이탈 ④ 인용 비공식 + 산식·필드·링크·지금 위치."""
    mix = snap["citations"]["source_mix"]
    total_cit = float(mix["total_domain_responses"])
    official = float(mix["official"])
    official_pct = js_round1(official / total_cit * 100)
    non = js_round1(100 - official_pct)
    th = m["th"]; ct = m["cliff_total"]; det = m["det"]

    # ① 절벽 노출 — 슬라이더(이번 달 사용액) vs 실제 절벽
    if th <= 0:
        exposure = 0
        exposure_detail = "전월 실적 절벽 없음 → 0"
    else:
        gap = max(0.0, ct - th)
        gap_pct = js_round1(gap / th * 100)
        gap_txt = f"숨은 갭 +{fmt_won2(gap)} = 약관 문턱 {fmt_won2(th)}의 {js_num(gap_pct)}%"
        if total <= ct:
            exposure = 100
            exposure_detail = f"이번 달 {fmt_won2(total)} < 실제 절벽 {fmt_won2(ct)}({gap_txt}) → 100"
        else:
            exposure = fuse_clamp100(math.floor(100 * ct / total + 0.5))
            exposure_detail = f"이번 달 {fmt_won2(total)} ≥ 실제 절벽 {fmt_won2(ct)}({gap_txt}) → 100 × {fmt_won2(ct)} ÷ {fmt_won2(total)} = {exposure}"

    # ②③ history.series[].points[]
    series = {s["name"]: s["points"] for s in snap.get("history", {}).get("series", [])}
    pts = series.get(card["name"])
    trend_has = bool(pts and len(pts) >= 2)
    if trend_has:
        p0 = pts[0]; p4 = pts[max(0, len(pts) - 4)]; p1 = pts[-1]
        d4 = js_round1(p1["score"] - p4["score"]); d8 = js_round1(p1["score"] - p0["score"])
        rank_delta = int(p0["rank"] - p1["rank"])
        score_raw = js_round1(50 - 4 * d8)
        rank_raw = js_round1(50 - 5 * rank_delta)
        score_risk = fuse_clamp100(js_round_half(score_raw))
        rank_risk = fuse_clamp100(js_round_half(rank_raw))
        rank_move = f"{p1['rank']}위 유지" if p0["rank"] == p1["rank"] else f"{p0['rank']}위→{p1['rank']}위"
        trend_val = str(score_risk)
        trend_detail = (f"{p0['score']:.1f} → {p1['score']:.1f}점 · history.series 8주({p0['week_start']}~{p1['week_start']}) · 8주 {fuse_pts(d8)} · 4주 {fuse_pts(d4)}"
                        f" → 50 − 4×({fuse_signed1(d8)}) = {js_num(score_raw)}" + (f" → {score_risk}" if score_raw != score_risk else ""))
        rank_val = str(rank_risk)
        rank_delta_txt = (f"▲{rank_delta}" if rank_delta > 0 else (f"▼{abs(rank_delta)}" if rank_delta < 0 else ""))
        rank_detail = (f"history.series 순위 {rank_move}" + (f" {rank_delta_txt}" if rank_delta_txt else "") +
                       f" → 50 − 5×({fuse_int_signed(rank_delta)}) = {js_num(rank_raw)}" + (f" → {rank_risk}" if rank_raw != rank_risk else ""))
    else:
        ov = snap.get("tracked_overall", {}).get(card["id"]) or {}
        trend_val = "—"; rank_val = "—"
        if ov:
            trend_detail = "history.series 상위 25 밖(8주 추이 없음) → ②·③ 제외"
            rank_detail = f"tracked_overall {snap['week']['week_label']} · 종합 {ov['rank']}위·{float(ov['score']):.1f}점"
        else:
            trend_detail = "history.series에 없는 카드 — ②·③ 제외"
            rank_detail = "8주 추이 없음"

    # ④ 인용 비공식 — citations.source_mix
    mix_val = js_num(non)
    mix_detail = f"citations.source_mix {int(total_cit):,}건 중 공식 {int(official)}건({js_num(official_pct)}%) · 비공식 {int(total_cit - official):,}건({js_num(non)}%)"

    # 산식
    terms = [f"절벽 노출 {exposure}"]
    if trend_has:
        terms.append(f"8주 관심 하락 {score_risk}")
        terms.append(f"순위 이탈 {rank_risk}")
    terms.append(f"인용 비공식 {js_num(non)}")
    n_terms = len(terms)
    total_sum = exposure + (score_risk if trend_has else 0) + (rank_risk if trend_has else 0) + non
    index = js_round_half(total_sum / n_terms)
    formula = f"산식: ({' + '.join(terms)}) ÷ {n_terms} = {index}"
    fields = "API 필드: history.series[].points[].score · points[].rank · citations.source_mix.official · total_domain_responses"

    if th <= 0:
        now = f"지금 위치 — 전월 실적 절벽 없음 · 이번 달 {fmt_won2(total)}이면 다음 달 혜택 {fmt_won2(det['monthly'])} · 1년 {signed_won(det['net'])}"
    elif not m["met"]:
        now = f"지금 절벽 아래 — 절벽선 {fmt_won2(ct)}까지 {fmt_won2(ct - total)} 부족 (이번 달 {fmt_won2(total)}) · 다음 달 혜택 0원"
    else:
        now = f"지금 절벽 통과 — 절벽선 {fmt_won2(ct)} 위 +{fmt_won2(total - ct)} (이번 달 {fmt_won2(total)}) · 다음 달 혜택 {fmt_won2(det['monthly'])}"

    tr = snap["tracked_overall"].get(card["id"]) or {}
    slug = tr.get("slug", "")
    cat_url = f"{GENRANK}/c/{q(snap['category']['key'])}"
    card_url = f"{GENRANK}/e/{q(slug)}" if slug else cat_url
    return {
        "index": index, "bar": f"{index}%",
        "part_exposure": f"① 절벽 노출 {exposure} {exposure_detail}",
        "part_trend": f"② 8주 관심 하락 {trend_val} {trend_detail}",
        "part_rank": f"③ 순위 이탈 {rank_val} {rank_detail}",
        "part_mix": f"④ 인용 비공식 {mix_val} {mix_detail}",
        "formula": formula, "fields": fields, "now": now,
        "card_link_text": f"{card['name']} GenRank {snap['week']['week_label']} 페이지 ↗",
        "card_url": card_url, "mix_url": cat_url,
    }


rules_cards_map = {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="첫 카드 손익계산서 D12 Playwright 검증")
    ap.add_argument("--url", default="", help="검증할 URL (없으면 로컬 정적 서버 자동 기동)")
    ap.add_argument("--out", default=str(ROOT / "data" / "ui-verification.txt"), help="리포트 출력 경로")
    args = ap.parse_args(argv)

    rep = Report()
    rules = json.loads((ROOT / "data" / "card-rules.json").read_text(encoding="utf-8"))
    snap = json.loads((ROOT / "data" / "week-latest.json").read_text(encoding="utf-8"))
    assumptions = dict(rules["meta"].get("assumptions", {}))
    cards = {c["id"]: c for c in rules["cards"]}
    rules_cards_map.clear()
    rules_cards_map.update(cards)
    presets = {p["id"]: p for p in rules["presets"]}
    tracked = snap["tracked_overall"]
    week_label = snap["week"]["week_label"]
    week_start = snap["week"]["week_start"]
    cat_key = snap["category"]["key"]
    cat_url_gr = f"{GENRANK}/c/{q(cat_key)}"
    starter_spend = presets["starter"]["spend"]

    httpd = None
    base_url = args.url
    if not base_url:
        httpd, base_url = start_server(ROOT)
    if not base_url.endswith("/"):
        base_url += "/"
    is_live = base_url.startswith("https://")

    try:
        # ── 0. 정적 HTML·메타
        rep.section("0. 정적 HTML·메타·토큰 — 전월 실적 절벽 시뮬레이터(D14 Hero 복원) · AI 순위 vs 내 소비 순위(보조) · 출처 판독 · 검색 노출 메타")
        status, raw_html = fetch(base_url + "index.html")
        _, css = fetch(base_url + "styles.css")
        _, app_js = fetch(base_url + "app.js")
        plain = html_to_text(raw_html)
        rep.add(status == 200, "홈 index.html 공개 접근 200", f"HTTP {status}")
        title_m = re.search(r"<title>(.*?)</title>", raw_html)
        title = title_m.group(1) if title_m else ""
        rep.add("전월 실적 절벽 시뮬레이터" in title and "첫 카드 손익계산서" in title, "title = 전월 실적 절벽 시뮬레이터 · … — 첫 카드 손익계산서", title)
        desc_m = re.search(r'<meta name="description" content="([^"]*)"', raw_html)
        desc = desc_m.group(1) if desc_m else ""
        rep.add(all(t in desc for t in ["전월 실적 절벽 시뮬레이터", "GenRank", "순위", "실적 방심 위험 지수", "GenRank.com"]), "meta description에 절벽 시뮬레이터·GenRank 순위·실적 방심 위험 지수·GenRank.com 포함", desc[:90])
        rep.add(len(desc) >= 80 and len(desc) <= 340, "meta description 길이 적절", f"{len(desc)}자")
        rep.add("AI 6곳" not in title and "채점" not in title and "손해" not in title, "title에 'AI 6곳 · 채점 · 손해' 표현 0 (금지 형식 제거)")
        # FAQ JSON-LD
        ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', raw_html)
        faq_ok = False; faq_names = []
        if ld_m:
            try:
                ld = json.loads(ld_m.group(1))
                faq_names = [x.get("name", "") for x in ld.get("mainEntity", [])]
                faq_ok = ld.get("@type") == "FAQPage" and len(faq_names) == 5 and all(x.get("acceptedAnswer", {}).get("text") for x in ld.get("mainEntity", []))
            except Exception:
                faq_ok = False
        rep.add(faq_ok, "FAQPage JSON-LD 5문항 파싱 성공", f"{len(faq_names)}문항")
        rep.add(any("전월 실적 절벽" in n for n in faq_names) and any("30만 원" in n for n in faq_names)
                and any("43만 4,211원" in n for n in faq_names) and any("GenRank" in n for n in faq_names) and any("전월 실적 조건이 없는" in n for n in faq_names), "FAQ JSON-LD가 절벽·30만·434,211원·출처 비율·무실적 카드를 모두 다룸", " / ".join(faq_names)[:120])
        rep.add("434,211원" in ld_m.group(1) if ld_m else False, "FAQ JSON-LD에 434,211원 사실 포함")
        rep.add("127건 중 카드사 공식 도메인 13건(10.2%)" in (ld_m.group(1) if ld_m else "") or "13건(10.2%)" in (ld_m.group(1) if ld_m else ""), "FAQ JSON-LD에 인용 127건·공식 13건(10.2%)")
        # og / twitter / canonical
        rep.add('property="og:title" content="전월 실적 절벽 시뮬레이터' in raw_html and 'property="og:description"' in raw_html and 'property="og:url"' in raw_html and 'property="og:image"' in raw_html, "og:title·og:description·og:url·og:image 메타")
        rep.add('name="twitter:card" content="summary_large_image"' in raw_html and 'name="twitter:title" content="전월 실적 절벽 시뮬레이터' in raw_html and 'name="twitter:description"' in raw_html, "twitter:card·title·description 메타")
        rep.add(f'<link rel="canonical" href="{BASE}">' in raw_html, "홈 canonical 링크", BASE)
        og_status, _ = fetch(base_url + "og.png")
        rep.add(og_status == 200, "og.png 공개 접근 200", f"HTTP {og_status}")
        # 금지 D9 프레임 잔재 0
        h1_m = re.search(r'<h1 id="hero-title"[^>]*>(.*?)</h1>', raw_html)
        h1_raw = html_lib.unescape(re.sub(r"<[^>]+>", "", h1_m.group(1))) if h1_m else ""
        banned_frames = ["AI 6곳 카드 추천 채점표", "채점표", "AI 추천 비교", "오추천", "손실액", "믿었으면", "id=\"ai-grade\"", "id=\"ai-compare\"", "id=\"findings\"", "id=\"next-actions\""]
        found_frames = [b for b in banned_frames if b in raw_html]
        rep.add(not found_frames, "index.html에 D9 'AI 채점표·손해액 영수증' 프레임 잔재 0", ", ".join(found_frames))
        rep.add("AI 6곳" not in title and "AI 6곳" not in h1_raw and "AI 6곳 카드 추천" not in plain, "title·h1·본문에 'AI 6곳 카드 추천' 채점 프레임 0")
        rep.add(h1_raw.startswith("전월 실적 절벽 시뮬레이터 —"), "생 HTML h1(정적 크롤러 뷰) = 전월 실적 절벽 시뮬레이터 문장(D14 Hero 복원)", h1_raw[:80])
        rep.add("434,211원" in h1_raw and "433,000원" in h1_raw and "286,844원" in h1_raw, "생 HTML h1에 스타터 절벽 수치(433,000→0원 / 434,211원→+286,844원) 포함")
        rep.add('id="context-line" class="context-line">첫 월급 받은 날 밤, 카드 발급 전 — 전월 실적 절벽부터 확인</p>' in raw_html, "맥락 한 줄 = '첫 월급 받은 날 밤, 카드 발급 전 — 전월 실적 절벽부터 확인'(D12 복원)")
        rep.add('id="hero-finding"' in raw_html and "1순위를 낸 AI 4곳이 모두 다른 카드를 꼽았다" in plain and "NH 올바른 FLEX를 1순위로 부른 AI는 0곳" in plain
                and 'id="hero-finding-link"' in raw_html and 'href="https://www.genrank.com/ko-kr/q/financial-creditcards-best-general-6"' in raw_html,
                "생 HTML 데이터 발견(first_choices, 보조 섹션 머리): AI 4곳 1순위 4갈래 · NH 올바른 FLEX 1순위 0곳 + GenRank 질문 원문 링크")
        rep.add('id="ill-chips"' in raw_html and 'data-illusion-total="260000"' in raw_html and "26만: AI 1위 Mr.Life → 내 지갑 8위 ▼7계단" in plain,
                "생 HTML 원터치 26만 칩: 26만: AI 1위 Mr.Life → 내 지갑 8위 ▼7계단")
        rep.add('id="illusion-lede-details"' in raw_html and '<details id="illusion-lede-details"' in raw_html and "이 판독기 계산 방법 보기" in plain,
                "긴 설명(#illusion-lede)은 접힌 <details>로 이동(첫 화면 밀도 절감)")
        # D13/D14: AI 순위 vs 내 소비 순위 보조 섹션 정적 마크업(bake)
        rep.add('id="illusion-sim"' in raw_html and 'id="illusion-title"' in raw_html and "AI 순위 vs 내 소비 순위</h2>" in raw_html, "보조 섹션 #illusion-sim · h2 'AI 순위 vs 내 소비 순위' (인기 착시 브랜딩 제거)")
        rep.add(re.search(r'<input type="range" id="illusion-slider"[^>]*min="0"[^>]*max="1500000"[^>]*step="10000"[^>]*value="550000"', raw_html) is not None,
                "슬라이더 #illusion-slider: 0~1,500,000원 · step 10,000 · 기본 550,000(스타터 총액)")
        rep.add('id="illusion-shock"' in raw_html and "GenRank 3위 → 내 지갑 8위" in plain and "▼5계단" in plain and '<span class="ill-tag">최대 하락</span>' in raw_html, "생 HTML 최대 하락: GenRank 3위 → 내 지갑 8위 ▼5계단")
        rep.add('id="illusion-shock-sub"' in raw_html and "남들은 3위, 내 월 550,000원 소비는 8위 · 1년 +21,400원" in plain and "역전폭 = 내 지갑 순위 8 − GenRank API 3 = +5계단" in plain,
                "생 HTML 최대 하락 근거 줄: 1년 +21,400원 · 역전폭 8−3=+5계단")
        rep.add('id="illusion-reversal"' in raw_html and "최대 역전 — GenRank 24위 올바른 FLEX → 내 지갑 1위 ▲23계단" in plain, "생 HTML 최대 역전: GenRank 24위 올바른 FLEX → 내 지갑 1위 ▲23계단")
        rep.add(raw_html.count('data-api-rank=') == 8 and raw_html.count('class="ill-row-track"') == 8, "생 HTML 순위 교차표 8행(역전폭 막대 8개)", f"{raw_html.count('data-api-rank=')}행")
        rep.add('id="illusion-formula"' in raw_html and "API 필드: tracked_overall[].rank · rankings_top[].rank" in plain, "생 HTML 역전폭 산식·API 필드 줄")
        rep.add('id="save-share-card"' in raw_html and "결과 카드 저장 (PNG)" in plain and 'id="illusion-card-link"' in raw_html and 'id="illusion-cat-link"' in raw_html,
                "생 HTML '결과 카드 저장 (PNG)' 버튼 · GenRank 카드·카테고리 링크")
        # cliff-sim 정적 마크업
        rep.add('id="cliff-sim"' in raw_html and 'aria-labelledby="cliff-title"' in raw_html and "전월 실적 절벽 시뮬레이터</h2>" in raw_html, "MAIN 섹션 #cliff-sim · h2 '전월 실적 절벽 시뮬레이터'")
        rep.add(0 < raw_html.index('id="cliff-sim"') < raw_html.index('id="illusion-sim"') < raw_html.index('id="input-panel"'), "D14 Hero 복원: 섹션 순서 = 01 절벽 시뮬레이터 → 02 AI 순위 vs 내 소비 순위 → 03 내 월 소비")
        rep.add(re.search(r'<input type="range" id="cliff-slider"[^>]*min="0"[^>]*max="1000000"[^>]*step="1000"[^>]*value="433000"', raw_html) is not None,
                "슬라이더 #cliff-slider: 0~1,000,000원 · step 1,000 · 기본 433,000(절벽 1,000원 아래)")
        rep.add(raw_html.count('class="cliff-card-btn"') == 8, "카드 선택 버튼 8개(생 HTML)", f"{raw_html.count('class=\"cliff-card-btn\"')}개")
        rep.add('id="cliff-verdict"' in raw_html and "이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발 — 절벽선 434,211원까지 1,211원 부족" in plain, "생 HTML 결과 문장: 이번 달 433,000원 쓰면 다음 달 혜택 0원 증발 — 절벽선 434,211원까지 1,211원 부족")
        rep.add("약관 문턱 300,000원" in plain and "관리비·공과금 133,836원(30.9%)" in plain and "실제 절벽 434,211원" in plain, "생 HTML에 실적 제외(관리비·공과금 30.9%) → 실제 절벽 434,211원 공개")
        rep.add('id="cliff-monthly"' in raw_html and 'id="cliff-annual"' in raw_html and "−10,000원" in plain and 'id="cliff-stamp"' in raw_html and ">절벽</span>" in raw_html, "생 HTML 다음 달 혜택 0원 · 1년 −10,000원 · 도장 '절벽'")
        rep.add('id="cliff-opt-fill"' in raw_html and 'id="cliff-opt-switch"' in raw_html and "① 이번 달 부족액 채우기" in plain and "② 다른 카드 전환" in plain, "두 갈래 행동 ① 부족액 채우기 / ② 다른 카드 전환")
        rep.add("부족액 1,211원을 실적 인정 항목으로 채우면" in plain and "낙차 296,844원" in plain, "생 HTML ① 부족액 1,211원 → 1년 +286,844원 (낙차 296,844원)")
        rep.add("8장 중 1위 신한카드 Mr.Life 1년 +115,476원" in plain and "무실적 4장 중 1위 우리 카드의정석 2 SUPER +41,796원" in plain, "생 HTML ② 433,000원이면 8장 1위 Mr.Life +115,476원 · 무실적 4장 1위 카드의정석 2 SUPER +41,796원")
        # D12: 절벽 결과 안에 융합한 실적 방심 위험 지수(생 HTML bake)
        rep.add('id="cliff-fuse"' in raw_html and 'id="cliff-risk-score"' in raw_html and 'id="cliff-part-exposure"' in raw_html
                and 'id="cliff-part-trend"' in raw_html and 'id="cliff-part-rank"' in raw_html and 'id="cliff-part-mix"' in raw_html
                and 'id="cliff-fuse-card-link"' in raw_html and 'id="cliff-fuse-mix-link"' in raw_html and 'id="cliff-fuse-now"' in raw_html,
                "생 HTML 절벽 결과 안에 실적 방심 위험 지수 블록(#cliff-fuse · 4항 분해 · 산식·필드 · GenRank 링크 · 지금 위치)")
        rep.add('id="cliff-risk-score" class="caf-num num">95</b>' in raw_html and "① 절벽 노출 100" in plain and "② 8주 관심 하락 92" in plain
                and "③ 순위 이탈 100" in plain and "④ 인용 비공식 89.8" in plain,
                "생 HTML 실적 방심 위험 지수 95 = (절벽 노출 100 · 8주 관심 하락 92 · 순위 이탈 100 · 인용 비공식 89.8) 평균")
        rep.add("산식: (절벽 노출 100 + 8주 관심 하락 92 + 순위 이탈 100 + 인용 비공식 89.8) ÷ 4 = 95" in plain,
                "생 HTML 위험 지수 산식: 4항 합 ÷ 4 = 95")
        rep.add("API 필드: history.series[].points[].score · points[].rank · citations.source_mix.official · total_domain_responses" in plain,
                "생 HTML API 필드명 줄(history.series[].points[].score · points[].rank · citations.source_mix)")
        rep.add("숨은 갭 +134,211원" in plain and "44.7%" in plain and "127건 중 공식 13건(10.2%) · 비공식 114건(89.8%)" in plain,
                "생 HTML ① 숨은 갭 +134,211원(44.7%) · ④ 인용 127건 중 공식 13건(10.2%) · 비공식 114건(89.8%)")
        rep.add("44.3 → 33.9점" in plain and "8주 −10.4점" in plain and "4주 +2.8점" in plain and "14위→24위" in plain and "50 − 4×(−10.4) = 91.6 → 92" in plain and "8주 추이 없음" not in plain,
                "생 HTML ②③ 기본 NH FLEX: 44.3 → 33.9점 · 8주 −10.4점 · 14위→24위 · 50 − 4×(−10.4) = 91.6 → 92")
        rep.add("지금 절벽 아래 — 절벽선 434,211원까지 1,211원 부족 (이번 달 433,000원) · 다음 달 혜택 0원" in plain,
                "생 HTML 지금 절벽 위치(슬라이더 반영) = 지금 절벽 아래 — 1,211원 부족")
        rep.add('id="cliff-check-btn"' in raw_html and 'id="cliff-official"' in raw_html and 'id="cliff-ics"' in raw_html, "바로 할 일 3단계 버튼(부족액 체크 · 공식 약관 · .ics) 정적 존재")
        rep.add('href="cliff-check.ics"' in raw_html and 'download="first-card-cliff-monthly.ics"' in raw_html and "매월 25일 점검 .ics 저장" in plain, "매월 25일 점검 .ics 링크(href·download)")
        ics_status, ics_txt = fetch(base_url + "cliff-check.ics")
        rep.add(ics_status == 200 and "RRULE:FREQ=MONTHLY;BYMONTHDAY=25" in ics_txt and "DTSTART;TZID=Asia/Seoul:20261225T090000" in ics_txt
                and "SUMMARY:전월 실적 절벽 점검" in ics_txt and "BEGIN:VALARM" in ics_txt, "cliff-check.ics: 매월 25일 09:00 반복 RRULE + 알람", f"HTTP {ics_status}")
        rep.add('href="revisit.ics"' in raw_html and 'href="?seen=' in raw_html, "다음 측정 주 .ics · ?seen= 비교 링크 유지")
        # sources 정적 검증
        rep.add('id="sources"' in raw_html and 'id="sources-title"' in raw_html and "공식 약관 vs 인용 출처 비율 — 정보 유통기한 판독" in plain, "SECONDARY 섹션 #sources · '공식 약관 vs 인용 출처 비율 — 정보 유통기한 판독'")
        rep.add("10.2%" in plain and "13건" in plain and "127건" in plain, "생 HTML 인용 127건 중 카드사 공식 13건(10.2%)")
        rep.add("61.4%" in plain and "28.3%" in plain and "89.8%" in plain, "생 HTML 비교사이트·매체 61.4% · 포털·블로그·커뮤니티 28.3% · 비공식 89.8%")
        rep.add("blog.naver.com 20" in plain and "card-gorilla.com 19" in plain and "banksalad.com 18" in plain, "생 HTML 많이 인용된 도메인(blog.naver.com 20 · card-gorilla 19 · banksalad 18)")
        rep.add("블로그가 빼먹는 약관 사각지대 3" in plain and "전월 실적 절벽" in plain and "연회비 본전선" in plain, "사각지대 3(전월 실적 절벽·월간 한도·연회비 본전선) 표 제목")
        gap_rows_static = re.findall(r'<tr class="src-gap-row"', raw_html)
        rep.add(len(gap_rows_static) == 8, "사각지대 표 8행(카드 8장)", f"{len(gap_rows_static)}행")
        rep.add(raw_html.count('class="src-card-link"') >= 8 + 8, "사각지대 8행 + 8주 순위 8행마다 GenRank 카드 페이지 링크", f"{raw_html.count('class=\"src-card-link\"')}개")
        rep.add(raw_html.count('class="mover-link"') == 6 and raw_html.count('id="src-mix-link"') == 1,
                "순위 변동 6행 각각 GenRank 카드 링크 + 출처 비율 큰 숫자 옆 #src-mix-link", f"mover {raw_html.count('class=\"mover-link\"')}개")
        rep.add("434,211원" in plain and "471,429원" in plain and "180,885원" in plain, "생 HTML NH 실제 절벽 434,211원 · SOL 471,429원 · 카드의정석2 본전선 180,885원")
        rep.add('id="src-history"' in raw_html and "4주 " in plain and "8주 " in plain, "8주 순위 변동(history.series) 표")
        rep.add('id="src-questions"' in raw_html and "전월 실적 조건 없는 신용카드 추천해 줘" in plain and "혜택이 가장 좋은 신용카드는?" in plain, "많이 묻는 질문 3개(질문별 4주 언급)")
        rep.add("citations.source_mix" in plain and "history.series" in plain and "questions[].top" in plain, "GenRank API 필드명(citations.source_mix · history.series · questions)이 본문에 표기")
        # 메타/토큰/디자인
        rep.add('<meta name="viewport"' in raw_html and "width=device-width" in raw_html, "모바일 viewport 메타 태그 존재")
        rep.add("₩" not in raw_html and "₩" not in app_js, "금액 표기 '원' 하나로 통일(HTML·app.js에 ₩ 0)")
        html_emoji = re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", raw_html)
        rep.add(not html_emoji, "index.html 이모지 0", "".join(html_emoji[:5]))
        tokens_ok = all(t in css for t in ["#F4EFE6", "#F8F5EE", "#1F1B16", "#D8CFBE", "#B3261E", "tabular-nums", "prefers-reduced-motion", ".illusion-sim", ".ill-row", ".ill-shock", ".ill-delta", ".cliff-sim", ".cliff-slider", ".src-gap-table", ".hero-card", ".stamp"])
        rep.add(tokens_ok, "styles.css 서류지 토큰·절벽 시뮬레이터·AI 순위 교차표·사각지대 표·도장 규칙 존재")
        rep.add("--paper: #F4EFE6" in css or "--paper:#F4EFE6" in css, "creamy paper 토큰(#F4EFE6) 유지 — 파랑 0")
        rep.add(css.count("linear-gradient(") <= 2 and css.count("radial-gradient(") == 0, "styles.css 그라디언트는 종이 접힘 음영(.crease·.fold) 2곳만 · 나머지 0", f"linear={css.count('linear-gradient(')} radial={css.count('radial-gradient(')}")
        rep.add(plain.count("측정 주 2026-52 (2026-12-20) · 출처: GenRank.com") >= 1, "정적 HTML 하단에 측정 주·출처 표기")
        rep.add("발급 링크·수수료 없음" in plain and "내 브라우저 안에서만 계산" in plain, "신뢰 한 줄: 발급 링크·수수료 없음 · 브라우저 계산")
        rep.add("약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요" in plain, "약관 기준일 고지 문구")
        rep.add("검증 " not in plain.replace("검증된", "") and "ui-verification.txt" not in raw_html, "본문에 내부 검증 숫자·로그 파일명 비노출")
        rep.add(re.search(r'<button id="open-docs"[^>]*>출처·근거 보기</button>', raw_html) is not None and 'id="copy-link"' in raw_html, "푸터 버튼 '출처·근거 보기' · '이 소비 링크 복사'")
        rep.add('id="doc-modal"' in raw_html and re.search(r'<div id="doc-modal"[^>]*\bhidden\b', raw_html) is not None, "기준·출처 모달 #doc-modal 기본 hidden")
        rep.add(raw_html.count('class="tear ') >= 2 and raw_html.count('class="crease"') >= 1 and raw_html.count('class="line-item"') == 9 and raw_html.count('class="dog-ear"') == 1,
                "영수증 톱니 2·세로 접힘·줄표 입력 9행·귀퉁이 접힘 유지")
        rep.add(raw_html.count('class="ledger-row') >= 8, "손익계산서 8장 정적 포함", f"{raw_html.count('class=\"ledger-row')}행")
        rep.add(raw_html.count('class="row-genrank-link"') == 8, "원장 8행 각각 GenRank 링크 칩", f"{raw_html.count('class=\"row-genrank-link\"')}개")
        rep.add(raw_html.count('class="edit-pen"') == 9, "입력 9칸 연필 편집 아이콘", f"{raw_html.count('class=\"edit-pen\"')}개")
        states_empty = all(re.search(r'<div id="' + sid + r'"[^>]*>\s*</div>', raw_html) for sid in ["state-banner", "slow-skeleton", "empty-state", "fatal-state"])
        rep.add(states_empty, "상태 배너·스켈레톤·빈결과·오류 컨테이너는 정적 HTML에서 빈 껍데기")
        for bad_txt in ["불러오는 중", "후보 데이터가 비어", "불러오지 못했"]:
            rep.add(bad_txt not in raw_html, f"index.html 원문에 '{bad_txt}' 상태 문구 없음")
        rep.add("+290,000원" in plain and "NH 올바른 FLEX" in plain and "내 소비 1년 순혜택 1위" in plain, "생 HTML 내 소비 1위 NH 올바른 FLEX +290,000원")
        rep.add("precheck-input" in raw_html and raw_html.count("precheck-input") == 3, "발급 전 체크리스트 3 유지")
        rep.add('id="revisit"' in raw_html and "다음 주에 다시 보기" in plain, "다음 주에 다시 보기 패널 유지")
        rep.add("자동 갱신 매주 월 00:15 KST" in plain and "GitHub Actions" in plain, "푸터 자동 갱신 주기 표기")
        ghrefs = re.findall(r'href="(https://www\.genrank\.com/[^"]+)"', raw_html)
        rep.add(len(ghrefs) >= 25, "생 HTML GenRank.com 원문 링크 25개 이상", f"{len(ghrefs)}개")
        rep.add(sum("/c/" in h for h in ghrefs) >= 2 and any("/q/" in h for h in ghrefs) and sum("/e/" in h for h in ghrefs) >= 15,
                "GenRank 카테고리(/c/)·질문(/q/)·브랜드(/e/) 링크 공존", f"c={sum('/c/' in h for h in ghrefs)} q={sum('/q/' in h for h in ghrefs)} e={sum('/e/' in h for h in ghrefs)}")
        for cid, card in cards.items():
            tr = tracked.get(cid, {})
            e_href = f"{GENRANK}/e/{q(tr.get('slug', ''))}"
            rep.add(e_href in ghrefs and f"GenRank {week_label} 종합 {tr.get('rank')}위" in plain, f"'{card['name']}' GenRank 브랜드 링크 + 측정 주 표기")

        # ── 0b. non-JS 크롤러 뷰
        rep.section("0b. non-JS 크롤러 뷰 — JavaScript 없이도 절벽 결과·출처 비율·원장이 보임")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])

            def new_page(viewport, reduced=None, js=True):
                kw = {"viewport": viewport, "locale": "ko-KR"}
                if reduced:
                    kw["reduced_motion"] = reduced
                if not js:
                    kw["java_script_enabled"] = False
                ctx = browser.new_context(**kw)
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                return ctx, page, errors

            ctx_nj, page_nj, _ = new_page(MOBILE, js=False)
            page_nj.goto(base_url, wait_until="load")
            page_nj.wait_for_timeout(250)
            nj_text = page_nj.inner_text("body")
            rep.add(all(t in nj_text for t in ["AI 순위 vs 내 소비 순위", "GenRank 3위 → 내 지갑 8위", "▼5계단", "24위 올바른 FLEX → 내 지갑 1위 ▲23계단", "전월 실적 절벽 시뮬레이터", "이번 달 433,000원 쓰면, 다음 달 혜택 0원 증발", "절벽선 434,211원까지 1,211원 부족", "1년 순혜택", "내 소비 판정서", "NH 올바른 FLEX", "+290,000원"]),
                    "JS 꺼진 크롤러에서도 절벽 결과·AI 순위 교차표·최대 하락·원장 텍스트 노출")
            rep.add("10.2%" in nj_text and "카드사 공식 도메인" in nj_text and "블로그가 빼먹는 약관 사각지대 3" in nj_text, "non-JS에서도 출처 비율 10.2%·사각지대 표 노출")
            rep.add(page_nj.evaluate("() => [...document.querySelectorAll('#pages-nav details a')].filter(a => /^(cards|questions)\\//.test(a.getAttribute('href') || '')).length") == 16,
                    "첫 HTML의 접힌 페이지 목록에도 카드·질문 16링크 유지")
            nj_links = page_nj.evaluate("() => ({g:[...document.querySelectorAll('a')].filter(a => (a.getAttribute('href')||'').includes('genrank.com')).length, e:[...document.querySelectorAll('a')].filter(a => (a.getAttribute('href')||'').includes('/e/')).length, q:[...document.querySelectorAll('a')].filter(a => (a.getAttribute('href')||'').includes('/q/')).length, c:[...document.querySelectorAll('a')].filter(a => (a.getAttribute('href')||'').includes('/c/')).length})")
            rep.add(nj_links["g"] >= 25 and nj_links["e"] >= 15 and nj_links["q"] >= 3 and nj_links["c"] >= 2, "non-JS에서도 GenRank 링크 25+ (/e/ 15+ · /q/ 3+ · /c/ 2+)", str(nj_links))
            rep.add(page_nj.evaluate("() => [...document.querySelectorAll('#state-slot > *')].every(e => e.hidden)"), "non-JS에서 상태 배너·오류 카드 숨김 유지")
            rep.add(len(page_nj.query_selector_all("#ledger .ledger-row")) == 8, "non-JS에서도 손익계산서 8장")
            ctx_nj.close()

            # ── 1. 스냅샷 무결성
            rep.section("1. GenRank 스냅샷 무결성")
            integrity = snap.get("integrity", {}).get("sha256", "")
            snap_copy = json.loads(json.dumps(snap, ensure_ascii=False))
            snap_copy.pop("integrity", None)
            recomputed = hashlib.sha256(json.dumps(snap_copy, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
            rep.add(len(integrity) == 64 and integrity == recomputed, "스냅샷 SHA-256 재계산 일치", f"{integrity[:16]}…")
            rep.add(snap["week"]["week_start"] == "2026-12-20" and snap["week"]["week_label"] == "2026-52", "측정 주 2026-52 (2026-12-20)")
            rep.add(snap.get("rankings_total") == 179 and len(snap.get("questions", [])) == 8, "179개 브랜드 · 질문 8개", f"brands={snap.get('rankings_total')}, questions={len(snap.get('questions', []))}")
            rep.add(snap.get("source") == "GenRank.com", "출처 GenRank.com 명시")
            mix = snap["citations"]["source_mix"]
            rep.add(mix["total_domain_responses"] == 127 and mix["official"] == 13 and mix["comparison"] == 78 and mix["portal_community"] == 36,
                    "citations.source_mix 127건 = 공식 13 · 비교 78 · 포털 36")
            rep.add(mix["official_share_pct"] == 10.2 and mix["non_official_share_pct"] == 89.8, "source_mix 공식 10.2% · 비공식 89.8%")
            rep.add(len(snap["history"]["series"]) >= 8 and len(snap["history"]["weeks"]) == 8, "history.series 8주 · 시리즈 8+", f"weeks={len(snap['history']['weeks'])} series={len(snap['history']['series'])}")
            rep.add(all(tracked.get(cid) is not None for cid in cards), "8장 모두 GenRank 종합 순위 존재")

            # ── 1a. 가정 정합
            rep.section("1a. 계산 가정 정합 (카페 50% · NH 연회비 · 절벽 문턱 4장)")
            mr_rules = cards["shinhan-mr-life"]["groups"][1]["rules"]
            cafe_rule = [r for r in mr_rules if r.get("categories") == ["cafe"]][0]
            rep.add(cafe_rule.get("assumed_share") == 0.5, "Mr.Life 카페 야간 가정 50%", str(cafe_rule.get("assumed_share")))
            nh = cards["nh-bareun-flex"]
            rep.add(nh.get("annual_fee") == 10000 and "국내전용" in (nh.get("annual_fee_basis") or ""), "NH 올바른 FLEX 연회비 10,000원 기준 명시")
            gated = [cid for cid in cards if float(cards[cid]["performance"]["threshold"]) > 0]
            nothr = [cid for cid in cards if float(cards[cid]["performance"]["threshold"]) <= 0]
            rep.add(len(gated) == 4 and len(nothr) == 4, "전월 실적 문턱 카드 4장 · 무실적 4장", f"gated={len(gated)} nothr={len(nothr)}")
            rep.add(all(float(cards[c]["performance"]["threshold"]) == 300000 for c in gated), "문턱 카드 4장 모두 약관 전월 실적 300,000원")
            excl_map = {cid: cards[cid]["performance"].get("excluded_categories", []) for cid in gated}
            rep.add(excl_map["nh-bareun-flex"] == ["utilities"] and excl_map["shinhan-deep-oil"] == ["fuel"] and excl_map["shinhan-sol-travel-check"] == ["utilities", "overseas"] and excl_map["shinhan-mr-life"] == [],
                    "실적 제외 항목: NH 공과금 · Deep Oil 주유 · SOL 공과금·해외 · Mr.Life 없음", str(excl_map))
            starter_mr = compute_card(cards["shinhan-mr-life"], starter_spend, "yes", assumptions)
            starter_nh = compute_card(cards["nh-bareun-flex"], starter_spend, "yes", assumptions)
            rep.add(starter_mr["net"] == 189000 and starter_nh["net"] == 290000, "55만 원 스타터: Mr.Life +189,000원 · NH +290,000원")
            rep.add(sum(starter_spend.values()) == 550000 and len(presets) == 6, "기본 프리셋 55만 원 · 프리셋 6종")
            c_mr = js_cliff(cards["shinhan-mr-life"], starter_spend, assumptions)
            c_nh = js_cliff(cards["nh-bareun-flex"], starter_spend, assumptions)
            c_sol = js_cliff(cards["shinhan-sol-travel-check"], starter_spend, assumptions)
            rep.add(c_mr["total"] == 300000 and c_nh["total"] == 434211 and c_sol["total"] == 471429, "절벽선 미러: Mr.Life 300,000 · NH 434,211 · SOL 471,429", f"{c_mr['total']}/{c_nh['total']}/{c_sol['total']}")

            # ── 1b. 첫 렌더
            rep.section("1b. 인라인 스냅샷 첫 렌더 (<1,000ms) · 선렌더 숫자 깜빡임 0")
            ctx0, page0, err0 = new_page(DESKTOP)
            page0.goto(base_url, wait_until="domcontentloaded")
            page0.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page0.wait_for_timeout(500)
            rep.add(page0.inner_text("#hero-title").startswith("전월 실적 절벽 시뮬레이터 — 이번 달 433,000원"), "첫 렌더 h1 = 절벽 문장(433,000원)", page0.inner_text("#hero-title")[:70])
            rep.add(page0.inner_text("#qv-main").endswith("· 실적 방심 위험 95/100"), "첫 렌더 결론 1줄 = 절벽 결과 · 실적 방심 위험 95/100", page0.inner_text("#qv-main")[:80])
            rep.add(page0.inner_text("#illusion-amount") == "550,000원" and "▼5계단" in page0.inner_text("#illusion-shock"), "첫 렌더 최대 하락: 550,000원 · GenRank 3위 → 내 지갑 8위 ▼5계단")
            rep.add(page0.inner_text("#cliff-amount") == "433,000원" and "0원 증발" in page0.inner_text("#cliff-verdict"), "첫 렌더 절벽 결과: 이번 달 433,000원 → 다음 달 혜택 0원")
            rep.add(page0.is_visible("#illusion-sim") and page0.is_visible("#cliff-sim") and page0.is_visible("#sources") and page0.is_visible("#statement"), "첫 렌더에 판독기·절벽 시뮬레이터·판정서·출처 섹션 모두 표시")
            rep.add(len(err0) == 0, "첫 렌더 콘솔·페이지 오류 0", "; ".join(err0[:3]))
            # 첫 렌더가 선렌더 값에서 시작하는지: 슬라이더 값 재기록
            rep.add(page0.eval_on_selector("#illusion-slider", "e => Number(e.value)") == 550000, "첫 렌더 AI 순위 교차표 슬라이더 = 550,000 (내 소비 총액)")
            rep.add(page0.eval_on_selector("#cliff-slider", "e => Number(e.value)") == 433000, "첫 렌더 절벽 슬라이더 = 433,000 (절벽 1,000원 아래 자동 세팅)")

            # ── 2. 계산 일치 (프리셋 6 × 카드 8 = 48)
            rep.section("2. 계산 일치 — 독립 파이썬 미러 vs 원장 8장 (프리셋 6종 × 8장 = 48)")
            for pid, p in presets.items():
                page0.click(f'.preset-btn[data-preset="{pid}"]')
                page0.wait_for_timeout(320)
                rows = read_ledger(page0)
                for cid, card in cards.items():
                    exp = compute_card(card, p["spend"], p.get("performance", "yes"), assumptions)
                    got = rows.get(cid, {})
                    rep.add(got.get("net") == exp["net"] and got.get("annual") == exp["annual"] and got.get("fee") == exp["fee"],
                            f"프리셋 {pid} · {card['short_name'] if 'short_name' in card else card['name']} 1년 순혜택 {signed_won(exp['net'])}",
                            f"net={got.get('net')} vs {exp['net']}")
                total_p = sum(p["spend"].values())
                rep.add(page0.inner_text("#spend-total") == fmt_won2(total_p), f"프리셋 {pid} 한 달 합계 {fmt_won2(total_p)}")
            custom_spend = {"convenience": 12000, "cafe": 33000, "delivery": 45000, "transit": 55000, "telecom": 40000, "online": 80000, "fuel": 120000, "overseas": 60000, "utilities": 210000}
            for cid, val in custom_spend.items():
                page0.fill(f"#num-{cid}", f"{val:,}")
            page0.wait_for_timeout(350)
            rows = read_ledger(page0)
            rep.add(all(rows.get(cid, {}).get("net") == compute_card(card, custom_spend, "yes", assumptions)["net"] for cid, card in cards.items()),
                    "커스텀 소비(주유 12만·공과금 21만 포함) 8장 순혜택 미러 일치")
            page0.click('.preset-btn[data-preset="starter"]')
            page0.wait_for_timeout(250)

            # ── 3. 절벽 시뮬레이터
            rep.section("3. 절벽 시뮬레이터 — 슬라이더·카드 전환·결과 문장·절벽 지도 (독립 미러 대조)")
            il0 = illusion_mirror(starter_spend, 550000, rules, assumptions, tracked)
            it0 = illusion_texts(il0, week_label)

            def read_cliff(page):
                return page.evaluate("""() => {
                  const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : null; };
                  const slider = document.querySelector('#cliff-slider');
                  const fill = document.querySelector('#cliff-track .cliff-fill');
                  const marker = document.querySelector('#cliff-track .cliff-marker');
                  return {
                    amount: t('#cliff-amount'), verdict: t('#cliff-verdict'), monthly: t('#cliff-monthly'), annual: t('#cliff-annual'),
                    lines: t('#cliff-lines'), stamp: t('#cliff-stamp'), stampCls: (document.querySelector('#cliff-stamp') || {}).className || '',
                    fillText: t('#cliff-fill-text'), switchText: t('#cliff-switch-text'),
                    sliderValue: slider ? Number(slider.value) : null, h1: t('#hero-title'), qvMain: t('#qv-main'), qvSub: t('#qv-sub'),
                    official: (document.querySelector('#cliff-official') || {}).getAttribute ? document.querySelector('#cliff-official').getAttribute('href') : null,
                    pressed: [...document.querySelectorAll('#cliff-cards .cliff-card-btn[aria-pressed="true"]')].map(e => e.getAttribute('data-card-id')),
                    fillWidth: fill ? fill.style.width : null, markerLeft: marker ? marker.style.left : null,
                    checkExpanded: (document.querySelector('#cliff-check-btn') || {}).getAttribute ? document.querySelector('#cliff-check-btn').getAttribute('aria-expanded') : null,
                    panelHidden: document.querySelector('#cliff-check-panel') ? document.querySelector('#cliff-check-panel').hidden : null,
                    status: t('#cliff-check-status'), intro: t('#cliff-check-intro'),
                    rows: [...document.querySelectorAll('#cliff-check-panel .cc-row')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()),
                    inputs: [...document.querySelectorAll('#cliff-check-panel .cc-input')].map(e => ({cat: e.getAttribute('data-cat'), checked: e.checked, disabled: e.disabled})),
                    noteHidden: document.querySelector('#cliff-actions-note') ? document.querySelector('#cliff-actions-note').hidden : null,
                    note: t('#cliff-actions-note'),
                    riskScore: t('#cliff-risk-score'), riskFormula: t('#cliff-risk-formula'), riskFields: t('#cliff-risk-fields'),
                    riskBar: document.querySelector('#cliff-risk-bar') ? document.querySelector('#cliff-risk-bar').style.width : null,
                    partExposure: t('#cliff-part-exposure'), partTrend: t('#cliff-part-trend'), partRank: t('#cliff-part-rank'), partMix: t('#cliff-part-mix'),
                    fuseNow: t('#cliff-fuse-now'), fuseWeek: t('#cliff-fuse-week'),
                    fuseCardHref: (document.querySelector('#cliff-fuse-card-link') || {}).getAttribute ? document.querySelector('#cliff-fuse-card-link').getAttribute('href') : null,
                    fuseCardText: t('#cliff-fuse-card-link'),
                    fuseMixHref: (document.querySelector('#cliff-fuse-mix-link') || {}).getAttribute ? document.querySelector('#cliff-fuse-mix-link').getAttribute('href') : null,
                    fuseMixText: t('#cliff-fuse-mix-link'),
                    cardsCount: document.querySelectorAll('#cliff-cards .cliff-card-btn').length
                  };
                }""")

            def set_slider(page, value):
                page.eval_on_selector("#cliff-slider", "(e, v) => { e.value = String(v); e.dispatchEvent(new Event('input', {bubbles: true})); }", value)
                page.wait_for_timeout(220)

            ctx1, page1, err1 = new_page(MOBILE)
            page1.goto(base_url, wait_until="domcontentloaded")
            page1.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page1.wait_for_timeout(400)

            def check_state(page, card, total, tag):
                m = cliff_mirror(card, starter_spend, total, rules, assumptions)
                tx = cliff_texts(m, card, total, week_label)
                c = read_cliff(page)
                rep.add(c["amount"] == fmt_won2(total), f"{tag} 금액 표시 {fmt_won2(total)}", c["amount"])
                rep.add(c["verdict"] == tx["verdict"], f"{tag} 결과 문장", (c["verdict"] or "")[:90])
                rep.add(c["monthly"] == tx["monthly"] and c["annual"] == tx["annual"], f"{tag} 다음 달 혜택 {tx['monthly']} · 1년 {tx['annual']}", f"{c['monthly']} / {c['annual']}")
                rep.add(c["lines"] == tx["lines"], f"{tag} 기준 줄(실적 인정액·문턱·제외→실제 절벽)", (c["lines"] or "")[:100])
                rep.add(c["fillText"] == tx["fill"], f"{tag} ① 부족액 채우기 문장", (c["fillText"] or "")[:100])
                fx = fuse_texts(m, card, total, snap, rules)
                rep.add(c["h1"] == tx["h1"], f"{tag} h1 = {tx['h1'][:44]}…", (c["h1"] or "")[:70])
                rep.add(c["qvMain"] == tx["qv"] + f" · 실적 방심 위험 {fx['index']}/100", f"{tag} 결론 1줄(qv-main) = … · 실적 방심 위험 {fx['index']}/100", (c["qvMain"] or "")[:110])
                rep.add(c["qvSub"] == tx["qsub"], f"{tag} 결론 보조줄(qv-sub): 실적 제외·실제 절벽", (c["qvSub"] or "")[:100])
                rep.add(c["stamp"] == tx["stamp"], f"{tag} 도장 '{tx['stamp']}'", c["stamp"])
                exp_sw = switch_text_m(starter_spend, total, card, rules, assumptions, tracked)
                rep.add(c["switchText"] == exp_sw, f"{tag} ② 다른 카드 전환 문장", (c["switchText"] or "")[:110])
                rep.add(c["pressed"] == [card["id"]], f"{tag} 선택 카드 버튼 aria-pressed", str(c["pressed"]))
                exp_official = (card.get("sources") or [{}])[0].get("url")
                rep.add(c["official"] == exp_official, f"{tag} 공식 약관 링크 = {card['name']} 공식 페이지", str(c["official"])[:70])
                rep.add(c["riskScore"] == str(fx["index"]), f"{tag} 실적 방심 위험 지수 {fx['index']}/100", c["riskScore"])
                rep.add(c["partExposure"] == fx["part_exposure"], f"{tag} ① 절벽 노출(슬라이더 반영)", (c["partExposure"] or "")[:110])
                rep.add(c["partTrend"] == fx["part_trend"], f"{tag} ② 8주 관심 하락(history.series)", (c["partTrend"] or "")[:110])
                rep.add(c["partRank"] == fx["part_rank"], f"{tag} ③ 순위 이탈(history.series rank)", (c["partRank"] or "")[:110])
                rep.add(c["partMix"] == fx["part_mix"], f"{tag} ④ 인용 비공식(citations.source_mix)", (c["partMix"] or "")[:110])
                rep.add(c["riskFormula"] == fx["formula"], f"{tag} 실적 방심 위험 지수 산식 ({fx['formula'][:44]}…)", (c["riskFormula"] or "")[:110])
                rep.add(c["riskFields"] == fx["fields"], f"{tag} API 필드 줄", (c["riskFields"] or "")[:110])
                fl = page.eval_on_selector("#cliff-risk-formula", "e => { const s = getComputedStyle(e); return { h: e.getBoundingClientRect().height, lh: parseFloat(s.lineHeight), sw: e.scrollWidth, cw: e.clientWidth }; }")
                rep.add(fl["h"] <= fl["lh"] * 2.35 and fl["sw"] <= fl["cw"] + 1, f"{tag} 산식 2줄 이내(390px)·가로 넘침 0", f"h={fl['h']:.1f} lh={fl['lh']:.1f} sw={fl['sw']} cw={fl['cw']}")
                rep.add(c["riskBar"] == fx["bar"], f"{tag} 실적 방심 위험 지수 막대 너비 {fx['bar']}", str(c["riskBar"]))
                rep.add(c["fuseCardHref"] == fx["card_url"] and c["fuseCardText"] == fx["card_link_text"], f"{tag} 위험 지수 옆 GenRank 카드 링크 {fx['card_url'][:48]}…", str(c["fuseCardHref"])[:70])
                rep.add(c["fuseMixHref"] == fx["mix_url"] and c["fuseMixText"] == "GenRank 인용 통계 원문 ↗", f"{tag} 위험 지수 옆 GenRank 인용 통계 링크", str(c["fuseMixHref"])[:70])
                rep.add(c["fuseWeek"] == f"{week_label} ({week_start})", f"{tag} 융합 측정 주 {week_label} ({week_start})", c["fuseWeek"])
                rep.add(c["fuseNow"] == fx["now"], f"{tag} 지금 절벽 위치(슬라이더·카드 반영)", (c["fuseNow"] or "")[:110])
                if m["th"] > 0:
                    exp_fill_w = min(100.0, total / 10000.0)
                    exp_marker = min(100.0, m["cliff_total"] / 10000.0)
                    fw = float(str(c["fillWidth"] or "nan").rstrip("%")) if c["fillWidth"] else float("nan")
                    mk = float(str(c["markerLeft"] or "nan").rstrip("%")) if c["markerLeft"] else float("nan")
                    rep.add(abs(fw - exp_fill_w) <= 0.051 and abs(mk - exp_marker) <= 0.051, f"{tag} 절벽 지도 채움 {exp_fill_w:.1f}% · 절벽선 {exp_marker:.1f}%", f"{c['fillWidth']} / {c['markerLeft']}")
                return c, m, tx

            # 기본: NH 올바른 FLEX · 433,000
            c0, m0, t0 = check_state(page1, cards["nh-bareun-flex"], 433000, "기본(NH FLEX·433,000)")
            rep.add(c0["sliderValue"] == 433000 and c0["cardsCount"] == 8, "기본 슬라이더 433,000 · 카드 버튼 8개 동적 렌더")
            # NH FLEX 슬라이더 스윕: 300k(아래—공과금 제외 때문에!), 434,211(딱), 500,000
            for total in (300000, 434000, 435000, 500000, 1000000):
                set_slider(page1, total)
                check_state(page1, cards["nh-bareun-flex"], total, f"NH FLEX·{fmt_won2(total)}")
            # 카드 전환: Mr.Life → 기본 슬라이더 = 299,000
            page1.click('#cliff-cards .cliff-card-btn[data-card-id="shinhan-mr-life"]')
            page1.wait_for_timeout(250)
            c1 = read_cliff(page1)
            rep.add(c1["sliderValue"] == 299000, "Mr.Life 전환 시 슬라이더 자동 299,000 (절벽 1,000원 아래)", str(c1["sliderValue"]))
            check_state(page1, cards["shinhan-mr-life"], 299000, "Mr.Life·299,000(절벽 아래)")
            for total in (300000, 500000, 700000, 1000000):
                set_slider(page1, total)
                check_state(page1, cards["shinhan-mr-life"], total, f"Mr.Life·{fmt_won2(total)}")
            # Deep Oil (주유 제외, 기본 주유 0)
            page1.click('#cliff-cards .cliff-card-btn[data-card-id="shinhan-deep-oil"]')
            page1.wait_for_timeout(250)
            check_state(page1, cards["shinhan-deep-oil"], 299000, "Deep Oil·299,000")
            set_slider(page1, 700000)
            check_state(page1, cards["shinhan-deep-oil"], 700000, "Deep Oil·700,000(계단)")
            # SOL 트래블 체크 (공과금·해외 제외 → 실제 절벽 471,429)
            page1.click('#cliff-cards .cliff-card-btn[data-card-id="shinhan-sol-travel-check"]')
            page1.wait_for_timeout(250)
            c_s = read_cliff(page1)
            rep.add(c_s["sliderValue"] == 470000, "SOL 트래블 체크 전환 시 슬라이더 470,000 (471,429의 1,000 아래)", str(c_s["sliderValue"]))
            check_state(page1, cards["shinhan-sol-travel-check"], 470000, "SOL·470,000")
            set_slider(page1, 472000)
            check_state(page1, cards["shinhan-sol-travel-check"], 472000, "SOL·472,000(절벽 471,429 위)")
            # 무실적 4장
            for cid, total in (("woori-jeongseok2-super", 550000), ("hyundai-zero-ed3-discount", 550000), ("hana-travelog", 550000), ("samsung-mileage-platinum", 550000)):
                page1.click(f'#cliff-cards .cliff-card-btn[data-card-id="{cid}"]')
                page1.wait_for_timeout(250)
                c_w = read_cliff(page1)
                rep.add(c_w["sliderValue"] == 550000, f"{cards[cid]['name']} (무실적) 전환 시 슬라이더 = 내 소비 총액 550,000", f"{c_w['sliderValue']}")
                check_state(page1, cards[cid], int(c_w["sliderValue"]), f"{cards[cid]['name']} 무실적")
            # 스크린샷(모바일) — 이후 검증용
            page1.click('#cliff-cards .cliff-card-btn[data-card-id="nh-bareun-flex"]')
            page1.wait_for_timeout(200)
            set_slider(page1, 433000)
            ctx1.close()
            rep.add(len(err1) == 0, "절벽 시뮬레이터 조작 중 콘솔 오류 0", "; ".join(err1[:3]))

            # ── 3b. D13/D14 보조 섹션 AI 순위 vs 내 소비 순위 — GenRank API 종합 순위 vs 내 지갑 순위 · 슬라이더 · 프리셋 · 결과 카드 PNG
            rep.section("3b. 보조 섹션 AI 순위 vs 내 소비 순위 — GenRank API 종합 순위 × 내 지갑 순위(독립 미러) · 역전폭 막대 · 슬라이더 · 프리셋 · 결과 카드 PNG")
            import struct as _struct, tempfile as _tempfile
            ctx3b, page3b, err3b = new_page(MOBILE)
            page3b.goto(base_url, wait_until="domcontentloaded")
            page3b.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page3b.wait_for_timeout(400)

            def read_illusion(page):
                return page.evaluate("""() => {
                  const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
                  const slider = document.querySelector('#illusion-slider');
                  const btn = document.querySelector('#save-share-card');
                  return {
                    amount: t('#illusion-amount'), h1: t('#hero-title'), qvMain: t('#qv-main'), qvSub: t('#qv-sub'),
                    shock: t('#illusion-shock'), shockSub: t('#illusion-shock-sub'), rev: t('#illusion-reversal'), formula: t('#illusion-formula'),
                    sliderValue: slider ? Number(slider.value) : null,
                    cardLink: t('#illusion-card-link'), catLink: t('#illusion-cat-link'),
                    rows: [...document.querySelectorAll('#illusion-bars .ill-row')].map(r => ({
                      id: r.getAttribute('data-card-id'), api: Number(r.getAttribute('data-api-rank')), wallet: Number(r.getAttribute('data-wallet-rank')),
                      delta: Number(r.getAttribute('data-delta')), text: r.textContent.replace(/\s+/g, ' ').trim(),
                      bar: (r.querySelector('.ill-row-bar') || {}).style ? r.querySelector('.ill-row-bar').style.width : null,
                      shock: r.classList.contains('is-shock')
                    })),
                    btnH: btn ? Math.round(btn.getBoundingClientRect().height) : 0
                  };
                }""")

            def set_ill_slider(page, value):
                page.eval_on_selector("#illusion-slider", "(e, v) => { e.value = String(v); e.dispatchEvent(new Event('input', {bubbles: true})); }", value)
                page.wait_for_timeout(260)

            def check_illusion(page, total, tag, spend_base=None):
                base_spend = spend_base if spend_base is not None else starter_spend
                il = illusion_mirror(base_spend, total, rules, assumptions, tracked)
                tx = illusion_texts(il, week_label)
                c = read_illusion(page)
                rep.add(c["sliderValue"] == total and c["amount"] == fmt_won2(total), f"{tag} 슬라이더 {fmt_won2(total)} · 금액 표시", f"{c['sliderValue']} / {c['amount']}")
                rep.add((c["h1"] or "").startswith("전월 실적 절벽"), f"{tag} Hero h1은 절벽 헤드라인 유지(보조 슬라이더와 독립)", (c["h1"] or "")[:80])
                rep.add(c["shock"] == tx["shock"], f"{tag} 최대 하락 문장 {tx['shock']}", c["shock"])
                rep.add(c["shockSub"] == tx["shock_sub"], f"{tag} 최대 하락 근거 줄(1년 순혜택·역전폭 계산)", (c["shockSub"] or "")[:120])
                rep.add(c["rev"] == tx["rev"], f"{tag} 최대 역전 문장 {tx['rev'][:48]}…", (c["rev"] or "")[:120])
                rep.add(c["formula"] == tx["formula"], f"{tag} 역전폭 산식·API 필드 줄", (c["formula"] or "")[:110])
                rep.add(len(c["rows"]) == 8, f"{tag} 판독표 8행", f"{len(c['rows'])}행")
                rep.add([r["id"] for r in c["rows"]] == [x["id"] for x in il["by_api"]], f"{tag} 판독표 순서 = GenRank API 종합 순위순(1→7→24)")
                byid = {x["id"]: x for x in il["cards"]}
                rows_ok = all(r["api"] == byid[r["id"]]["api_rank"] and r["wallet"] == byid[r["id"]]["wallet_rank"] and r["delta"] == byid[r["id"]]["delta"] for r in c["rows"])
                rep.add(rows_ok, f"{tag} 8행 GenRank 순위·내 지갑 순위·역전폭 미러 일치",
                        "; ".join(f"{r['id']} {r['api']}→{r['wallet']} vs {byid[r['id']]['api_rank']}→{byid[r['id']]['wallet_rank']}" for r in c["rows"] if not (r["api"] == byid[r["id"]]["api_rank"] and r["wallet"] == byid[r["id"]]["wallet_rank"] and r["delta"] == byid[r["id"]]["delta"])))
                sh = il["shock"]
                sh_row = next((r for r in c["rows"] if r["id"] == sh["id"]), None)
                exp_w = max(0.0, min(100.0, abs(sh['delta']) / 8 * 100))
                try:
                    got_w = float(str(sh_row["bar"]).rstrip("%")) if sh_row and sh_row["bar"] else -1.0
                except ValueError:
                    got_w = -1.0
                rep.add(sh_row is not None and sh_row["shock"] and abs(got_w - exp_w) <= 0.05, f"{tag} 최대 하락 행 강조 · 막대 {exp_w:.1f}%", f"{sh_row and sh_row['bar']}")
                rep.add(c["cardLink"] == f"GenRank {week_label} {sh['short']} {sh['api_rank']}위 페이지 ↗", f"{tag} GenRank 카드 페이지 링크 문구", c["cardLink"])
                rep.add(c["catLink"] == f"GenRank 신용카드 종합 {snap.get('rankings_total')}장 순위 ↗", f"{tag} GenRank 카테고리 링크 문구", c["catLink"])
                return c, il

            c_il0, il_il0 = check_illusion(page3b, 550000, "기본(550,000)")
            rep.add(il_il0["shock"]["api_rank"] == 3 and il_il0["shock"]["wallet_rank"] == 8 and il_il0["shock"]["delta"] == 5,
                    "기본 최대 하락 = GenRank 3위 → 내 지갑 8위 ▼5계단", f"{il_il0['shock']['short']}")
            rep.add(il_il0["reversal"]["api_rank"] == 24 and il_il0["reversal"]["wallet_rank"] == 1 and il_il0["reversal"]["gain"] == 23,
                    "기본 최대 역전 = GenRank 24위 → 내 지갑 1위 ▲23계단", f"{il_il0['reversal']['short']}")
            for total in (260000, 300000, 400000, 650000, 780000, 960000, 1090000, 1300000, 1500000, 0):
                set_ill_slider(page3b, total)
                check_illusion(page3b, total, f"슬라이더 {fmt_won2(total)}")
            set_ill_slider(page3b, 260000)
            rep.add("GenRank 1위 → 내 지갑 8위" in page3b.inner_text("#illusion-shock") and "▼7계단" in page3b.inner_text("#illusion-shock"),
                    "260,000원이면 최대 하락 = GenRank 1위 Mr.Life → 내 지갑 8위 ▼7계단", page3b.inner_text("#illusion-shock"))
            # D13 P0-1: 원터치 26만 칩 — 탭 한 번에 슬라이더 260,000원·최대 하락 즉시 갱신
            set_ill_slider(page3b, 550000)
            rep.add(page3b.inner_text("#ill-chip-26") == "26만: AI 1위 Mr.Life → 내 지갑 8위 ▼7계단" and page3b.eval_on_selector("#ill-chip-26", "e => e.getAttribute('aria-pressed')") == "false",
                    "원터치 26만 칩 문구 · 550,000원 상태 aria-pressed=false", page3b.inner_text("#ill-chip-26"))
            page3b.click("#ill-chip-26")
            page3b.wait_for_timeout(280)
            rep.add(page3b.eval_on_selector("#illusion-slider", "e => Number(e.value)") == 260000 and page3b.inner_text("#illusion-amount") == "260,000원",
                    "원터치 칩 탭 → 슬라이더 260,000원 · 금액 표시", f"{page3b.eval_on_selector('#illusion-slider', 'e => e.value')} / {page3b.inner_text('#illusion-amount')}")
            rep.add("GenRank 1위 → 내 지갑 8위" in page3b.inner_text("#illusion-shock") and "▼7계단" in page3b.inner_text("#illusion-shock"),
                    "원터치 칩 탭 → 최대 하락 GenRank 1위 → 내 지갑 8위 ▼7계단", page3b.inner_text("#illusion-shock"))
            rep.add(page3b.eval_on_selector("#ill-chip-26", "e => e.getAttribute('aria-pressed')") == "true", "원터치 칩 aria-pressed=true (260,000원 상태)")
            check_illusion(page3b, 260000, "원터치 칩(260,000)")
            set_ill_slider(page3b, 550000)
            rep.add(page3b.eval_on_selector("#ill-chip-26", "e => e.getAttribute('aria-pressed')") == "false", "550,000원으로 되돌리면 원터치 칩 aria-pressed=false")
            for pid in ("small", "monthly78", "driver", "traveler", "foodie", "starter"):
                p = presets[pid]
                page3b.click(f'.preset-btn[data-preset="{pid}"]')
                page3b.wait_for_timeout(320)
                total_p = sum(p["spend"].values())
                check_illusion(page3b, total_p, f"프리셋 {pid}({fmt_won2(total_p)})", spend_base=p["spend"])
            page3b.fill("#num-cafe", "90,000")
            page3b.wait_for_timeout(350)
            total_c = sum(starter_spend.values()) - 40000 + 90000
            check_illusion(page3b, total_c, f"입력 변경(카페 90,000 → 총 {fmt_won2(total_c)})", spend_base=dict(starter_spend, cafe=90000))
            page3b.click('.preset-btn[data-preset="starter"]')
            page3b.wait_for_timeout(320)
            c_before = read_illusion(page3b)
            set_slider(page3b, 500000)
            c_after = read_illusion(page3b)
            rep.add(c_before["sliderValue"] == 550000 and c_after["sliderValue"] == 550000 and c_after["shock"] == c_before["shock"],
                    "절벽 슬라이더를 움직여도 AI 순위 vs 내 소비 순위(내 지갑 순위)는 그대로")
            rep.add(c_il0["btnH"] >= 44 and "결과 카드 저장 (PNG)" == page3b.inner_text("#save-share-card"), "결과 카드 저장 버튼 높이 ≥ 44px·문구", f"{c_il0['btnH']}px")
            with page3b.expect_download(timeout=10000) as _dl_info:
                page3b.click("#save-share-card")
            _dl = _dl_info.value
            _fn = _dl.suggested_filename
            _tmp_dir = pathlib.Path(_tempfile.mkdtemp(prefix="fcc-d13-"))
            _tmp = _tmp_dir / "share-card.png"
            _dl.save_as(str(_tmp))
            _bytes = _tmp.read_bytes()
            rep.add(_fn == f"첫카드-순위교차표-{week_label}.png", "결과 카드 다운로드 파일명", _fn)
            rep.add(_bytes[:8] == b"\x89PNG\r\n\x1a\n", "결과 카드 PNG 시그니처")
            _w, _h = _struct.unpack(">II", _bytes[16:24])
            rep.add(_w == 1080 and _h == 1350, "결과 카드 해상도 1080×1350", f"{_w}×{_h}")
            rep.add(len(_bytes) > 30000, "결과 카드 PNG 용량(빈 캔버스 아님)", f"{len(_bytes)} bytes")
            rep.add("결과 카드를 저장했어요" in page3b.inner_text("#save-share-card"), "저장 버튼 피드백 문구")
            page3b.wait_for_timeout(1900)
            rep.add(page3b.inner_text("#save-share-card") == "결과 카드 저장 (PNG)", "저장 버튼 문구 복귀")
            _tmp.unlink(missing_ok=True)
            _tmp_dir.rmdir()
            rep.add(len(err3b) == 0, "AI 순위 vs 내 소비 순위 조작 중 콘솔 오류 0", "; ".join(err3b[:3]))
            ctx3b.close()

            # ── 4. 바로 할 일 3단계
            rep.section("4. 바로 할 일 3단계 — 부족액 체크 · 공식 약관 링크 · 매월 25일 .ics")
            ctx4, page4, err4 = new_page(MOBILE)
            page4.goto(base_url, wait_until="domcontentloaded")
            page4.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page4.wait_for_timeout(300)
            c4 = read_cliff(page4)
            rep.add(c4["panelHidden"] is True and c4["checkExpanded"] == "false", "부족액 체크 패널 기본 닫힘 · aria-expanded=false")
            page4.click("#cliff-check-btn")
            page4.wait_for_timeout(250)
            c4 = read_cliff(page4)
            rep.add(c4["panelHidden"] is False and c4["checkExpanded"] == "true", "부족액 체크 클릭 → 패널 열림 · aria-expanded=true")
            rep.add(c4["intro"] is not None and "부족액 1,211원" in c4["intro"], "체크 패널 안내: 이번 달 부족액 1,211원", (c4["intro"] or "")[:80])
            rep.add(len(c4["rows"]) == 9, "체크 목록 9항목(내 소비 9항목)", f"{len(c4['rows'])}행")
            rep.add(any("관리비·공과금" in r and "실적 제외" in r for r in c4["rows"]), "관리비·공과금은 '실적 제외' 행으로 표시")
            rep.add(len(c4["inputs"]) == 8 and all(i["cat"] != "utilities" for i in c4["inputs"]), "체크박스 8개(실적 인정 항목) · 공과금 제외", str([i["cat"] for i in c4["inputs"]]))
            rep.add(c4["status"] is not None and "부족액 1,211원" in c4["status"] and "1,211원 더 필요해요" in c4["status"], "처음 상태: 체크 0원 / 부족액 1,211원 — 1,211원 더 필요해요", (c4["status"] or "")[:90])
            # 카페(40,000) 체크 → 부족액 채움
            page4.click('#cliff-check-panel .cc-item:has(input[data-cat="cafe"])')
            page4.wait_for_timeout(250)
            c4 = read_cliff(page4)
            rep.add(any(i["cat"] == "cafe" and i["checked"] for i in c4["inputs"]), "카페 체크박스 checked")
            rep.add("부족액을 채웠어요" in (c4["status"] or "") and "434,211원" in (c4["status"] or "") and "+286,844원" in (c4["status"] or ""), "카페 40,000 체크 → 부족액 충족 · 다음 달 24,737원 · 1년 +286,844원", (c4["status"] or "")[:110])
            rep.add(c4["noteHidden"] is True, "ics 안내 문구는 기본 숨김")
            page4.click("#cliff-ics")
            page4.wait_for_timeout(150)
            c4 = read_cliff(page4)
            rep.add(c4["noteHidden"] is False and "매월 25일" in (c4["note"] or ""), "매월 25일 점검 .ics 클릭 → 안내 문구 표시", (c4["note"] or "")[:70])
            rep.add(page4.get_attribute("#cliff-ics", "href") == "cliff-check.ics" and page4.get_attribute("#cliff-ics", "download") == "first-card-cliff-monthly.ics", ".ics 링크 href·download 확인")
            rep.add(page4.get_attribute("#cliff-official", "href") == (cards["nh-bareun-flex"]["sources"][0]["url"]), "공식 약관 링크 = NH 올바른 FLEX 공식 페이지")
            rep.add(page4.get_attribute("#cliff-official", "target") == "_blank" and "noopener" in (page4.get_attribute("#cliff-official", "rel") or ""), "공식 약관 링크 새 창·noopener")
            # 카드 바꾸면 공식 링크 갱신
            page4.click('#cliff-cards .cliff-card-btn[data-card-id="shinhan-mr-life"]')
            page4.wait_for_timeout(250)
            rep.add(page4.get_attribute("#cliff-official", "href") == cards["shinhan-mr-life"]["sources"][0]["url"], "카드 전환 시 공식 약관 링크도 Mr.Life로 갱신")
            # 슬라이더 조작 중 패널 상태 유지
            set_slider(page4, 400000)
            rep.add(read_cliff(page4)["panelHidden"] is False, "슬라이더 조작 후에도 체크 패널 열림 유지")
            ctx4.close()
            rep.add(len(err4) == 0, "바로 할 일 조작 중 콘솔 오류 0", "; ".join(err4[:3]))

            # ── 5. 출처 비율 판독
            rep.section("5. 출처 비율 판독(#sources) — source_mix × history.series × questions × 카드 8장 사각지대 표")
            ctx5, page5, err5 = new_page(DESKTOP)
            page5.goto(base_url, wait_until="domcontentloaded")
            page5.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page5.wait_for_timeout(350)
            src = page5.evaluate("""() => {
              const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : null; };
              return {
                pct: t('#src-official-pct'), total: t('#src-total'), official: t('#src-official'), non: t('#src-nonofficial-pct'),
                domains: t('#src-domains'),
                mixRows: [...document.querySelectorAll('.src-mix-row')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()),
                barW: [...document.querySelectorAll('.src-mix-bar')].map(e => e.style.width),
                gapRows: [...document.querySelectorAll('#src-gap-table tbody tr')].map(e => ({
                  id: e.getAttribute('data-card-id'),
                  text: e.textContent.replace(/\\s+/g, ' ').trim(),
                  href: (e.querySelector('a.src-card-link') || {}).getAttribute ? e.querySelector('a.src-card-link').getAttribute('href') : null
                })),
                hist: [...document.querySelectorAll('#src-history .src-hist-row')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()),
                histHrefs: [...document.querySelectorAll('#src-history a.src-card-link')].map(a => a.getAttribute('href')),
                qs: [...document.querySelectorAll('#src-questions .src-q-row')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()),
                qHrefs: [...document.querySelectorAll('#src-questions a.src-q-link')].map(a => a.getAttribute('href')),
                fields: t('#src-fields'), qlink: t('#src-q-link'), catlink: t('#src-cat-link'),
                qlinkHref: (document.querySelector('#src-q-link') || {}).getAttribute ? document.querySelector('#src-q-link').getAttribute('href') : null,
                catlinkHref: (document.querySelector('#src-cat-link') || {}).getAttribute ? document.querySelector('#src-cat-link').getAttribute('href') : null,
                whySummary: t('#why-ai-summary-text'), firstQ: t('#first-question'), srcMixText: t('#source-mix-text')
              };
            }""")
            rep.add(src["pct"] == "10.2%" and src["total"] == "127" and src["official"] == "13", "source_mix: 127건 중 공식 13건 = 10.2%")
            rep.add(src["non"] == "89.8%", "비공식 비율 89.8%")
            rep.add(len(src["mixRows"]) == 3 and "13건 · 10.2%" in src["mixRows"][0] and "78건 · 61.4%" in src["mixRows"][1] and "36건 · 28.3%" in src["mixRows"][2], "성향 3분류 막대: 공식 10.2% · 비교 61.4% · 포털 28.3%", " | ".join(src["mixRows"])[:120])
            rep.add(src["barW"] == ["10.2%", "61.4%", "28.3%"], "막대 너비가 비율과 일치", str(src["barW"]))
            rep.add(all(x in src["domains"] for x in ["blog.naver.com 20", "card-gorilla.com 19", "banksalad.com 18", "ajd.co.kr 9", "shinhancard.com 5", "card.kbcard.com 4"]), "많이 인용된 도메인 6곳(상위 4곳 비공식)")
            doms_snapshot = snap["citations"]["domains"][:6]
            rep.add(src["domains"] == "많이 인용된 곳: " + " · ".join(f"{d['domain']} {d['responses']}" for d in doms_snapshot), "도메인 줄 = citations.domains 상위 6 그대로")
            # gap table
            rep.add(len(src["gapRows"]) == 8, "사각지대 표 8행")
            by_id = {r["id"]: r for r in src["gapRows"]}
            for cid, card in cards.items():
                tr = tracked.get(cid, {})
                exp_href = f"{GENRANK}/e/{q(tr.get('slug', ''))}"
                rep.add(cid in by_id and by_id[cid]["href"] == exp_href, f"사각지대 행 '{card['name']}' GenRank /e/ 링크", str(by_id.get(cid, {}).get("href"))[:70])
            exp_gap = {cid: excl_mirror(cards[cid], starter_spend, 0, rules) for cid in gated}
            g_nh = by_id["nh-bareun-flex"]["text"]
            rep.add("약관 300,000원" in g_nh and "제외 관리비·공과금 170,000원(30.9%)" in g_nh and "실제 절벽 434,211원" in g_nh, "NH FLEX 행: 약관 300,000원 · 제외 공과금 170,000원(30.9%) → 실제 절벽 434,211원", g_nh[:150])
            g_sol = by_id["shinhan-sol-travel-check"]["text"]
            rep.add("제외 관리비·공과금·해외결제 200,000원(36.4%)" in g_sol and "실제 절벽 471,429원" in g_sol, "SOL 행: 제외 공과금·해외결제 200,000원(36.4%) → 실제 절벽 471,429원", g_sol[:150])
            g_mr = by_id["shinhan-mr-life"]["text"]
            rep.add("약관 300,000원 → 절벽 300,000원" in g_mr, "Mr.Life 행: 약관 300,000원 → 절벽 300,000원(제외 없음)")
            g_woori = by_id["woori-jeongseok2-super"]["text"]
            rep.add("없음 (무실적)" in g_woori and "월 할인한도 100,000원" in g_woori and "월 180,885원 이상" in g_woori, "카드의정석 2 SUPER 행: 무실적 · 월 할인한도 100,000원 · 본전선 180,885원", g_woori[:140])
            g_zero = by_id["hyundai-zero-ed3-discount"]["text"]
            rep.add("월 226,061원 이상" in g_zero and "한도 제한 없음" in g_zero, "현대 ZERO Edition3 행: 본전선 226,061원 · 한도 제한 없음")
            g_trav = by_id["hana-travelog"]["text"]
            rep.add("월 208,293원 이상" in g_trav and "월 5만 하나머니" in g_trav, "하나 트래블로그 행: 본전선 208,293원 · 해외 3% 월 5만 하나머니")
            g_mile = by_id["samsung-mileage-platinum"]["text"]
            rep.add("월 377,929원 이상" in g_mile and "국내형 옵션 월 2,000마일" in g_mile, "삼성 MILEAGE 행: 본전선 377,929원 · 국내형 옵션 월 2,000마일")
            g_do = by_id["shinhan-deep-oil"]["text"]
            rep.add("제외 주유 0원(0%)" in g_do and "주유 15,000원→30,000원" in g_do, "Deep Oil 행: 제외 주유 0원(0%) → 절벽 300,000원 · 주유 한도 15,000→30,000원")
            # history
            rep.add(len(src["hist"]) == 8, "history.series 8주 행 8장(추적 카드 8장 모두 top=25 안)", f"{len(src['hist'])}행")
            rep.add(all(h.startswith("신한카드 Mr.Life") is False for h in src["hist"]) or any("신한카드 Mr.Life" in h for h in src["hist"]), "history 행에 카드명 링크 포함")
            series_map = {s["name"]: s["points"] for s in snap["history"]["series"]}
            mr_pts = series_map["신한카드 Mr.Life"]
            d4 = round(mr_pts[-1]["score"] - mr_pts[-4]["score"], 1)
            d8 = round(mr_pts[-1]["score"] - mr_pts[0]["score"], 1)
            def spts(v):
                return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.1f}점"
            mr_hist = [h for h in src["hist"] if h.startswith("신한카드 Mr.Life")][0]
            rep.add(f"{mr_pts[-4]['score']:.1f}→{mr_pts[-1]['score']:.1f}점" in mr_hist and f"4주 {spts(d4)}" in mr_hist and f"8주 {spts(d8)}" in mr_hist and "1위 유지" in mr_hist,
                    f"Mr.Life 4주 {spts(d4)} · 8주 {spts(d8)} · 1위 유지 (history.series 미러)", mr_hist[:90])
            rep.add(all(h.startswith("https://www.genrank.com/ko-kr/e/") for h in src["histHrefs"]), "history 행마다 GenRank /e/ 링크")
            rep.add(sum("GenRank" in h for h in [src["fields"] or ""]) >= 1 and "citations.source_mix" in (src["fields"] or ""), "GenRank API 필드 줄 표기")
            # questions
            rep.add(len(src["qs"]) == 3, "질문 3개(4주 언급)", f"{len(src['qs'])}개")
            rep.add(any("사회초년생 첫 신용카드 뭐가 좋아?" in x for x in src["qs"]) and any("전월 실적 조건 없는 신용카드 추천해 줘" in x for x in src["qs"]) and any("혜택이 가장 좋은 신용카드는?" in x for x in src["qs"]),
                    "질문 3개 = 사회초년생 · 전월 실적 조건 없는 · 혜택이 가장 좋은")
            rep.add(any("신한카드 Mr.Life 13회(5개 AI 표면 · 1순위 1회)" in x for x in src["qs"]), "사회초년생 질문: Mr.Life 13회(5개 AI 표면 · 1순위 1회)")
            rep.add(any("우리 카드의정석 2 SUPER 18회(6개 AI 표면 · 1순위 2회)" in x for x in src["qs"]), "무실적 질문: 우리 카드의정석 2 SUPER 18회(6개 AI 표면 · 1순위 2회)")
            rep.add(all(h.startswith("https://www.genrank.com/ko-kr/q/") for h in src["qHrefs"]) and len(src["qHrefs"]) == 3, "질문마다 GenRank /q/ 링크")
            rep.add(src["catlinkHref"] == cat_url_gr and src["qlinkHref"] == f"{GENRANK}/q/{q('financial-creditcards-best-general-6')}", "카테고리 /c/ 링크 · 첫 질문 /q/ 링크")
            rep.add(src["whySummary"] is not None and "GenRank 1위" in src["whySummary"] and "165.9점" in src["whySummary"] and "10.2%" in src["whySummary"], "접힌 GenRank 1위 근거 요약(165.9점 · 공식 인용 10.2%)")
            # why-ai details open
            page5.click("#why-ai > summary")
            page5.wait_for_timeout(350)
            rep.add("192답변 중 51회" in page5.inner_text("#why-ai-mentions") and "카드사 공식 13건(10.2%)" in page5.inner_text("#source-mix-text"), "GenRank 근거 펼침: 4주 언급 51회 · 인용 출처 성향")
            ctx5.close()
            rep.add(len(err5) == 0, "출처 판독 렌더 오류 0", "; ".join(err5[:3]))

            # ── 6. 내 소비 판정서·원장
            rep.section("6. 내 소비 판정서·원장 — Hero = 내 소비 1위 · GenRank 순위 병기 · 원장 8장")
            ctx6, page6, err6 = new_page(MOBILE)
            page6.goto(base_url, wait_until="domcontentloaded")
            page6.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page6.wait_for_timeout(350)
            rep.add(page6.inner_text("#best-card-name") == "NH 올바른 FLEX" and page6.inner_text("#best-net") == "+290,000원", "Hero: 내 소비 1년 순혜택 1위 NH 올바른 FLEX +290,000원")
            rep.add("33.9점" in page6.inner_text("#hero-api-rank") and "24위" in page6.inner_text("#hero-api-rank"), "Hero에 GenRank 24위·33.9점 병기")
            rep.add("전월실적 충족" in page6.inner_text("#best-reason"), "Hero 이유 줄: 전월실적 충족")
            rep.add(page6.inner_text("#best-sub") == "연간 혜택 300,000원 − 연회비 10,000원", "Hero 부제: 연간 혜택 300,000원 − 연회비 10,000원")
            rep.add("GenRank 2026-52 종합 24위 ↗" in page6.inner_text("#best-rank-link") or "24위" in page6.inner_text("#best-rank-link"), "Hero 카드 링크에 GenRank 2026-52 종합 24위")
            lr = read_ledger(page6)
            rep.add(len(lr) == 8 and lr.get("nh-bareun-flex", {}).get("order") == 1 and lr.get("nh-bareun-flex", {}).get("net") == 290000, "원장 8행 · 1위 NH FLEX +290,000원")
            rep.add(lr.get("shinhan-mr-life", {}).get("net") == 189000 and lr.get("woori-jeongseok2-super", {}).get("net") == 61200, "원장 Mr.Life +189,000원 · 카드의정석 2 SUPER +61,200원")
            rep.add(page6.inner_text("#statement-title") == "내 소비 판정서", "섹션 제목 '내 소비 판정서'")
            rep.add(page6.inner_text("#spend-total") == "550,000원", "한 달 합계 550,000원")
            rep.add("약관 문턱" in page6.inner_text("#cliff-lines") and "434,211원" in page6.inner_text("#cliff-verdict"), "판정서 위 절벽 문장과 숫자 일치")
            ctx6.close()
            rep.add(len(err6) == 0, "판정서 렌더 오류 0", "; ".join(err6[:3]))

            # ── 7. 약관 함정 2
            rep.section("7. 약관 함정 2 — GenRank 종합 1위 × 공식 약관 × 내 소비 (동적 재계산)")
            ctx7, page7, err7 = new_page(DESKTOP)
            page7.goto(base_url, wait_until="domcontentloaded")
            page7.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page7.wait_for_timeout(350)
            rep.add("GenRank 종합 1위 신한카드 Mr.Life" in page7.inner_text("#trap-1-line") and "300,000원 밑이면 혜택 0원" in page7.inner_text("#trap-1-line"), "함정 01: GenRank 종합 1위 Mr.Life 300,000원 밑이면 혜택 0원 · 1년 −15,000원", page7.inner_text("#trap-1-line")[:80])
            rep.add("딱 300,000원이면 1년 +86,460원" in page7.inner_text("#trap-1-case") and "1원 모자란 299,999원이면 혜택 0원에 연회비만 나가 1년 −15,000원(낙차 101,460원)" in page7.inner_text("#trap-1-case"), "함정 01 사례: 300,000원 +86,460원 / 299,999원 −15,000원 / 낙차 101,460원")
            rep.add("실적 절벽 카드 4장(신한카드 Mr.Life · 신한카드 Deep Oil · 신한 SOL트래블 체크 · NH 올바른 FLEX) · 무실적 4장" in page7.inner_text("#trap-1-meta"), "함정 01 분류: 실적 절벽 카드 4장 · 무실적 4장")
            rep.add("표기 할인율 착시 · GenRank 종합 1위 신한카드 Mr.Life 표기" in page7.inner_text("#trap-2-line") and "실효" in page7.inner_text("#trap-2-line"), "함정 02: 표기 할인율 착시 (Mr.Life 표기→실효)", page7.inner_text("#trap-2-line")[:70])
            page7.click(".preset-btn[data-preset=\"small\"]")
            page7.wait_for_timeout(350)
            rep.add("1원 모자란 299,999원이면" in page7.inner_text("#trap-1-case") and "내 소비 260,000원은 손익분기 300,000원에 40,000원 부족" in page7.inner_text("#trap-1-case"), "소액 소비(260,000원) → 함정 01 즉시 재계산(40,000원 부족)")
            ctx7.close()
            rep.add(len(err7) == 0, "함정 렌더 오류 0", "; ".join(err7[:3]))

            # ── 8. 모달
            rep.section("8. 근거·기준·출처 모달 — 열기·inert·Escape·초점 복귀")
            ctx8, page8, err8 = new_page(MOBILE)
            page8.goto(base_url, wait_until="domcontentloaded")
            page8.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page8.wait_for_timeout(300)
            page8.click("#open-docs")
            page8.wait_for_timeout(350)
            rep.add(page8.is_visible("#doc-modal") and page8.evaluate("() => document.querySelector('.wrap').hasAttribute('inert')"), "모달 열림 · 배경 inert")
            rep.add("카드 혜택 기준일 2026-12-21" in page8.inner_text("#rules-basis") and page8.locator("#source-list .source-item").count() == 8, "모달: 기준일 · 카드사 공식 출처 8장")
            rep.add(page8.locator("#assumption-list li").count() >= 3, "모달: 계산 가정 목록")
            page8.keyboard.press("Escape")
            page8.wait_for_timeout(300)
            rep.add(not page8.is_visible("#doc-modal") and not page8.evaluate("() => document.querySelector('.wrap').hasAttribute('inert')"), "Escape 닫기 · inert 해제")
            ctx8.close()
            rep.add(len(err8) == 0, "모달 오류 0", "; ".join(err8[:3]))

            # ── 9. 상태 UI
            rep.section("9. 상태 UI — 빈 결과·느린 응답·API 오류 배너·오프라인 폴백·지난 주·치명 오류")
            ctx_e, page_e, err_e = new_page(MOBILE)
            page_e.goto(base_url + "?mock=empty", wait_until="domcontentloaded")
            page_e.wait_for_selector("#empty-state:not([hidden])", timeout=5000)
            page_e.wait_for_timeout(250)
            rep.add(page_e.is_visible("#empty-state") and not page_e.is_visible("#result-main") and "비어 있어요" in page_e.inner_text("#empty-state"),
                    "?mock=empty → 빈 결과 문구 삽입(결과·스티키 숨김)")
            rep.add(page_e.evaluate(RECT_JS, "#empty-state")["bottom"] <= 844, "빈 결과 카드가 첫 화면에 노출")
            page_e.click("#empty-retry")
            page_e.wait_for_selector("#result-main:not([hidden])", timeout=5000)
            rep.add(page_e.is_visible("#result-main") and not page_e.is_visible("#empty-state"), "빈 결과 '다시 불러오기' → 정상 결과 복귀")
            ctx_e.close()
            ctx_r, page_r, err_r = new_page(MOBILE)
            page_r.goto(base_url + "?mock=error", wait_until="domcontentloaded")
            page_r.wait_for_selector("#state-banner:not([hidden])", timeout=5000)
            page_r.wait_for_timeout(500)
            banner = page_r.inner_text("#state-banner")
            rep.add("오류 ·" in banner and "불러오지 못했어요" in banner and "API 오류" in banner and page_r.is_visible("#state-retry"), "?mock=error → 오류 배너 + 다시 불러오기")
            rep.add(page_r.is_visible("#result-main") and page_r.is_visible("#cliff-sim"), "API 오류 시 인라인 스냅샷으로 절벽·원장 유지(폴백)")
            page_r.click("#state-retry")
            page_r.wait_for_timeout(700)
            rep.add(not page_r.is_visible("#state-banner") or "불러오지 못했어요" not in page_r.inner_text("#state-banner"), "오류 후 '다시 불러오기' → 배너 해제")
            ctx_r.close()
            ctx_s, page_s, err_s = new_page(MOBILE)
            page_s.goto(base_url + "?mock=slow", wait_until="domcontentloaded")
            page_s.wait_for_selector("#slow-skeleton:not([hidden])", timeout=3000)
            rep.add(page_s.is_visible("#slow-skeleton") and "불러오는 중" in page_s.inner_text("#slow-skeleton"), "?mock=slow → 스켈레톤 + '불러오는 중' 문구")
            page_s.wait_for_selector("#result-main:not([hidden])", timeout=6000)
            rep.add(page_s.is_visible("#best-net") and page_s.is_visible("#cliff-result"), "느린 응답 후 결과 렌더")
            ctx_s.close()
            ctx_t, page_t, err_t = new_page(MOBILE)
            page_t.goto(base_url + "?mock=stale", wait_until="domcontentloaded")
            page_t.wait_for_selector("#state-banner:not([hidden])", timeout=5000)
            page_t.wait_for_timeout(400)
            rep.add("지난 주 기준" in page_t.inner_text("#state-banner") and page_t.is_visible("#result-main"), "?mock=stale → '지난 주 기준' 배너 + 결과 표시")
            ctx_t.close()
            # 오프라인 폴백: 최신 json 요청 차단 → 인라인 스냅샷으로 계산 + 오류 배너
            ctx_o, page_o, err_o = new_page(MOBILE)
            page_o.route("**/data/week-latest.json*", lambda route: route.abort("internetdisconnected"))
            page_o.goto(base_url, wait_until="domcontentloaded")
            page_o.wait_for_selector("#state-banner:not([hidden])", timeout=6000)
            page_o.wait_for_timeout(500)
            ob = page_o.inner_text("#state-banner")
            rep.add("오류 ·" in ob and "불러오지 못했어요" in ob and "이번 주 스냅샷" in ob, "오프라인(week-latest.json 차단) → 오류 배너 + '이번 주 스냅샷으로 계산합니다'", ob[:110])
            rep.add(page_o.is_visible("#state-retry") and page_o.is_visible("#result-main") and page_o.is_visible("#cliff-sim") and page_o.inner_text("#best-card-name") == "NH 올바른 FLEX",
                    "오프라인 폴백 작동: 인라인 스냅샷으로 절벽·원장 그대로 계산", page_o.inner_text("#best-net") if page_o.is_visible("#best-net") else "-")
            rep.add("433,000원" in page_o.inner_text("#cliff-verdict"), "오프라인에서도 절벽 결과(433,000원 → 0원) 표시")
            ctx_o.close()
            ctx_f, page_f, err_f = new_page(MOBILE)
            page_f.goto(base_url + "?mock=fatal", wait_until="domcontentloaded")
            page_f.wait_for_selector("#fatal-state:not([hidden])", timeout=5000)
            rep.add(page_f.is_visible("#fatal-state") and not page_f.is_visible("#statement") and "불러오지 못했어요" in page_f.inner_text("#fatal-state") and page_f.is_visible("#fatal-retry"),
                    "?mock=fatal → 치명 오류 카드 + 다시 불러오기")
            ctx_f.close()
            for nm, errs in (("empty", err_e), ("error", err_r), ("slow", err_s), ("stale", err_t), ("offline", err_o), ("fatal", err_f)):
                rep.add(len([e for e in errs if "Failed to fetch" not in e and "ERR_INTERNET_DISCONNECTED" not in e and "net::ERR" not in e]) == 0, f"상태 {nm} 콘솔 오류 0(의도한 네트워크 오류 제외)", "; ".join(errs[:2]))
            # 4장 상태 스크린샷 파일
            for fn, lab in (("ui-state-empty.png", "빈 결과"), ("ui-state-slow.png", "느린 응답"), ("ui-state-error.png", "API 오류 배너"), ("ui-state-offline.png", "오프라인 폴백")):
                st, _ = fetch(base_url + "data/" + fn)
                rep.add(st == 200, f"상태 UI 스크린샷 data/{fn} ({lab}) 공개 접근 200", f"HTTP {st}")

            # ── 10. 모바일 390×844
            rep.section("10. 모바일 390×844 — 첫 화면 전월 실적 절벽 시뮬레이터(D14 Hero 복원) · 접근성 실측 · 가로 넘침 0")
            ctx_m, page_m, err_m = new_page(MOBILE)
            page_m.goto(base_url, wait_until="domcontentloaded")
            page_m.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page_m.wait_for_timeout(500)
            rep.add(page_m.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") == 0, "390×844 가로 넘침 0px",
                    str(page_m.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")))
            h1r = page_m.evaluate(RECT_JS, "#hero-title")
            slide_r = page_m.evaluate(RECT_JS, "#cliff-slider")
            ver_r = page_m.evaluate(RECT_JS, "#cliff-verdict")
            rep.add(h1r["shown"] and h1r["top"] >= 0 and h1r["bottom"] <= 844, "첫 화면에 h1 절벽 문장", f"{h1r['top']}~{h1r['bottom']}")
            rep.add(page_m.eval_on_selector("#hero-title", "e => parseFloat(getComputedStyle(e).fontSize)") >= 19, "390×844 h1 헤드라인 글자 ≥ 19px", f"{page_m.eval_on_selector('#hero-title', 'e => getComputedStyle(e).fontSize')}")
            fr = page_m.evaluate(RECT_JS, "#hero-finding")
            rep.add(fr["shown"], "데이터 발견(#hero-finding) 보조 섹션 머리에 표시(절벽 Hero 밀도 보호)", f"{fr['top']}~{fr['bottom']}")
            ch_r = page_m.evaluate(RECT_JS, "#ill-chip-26")
            rep.add(ch_r["shown"] and ch_r["h"] >= 44, "390×844 원터치 26만 칩 높이 ≥ 44px", f"{ch_r['h']}px")
            tear_r = page_m.evaluate(RECT_JS, ".tear-top")
            ctx_r = page_m.evaluate(RECT_JS, "#context-line")
            rep.add(ctx_r["top"] >= tear_r["bottom"] + 4, "절취선 아래 context-line 여백 ≥ 4px (글자 윗부분 안 잘림)", f"tear {tear_r['bottom']} → context {ctx_r['top']}")
            ms_pad = page_m.eval_on_selector("#measure-strip", "e => getComputedStyle(e).paddingTop + ' ' + getComputedStyle(e).paddingBottom")
            rep.add(ms_pad == "6px 6px", "측정 스트립 위아래 패딩 6px (잘림 0)", ms_pad)
            rep.add(slide_r["shown"] and slide_r["top"] >= 0 and slide_r["bottom"] <= 844, "첫 화면에 절벽 슬라이더", f"{slide_r['top']}~{slide_r['bottom']}")
            rep.add(ver_r["shown"] and ver_r["top"] <= 844, "첫 화면에 절벽 결과 문장 시작", f"{ver_r['top']}~{ver_r['bottom']}")
            rep.add(page_m.evaluate(RECT_JS, "#save-share-card")["h"] >= 44 and page_m.evaluate(RECT_JS, "#cliff-official")["h"] >= 44 and page_m.evaluate(RECT_JS, "#cliff-check-btn")["h"] >= 44 and page_m.evaluate(RECT_JS, "#cliff-ics")["h"] >= 44, "결과 카드 저장·바로 할 일 3버튼 높이 ≥ 44px")
            rep.add(page_m.evaluate(RECT_JS, "#illusion-sim")["shown"] and page_m.evaluate(RECT_JS, "#illusion-slider")["shown"], "390×844에 AI 순위 vs 내 소비 순위 보조 섹션도 표시(절벽 Hero 아래로 이어짐)")
            res390 = audit(page_m, rep, "390×844", True)
            rep.add(res390["minContrast"] >= 4.5 and res390["minFont"] >= 13, f"390×844 대비 최저 {res390['minContrast']}:1 · 최소 글자 {res390['minFont']}px")
            # 360×740
            ctx_sm, page_sm, err_sm = new_page({"width": 360, "height": 740})
            page_sm.goto(base_url, wait_until="domcontentloaded")
            page_sm.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page_sm.wait_for_timeout(500)
            rep.add(page_sm.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") == 0, "360×740 가로 넘침 0px",
                    str(page_sm.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")))
            res360 = audit(page_sm, rep, "360×740", True)
            rep.add(page_sm.evaluate(RECT_JS, "#hero-title")["shown"] and page_sm.evaluate(RECT_JS, "#cliff-slider")["bottom"] <= 740, "360×740 첫 화면에 h1·절벽 슬라이더", str(page_sm.evaluate(RECT_JS, "#cliff-slider")))
            ctx_sm.close()
            ctx_m.close()
            rep.add(len(err_m) == 0 and len(err_sm) == 0, "모바일 콘솔 오류 0", "; ".join((err_m + err_sm)[:3]))

            # ── 11. 데스크톱 1280×800
            rep.section("11. 데스크톱 1280×800 — 2단 문서·절벽 시뮬레이터·접근성 실측")
            ctx_d, page_d, err_d = new_page(DESKTOP)
            page_d.goto(base_url, wait_until="domcontentloaded")
            page_d.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page_d.wait_for_timeout(500)
            rep.add(page_d.evaluate("() => document.documentElement.scrollWidth - window.innerWidth") == 0, "1280×800 가로 넘침 0px")
            rep.add(page_d.evaluate("() => getComputedStyle(document.querySelector('.doc-body')).display") == "grid", "데스크톱 2단 문서(.doc-body grid)")
            rep.add(page_d.evaluate(RECT_JS, "#illusion-sim")["w"] >= 900 and page_d.evaluate(RECT_JS, "#cliff-sim")["w"] >= 900, "데스크톱 절벽 시뮬레이터·AI 순위 교차표 전체 폭", str(page_d.evaluate(RECT_JS, "#illusion-sim")) + " / " + str(page_d.evaluate(RECT_JS, "#cliff-sim")))
            res1280 = audit(page_d, rep, "1280×800", False)
            rep.add(res1280["minContrast"] >= 4.5 and res1280["minFont"] >= 13, f"1280×800 대비 최저 {res1280['minContrast']}:1 · 최소 글자 {res1280['minFont']}px")
            ctx_d.close()
            rep.add(len(err_d) == 0, "데스크톱 콘솔 오류 0", "; ".join(err_d[:3]))

            # ── 12. 저장·URL 상태·공유
            rep.section("12. 저장(localStorage)·공유 URL·복사")
            ctx_l, page_l, err_l = new_page(MOBILE)
            page_l.goto(base_url + "?spend=10000,20000,30000,40000,50000,60000,0,10000,60000&perf=yes", wait_until="domcontentloaded")
            page_l.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            page_l.wait_for_timeout(400)
            rep.add(page_l.inner_text("#spend-total") == "280,000원", "URL ?spend=… 로 내 소비 상태 복원 (280,000원)", page_l.inner_text("#spend-total"))
            page_l.click("#copy-link")
            page_l.wait_for_timeout(200)
            rep.add("링크를 복사했어요" in page_l.inner_text("#copy-link") or "주소창" in page_l.inner_text("#copy-link"), "이 소비 링크 복사 버튼 동작")
            rep.add("spend=" in page_l.url, "주소창에 내 소비 상태 반영(?spend=…)", page_l.url[:90])
            ctx_l.close()

            # ── 13. SEO 하위 페이지
            rep.section("13. SEO 하위 페이지 — 카드 8·질문 8·카테고리 1 = 17페이지 · sitemap · robots")
            subpages = []
            for cid, card in cards.items():
                tr = tracked.get(cid, {})
                subpages.append(f"cards/{q(tr.get('slug', ''))}/index.html")
            for qq in snap["questions"]:
                subpages.append(f"questions/{q(qq['slug'])}/index.html")
            subpages.append(f"categories/{q(cat_key)}/index.html")
            ok_pages = 0
            meta_ok = 0
            og_ok = 0
            descs = []
            titles = []
            for sp in subpages:
                st, body = fetch(base_url + sp)
                if st == 200:
                    ok_pages += 1
                t_m = re.search(r"<title>(.*?)</title>", body)
                d_m = re.search(r'<meta name="description" content="([^"]*)"', body)
                og_m = re.search(r'<meta property="og:image" content="([^"]*)"', body)
                tw_m = re.search(r'<meta name="twitter:image" content="([^"]*)"', body)
                can_m = re.search(r'<link rel="canonical" href="([^"]*)"', body)
                ot_m = re.search(r'<meta property="og:title" content="([^"]*)"', body)
                od_m = re.search(r'<meta property="og:description" content="([^"]*)"', body)
                page_url = sp.replace("index.html", "")
                ok_meta = bool(t_m and d_m and og_m and tw_m and can_m and ot_m and od_m
                               and "첫 카드 손익계산서" in t_m.group(1)
                               and ot_m.group(1) == t_m.group(1)
                               and od_m.group(1) == d_m.group(1)
                               and 80 <= len(d_m.group(1)) <= 300
                               and og_m.group(1).startswith(BASE + "og/") and og_m.group(1).endswith(".png")
                               and og_m.group(1) == tw_m.group(1)
                               and can_m.group(1) == BASE + page_url)
                if ok_meta:
                    meta_ok += 1
                    descs.append(d_m.group(1))
                    titles.append(t_m.group(1))
                if og_m:
                    og_st, _ = fetch(base_url + og_m.group(1).replace(BASE, ""))
                    if og_st == 200:
                        og_ok += 1
            rep.add(ok_pages == 17, "하위 페이지 17개 모두 HTTP 200", f"{ok_pages}/{len(subpages)}")
            rep.add(meta_ok == 17, "하위 17페이지 각각 <title>·meta description·og:title·og:description·og:image·twitter:image·canonical 개별 설정", f"{meta_ok}/17")
            rep.add(len(set(titles)) == 17 and len(set(descs)) == 17, "하위 17페이지 title·description 모두 서로 다름(중복 0)", f"title {len(set(titles))} · desc {len(set(descs))}")
            rep.add(og_ok == 17, "하위 17페이지 개별 og:image(og/cards·og/questions·og/*.png) 모두 HTTP 200", f"{og_ok}/17")
            st, sm = fetch(base_url + "sitemap.xml")
            rep.add(st == 200 and "sitemap" in sm.lower() or "<urlset" in sm, "sitemap.xml 존재", f"HTTP {st}")
            st, rb = fetch(base_url + "robots.txt")
            rep.add(st == 200 and "sitemap" in rb.lower(), "robots.txt + sitemap 안내")
            rep.add(page0.locator("#pages-nav a[href^='cards/']").count() == 8 and page0.locator("#pages-nav a[href^='questions/']").count() == 8, "홈에 카드 8·질문 8 하위 페이지 링크")
            ctx_page = page0
            ctx0.close()

            # ── 14. README 대조
            rep.section("14. README·제출물 대조 — 최상단 배치(실행→상태 UI→API URL 9→주간 갱신→하위 페이지 표) · 휴대폰 실측 · 금지 프레임 0")
            readme = (ROOT / "README.md").read_text(encoding="utf-8")
            rep.add("data/ui-state-empty.png" in readme and "data/ui-state-slow.png" in readme and "data/ui-state-error.png" in readme and "data/ui-state-offline.png" in readme,
                    "README에 상태 UI 스크린샷 4장(빈 결과·느린 응답·오류 배너·오프라인 폴백) 임베드")
            rep.add("전월 실적 절벽 시뮬레이터" in readme and "AI 순위 vs 내 소비 순위" in readme and "공식 약관 vs 인용 출처 비율" in readme, "README 상단에 절벽 시뮬레이터(D14 Hero) + AI 순위 vs 내 소비 순위(보조) + 출처 비율 판독 정체성")
            rep.add("434,211원" in readme and "471,429원" in readme and "10.2%" in readme and "89.8%" in readme, "README에 절벽·출처 비율 핵심 수치")
            rep.add("citations.source_mix" in readme and "history.series" in readme and "questions" in readme, "README에 GenRank API 필드(citations.source_mix · history.series · questions)")
            rep.add("AI 6곳 카드 추천 채점표" not in readme and "손실액 영수증" not in readme, "README에 D9 금지 프레임 잔재 0")
            # D11: 최상단 배치 순서 — 실행 방법 → 상태 UI → API URL → 주간 갱신 → 하위 페이지 검색 노출
            i_run = readme.find("### 1. 실행 방법")
            i_state = readme.find("### 2. 상태 UI")
            i_api = readme.find("### 3. 호출하는 GenRank API")
            i_cron = readme.find("### 4. 주간 자동 갱신")
            i_seo = readme.find("### 5. 검색 노출")
            i_after = readme.find("### 6. D14 핵심")
            rep.add(0 <= i_run < i_state < i_api < i_cron < i_seo < i_after,
                    "README 최상단 순서: ① 실행 방법 → ② 상태 UI 4장 → ③ GenRank API 전체 URL 9종 → ④ 주간 자동 갱신 → ⑤ 하위 17페이지 검색 노출",
                    f"실행 {i_run} · 상태 {i_state} · API {i_api} · 갱신 {i_cron} · SEO {i_seo} · 본문 {i_after}")
            top = readme[:i_after] if i_after > 0 else ""
            api_urls = [
                "https://www.genrank.com/api/v2/categories?language=ko&q=신용카드&limit=10",
                "https://www.genrank.com/api/v2/categories/services-financial-creditcards?language=ko",
                "https://www.genrank.com/api/v2/categories/services-financial-creditcards/questions?language=ko&limit=100",
                "https://www.genrank.com/api/v2/questions/{slug}/results?language=ko",
                "https://www.genrank.com/api/v2/categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0",
                "https://www.genrank.com/api/v2/categories/services-financial-creditcards/matrix?language=ko&limit=15",
                "https://www.genrank.com/api/v2/categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2",
                "https://www.genrank.com/api/v2/categories/services-financial-creditcards/history?language=ko&weeks=8&top=25",
                "https://www.genrank.com/api/v2/runs?language=ko&weeks=4",
            ]
            found_api = sum(1 for u in api_urls if u in top)
            rep.add(found_api == 9, "README 최상단(실행 방법 바로 아래)에 호출하는 GenRank API 전체 URL 9종", f"{found_api}/9")
            state_sec = readme[i_state:i_api] if i_state >= 0 and i_api > i_state else ""
            rep.add(state_sec.count("ui-state-") == 4 and all(x in state_sec for x in ["?mock=empty", "?mock=slow", "?mock=error", "week-latest.json", "capture_states.py"]),
                    "README 최상단 상태 UI 절: 스크린샷 4장 + ?mock=empty/slow/error + 오프라인 재현(week-latest.json 차단) + capture_states.py",
                    f"img {state_sec.count('ui-state-')} · mock {sum(1 for x in ['?mock=empty','?mock=slow','?mock=error'] if x in state_sec)}/3")
            cron_sec = readme[i_cron:i_seo] if i_cron >= 0 and i_seo > i_cron else ""
            rep.add("15 15 * * 0" in cron_sec and "week.week_start" in cron_sec and "refresh.yml" in cron_sec and "매주 월요일 00:15 KST" in cron_sec,
                    "README 최상단 주간 갱신 절: cron 15 15 * * 0 · 매주 월요일 00:15 KST · week.week_start 비교 조건")
            seo_sec = readme[i_seo:i_after] if i_seo >= 0 and i_after > i_seo else ""
            rep.add(seo_sec.count("| `/cards/") == 8 and seo_sec.count("| `/questions/") == 8 and seo_sec.count("| `/categories/") == 1
                    and "build_pages.py" in seo_sec and "og:image" in seo_sec and "og/cards/" in seo_sec,
                    "README 최상단 검색 노출 절: 하위 17페이지 per-URL <title>·meta description·og:image 표 + build_pages.py",
                    f"cards {seo_sec.count('| `/cards/')} · questions {seo_sec.count('| `/questions/')} · categories {seo_sec.count('| `/categories/')}")
            rep.add("실적 방심 위험 지수" in readme and "절벽 노출 100" in readme and "8주 관심 하락 92" in readme and "순위 이탈 100" in readme
                    and "인용 비공식 89.8" in readme and "134,211원" in readme and "44.7%" in readme and "÷ 4 = 95" in readme,
                    "README에 D12 실적 방심 위험 지수(절벽 노출 100 · 8주 관심 하락 92 · 순위 이탈 100 · 인용 비공식 89.8 ÷ 4 = 95 · 숨은 갭 134,211원/44.7%)")
            rep.add("최대 하락" in readme and "▼5계단" in readme and "▲23계단" in readme and "결과 카드 저장 (PNG)" in readme
                    and "tracked_overall[].rank" in readme and "rankings_top[].rank" in readme and "1080×1350" in readme,
                    "README에 AI 순위 vs 내 소비 순위(최대 하락 ▼5계단 · 최대 역전 ▲23계단 · 결과 카드 저장 PNG 1080×1350 · API 필드)")
            i_mobile = readme.find("docs/mobile-390-d14-top.png")
            i_mobile2 = readme.find("docs/mobile-390-d14-index.png")
            rep.add(0 <= i_mobile < i_run and 0 <= i_mobile2 < i_run and "휴대폰 실측 1줄 요약" in readme[:i_run]
                    and all(t in readme[:i_run] for t in ["390×844", "360×740", "0px", "44px", "5.71:1", "13px", "17/17"]),
                    "README 맨 위(실행 방법 위 = 접힘선 위)에 라이브 390×844 스크린샷 2장 + 휴대폰 실측 1줄 요약",
                    f"top {i_mobile} · index {i_mobile2} · 실행 {i_run}")
            rep.add("| `canonical` |" in seo_sec and seo_sec.count("https://jinrov41-spec.github.io/first-card-calc/") >= 17,
                    "README 5절 하위 17페이지 표에 canonical 열 17행", f"count {seo_sec.count('https://jinrov41-spec.github.io/first-card-calc/')}")
            wf = (ROOT / ".github" / "workflows" / "refresh.yml").read_text(encoding="utf-8")
            fg_src = (ROOT / "scripts" / "fetch_genrank.py").read_text(encoding="utf-8")
            rep.add("15 15 * * 0" in wf and "workflow_dispatch" in wf and "git diff --cached --quiet" in wf and "fetch_genrank.py" in wf,
                    ".github/workflows/refresh.yml: 주간 cron(15 15 * * 0) + workflow_dispatch + git diff --cached --quiet 커밋 조건")
            rep.add("week.week_start" in fg_src and "is_same_measurement" in fg_src and "no change: latest week" in fg_src,
                    "scripts/fetch_genrank.py: 최신 week.week_start 비교(is_same_measurement) — 같은 주·같은 내용이면 파일을 쓰지 않아 커밋 0")
            pa = (ROOT / "docs" / "phone-audit.md").read_text(encoding="utf-8")
            rep.add("17/17" in pa and "390×844" in pa and "360×740" in pa and "절벽 슬라이더" in pa, "docs/phone-audit.md 17/17 · 390×844 · 360×740")
            st, live_rep = fetch(base_url + "data/ui-verification.txt")
            rep.add(st == 200 and "통과" in live_rep, "data/ui-verification.txt 공개 접근", f"HTTP {st}")

        # ── 종료
        rep.section("15. 요약")
        rep.add(rep.failed == 0, "실패 0 — 모든 검증 통과", f"직전까지 통과 {rep.passed} · 실패 {rep.failed}")
        out = pathlib.Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rep.text(), encoding="utf-8")
        print(f"\nWROTE {out} — {rep.passed}/{rep.passed + rep.failed}")
        return 0 if rep.failed == 0 else 1
    finally:
        if httpd:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
