#!/usr/bin/env python3
"""첫 카드 손익계산서 — Playwright UI·계산·디자인·모션·SEO 검증 리포트 (3차).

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
            "첫 카드 손익계산서 — Playwright UI·계산·디자인·모션·SEO 검증 리포트 (3차)",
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="첫 카드 손익계산서 Playwright 검증 (3차)")
    ap.add_argument("--url", default="", help="검증할 URL (없으면 로컬 정적 서버 자동 기동)")
    ap.add_argument("--out", default=str(ROOT / "data" / "ui-verification.txt"), help="리포트 출력 경로")
    args = ap.parse_args(argv)

    rep = Report()
    rules = json.loads((ROOT / "data" / "card-rules.json").read_text(encoding="utf-8"))
    snap = json.loads((ROOT / "data" / "week-latest.json").read_text(encoding="utf-8"))
    assumptions = dict(rules["meta"].get("assumptions", {}))
    cards = {c["id"]: c for c in rules["cards"]}
    presets = {p["id"]: p for p in rules["presets"]}
    tracked = snap["tracked_overall"]
    week_label = snap["week"]["week_label"]
    week_start = snap["week"]["week_start"]
    cat_key = snap["category"]["key"]
    cat_url_gr = f"{GENRANK}/c/{q(cat_key)}"

    httpd = None
    base_url = args.url
    if not base_url:
        httpd, base_url = start_server(ROOT)
    if not base_url.endswith("/"):
        base_url += "/"

    try:
        # ── 0. 정적 HTML·메타·토큰
        rep.section("0. 정적 HTML·메타·토큰 — 검색 노출 메타 · 외부 리뷰 5건 반영 · 생 HTML 크롤러 방어")
        status, raw_html = fetch(base_url + "index.html")
        _, css = fetch(base_url + "styles.css")
        _, app_js = fetch(base_url + "app.js")
        plain = html_to_text(raw_html)
        rep.add(status == 200, "홈 index.html 공개 접근 200", f"HTTP {status}")
        week_text = f"측정 주 {week_label} ({week_start}) · 출처: GenRank.com"
        rep.add(week_text in plain, "정적 HTML 하단에 측정 주·출처 표기", week_text)
        rep.add(f"{week_label}주 · 출처: GenRank.com" in plain and "NO. 2026-52-1220" in plain, "상단 메타 1줄(2026-52주 · 출처: GenRank.com + NO. 2026-52-1220)")
        rep.add('<meta name="viewport"' in raw_html and "width=device-width" in raw_html, "모바일 viewport 메타 태그 존재")
        rep.add("첫 카드 손익계산서" in plain and ("손익" in plain and "순혜택" in plain), "정적 HTML에 서비스명·설명 존재")
        banned = ["#1d4ed8", "#e8eeff", "#173ea8", "#dbeafe", "#1e3a8a", "#b9caf7", "#9fb0d0", "#101827", "#17307a", "#facc15", "#0b4fd6", "#f3f0e7", "#fffdf8", "#fbf8f0", "#e9e4d6", "#86efac", "#fca5a5", "#cbd5e1", "#e2e8f0", "#f8fafc", "#f9f8f6", "#ffffff"]
        found_banned = [b for b in banned if b in css.lower()]
        if re.search(r"border-radius\s*:\s*999px", css):
            found_banned.append("border-radius:999px")
        rep.add(not found_banned, "styles.css에 파랑·크림·머스타드·옛 흰 토큰 0", ", ".join(found_banned))
        tokens_ok = all(t in css for t in ["#F4EFE6", "#F8F5EE", "#1F1B16", "#D8CFBE", "#B3261E", "tabular-nums", "prefers-reduced-motion", "@media print", "border-radius: 50%", ".fold", ".dog-ear", ".tear", ".crease", ".hero-card", ".ai-compare", ".line-item", ".bar-fill", ".modal", "opacity='.06'", ".cell-input", ".edit-pen", ".sort-toggle", ".ledger-quip", ".pages-details", "rowPulse", ".bar-track.mode-pos", ".result-notes"])
        rep.add(tokens_ok, "서류지 토큰·톱니(.tear)·세로접힘(.crease)·영수증 줄표(.line-item)·Hero·도장·접힘선·인쇄 규칙 존재")
        html_emoji = re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", raw_html)
        rep.add(not html_emoji, "index.html 이모지 0", "".join(html_emoji[:5]))
        rep.add(not any("emoji" in c for c in rules["input_categories"]), "card-rules.json 입력 항목에 이모지 없음")
        rep.add(all("color" not in c for c in rules["cards"]), "card-rules.json 카드 color 토큰 제거")

        # 검색 노출 메타
        rep.add(re.search(r'<meta property="og:image" content="https://jinrov41-spec\.github\.io/first-card-calc/og\.png"', raw_html) is not None, "og:image 절대 URL(og.png) 메타 존재")
        rep.add('property="og:title"' in raw_html and 'property="og:description"' in raw_html and 'property="og:type"' in raw_html and 'property="og:url"' in raw_html, "og:title·og:description·og:type·og:url 메타 존재")
        rep.add('name="twitter:card" content="summary_large_image"' in raw_html and 'name="twitter:image"' in raw_html and 'name="twitter:title"' in raw_html, "twitter:card·twitter:image·twitter:title 메타 존재")
        rep.add(f'<link rel="canonical" href="{BASE}">' in raw_html, "홈 canonical 링크", BASE)
        og_status, og_raw = fetch(base_url + "og.png") if base_url.startswith("http") else (0, "")
        rep.add(og_status == 200, "og.png 공개 접근 200", f"HTTP {og_status}")
        rep.add('name="description"' in raw_html and "첫 월급 받고 첫 신용카드를 만들기 직전" in raw_html, "meta description에 사용자·순간 포함")

        # 외부 리뷰 5건 반영(정적 HTML)
        rep.add("₩" not in raw_html and "₩" not in app_js, "금액 표기 '원' 하나로 통일(HTML·app.js에 ₩ 0)")
        rep.add("반전 판정" not in raw_html and "시각화" not in raw_html and "AI 1위 vs" not in raw_html, "‘반전 판정’·‘시각화’·‘AI 1위 vs’ 문구 0")
        rep.add("내 소비 판정서" in plain and 'id="statement-title">내 소비 판정서<' in raw_html, "섹션 제목 '내 소비 판정서'")
        rep.add("첫 월급 받고 첫 신용카드 만들기 직전" in plain and "전날 밤 내 소비로 직접 따져보는" in plain and "30~40분" in plain and "1분" in plain and "또래가 많이 쓴다" in plain and "광고 대신" in plain, "첫 화면에 사용자·순간·개선점 + 또래 추천·광고 대신 약관 계산 맥락(첫 월급·전날 밤·30~40분→1분)")
        rep.add('class="verdict-notes"' not in raw_html and "ai-verdict-reason" not in raw_html and "ai-verdict-detail" not in raw_html, "대결 카드 아래 4문단 .verdict-notes 제거")
        rep.add("modal-kicker" not in raw_html, "모달 modal-kicker('03 · 04') 제거")
        modal_start = raw_html.find('id="doc-modal"')
        sticky_start = raw_html.find('id="sticky-result"')
        modal_html = raw_html[modal_start:sticky_start] if modal_start >= 0 and sticky_start > modal_start else ""
        rep.add(modal_start > 0 and 'class="sec-label"' not in modal_html, "모달 안 .sec-label 번호(03/04) 제거")
        rep.add('class="bar-scale' not in raw_html, "행마다 반복되던 .bar-scale 8개 제거")
        rep.add("+ 순혜택" in plain and "연회비 초과 손실" not in plain, "전부 플러스 기본 상태 범례: 0원·+ 순혜택만(손실 라벨은 음수일 때만)", f"순혜택 {raw_html.count('+ 순혜택')}")
        rep.add("약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요" in plain, "결과 근처 약관 기준일 고지 문구", "약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요")
        rep.add("발급 링크·수수료 없음" in plain and "내 브라우저 안에서만 계산" in plain and "서버 전송 없음" in plain, "신뢰 한 줄: 발급 링크·수수료 없음 · 내 브라우저 계산(서버 전송 없음)")
        rep.add("주소엔 내 소비 금액만 담겨요" in plain, "링크 복사 옆 안내: 주소엔 내 소비 금액만 담겨요")
        rep.add(re.search(r"검증 \d+/\d+", raw_html) is None and "data/ui-verification.txt" not in raw_html and "344/344" not in raw_html, "본문·푸터에 내부 검증 숫자(검증 N/N·SHA·로그 파일) 0")
        rep.add("class=\"edit-pen\"" in raw_html and raw_html.count('class=\"edit-pen\"') == 9, "입력 9칸 모두 연필 편집 아이콘 포함", f"{raw_html.count('class=\"edit-pen\"')}개")
        rep.add('class="ledger-net-label"' not in raw_html, "원장 행마다 반복되던 ‘1년 순혜택’ 라벨 제거")
        bad_josa = re.findall(r"(?:FLEX|SUPER|Mr\.Life|Deep Oil|SOL트래블 체크|트래블로그)(?:이|은|을)\b", plain)
        rep.add(not bad_josa, "받침 조사 오류 0(생 HTML)", ", ".join(bad_josa[:3]))

        rep.add(re.search(r">\s*—\s*<", raw_html) is None, "index.html 원문에 '—' 자리표시자 0")
        for bad_txt in ["불러오는 중", "후보 데이터가 비어", "불러오지 못했", "확인하는 중"]:
            rep.add(bad_txt not in raw_html, f"index.html 원문에 '{bad_txt}' 로딩/오류 문구 없음")
        states_empty = all(re.search(r'<div id="' + sid + r'"[^>]*>\s*</div>', raw_html) for sid in ["state-banner", "slow-skeleton", "empty-state", "fatal-state"])
        rep.add(states_empty, "상태 배너·스켈레톤·빈결과·오류 컨테이너가 정적 HTML에서 빈 껍데기(JS가 상태 시에만 삽입)")

        starter_plain_checks = [
            ("NH 올바른 FLEX", "내 소비 1위 NH 올바른 FLEX"),
            ("+290,000원", "NH +290,000원"),
            ("신한카드 Mr.Life", "GenRank 1위 신한카드 Mr.Life"),
            ("+189,000원", "Mr.Life +189,000원"),
            ("101,000원 손해", "차액 101,000원 손해"),
            ("550,000원", "한 달 소비 합계 550,000원"),
        ]
        for tok, label in starter_plain_checks:
            rep.add(tok in plain, f"생 HTML에 사회초년생 실제 계산 결과 '{label}' 포함")
        rep.add('id="num-convenience"' in raw_html and 'value="30,000"' in raw_html and 'value="170,000"' in raw_html and raw_html.count('class="ledger-row') >= 8,
                "생 HTML에 55만 원 스타터 프리셋 입력값·손익계산서 8장 행 채움", f"ledger-row {raw_html.count('class=\"ledger-row')}개")
        rep.add(raw_html.count('class="bar-fill') >= 8 and raw_html.count('class="fold') >= 2 and raw_html.count('class="dog-ear"') == 1, "생 HTML에 0원 기준 막대 8개·접힘선·귀퉁이 접힘 포함")
        rep.add("왼쪽 빨간 막대" not in raw_html and "전부 플러스예요" in plain, "생 HTML 원장 설명은 전부 플러스(mode-pos) 문구만 — 왼쪽 빨간 막대 설명 0")
        rep.add(raw_html.count('class="part-sep"') == 24 and raw_html.count('class="ledger-parts num"') == 8, "생 HTML 손익계산서 통계 줄에 · 구분자(8행×3)", f"{raw_html.count('class=\"part-sep\"')}개")
        rep.add("월 한도 합 25,000원에 꽉 차서" in plain and "소비가 늘어도" in plain and "+290,000원 그대로" in plain, "생 HTML에 NH 월 한도 도달 이유 1줄(소비가 늘어도 +290,000원 그대로)")
        rep.add('id="ai-compare-note"' in raw_html and "AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식" in plain, "생 HTML에 판정서 핵심 1줄(101,000원 손해 · 카드사 공식 10.2%) 포함")
        rep.add(raw_html.count('class="row-genrank-link"') == 8 and raw_html.count('row-genrank-chip') == 8 and "GenRank ↗" in plain, "생 HTML 원장 8행 메타 옆 'GenRank ↗' 링크 칩", f"{raw_html.count('class=\"row-genrank-link\"')}개")
        rep.add('id="precheck"' in raw_html and raw_html.count('precheck-input') == 3 and "NH 올바른 FLEX 발급 전 체크리스트 3" in plain and "전월실적 30만 원·제외 항목 확인" in plain and "월 통합 할인 한도 확인 · 월 최대 25,000원" in plain, "생 HTML에 발급 전 체크리스트 3줄(1위 NH 기준)")
        rep.add('id="findings"' in raw_html and "이번 주 AI 카드 추천 판정 · 발견 3" in plain and "AI가 인용한 127건 중 카드사 공식은 13건(10.2%)" in plain and "AI 6곳의 1순위가 4갈래" in plain and "4주 언급 1위 신한카드 Mr.Life 24회 · 이번 주 1순위 4회" in plain,
                "생 HTML에 '발견 3' 블록(인용 공식 10.2% · 1순위 4갈래 · 4주 언급 1위 Mr.Life 24회) 포함 — JS 꺼진 크롤러도 읽음")
        rep.add(plain.count("출처: GenRank.com ↗ · 2026-52") >= 4 and "Claude → 롯데카드 LOCA LIKIT 1.2" in plain and "AI 1위 신한카드 Mr.Life(165.9점)를 믿었으면 연 101,000원 손해" in plain,
                "생 HTML 발견 3 각 항목 옆 짧은 출처 앵커 + AI별 1순위 원문 + 반전 헤드라인")
        rep.add(raw_html.count('class="precheck-link"') == 3 and 'id="precheck-official-link"' in raw_html and "NH농협카드 공식 페이지에서 발급 전 확인하기" in plain and 'id="precheck-status"' in raw_html,
                "생 HTML 체크리스트 3줄 공식 약관 링크 + 카드사 공식 페이지 버튼 + 3/3 상태")
        rep.add('id="revisit"' in raw_html and "다음 주에 다시 보기" in plain and 'href="revisit.ics"' in raw_html and "이 브라우저에 저장됨" in plain and "2026-12-27(일)" in plain,
                "생 HTML '다음 주에 다시 보기' 패널(.ics 링크·저장 배지·다음 측정 주 2026-12-27)")
        rep.add("자동 갱신 매주 월 00:15 KST" in plain and "GitHub Actions" in plain, "푸터에 자동 갱신 주기(매주 월 00:15 KST · GitHub Actions) 표기")
        rep.add("@media (max-width:760px)" in raw_html and "@media (min-width:761px)" in raw_html and "--stamp:#B3261E" in raw_html and "<style id=\"critical-css\">" in raw_html, "홈 첫 HTML에 디자인 토큰·반응형 @media 인라인 CSS 존재")
        rep.add('<div class="ledger-badges"></div>' not in raw_html and raw_html.count('class="ledger-badges"') == 6, "생 HTML 배지 없는 행(5·6위)에 빈 배지 칸 없음", f"{raw_html.count('class=\"ledger-badges\"')}개")
        rep.add(raw_html.count('class="tear ') >= 2 and raw_html.count('class="crease"') >= 1 and raw_html.count('class="line-item"') == 9 and 'class="cell"' not in raw_html,
                "영수증 톱니 절취선 2개·세로 접힘·줄표 입력 9행(상자 격자 .cell 0)", f"tear {raw_html.count('class=\"tear ')} · line-item {raw_html.count('class=\"line-item\"')}")
        rep.add(re.search(r'<div id="doc-modal"[^>]*\bhidden\b', raw_html) is not None, "기준·출처 모달 #doc-modal은 기본 hidden(접힘)")
        rep.add(all(t in modal_html for t in ['id="basis"', 'id="next-week"', 'id="assumption-list"', 'id="source-list"', 'id="verify-line"', 'id="movers"', 'id="perf-hint"']),
                "모달 안에 기준과 출처(가정·전월실적 안내·공식 출처·면책·검증 로그) + 다음 주(후보 변동) 포함")
        rep.add(raw_html.find('id="basis"') > modal_start and raw_html.find('id="next-week"') > modal_start, "본문은 01·02만 두고 03·04는 모달로 이동")
        rep.add(re.search(r'<button id="open-docs"[^>]*>출처·근거 보기</button>', raw_html) is not None, "푸터 버튼 '출처·근거 보기' 존재(내부 검증 숫자 없음)")
        rep.add("카드 혜택 기준일 " in modal_html and "카드사 공식 상품 페이지" in modal_html and "GenRank.com" in modal_html, "모달에 기준일·출처 한 줄 표기(내부 검증 숫자 없음)")
        rep.add(raw_html.find("</main>") > 0 and raw_html.find("<footer") > raw_html.find("</main>"), "footer가 main 밖(contentinfo 랜드마크)")
        rep.add(raw_html.find('id="hero-card"') > 0 and raw_html.find('id="hero-card"') < raw_html.find('id="ai-compare"') < raw_html.find('id="ledger"'), "판정서 맨 위 Hero(#hero-card) → 보조 비교(#ai-compare) → 원장(#ledger) 순서")
        # GenRank 링크(정적 HTML)
        ghrefs = re.findall(r'href="(https://www\.genrank\.com/[^"]+)"', raw_html)
        rep.add(len(ghrefs) >= 18, "생 HTML에 GenRank.com 원문 링크 18개 이상", f"{len(ghrefs)}개")
        rep.add(sum("/c/" in h for h in ghrefs) >= 2 and any("/q/" in h for h in ghrefs) and sum("/e/" in h for h in ghrefs) >= 8,
                "GenRank 카테고리(/c/)·질문(/q/)·브랜드(/e/) 링크 모두 존재", f"c={sum('/c/' in h for h in ghrefs)} q={sum('/q/' in h for h in ghrefs)} e={sum('/e/' in h for h in ghrefs)}")
        for cid, card in cards.items():
            tr = tracked.get(cid, {})
            e_href = f"{GENRANK}/e/{q(tr.get('slug', ''))}"
            rep.add(e_href in ghrefs and f"GenRank {week_label} 종합 {tr.get('rank')}위" in plain, f"'{card['name']}' GenRank 브랜드 링크 + 측정 주 표기")
        rep.add("cards/" in raw_html and "questions/" in raw_html and "categories/" in raw_html, "홈에 카드별·질문별·카테고리 페이지 링크 존재")
        rep.add(raw_html.count('href="cards/') >= 8 and raw_html.count('href="questions/') >= 8, "홈에 카드별 8·질문별 8 페이지 링크", f"cards {raw_html.count('href=\"cards/')} · questions {raw_html.count('href=\"questions/')}")

        # ── 1. 스냅샷 무결성
        rep.section("1. GenRank 스냅샷 무결성")
        integrity = snap.get("integrity", {}).get("sha256", "")
        snap_copy = json.loads(json.dumps(snap, ensure_ascii=False))
        snap_copy.pop("integrity", None)
        recomputed = hashlib.sha256(json.dumps(snap_copy, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
        rep.add(len(integrity) == 64 and integrity == recomputed, "스냅샷 SHA-256 재계산 일치", f"{integrity[:16]}…")
        rep.add(snap["week"]["week_start"] == "2026-12-20" and snap["week"]["week_label"] == "2026-52", "측정 주 2026-52 (2026-12-20)", str(snap["week"]))
        rep.add(snap["week"].get("methodology_version") == "7.2", "방법론 버전 7.2", str(snap["week"].get("methodology_version")))
        rep.add(snap.get("rankings_total") == 179 and len(snap.get("questions", [])) == 8, "179개 브랜드 · 질문 8개", f"brands={snap.get('rankings_total')}, questions={len(snap.get('questions', []))}")
        rep.add(snap.get("source") == "GenRank.com", "출처 GenRank.com 명시")
        top1 = (snap.get("rankings_top") or [{}])[0]
        rep.add(top1.get("name") == "신한카드 Mr.Life" and top1.get("rank") == 1, "종합 1위 신한카드 Mr.Life", f"score={top1.get('score')}")
        rep.add(len(snap.get("citations", {}).get("domains", [])) >= 15, "인용 출처 도메인 수집", f"{len(snap['citations']['domains'])}개 도메인")
        rep.add(all(tracked.get(cid) is not None for cid in cards), "8장 모두 GenRank 종합 순위 존재", ", ".join(f"{cid}:{tracked.get(cid, {}).get('rank')}" for cid in cards))

        # 규칙 가정 정합
        rep.section("1a. 계산 가정 정합 (카페 50% · NH 연회비)")
        mr_rules = cards["shinhan-mr-life"]["groups"][1]["rules"]
        cafe_rule = [r for r in mr_rules if r.get("categories") == ["cafe"]][0]
        online_rule = [r for r in mr_rules if r.get("categories") == ["online"]][0]
        rep.add(cafe_rule.get("assumed_share") == 0.5 and online_rule.get("assumed_share") == 0.5, "Mr.Life 카페·온라인 야간 가정 50%로 통일", f"cafe={cafe_rule.get('assumed_share')}, online={online_rule.get('assumed_share')}")
        rep.add(any("카페" in n and "50%" in n for n in rules["meta"].get("assumption_notes", [])), "가정 목록에 카페 야간 50% 명시")
        nh = cards["nh-bareun-flex"]
        rep.add(nh.get("annual_fee") == 10000 and "국내전용(일반)" in (nh.get("annual_fee_basis") or ""), "NH 올바른 FLEX 연회비 기준(국내전용 일반 10,000원 · 모바일 제외) 명시", nh.get("annual_fee_basis", ""))
        starter_mr = compute_card(cards["shinhan-mr-life"], presets["starter"]["spend"], "yes", assumptions)
        starter_nh = compute_card(cards["nh-bareun-flex"], presets["starter"]["spend"], "yes", assumptions)
        rep.add(starter_mr["net"] == 189000 and starter_nh["net"] == 290000, "55만 원 사회초년생 스타터: Mr.Life +189,000원 · NH +290,000원", f"mr={starter_mr['net']}, nh={starter_nh['net']}")
        rep.add(sum(presets["starter"]["spend"].values()) == 550000, "기본 프리셋 = 첫 월급 기준 55만 원대", f"{sum(presets['starter']['spend'].values()):,}원")
        rep.add(len(presets) == 6 and any(sum(x["spend"].values()) == 780000 for x in presets.values()), "프리셋 6종(기존 78만 원 프리셋 유지)", str([(x["id"], sum(x["spend"].values())) for x in presets.values()]))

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

            # ── 0b. non-JS 크롤러 뷰
            rep.section("0b. non-JS 크롤러 뷰 — JavaScript 없이도 실제 결과·링크·하위 페이지 목록이 보임")
            ctx_nj, page_nj, _ = new_page(MOBILE, js=False)
            page_nj.goto(base_url, wait_until="load")
            page_nj.wait_for_timeout(300)
            nj_text = page_nj.inner_text("body")
            rep.add(all(t in nj_text for t in ["NH 올바른 FLEX", "+290,000원", "신한카드 Mr.Life", "+189,000원", "101,000원 손해", "이득", "내 소비 판정서", "약관 2026-12-20 기준"]),
                    "JS 꺼진 브라우저(크롤러)에서도 내 소비 1위·금액·비교·도장·약관 기준일 텍스트 노출")
            rep.add(page_nj.evaluate("() => [...document.querySelectorAll('#pages-nav details a')].filter(a => /^(cards|questions)\\//.test(a.getAttribute('href') || '')).length") == 16,
                    "첫 HTML의 접힌 페이지 목록 안에도 카드·질문 16링크 유지(크롤러 노출)")
            rep.add(re.search(r"(^|\n)\s*—\s*($|\n)", nj_text) is None and "불러오는 중" not in nj_text and "후보 데이터가 비어" not in nj_text, "JS 꺼진 화면에 '—'·로딩·빈결과 문구 0")
            rep.add(page_nj.evaluate("() => [...document.querySelectorAll('#state-slot > *')].every(e => e.hidden)"), "non-JS에서 상태 배너·오류 카드 숨김 유지")
            rep.add(len(page_nj.query_selector_all("#ledger .ledger-row")) == 8 and page_nj.evaluate("() => [...document.querySelectorAll('#ledger .bar-fill')].every(f => Number(f.dataset.scale) >= 0)"),
                    "non-JS에서도 손익계산서 8장 + 0원 기준 막대 표시")
            nj_links = page_nj.evaluate("() => ({g:[...document.querySelectorAll('a')].filter(a => (a.getAttribute('href')||'').includes('genrank.com')).length, cards:document.querySelectorAll('#pages-nav a[href^=\"cards/\"]').length, qs:document.querySelectorAll('#pages-nav a[href^=\"questions/\"]').length})")
            rep.add(nj_links["g"] >= 18 and nj_links["cards"] == 8 and nj_links["qs"] == 8, "non-JS에서도 GenRank 링크 18+ · 카드 8·질문 8 페이지 링크", str(nj_links))
            ctx_nj.close()

            # ── 1b. 인라인 스냅샷 첫 렌더 + 깜빡임 0
            rep.section("1b. 인라인 스냅샷 첫 렌더 (<1,000ms) · 선렌더 숫자 깜빡임 0")
            ctx0, page0, err0 = new_page(DESKTOP)
            page0.add_init_script("""
              window.__firstResultAt = null;
              window.__loadingTextSeen = false;
              window.__netLog = [];
              window.__stampSeen = false;
              window.__underlineSeen = false;
              const rec = () => {
                try {
                  const n = document.getElementById('best-net');
                  if (n) { const t = n.textContent; if (window.__netLog[window.__netLog.length - 1] !== t) window.__netLog.push(t); }
                  const s = document.getElementById('verdict-stamp');
                  if (s && s.classList.contains('is-stamping')) window.__stampSeen = true;
                  const u = document.getElementById('best-underline');
                  if (u && u.classList.contains('is-drawing')) window.__underlineSeen = true;
                } catch (e) {}
              };
              try {
                new MutationObserver(rec).observe(document, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['class']});
              } catch (e) {}
              document.addEventListener('DOMContentLoaded', () => {
                try {
                  rec();
                  const el = document.querySelector('#result-main');
                  if (el && !el.hidden && window.__firstResultAt === null) window.__firstResultAt = Math.round(performance.now());
                  const obs = new MutationObserver(() => {
                    rec();
                    if (document.body && /불러오는 중|확인하는 중/.test(document.body.innerText)) window.__loadingTextSeen = true;
                  });
                  obs.observe(document.documentElement, {subtree: true, attributes: true, childList: true, characterData: true});
                } catch (e) {}
              });
            """)
            page0.goto(base_url, wait_until="domcontentloaded")
            page0.wait_for_selector("#result-main:not([hidden])", timeout=5000)
            page0.wait_for_timeout(600)
            first_at = page0.evaluate("window.__firstResultAt")
            loading_seen = page0.evaluate("window.__loadingTextSeen")
            net_log = page0.evaluate("window.__netLog")
            rep.add(first_at is not None and first_at < 1000, "인라인 스냅샷으로 첫 결과 렌더 < 1,000ms(생 HTML 선렌더)", f"{first_at}ms")
            rep.add(loading_seen is False, "정상 로드에서 '불러오는 중/확인하는 중' 로딩 문구 없음")
            rep.add(len(net_log) >= 1 and all(x == "+290,000원" for x in net_log), "첫 로드에 선렌더 숫자가 0으로 덮였다 올라가지 않음(깜빡임 0)", f"기록 {net_log[:5]}")
            rep.add(page0.evaluate("window.__stampSeen") is False and page0.evaluate("window.__underlineSeen") is False, "첫 로드에는 도장·밑줄 모션 재생 없음(값이 바뀐 뒤에만)")
            ctx0.close()

            # ── 2. 계산 일치
            rep.section("2. 계산 일치 — 독립 파이썬 재계산 vs 화면")
            ctx, page, errors = new_page(DESKTOP)
            page.goto(base_url, wait_until="domcontentloaded")
            page.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page.wait_for_timeout(900)

            total_checked = 0
            mismatches = []
            for pid in ["starter", "monthly78", "driver", "traveler", "foodie", "small"]:
                page.click(f'.preset-btn[data-preset="{pid}"]')
                page.wait_for_timeout(300)
                rows = read_ledger(page)
                mode = presets[pid]["performance"]
                for cid, card in cards.items():
                    exp = compute_card(card, presets[pid]["spend"], mode, assumptions)
                    got = rows.get(cid)
                    total_checked += 1
                    if not got:
                        mismatches.append(f"{pid}/{cid}: 행 없음")
                        continue
                    for k_src, k_exp in (("net", "net"), ("annual", "annual"), ("fee", "fee"), ("monthly", "monthly"), ("months", "months")):
                        if got[k_src] != exp[k_exp]:
                            mismatches.append(f"{pid}/{cid} {k_src}: 화면 {got[k_src]} ≠ 계산 {exp[k_exp]}")
                    if got["net_text"] != signed_won(exp["net"]):
                        mismatches.append(f"{pid}/{cid} net_text: {got['net_text']} ≠ {signed_won(exp['net'])}")
                ordered = sorted(rows.items(), key=lambda kv: kv[1]["order"])
                nets = [v["net"] for _, v in ordered]
                if nets != sorted(nets, reverse=True):
                    mismatches.append(f"{pid}: 손익계산서 정렬이 순혜택 내림차순이 아님 {nets}")
            rep.add(not mismatches, f"프리셋 {len(presets)}종 × 카드 8장 = {total_checked}회 독립 재계산 일치 + 금액 '원' 표기 일치", "; ".join(mismatches[:6]) or "전부 일치")

            # 커스텀 소비
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(300)
            for cat in rules["input_categories"]:
                page.fill(f"#num-{cat['id']}", "0")
            page.fill("#num-overseas", "1000000")
            page.fill("#num-online", "400000")
            page.fill("#num-convenience", "50000")
            page.wait_for_timeout(500)
            custom_spend = {"overseas": 1000000, "online": 400000, "convenience": 50000}
            rows = read_ledger(page)
            m2 = []
            for cid, card in cards.items():
                exp = compute_card(card, custom_spend, "yes", assumptions)
                got = rows.get(cid, {})
                if any(got.get(k) != exp[k] for k in ("net", "annual", "fee", "monthly", "months")):
                    m2.append(f"{cid}: 화면 {got.get('net')} ≠ 계산 {exp['net']}")
            rep.add(not m2, "커스텀 소비(해외 100만·온라인 40만·편의점 5만) 재계산 일치", "; ".join(m2[:4]) or f"총 {len(cards)}장")

            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(700)
            best_expect = max(
                (compute_card(c, presets["starter"]["spend"], "yes", assumptions) for c in cards.values()),
                key=lambda r: (r["net"], r["annual"], -tracked.get(r["id"], {}).get("rank", 999)),
            )
            best_dom_net = page.get_attribute("#ledger .ledger-row.is-best", "data-net")
            best_net_text = page.inner_text("#best-net")
            total_text = page.inner_text("#spend-total")
            rep.add(parse_won(best_net_text) == int(best_dom_net) == best_expect["net"] and best_net_text == signed_won(best_expect["net"]),
                    "카운트업 종료 뒤 1위 순혜택 텍스트 = 계산값", f"{best_net_text} (data-net {best_dom_net})")
            rep.add(total_text == fmt_won(sum(presets["starter"]["spend"].values())), "한 달 카드 소비 합계 텍스트 표시", total_text)
            body_txt = page.inner_text("body")
            rep.add("₩" not in body_txt, "화면 본문에 ₩ 기호 0(‘원’ 형식 단일)")
            rep.add(len(re.findall(r"(?:FLEX|SUPER|Mr\.Life|Deep Oil|SOL트래블 체크|트래블로그)(?:이|은|을)(?:\s|\.|,|$)", body_txt)) == 0, "화면 본문 받침 조사 오류 0")
            rep.add(page.evaluate("() => getComputedStyle(document.querySelector('#best-net')).fontVariantNumeric") != "normal" and
                    page.evaluate("() => getComputedStyle(document.querySelector('#ledger .ledger-net')).fontVariantNumeric") != "normal",
                    "금액 tabular-nums 적용(#best-net · .ledger-net)")

            page.click('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details > summary')
            page.wait_for_timeout(350)
            mr_steps = page.inner_text('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details').replace("\n", " ")
            page.click('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details > summary')
            page.wait_for_timeout(350)
            rep.add("기준 40,000원 × 10% × 50% 가정" in mr_steps, "계산 과정 줄: 카페 '기준 40,000원 × 10% × 50% 가정'")
            rep.add("기준 30,000원 × 10%" in mr_steps and "기준 220,000원 × 10%" in mr_steps, "계산 과정 줄: 편의점·월납요금 기준 금액 × 할인율 표시")
            rep.add("기준 주유 0원 × 2/7 가정 ÷ 1,700원/ℓ × 60원/ℓ" in mr_steps, "계산 과정 줄: 주유 0원의 2/7 가정 계산식 표시")
            rep.add("건당 한도 5,000원은 반영 안 함" in mr_steps, "계산 과정 줄: 건당 한도 미반영 명시")
            rep.add("월 한도 7,000원에 막혀 22,000원 → 7,000원만 받았어요" in mr_steps, "계산 과정 줄: 월 한도에 막힌 계산 전→후 표시(구어체)")
            rep.add("+ 204,000원" in mr_steps or "204,000원" in mr_steps, "계산 과정에 연간 혜택·연회비 반영(Mr.Life)")
            page.click('#ledger .ledger-row[data-card-id="nh-bareun-flex"] details > summary')
            page.wait_for_timeout(350)
            nh_steps = page.inner_text('#ledger .ledger-row[data-card-id="nh-bareun-flex"] details')
            page.click('#ledger .ledger-row[data-card-id="nh-bareun-flex"] details > summary')
            page.wait_for_timeout(350)
            rep.add("국내전용(일반) 10,000원 기준" in nh_steps and "가장 낮은 연회비" not in nh_steps, "NH 연회비 기준 문구 정정(모바일 선택지 제외)")
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(800)

            # ── 3. 내 소비 판정서 위계
            rep.section("3. 내 소비 판정서 위계 — Hero = 내 소비 1위·순혜택, GenRank 1위는 보조 비교")
            rep.add(page.inner_text("#statement-title") == "내 소비 판정서", "섹션 제목 = '내 소비 판정서'", page.inner_text("#statement-title"))
            rep.add(page.inner_text("#best-card-name") == "NH 올바른 FLEX" and page.inner_text("#best-net") == "+290,000원", "Hero = 내 소비 1위 NH 올바른 FLEX +290,000원", f"{page.inner_text('#best-card-name')} / {page.inner_text('#best-net')}")
            rep.add(" ".join(page.inner_text("#best-sub").split()) == "연간 혜택 300,000원 − 연회비 10,000원", "Hero 부제 = 연간 혜택 − 연회비", page.inner_text("#best-sub"))
            reason = page.inner_text("#best-reason")
            rep.add("한도까지 받아요" in reason and "전월실적" in reason and len(reason) <= 40, "Hero 핵심 1줄: 사람 말투(한도까지 받아요 + 전월실적, ≤40자)", f"{reason} ({len(reason)}자)")
            rep.add(page.inner_text("#ai-top-name") == "신한카드 Mr.Life" and page.inner_text("#ai-top-net") == "+189,000원", "보조 비교 = GenRank 1위 신한카드 Mr.Life +189,000원", f"{page.inner_text('#ai-top-name')} / {page.inner_text('#ai-top-net')}")
            rep.add(page.inner_text("#verdict-stamp") == "이득" and "GenRank 2026-52 종합 1위" in page.inner_text("#ai-compare-role"), "GenRank 1위 판정 '이득' 도장 + 측정 주 라벨")
            note = " ".join(page.inner_text("#ai-compare-note").split())
            rep.add(note == "AI 1위(신한카드 Mr.Life) 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식",
                    "판정서 핵심 1줄: AI 1위 믿었으면 연 101,000원 손해 · AI 인용의 10.2%만 카드사 공식", note)
            note_meta = page.evaluate("() => { const n = document.querySelector('#ai-compare-note'); const c = document.querySelector('#ai-compare'); return {inCompare: c.contains(n), fs: parseFloat(getComputedStyle(n).fontSize), weight: parseInt(getComputedStyle(n).fontWeight, 10), hit: getComputedStyle(n.querySelector('.truth-hit')).color}; }")
            rep.add(note_meta["inCompare"] and note_meta["fs"] == 13 and note_meta["weight"] >= 700 and note_meta["hit"] == "rgb(179, 38, 30)", "핵심 1줄은 비교 블록 안 13px 굵은 글씨 · '손해' 인주 빨강", str(note_meta))
            fs = page.evaluate("""() => {
              const f = s => parseFloat(getComputedStyle(document.querySelector(s)).fontSize);
              let max = 0, who = '';
              document.querySelectorAll('#statement *').forEach(el => {
                if (el.children.length === 0 && el.textContent.trim()) {
                  const v = parseFloat(getComputedStyle(el).fontSize);
                  if (v > max) { max = v; who = el.id || el.className || el.tagName; }
                }
              });
              return {max, who, best: f('#best-net'), delta: document.querySelector('#ai-compare-note .truth-amount') ? f('#ai-compare-note .truth-amount') : 0, ai: f('#ai-top-net'), h1: f('#hero-title')};
            }""")
            rep.add("best-net" in str(fs["who"]) and fs["max"] == fs["best"] and fs["best"] >= fs["delta"] * 1.8 and fs["best"] > fs["ai"],
                    "판정서 최대 글자 = Hero 순혜택 금액, 차액은 13~15px 문장", f"최대 {fs['max']}px({fs['who']}) vs 차액 {fs['delta']}px · AI 1위 금액 {fs['ai']}px")
            pos = page.evaluate("""() => ({hero: document.querySelector('#hero-card').getBoundingClientRect().top, cmp: document.querySelector('#ai-compare').getBoundingClientRect().top, cmpAfterHero: document.querySelector('#hero-card').compareDocumentPosition(document.querySelector('#ai-compare')) & Node.DOCUMENT_POSITION_FOLLOWING})""")
            rep.add(pos["hero"] < pos["cmp"] and pos["cmpAfterHero"] > 0, "Hero가 보조 비교보다 위(위계 원복)", f"hero top {round(pos['hero'])} · compare top {round(pos['cmp'])}")
            rep.add(page.query_selector(".verdict-notes") is None, ".verdict-notes 4문단 요소 0")
            st_txt = page.inner_text("#statement")
            rep.add("반전" not in st_txt and "시각화" not in st_txt, "판정서에 ‘반전’·‘시각화’ 문구 0")

            # D1 마감: 사람 한마디 · 행당 배지 1개 · 금액/메타 위계 · 접힌 텍스트 0
            q0 = page.evaluate("() => [...document.querySelectorAll('#ledger .ledger-row')].map(r => ({id:r.dataset.cardId, quip:(r.querySelector('.ledger-quip')||{}).textContent||'', badges:r.querySelectorAll('.ledger-badges .tag').length}))")
            rep.add(all(q["quip"].strip() for q in q0) and "한도까지 받았어요" in q0[0]["quip"] and "갈렸어요" in q0[1]["quip"],
                    "1·2위 카드 옆 사람 한마디(1위 한도까지 받았어요 · 2위 커피·배달에서 갈렸어요)", f"1위 {q0[0]['quip']} / 2위 {q0[1]['quip']}")
            rep.add(all(q["badges"] <= 1 for q in q0), "카드 행마다 배지 최대 1개(내 소비 1위/GenRank 1위/무실적 등)", str([q["badges"] for q in q0]))
            rep.add(q0[0]["badges"] == 1 and q0[1]["badges"] == 1, "1위=내 소비 1위 배지 · 2위=GenRank 1위 배지 단일")
            hyst = page.evaluate("""() => ({
              net: parseFloat(getComputedStyle(document.querySelector('.ledger-net')).fontSize),
              netW: getComputedStyle(document.querySelector('.ledger-net')).fontWeight,
              meta: parseFloat(getComputedStyle(document.querySelector('.ledger-meta')).fontSize),
              nameH: [...document.querySelectorAll('.ledger-name')].map(e => Math.round(e.getBoundingClientRect().height)),
              quipH: [...document.querySelectorAll('.ledger-quip')].map(e => Math.round(e.getBoundingClientRect().height))
            })""")
            rep.add(hyst["net"] >= 21 and int(hyst["netW"]) >= 700 and hyst["meta"] == 13 and hyst["net"] >= hyst["meta"] + 8, "순위 행 금액 크고 굵게(21px+·800) · 메타 13px", str(hyst))
            rep.add(max(hyst["nameH"]) - min(hyst["nameH"]) <= 1, "긴 카드명에서도 행 제목 높이 일정(2줄 고정)", str(hyst["nameH"]))
            clip = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#statement .ledger-sub, #statement .ledger-basis, #statement .ledger-quip, #statement .ledger-meta, #statement .ledger-name, #statement .hero-line, #statement .ai-compare-note, #statement .terms-note, #statement .trust-note, .footer-line, .pages-nav-note').forEach(el => {
                const s = getComputedStyle(el);
                if ((s.overflow !== 'visible' || s.webkitLineClamp !== 'none') && el.scrollHeight > el.clientHeight + 2) bad.push(el.className + ':' + el.textContent.slice(0, 20));
                if (s.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) bad.push(el.className + ':ellipsis');
              });
              return bad;
            }""")
            rep.add(len(clip) == 0, "설명 문단·카드명·한마디 잘림(overflow/ellipsis) 0", "; ".join(clip[:4]) or "0개")
            sub_txt = page.inner_text(".ledger-sub")
            rep.add(sub_txt.strip().endswith("보여요.") and "‘계산 과정’을 누르면" in sub_txt and "30~40분" in sub_txt, "계산 근거 설명이 완전한 한 문장(구어체·중간 잘림 0)", sub_txt)
            page.click('.preset-btn[data-preset="small"]')
            page.wait_for_timeout(400)
            rep.add(page.inner_text("#verdict-stamp") == "손해" and page.inner_text("#ai-top-net") == "−15,000원", "소액 소비 → GenRank 1위 Mr.Life −15,000원 '손해'", f"{page.inner_text('#verdict-stamp')} / {page.inner_text('#ai-top-net')}")
            rep.add(page.inner_text("#best-card-name") == "우리 카드의정석 2 SUPER" and page.inner_text("#best-net") == "+10,800원", "소액 소비 Hero = 우리 카드의정석 2 SUPER +10,800원")
            small_note = " ".join(page.inner_text("#ai-compare-note").split())
            rep.add(small_note == "AI 1위(신한카드 Mr.Life) 믿었으면 연 25,800원 손해 · AI 인용의 10.2%만 카드사 공식", "소액 소비 → 핵심 1줄 손해액 25,800원으로 동적 갱신", small_note)
            small_txt = page.inner_text("body")
            rep.add("SUPER이" not in small_txt and "SUPER은" not in small_txt and "SUPER을" not in small_txt, "소액 프리셋 받침 조사 오류 0('SUPER이' 없음)")

            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(400)
            rep.add(page.inner_text("#verdict-stamp") == "이득" and page.inner_text("#ai-top-net") == "+189,000원", "사회초년생 → GenRank 1위 '이득' +189,000원")

            page.click('.preset-btn[data-preset="foodie"]')
            page.wait_for_timeout(400)
            rep.add(page.inner_text("#ai-top-net") == "+201,000원" and page.inner_text("#best-net") == "+278,000원" and "77,000원 손해" in page.inner_text("#ai-compare-note") and page.inner_text("#verdict-stamp") == "이득",
                    "카페·배달 프리셋 → Mr.Life +201,000원 · 내 1위 NH +278,000원 · 핵심 1줄 77,000원 손해")
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(400)

            page.check('input[name="performance"][value="no"]')
            page.wait_for_timeout(400)
            rows = read_ledger(page)
            exp_no = compute_card(cards["shinhan-mr-life"], presets["starter"]["spend"], "no", assumptions)
            rep.add(rows["shinhan-mr-life"]["net"] == exp_no["net"] == -15000, "전월실적 '거의 못 채움' → Mr.Life 혜택 0 · 순혜택 −15,000원", f"화면 {rows['shinhan-mr-life']['net']}")
            rep.add(page.inner_text("#verdict-stamp") == "손해" and not page.evaluate("() => document.querySelector('#ai-compare-extra').hidden") and "전월실적" in page.inner_text("#ai-compare-extra"),
                    "전월실적 못 채움 → '손해' + 이유 1줄 표시")
            page.check('input[name="performance"][value="half"]')
            page.wait_for_timeout(400)
            rows = read_ledger(page)
            exp_half = compute_card(cards["shinhan-mr-life"], presets["starter"]["spend"], "half", assumptions)
            rep.add(rows["shinhan-mr-life"]["months"] == 6 and rows["shinhan-mr-life"]["annual"] == exp_half["annual"], "전월실적 '연 6개월만' → 6개월분만 계산", f"annual={rows['shinhan-mr-life']['annual']}")
            rep.add("6개월분" in page.inner_text("#ai-compare-extra"), "6개월 가정 이유 1줄 표시")
            page.check('input[name="performance"][value="yes"]')
            page.wait_for_timeout(800)

            # ── 4. GenRank.com 연결
            rep.section("4. GenRank.com 연결 — 데이터가 보이는 곳마다 원문 링크 + 측정 주")
            rep.add(page.get_attribute("#best-card-link", "href") == f"{GENRANK}/e/{q(tracked['nh-bareun-flex']['slug'])}", "Hero 카드명 링크 → GenRank 브랜드 페이지", page.get_attribute("#best-card-link", "href"))
            rep.add("GenRank 2026-52 종합 24위" in page.inner_text("#best-rank-link"), "Hero에 GenRank 측정 주·종합 순위 표시", page.inner_text("#best-rank-link"))
            rep.add(page.get_attribute("#ai-top-link", "href") == f"{GENRANK}/e/{q(tracked['shinhan-mr-life']['slug'])}", "GenRank 1위 비교 링크 → GenRank 브랜드 페이지", page.get_attribute("#ai-top-link", "href"))
            lrows = read_ledger(page)
            e_ok = all(lrows[cid]["href"] == f"{GENRANK}/e/{q(tracked[cid]['slug'])}" for cid in cards)
            rep.add(e_ok, "원장 8행 각각 GenRank 브랜드 페이지 링크", f"{sum(1 for cid in cards if lrows[cid]['href'].startswith(GENRANK + '/e/'))}/8")
            chips = page.evaluate("""() => [...document.querySelectorAll('#ledger .ledger-row')].map(r => { const a = r.querySelector('.ledger-meta .row-genrank-link'); const rc = a ? a.getBoundingClientRect() : null; return {id: r.dataset.cardId, href: a ? a.getAttribute('href') : '', text: a ? (a.innerText || '').trim().replace(/\\s+/g, ' ') : '', h: rc ? Math.round(rc.height) : 0, chip: !!(a && a.querySelector('.row-genrank-chip'))}; })""")
            chips_ok = len(chips) == 8 and all(c["href"] == f"{GENRANK}/e/{q(tracked[c['id']]['slug'])}" and c["text"] == "GenRank ↗" and c["h"] >= 44 and c["chip"] for c in chips)
            rep.add(chips_ok, "원장 8행 메타 옆 'GenRank ↗' 링크 칩(터치 44px · GenRank 브랜드 원문)", str(chips[0]) if chips else "0")
            meta_ok = all(f"GenRank {week_label} 종합 {tracked[cid]['rank']}위" in lrows[cid]["meta"] for cid in cards)
            rep.add(meta_ok, "원장 8행 메타에 측정 주+종합 순위 표기", lrows["nh-bareun-flex"]["meta"])
            basis_links = page.evaluate("() => [...document.querySelectorAll('.ledger-basis a')].map(a => a.href)")
            fq_slug = next(x["slug"] for x in snap["questions"] if "사회초년생" in x["text"])
            rep.add(f"{GENRANK}/c/{cat_key}" in basis_links and f"{GENRANK}/q/{fq_slug}" in basis_links, "원장 헤더 후보 8장 기준에 GenRank 카테고리·질문 링크", str(len(basis_links)))
            rep.add(week_label in page.inner_text(".ledger-basis") and week_start in page.inner_text(".ledger-basis"), "원장 헤더에 측정 주 명시")
            rep.add(page.get_attribute("#issue-week a", "href") == cat_url_gr and page.get_attribute("#footer-week a", "href") == cat_url_gr, "상단·하단 '출처: GenRank.com'이 카테고리 링크")
            rep.add(page.get_attribute("#why-ai-brand-link", "href") == f"{GENRANK}/e/{q(tracked['shinhan-mr-life']['slug'])}" and week_label in (page.text_content("#why-ai-brand-link") or ""),
                    "#why-ai 카드명 링크 → GenRank 브랜드 페이지 + 측정 주")
            page.click("#why-ai > summary")
            page.wait_for_timeout(350)
            fq_links = page.evaluate("() => [...document.querySelectorAll('#first-question a')].map(a => a.getAttribute('href'))")
            rep.add(f"{GENRANK}/q/{fq_slug}" in fq_links and any(x.startswith("questions/") for x in fq_links), "질문 줄 → GenRank 질문 페이지 + 질문별 페이지 링크", str(fq_links[:3]))
            rep.add(page.get_attribute("#citations-link", "href") == cat_url_gr, "#why-ai 카테고리 링크 유지")
            page.click("#why-ai > summary")
            page.wait_for_timeout(350)
            gcount = page.evaluate("() => [...document.querySelectorAll('a')].filter(a => (a.getAttribute('href')||'').includes('genrank.com')).length")
            rep.add(gcount >= 18, "홈 전체 GenRank.com 링크 18개 이상", f"{gcount}개")
            nav = page.evaluate("""() => ({
              cards: document.querySelectorAll('#pages-nav a[href^="cards/"]').length,
              qs: document.querySelectorAll('#pages-nav a[href^="questions/"]').length,
              cat: document.querySelectorAll('#pages-nav a[href^="categories/"]').length,
              g: document.querySelector('#pages-nav a[href^="https://www.genrank.com/"]') !== null
            })""")
            rep.add(nav["cards"] == 8 and nav["qs"] == 8 and nav["cat"] == 1 and nav["g"], "푸터 페이지 안내: 카드 8·질문 8·카테고리 1·GenRank 원문 링크", str(nav))

            # ── 5. 근거·기준·출처 모달
            rep.section("5. 근거·기준·출처 모달 — #why-ai 1줄 접힘 · 번호 잔재 0 · 배경 inert")
            why_open = page.evaluate("() => document.querySelector('#why-ai').open")
            why_height = page.evaluate("() => Math.round(document.querySelector('#why-ai').getBoundingClientRect().height)")
            rep.add(why_open is False and why_height < 80, "#why-ai 기본 접힘 + 높이 < 80px", f"open={why_open}, h={why_height}px")
            sum_info = page.evaluate("""() => {
              const el = document.querySelector('#why-ai-summary-text');
              const r = document.createRange(); r.selectNodeContents(el);
              const rects = [...r.getClientRects()].filter(x => x.width > 1 && x.height > 1);
              return {text: el.textContent, lines: rects.length, sw: el.scrollWidth, cw: el.clientWidth, h: Math.round(el.getBoundingClientRect().height)};
            }""")
            rep.add(sum_info["lines"] == 1 and sum_info["sw"] <= sum_info["cw"] + 1, "#why-ai 요약이 한 줄", f"lines={sum_info['lines']} · {sum_info['sw']}/{sum_info['cw']}px")
            rep.add(len(sum_info["text"]) <= 40 and "165.9점" in sum_info["text"] and "10.2%" in sum_info["text"], "#why-ai 요약 ≤40자(점수·공식 인용 포함)", sum_info["text"])
            page.click("#why-ai > summary")
            page.wait_for_timeout(350)
            rep.add(page.evaluate("() => document.querySelector('#why-ai').open") is True and page.evaluate("() => Math.round(document.querySelector('#why-ai').getBoundingClientRect().height)") > 250, "GenRank 1위 근거 펼침 동작")
            why_score = page.inner_text("#why-ai-score")
            rep.add("165.9점" in why_score and "종합 1위" in why_score, "종합 점수·순위 표시", why_score)
            rep.add("192답변 중 51회" in page.inner_text("#why-ai-mentions"), "4주 언급 192답변 중 51회")
            mix_text = page.inner_text("#source-mix-text")
            rep.add("카드사 공식 13건(10.2%)" in mix_text and "비교사이트·매체 78건(61.4%)" in mix_text and "36건(28.3%)" in mix_text and "127건" in mix_text, "출처 성향 비중 표시(127건 기준)")
            model_rows = page.query_selector_all("#why-ai-models tr")
            rep.add(len(model_rows) == 6 and "GPT-6 Luna" in page.inner_text("#why-ai-models") and "5 / 32" in page.inner_text("#why-ai-models"), "AI 6곳별 언급 표 6행", f"{len(model_rows)}행")
            sig_dom = page.inner_text("#source-mix-top")
            rep.add("blog.naver.com 20" in sig_dom and "card-gorilla.com 19" in sig_dom, "상위 인용 도메인 표시")
            card_ev = page.inner_text("#why-ai-card-evidence")
            rep.add("카드사 공식" in card_ev and "관련 이번 주 답변 11건" in card_ev and "3건(5.7%)" in card_ev, "Mr.Life 근거 답변·공식 출처 비중 표시", card_ev[:110])
            fq_txt = page.inner_text("#first-question")
            rep.add("사회초년생 첫 신용카드" in fq_txt and "NH 올바른 FLEX" in fq_txt, "'사회초년생 첫 신용카드' 질문 4주 언급 표시")
            page.click("#why-ai > summary")
            page.wait_for_timeout(350)

            rep.add(len(page.query_selector_all("#ledger .ledger-row")) == 8, "손익계산서 카드 8장 표시")
            rep.add(page.is_visible("#statement") and not page.is_visible("#basis") and not page.is_visible("#next-week") and not page.is_visible("#doc-modal"), "03·04 영역(#basis·#next-week)은 기본 닫힘 상태(모달 hidden)")
            btn_text = page.inner_text("#open-docs").strip()
            rep.add(btn_text == "출처·근거 보기", "푸터 버튼 '출처·근거 보기' 노출(내부 검증 숫자 없음)", btn_text)
            page.click("#open-docs")
            page.wait_for_timeout(400)
            rep.add(page.is_visible("#doc-modal") and page.get_attribute("#doc-modal", "role") == "dialog" and page.get_attribute("#doc-modal", "aria-modal") == "true", "버튼 클릭 → #doc-modal(role=dialog, aria-modal) 열림")
            rep.add(page.evaluate("() => document.activeElement && document.activeElement.id") == "modal-close", "모달 열면 초점이 닫기 버튼으로 이동")
            rep.add(page.evaluate("() => document.body.classList.contains('modal-open')"), "모달 열림 중 배경 스크롤 잠금(body.modal-open)")
            inert_state = page.evaluate("""() => ({
              wrap: document.querySelector('.wrap').hasAttribute('inert'),
              topbar: document.querySelector('.topbar').hasAttribute('inert'),
              mainInert: document.querySelector('main').closest('[inert]') !== null,
              modalInert: document.querySelector('#doc-modal').closest('[inert]') !== null
            })""")
            rep.add(inert_state["wrap"] and inert_state["topbar"] and inert_state["mainInert"] and not inert_state["modalInert"], "모달 열림 중 배경(.wrap·.topbar·main) inert 적용", str(inert_state))
            rep.add(page.get_attribute("#open-docs", "aria-expanded") == "true", "푸터 버튼 aria-expanded=true 갱신")
            rep.add(page.query_selector(".modal-kicker") is None and len(page.query_selector_all("#doc-modal .sec-label")) == 0, "모달에 modal-kicker·sec-label 번호 잔재 0")
            rules_basis = page.inner_text("#rules-basis")
            rep.add("카드 혜택 기준일 2026-12-21" in rules_basis and "확인해 주세요" in rules_basis, "카드 혜택 기준일 2026-12-21 표시(구어체)")
            assumptions_txt = page.inner_text("#assumption-list")
            rep.add("카페" in assumptions_txt and "50%" in assumptions_txt and "온라인쇼핑" in assumptions_txt, "가정 목록에 카페·온라인 야간 50% 명시")
            rep.add("전월실적" in page.inner_text("#perf-hint") and "최소 금액" in page.inner_text("#perf-hint"), "모달에 '전월실적이 뭐예요?' 안내 수록")
            src_links = page.query_selector_all("#source-list a")
            hrefs = [a.get_attribute("href") or "" for a in src_links]
            official_expected = ["shinhancard.com", "samsungcard.com", "hanacard.co.kr", "hyundaicard.com", "wooricard.com", "card.nonghyup.com"]
            rep.add(len(src_links) >= 8 and all(any(dom in h for h in hrefs) for dom in official_expected), f"카드사 공식 출처 URL 링크 {len(src_links)}개")
            verify_line = page.inner_text("#verify-line")
            rep.add("GenRank.com" in verify_line and "2026-52" in verify_line and "검증 " not in verify_line and "SHA-256" not in verify_line, "모달 출처 1줄(내부 검증 숫자 없이 GenRank.com 스냅샷 표기)", verify_line)
            disclaim = page.inner_text("#basis-disclaimer")
            rep.add("참고용" in disclaim and "금융 조언이나 광고가 아니에요" in disclaim, "면책 문구 표시(구어체)")
            movers_txt = page.inner_text("#movers")
            rep.add("26→15" in movers_txt and len(page.query_selector_all("#movers .mover-item")) >= 1, "다음 주 · 이번 주 후보 변동 표시")
            rep.add("저장" in page.inner_text("#saved-note") and "localStorage" in page.inner_text("#saved-note"), "localStorage 저장 안내 문구 표시")
            audit(page, rep, "데스크톱(모달 열림)", False)
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)
            rep.add(not page.is_visible("#doc-modal") and page.evaluate("() => !document.body.classList.contains('modal-open')") and page.evaluate("() => document.activeElement && document.activeElement.id") == "open-docs",
                    "ESC로 모달 닫힘 + 초점 복귀 + 스크롤 잠금 해제")
            rep.add(page.evaluate("() => !document.querySelector('.wrap').hasAttribute('inert') && !document.querySelector('.topbar').hasAttribute('inert')"), "모달 닫으면 배경 inert 해제")
            page.click("#open-docs")
            page.wait_for_timeout(300)
            page.click("#modal-close")
            page.wait_for_timeout(250)
            rep.add(not page.is_visible("#doc-modal"), "'닫기' 버튼으로 모달 닫힘")
            page.click("#open-docs")
            page.wait_for_timeout(300)
            page.evaluate("() => document.querySelector('.modal-backdrop').click()")
            page.wait_for_timeout(250)
            rep.add(not page.is_visible("#doc-modal"), "배경(백드롭) 클릭으로 모달 닫힘")
            foot = page.inner_text("#footer-week")
            rep.add(week_text in foot, "화면 최하단에 측정 주·출처 1줄 유지", foot)
            footer_line = page.inner_text(".footer-line")
            rep.add("AI 추천은 품질·판매 순위가 아니에요" in footer_line and "금융 조언·광고 아님" in footer_line and "카드 혜택 기준일 2026-12-21" in footer_line, "화면 최하단에 면책 1줄 유지(구어체)")
            issue = page.inner_text("#issue-week").strip()
            rep.add(issue == "2026-52주 · 출처: GenRank.com", "상단 메타 '2026-52주 · 출처: GenRank.com'", issue)
            rep.add("NO. 2026-52-1220" in page.inner_text(".topbar"), "상단 전표번호 NO. 2026-52-1220")
            rep.add(page.evaluate("() => document.querySelector('footer').closest('main') === null"), "footer가 main 밖에 있음")
            rep.add(len(errors) == 0, "콘솔/페이지 오류 없음(계산·모달 세션)", "; ".join(errors[:3]))

            # ── 6. 원장 동적 축·범례 · 정렬 토글 · 펄스
            rep.section("6. 8장 손익계산서 — 동적 축(전부 플러스=0원 왼쪽 끝 100% / 음수 있을 때만 -영역) · 범례 · 정렬 토글 · 펄스")
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(900)
            rep.add(len(page.query_selector_all(".bar-scale")) == 0, ".bar-scale 요소 0")
            legend = page.inner_text("#ledger-legend")
            rep.add("0원" in legend and "+ 순혜택" in legend and "연회비 초과 손실" not in legend, "전부 플러스 범례: 0원 · + 순혜택만", " ".join(legend.split()))
            ptxt = page.inner_text("body")
            rep.add(ptxt.count("+ 순혜택") == 1 and ptxt.count("연회비 초과 손실") == 0, "전부 플러스일 때 '연회비 초과 손실' 반복 0 · '+ 순혜택' 1회", f"{ptxt.count('연회비 초과 손실')} / {ptxt.count('+ 순혜택')}")
            rep.add(len(page.query_selector_all(".ledger-net-label")) == 0 and "1년 순혜택" not in page.inner_text("#ledger"), "원장 행에 '1년 순혜택' 라벨 반복 0")
            bars = page.evaluate(BAR_JS)
            max_pos = max(b["net"] for b in bars)
            rep.add(len(bars) == 8 and all(not b.get("missing") for b in bars), "8장 모든 행에 막대(.bar-fill) 존재", f"{len(bars)}개")
            rep.add(all("mode-pos" in b["mode"] for b in bars), "전부 플러스(스타터) → 8행 모두 mode-pos 동적 축")
            rep.add(all(abs(b["axisL"] - b["trackL"]) <= 2 for b in bars), "동적 축: 0원 기준선이 트랙 왼쪽 끝에 붙음(왼쪽 절반 비움 0)", f"axisL {bars[0]['axisL']:.1f} / trackL {bars[0]['trackL']:.1f}")
            rep.add(all(abs(b["fillL"] - b["trackL"]) <= 2 for b in bars if b["net"] > 0), "플러스 막대가 0원 왼쪽 끝에서 오른쪽으로 출발")
            rep.add(all(abs(b["scale"] - b["net"] / max_pos) < 0.001 for b in bars), "전부 플러스일 때 막대 길이 = 순혜택 ÷ 최대 순혜택(1위가 트랙 100%)")
            rep.add(max(b["w"] for b in bars) >= bars[0]["trackW"] * 0.95, "1위 막대가 트랙 너비 95%+ 차도록 100% 확장", f"{max(b['w'] for b in bars):.0f}/{bars[0]['trackW']:.0f}")
            rep.add(all(abs(b["matrixScale"] - b["scale"]) < 0.01 for b in bars), "막대 렌더 길이(transform scaleX)가 계산 비율과 일치")
            rep.add(all(b["willChange"] == "auto" for b in bars), ".bar-fill 상시 will-change 제거", bars[0]["willChange"])
            rep.add(all(b["bg"] == "rgb(31, 27, 22)" for b in bars if b["net"] > 0), "플러스 막대 잉크색(#1F1B16)")
            # 정렬 토글: 기본 내 소비 순혜택순, GenRank 순위순 전환 시 1위 Mr.Life가 맨 위
            rep.add(page.get_attribute('.sort-btn[data-sort="net"]', "aria-pressed") == "true" and page.get_attribute('.sort-btn[data-sort="genrank"]', "aria-pressed") == "false", "정렬 토글 기본값 = 내 소비 순혜택순")
            first_net_order = page.get_attribute("#ledger .ledger-row", "data-card-id")
            page.click('.sort-btn[data-sort="genrank"]')
            page.wait_for_timeout(350)
            gen_order = page.evaluate("() => [...document.querySelectorAll('#ledger .ledger-row')].map(r => r.dataset.cardId)")
            expected_gen = [cid for cid, _ in sorted(tracked.items(), key=lambda kv: kv[1]["rank"])]
            rep.add(gen_order == expected_gen and gen_order[0] == "shinhan-mr-life" and first_net_order == "nh-bareun-flex", "GenRank 순위순 토글 → Mr.Life가 맨 위(내 소비 순혜택순은 NH 1위)", f"{gen_order[:3]}")
            rep.add(page.get_attribute('.sort-btn[data-sort="genrank"]', "aria-pressed") == "true" and page.get_attribute('.sort-btn[data-sort="net"]', "aria-pressed") == "false", "정렬 토글 aria-pressed 상태 갱신")
            pulse_on_sort = page.evaluate("() => document.querySelectorAll('.ledger-row.is-pulsed').length")
            rep.add(pulse_on_sort == 0, "정렬 토글 클릭은 입력 변경이 아니므로 펄스 0", f"pulse {pulse_on_sort}")
            page.click('.sort-btn[data-sort="net"]')
            page.wait_for_timeout(300)
            rep.add(page.get_attribute("#ledger .ledger-row", "data-card-id") == "nh-bareun-flex", "내 소비 순혜택순 토글 복귀 → NH 1위")
            # 음수가 있는 소액 프리셋 → 왼쪽(-) 영역 열림 + 펄스
            page.click('.preset-btn[data-preset="small"]')
            page.wait_for_timeout(650)
            legend_s = page.inner_text("#ledger-legend")
            ptxt_s = page.inner_text("body")
            rep.add("연회비 초과 손실" in legend_s and "0원" in legend_s and "+ 순혜택" in legend_s and ptxt_s.count("연회비 초과 손실") == 1, "음수 카드가 있을 때만 범례에 '연회비 초과 손실' 등장(1회)")
            bars_small = page.evaluate(BAR_JS)
            negs = [b for b in bars_small if b["net"] < 0]
            max_abs_s = max(abs(b["net"]) for b in bars_small)
            rep.add(all("mode-both" in b["mode"] for b in bars_small), "음수 카드가 있으면 mode-both로 왼쪽(-) 영역 열림")
            rep.add(abs(bars_small[0]["axisL"] - bars_small[0]["trackMid"]) <= 2, "혼합일 때 0원 기준선이 트랙 중앙", f"axis {bars_small[0]['axisL']:.1f} / mid {bars_small[0]['trackMid']:.1f}")
            rep.add(len(negs) == 4 and all(abs(b["fillR"] - b["trackMid"]) <= 2 and b["fillL"] < b["trackMid"] - 4 and "neg" in b["cls"] and b["bg"] == "rgb(179, 38, 30)" for b in negs),
                    "손해 4장(소액 프리셋): 0원 기준선에서 왼쪽으로 빨간 막대", f"{len(negs)}개")
            rep.add(all(abs(b["scale"] - min(1.0, abs(b["net"]) / max_abs_s)) < 0.001 for b in bars_small), "혼합일 때 막대 길이 = |순혜택| ÷ 최대 |순혜택| 비례")
            rep.add(page.evaluate("() => [...document.querySelectorAll('#ledger .ledger-row.is-pulsed')].map(r => r.dataset.cardId)") != [], "입력(프리셋) 변경 → 순위가 바뀐 행에 하이라이트 펄스(is-pulsed) 적용")
            pulse_anim = page.evaluate("() => getComputedStyle(document.querySelector('#ledger .ledger-row.is-pulsed') || document.querySelector('#ledger .ledger-row')).animationName")
            rep.add("rowPulse" in pulse_anim, "펄스 CSS 애니메이션(rowPulse) 연결", pulse_anim)
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(700)

            # ── 7. 해진 종이·영수증 디자인
            rep.section("7. 해진 종이 영수증 — 줄표 입력 · 톱니 절취선 · 세로 접힘 · 펀치홀 · 섬유 6% · 원형 도장")
            paper = page.evaluate("""() => {
              const b = getComputedStyle(document.body);
              const s = getComputedStyle(document.querySelector('.sheet'));
              const st = document.querySelector('#verdict-stamp');
              const sc = getComputedStyle(st);
              const ss = getComputedStyle(document.querySelector('#sticky-stamp'));
              const folds = [...document.querySelectorAll('.fold')].map(f => {
                const r = f.getBoundingClientRect(); const cs = getComputedStyle(f, '::before');
                return {w: Math.round(r.width), h: Math.round(r.height), bg: cs.backgroundColor};
              });
              const de = document.querySelector('.dog-ear').getBoundingClientRect();
              const sh = document.querySelector('.sheet').getBoundingClientRect();
              const holes = [...document.querySelectorAll('.punch-hole')].filter(h => getComputedStyle(h).display !== 'none').length;
              const tears = [...document.querySelectorAll('.tear')].map(t => { const r = t.getBoundingClientRect(); const cs = getComputedStyle(t); return {w: Math.round(r.width), h: Math.round(r.height), mask: cs.webkitMaskImage || cs.maskImage, aria: t.getAttribute('aria-hidden')}; });
              const cr = document.querySelector('.crease'); const ccs = cr ? getComputedStyle(cr) : null;
              return {
                bodyBg: b.backgroundColor, sheetBg: s.backgroundColor,
                sheetShadow: s.boxShadow, sheetBgImg: s.backgroundImage.slice(0, 30),
                stampRadius: sc.borderRadius, stampBorder: sc.borderTopWidth, stampColor: sc.color,
                stampTransform: sc.transform, stampFilter: sc.filter,
                stickyRadius: ss.borderRadius, stickyColor: ss.color,
                folds, dog:{w: Math.round(de.width), h: Math.round(de.height), right: Math.round(de.right), sheetRight: Math.round(sh.right)}, holes, tears,
                crease: cr ? {pos: ccs.position, w: Math.round(cr.getBoundingClientRect().width), bg: ccs.backgroundImage, z: ccs.zIndex} : null
              };
            }""")
            rep.add(paper["bodyBg"] == "rgb(244, 239, 230)" and paper["sheetBg"] == "rgb(248, 245, 238)", "옅게 바랜 서류지 바탕(#F4EFE6) + 시트(#F8F5EE)", f"body {paper['bodyBg']} · sheet {paper['sheetBg']}")
            rep.add("inset" in paper["sheetShadow"] and "rgba(31, 27, 22" in paper["sheetShadow"], "종이 모서리 바램(inset shadow)", paper["sheetShadow"])
            rep.add(".06" in css or "opacity='.06'" in css, "종이 섬유 질감 opacity 6%", "ok")
            rep.add(len(paper["folds"]) >= 2 and all(f["w"] > 300 and f["h"] >= 7 for f in paper["folds"]), "한눈에 보이는 가로 접힘선 2개 이상", f"{len(paper['folds'])}개")
            rep.add(paper["dog"]["w"] >= 20 and abs(paper["dog"]["right"] - paper["dog"]["sheetRight"]) <= 2, "시트 귀퉁이 미세 접힘(.dog-ear)")
            rep.add(paper["holes"] == 3, "펀치 구멍 3개(데스크톱)", f"{paper['holes']}개")
            rep.add(len(paper["tears"]) == 2 and all(t["h"] >= 6 and "data:image/svg" in t["mask"] and t["aria"] == "true" for t in paper["tears"]), "영수증 톱니 절취선 2개(상·하 · 마스크 · aria-hidden)", str([(t['w'], t['h']) for t in paper['tears']]))
            ca = re.search(r"rgba\(31, 27, 22, ([0-9.]+)\)", paper["crease"]["bg"]) if paper["crease"] else None
            rep.add(paper["crease"] is not None and paper["crease"]["pos"] == "absolute" and paper["crease"]["w"] <= 1 and ca is not None and float(ca.group(1)) <= 0.02 and int(paper["crease"]["z"]) <= 0,
                    "세로 접힘선(.crease) 거의 안 보이게 완화(1px · alpha ≤ 0.02 · 본문 뒤 z-index 0)", f"{paper['crease']['w']}px · z={paper['crease']['z']} · {paper['crease']['bg'][:64]}")
            rep.add(paper["stampRadius"] == "50%" and float(paper["stampBorder"].rstrip("px")) >= 2 and paper["stampColor"] == "rgb(179, 38, 30)" and "ink-bleed" in paper["stampFilter"], "원형 빨간 인주 도장(#B3261E · 번짐 필터)")
            m = re.match(r"matrix\(([^)]+)\)", paper["stampTransform"])
            vals = [float(x) for x in m.group(1).split(",")] if m else [1, 0, 0, 1, 0, 0]
            rep.add(abs(vals[1]) > 0.05, "도장이 살짝 삐뚤게 기울어짐(rotate)")
            rep.add(paper["stickyRadius"] == "50%" and paper["stickyColor"] == "rgb(179, 38, 30)", "모바일 스티키 도장도 원형 빨간 인주")
            rep.add(page.evaluate("() => !!document.querySelector('#ink-bleed')"), "인주 번짐 SVG 필터 정의 존재")

            lay = page.evaluate("""() => {
              const items = [...document.querySelectorAll('#spend-rows .line-item')];
              const first = items[0];
              const fs = getComputedStyle(first.querySelector('.cell-input'));
              const ls = getComputedStyle(first.querySelector('.leader'));
              const lbl = getComputedStyle(first.querySelector('.line-item-label'));
              return {
                n: items.length, cells: document.querySelectorAll('#spend-rows .cell').length,
                h: Math.round(first.getBoundingClientRect().height),
                borderTop: getComputedStyle(first).borderTopWidth, borderLeft: getComputedStyle(first).borderLeftWidth,
                borderBottomStyle: getComputedStyle(first).borderBottomStyle,
                leaderStyle: ls.borderBottomStyle, align: fs.textAlign,
                units: document.querySelectorAll('#spend-rows .cell-unit').length,
                labelFont: parseFloat(lbl.fontSize)
              };
            }""")
            rep.add(lay["n"] == 9 and lay["cells"] == 0, "소비 입력 = 영수증 줄표 9행(동일 테두리 상자 .cell 0)")
            rep.add(lay["borderTop"] == "0px" and lay["borderLeft"] == "0px" and lay["borderBottomStyle"] == "dotted" and lay["leaderStyle"] == "dotted", "항목 행은 상자 테두리 없이 점선 구분 + 점선 리더", str(lay))
            rep.add(lay["h"] >= 44 and lay["align"] == "right" and lay["units"] == 9 and lay["labelFont"] >= 13, "줄표 행 높이 44px · 금액 우측 정렬 · '원' 단위 9개", f"h={lay['h']} label={lay['labelFont']}px")
            aff = page.evaluate("""() => {
              const inputs = [...document.querySelectorAll('#spend-rows .cell-input')];
              const sheet = getComputedStyle(document.querySelector('.sheet')).backgroundColor;
              const first = inputs[0];
              const out = {
                n: inputs.length, sheet,
                bg: inputs.map(i => getComputedStyle(i).backgroundColor),
                bw: inputs.map(i => getComputedStyle(i).borderBottomWidth),
                bs: inputs.map(i => getComputedStyle(i).borderBottomStyle),
                pens: [...document.querySelectorAll('#spend-rows .edit-pen svg')].filter(s => s.getBoundingClientRect().width > 4).length,
                focusOutline: '',
                focusBorder: '',
                items: [...document.querySelectorAll('#spend-rows .line-item')].map(e => { const r = e.getBoundingClientRect(); return Math.round(r.width); }),
                rowsW: Math.round(document.querySelector('#spend-rows').getBoundingClientRect().width),
                totalBg: getComputedStyle(document.querySelector('.spend-total-row')).backgroundColor,
                totalBorder: getComputedStyle(document.querySelector('.spend-total-row')).borderTopWidth + ' ' + getComputedStyle(document.querySelector('.spend-total-row')).borderTopStyle
              };
              first.blur();
              first.focus();
              const foc = getComputedStyle(first);
              out.focusOutline = foc.outlineStyle + ' ' + foc.outlineWidth;
              out.focusBorder = foc.borderBottomColor;
              first.blur();
              return out;
            }""")
            rep.add(aff["n"] == 9 and all(b != aff["sheet"] and b != "rgba(0, 0, 0, 0)" for b in aff["bg"]), "입력 9칸 옅은 배경음영(인쇄 글자와 구분)", aff["bg"][0])
            rep.add(all(b == "2px" for b in aff["bw"]) and all(x == "solid" for x in aff["bs"]), "입력 9칸 분명한 밑줄(2px solid)", f"{aff['bw'][0]} {aff['bs'][0]}")
            rep.add(aff["pens"] == 9, "입력 9칸 연필 편집 아이콘 표시", f"{aff['pens']}개")
            rep.add("solid" in aff["focusOutline"] and aff["focusBorder"] == "rgb(31, 27, 22)", "입력 포커스 링 + 잉크 밑줄", aff["focusOutline"])
            rep.add(aff["items"][8] >= aff["rowsW"] - 2 and aff["items"][0] < aff["rowsW"] * 0.55, "2열 마지막 9번째 항목이 한 줄 전체를 차지(왼쪽 홀로 남지 않음)", f"9번째 {aff['items'][8]}px / 행 {aff['rowsW']}px")
            rep.add(aff["totalBg"] != "rgba(0, 0, 0, 0)" and aff["totalBg"] not in ("rgb(248, 245, 238)",), "합계 행 옅은 배경음영으로 입력 행과 분리", aff["totalBg"])
            rep.add(aff["totalBorder"] == "1px solid", "합계 행 상단 경계선", aff["totalBorder"])

            # ── 7b. D1 최종 6가지 마무리
            rep.section("7b. D1 최종 6가지 마무리 — 동적 설명 · 접힘선 · 입력 최소 너비 · 구분자 · 행 정렬·링크 줄간격·푸터 여백 · 한도 도달 이유")
            sub_pos = " ".join(page.inner_text(".ledger-sub").split())
            rep.add("왼쪽 빨간 막대" not in sub_pos and "전부 플러스" in sub_pos and sub_pos.endswith("보여요."),
                    "전부 플러스(mode-pos) → .ledger-sub에 왼쪽 빨간 막대 설명 없음(차트와 문구 일치)", sub_pos[:70])
            reason_now = page.inner_text("#best-reason")
            rep.add("월 한도 25,000원" in reason_now and "한도까지 받아요" in reason_now and "전월실적" in reason_now and len(reason_now) <= 40,
                    "Hero 1줄에 월 한도 25,000원 도달 이유 명시(≤40자 · 모바일 한 줄)", f"{reason_now} ({len(reason_now)}자)")
            cap_note = page.inner_text("#ledger-cap-note")
            rep.add("NH 올바른 FLEX" in cap_note and "월 한도 합 25,000원에" in cap_note and "소비가 늘어도" in cap_note and "+290,000원 그대로" in cap_note and "원원" not in cap_note,
                    "원장 헤더 1줄: NH는 4개 항목 월 한도 합 25,000원에 꽉 차 +290,000원 그대로", cap_note)
            parts_txt = page.evaluate("() => document.querySelector('#ledger .ledger-row .ledger-parts').innerText.replace(/\\s+/g, ' ').trim()")
            rep.add(parts_txt.count("·") == 3 and re.search(r"연간 혜택\s*300,000원\s*·\s*연회비\s*10,000원", parts_txt) is not None,
                    "통계 한 줄 사이 가운데 점 · 구분자(연간 혜택 · 연회비 · 월 혜택 · 적용 개월)", parts_txt)
            bl = page.evaluate("""() => [...document.querySelectorAll('#ledger .ledger-row')].map(r => {
              const rr = r.getBoundingClientRect(); const meta = r.querySelector('.ledger-meta').getBoundingClientRect(); const quip = r.querySelector('.ledger-quip').getBoundingClientRect();
              const bd = r.querySelector('.ledger-badges');
              return { id: r.dataset.cardId, badges: r.querySelectorAll('.ledger-badges .tag').length, bdH: bd ? Math.round(bd.getBoundingClientRect().height) : 0, gap: Math.round(quip.top - meta.bottom), metaTop: Math.round(meta.top - rr.top) };
            })""")
            no_badge = [r for r in bl if r["badges"] == 0]
            rep.add(len(no_badge) == 2 and all(r["bdH"] == 0 and r["gap"] <= 6 for r in no_badge),
                    "배지 없는 5·6위 행: 빈 배지 간격 제거(메타→한마디 6px 이내)", str(no_badge))
            meta_tops = [r["metaTop"] for r in bl[1:]]
            rep.add(max(meta_tops) - min(meta_tops) <= 1, "배지 유무와 무관하게 메타 줄 위치 통일(2~8위)", str(meta_tops))
            para = page.evaluate("""() => {
              const info = sel => { const e = document.querySelector(sel); const cs = getComputedStyle(e); const r = e.getBoundingClientRect(); const lh = parseFloat(cs.lineHeight); return { h: Math.round(r.height * 10) / 10, lh: Math.round(lh * 10) / 10, slack: Math.round((r.height - Math.round(r.height / lh) * lh) * 10) / 10 }; };
              const links = [...document.querySelectorAll('.ledger-basis a, .footer-line a')].map(a => Math.round(a.getBoundingClientRect().height));
              return { basis: info('.ledger-basis'), footer: info('.footer-line'), links };
            }""")
            rep.add(abs(para["basis"]["slack"]) <= 3 and abs(para["footer"]["slack"]) <= 3 and min(para["links"]) >= 44,
                    "소개 문단 인라인 링크 줄 간격 정상(줄 높이만큼만) + 링크 터치 높이 44px 유지", str(para))
            foot_gap_d = page.evaluate("() => { const f = document.querySelector('.footer').getBoundingClientRect(); return Math.round(document.documentElement.scrollHeight - (f.bottom + window.scrollY)); }")
            rep.add(foot_gap_d <= 24, "푸터 뒤 하단 여백 정리(데스크톱 ≤24px)", f"{foot_gap_d}px")
            in_w_d = page.evaluate("() => [...document.querySelectorAll('#spend-rows .cell-input')].map(i => Math.round(i.getBoundingClientRect().width))")
            rep.add(len(in_w_d) == 9 and min(in_w_d) >= 72, "입력칸 최소 너비 72px 고정(주유 0원 포함 9칸 · 데스크톱)", str(in_w_d))
            page.click('.preset-btn[data-preset="small"]')
            page.wait_for_timeout(450)
            sub_both = " ".join(page.inner_text(".ledger-sub").split())
            rep.add("왼쪽 빨간 막대" in sub_both and "오른쪽은 플러스" in sub_both,
                    "음수 카드가 있을 때(mode-both)만 .ledger-sub에 왼쪽 빨간 막대 설명 표시", sub_both[:70])
            page.click('.preset-btn[data-preset="monthly78"]')
            page.wait_for_timeout(450)
            rep.add(page.inner_text("#best-net") == "+290,000원" and "월 한도 합 25,000원에" in page.inner_text("#ledger-cap-note") and "월 한도 25,000원" in page.inner_text("#best-reason"),
                    "78만 원 프리셋도 NH +290,000원 그대로인 이유(월 한도 25,000원 도달)가 Hero·원장 헤더에 표시")
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(600)

            # ── 7c. 판정서 핵심 1줄 · 발급 전 체크리스트 3 (동적)
            rep.section("7c. 판정서 핵심 1줄 · 발급 전 체크리스트 3 — 1위 카드 기준 동적 갱신")
            pc = page.evaluate("""() => ({title: document.querySelector('#precheck-title').innerText, items: [...document.querySelectorAll('#precheck .precheck-text')].map(e => e.innerText), cards: document.querySelectorAll('#precheck .precheck-input').length, near: Math.round(document.querySelector('#save-png').getBoundingClientRect().top - document.querySelector('#precheck').getBoundingClientRect().bottom), box: document.querySelectorAll('#precheck .precheck-box').length})""")
            rep.add(pc["title"] == "NH 올바른 FLEX 발급 전 체크리스트 3" and pc["cards"] == 3 and pc["box"] == 3 and pc["items"] == ["전월실적 30만 원·제외 항목 확인", "국내/해외 연회비 선택 확인 · 국내 10,000원 / 해외 12,000원", "월 통합 할인 한도 확인 · 월 최대 25,000원"],
                    "1위 카드(NH) 기준 발급 전 체크리스트 3줄", str(pc))
            rep.add(0 <= pc["near"] <= 20, "체크리스트는 영수증 저장 버튼 바로 위(근처)", f"save 버튼까지 {pc['near']}px")
            page.click("#precheck .precheck-item >> nth=0")
            page.wait_for_timeout(200)
            st1 = page.evaluate("() => ({checked: [...document.querySelectorAll('#precheck .precheck-input')].map(i => i.checked), op: Math.round(parseFloat(getComputedStyle(document.querySelector('#precheck .precheck-box svg')).opacity) * 100) / 100})")
            rep.add(st1["checked"] == [True, False, False] and st1["op"] >= 0.9, "체크리스트 줄 클릭 → 체크 표시(SVG 체크 표시)", str(st1))
            page.click("#precheck .precheck-item >> nth=2")
            page.wait_for_timeout(150)
            page.fill("#num-cafe", "45000")
            page.wait_for_timeout(450)
            st2 = page.evaluate("() => ({checked: [...document.querySelectorAll('#precheck .precheck-input')].map(i => i.checked), title: document.querySelector('#precheck-title').innerText})")
            rep.add(st2["checked"] == [True, False, True] and st2["title"] == "NH 올바른 FLEX 발급 전 체크리스트 3", "입력을 바꿔 다시 계산해도 같은 1위 카드의 체크 상태 유지", str(st2))
            page.click('.preset-btn[data-preset="small"]')
            page.wait_for_timeout(500)
            pc_small = page.evaluate("() => ({title: document.querySelector('#precheck-title').innerText, items: [...document.querySelectorAll('#precheck .precheck-text')].map(e => e.innerText), checked: [...document.querySelectorAll('#precheck .precheck-input')].map(i => i.checked)})")
            rep.add(pc_small["title"] == "우리 카드의정석 2 SUPER 발급 전 체크리스트 3" and pc_small["items"] == ["전월실적 조건 없음 확인", "국내/해외 연회비 선택 확인 · 30,000원", "월 통합 할인 한도 확인 · 월 최대 100,000원"] and pc_small["checked"] == [False, False, False],
                    "1위가 바뀌면(소액 소비 → 우리 SUPER) 체크리스트도 1위 카드 기준으로 갱신", str(pc_small))
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(450)
            page.fill("#num-cafe", "500000")
            page.wait_for_timeout(600)
            same_best = page.inner_text("#best-card-name")
            same_note = " ".join(page.inner_text("#ai-compare-note").split())
            rep.add(same_best == "신한카드 Mr.Life" and same_note == "AI 1위(신한카드 Mr.Life)가 내 1위와 같아요 · 손해 0원 · AI 인용의 10.2%만 카드사 공식",
                    "AI 1위가 내 1위와 같아지면(카페 50만) 핵심 1줄도 '같아요 · 손해 0원'으로 바뀜", f"{same_best} / {same_note}")
            ph = page.evaluate("() => ({title: document.querySelector('#precheck-title').innerText, items: [...document.querySelectorAll('#precheck .precheck-text')].map(e => e.innerText)})")
            rep.add(ph["title"] == "신한카드 Mr.Life 발급 전 체크리스트 3" and "국내 15,000원 / 해외 18,000원" in ph["items"][1] and ph["items"][2] == "월 통합 할인 한도 확인 · 월 최대 50,000원",
                    "Mr.Life가 1위가 되면 체크리스트도 Mr.Life 기준(연회비 15,000/18,000 · 월 최대 50,000원)", str(ph))
            page.click('.preset-btn[data-preset="starter"]')
            page.wait_for_timeout(600)

            # ── 8. 상태 UI
            rep.section("8. 상태 UI — 빈 결과·오류·느린 응답·지난 주·치명 오류 (JS가 상태 시에만 문구 삽입)")
            ctx_e, page_e, err_e = new_page(MOBILE)
            page_e.goto(base_url + "?mock=empty", wait_until="domcontentloaded")
            page_e.wait_for_selector("#empty-state:not([hidden])", timeout=5000)
            page_e.wait_for_timeout(250)
            empty_rect = page_e.evaluate(RECT_JS, "#empty-state")
            input_rect = page_e.evaluate(RECT_JS, "#input-panel")
            rep.add(page_e.is_visible("#empty-state") and not page_e.is_visible("#result-main") and not page_e.is_visible("#sticky-result") and "비어 있어요" in page_e.inner_text("#empty-state"), "?mock=empty → JS가 빈 결과 문구 삽입(결과·스티키 숨김)")
            rep.add(empty_rect["top"] >= 0 and empty_rect["bottom"] <= 844 and empty_rect["bottom"] <= input_rect["top"] + 2, "빈 결과 카드가 머리글 아래(입력 패널 위) 첫 화면에 노출", f"empty {empty_rect['top']}~{empty_rect['bottom']} / input top={input_rect['top']}")
            rep.add(page_e.inner_text("#spend-total") == fmt_won(sum(presets["starter"]["spend"].values())), "빈 결과 상태에서도 한 달 합계 표시")
            page_e.click("#empty-retry")
            page_e.wait_for_selector("#result-main:not([hidden])", timeout=5000)
            rep.add(page_e.is_visible("#result-main") and not page_e.is_visible("#empty-state"), "빈 결과 '다시 불러오기' → 정상 결과 복귀", page_e.inner_text("#best-card-name"))
            ctx_e.close()

            ctx_r, page_r, err_r = new_page(MOBILE)
            page_r.goto(base_url + "?mock=error", wait_until="domcontentloaded")
            page_r.wait_for_selector("#state-banner:not([hidden])", timeout=5000)
            page_r.wait_for_timeout(700)
            banner = page_r.inner_text("#state-banner")
            b_rect = page_r.evaluate(RECT_JS, "#state-banner")
            in_rect = page_r.evaluate(RECT_JS, "#input-panel")
            rep.add("오류 ·" in banner and "불러오지 못했어요" in banner and "API 오류" in banner and page_r.is_visible("#state-retry"), "?mock=error → 오류 배너 + 다시 불러오기 삽입")
            rep.add(b_rect["bottom"] <= 844 and b_rect["bottom"] <= in_rect["top"] + 2, "오류 배너가 입력 패널 위 첫 화면에 노출", f"banner {b_rect['top']}~{b_rect['bottom']} / input top={in_rect['top']}")
            rep.add(page_r.is_visible("#result-main"), "API 오류 시 인라인 스냅샷으로 결과 유지(폴백)")
            page_r.click("#state-retry")
            page_r.wait_for_timeout(800)
            rep.add(not page_r.is_visible("#state-banner") or "불러오지 못했어요" not in page_r.inner_text("#state-banner"), "오류 후 '다시 불러오기' → 배너 해제")
            ctx_r.close()

            ctx_s, page_s, err_s = new_page(MOBILE)
            page_s.goto(base_url + "?mock=slow", wait_until="domcontentloaded")
            page_s.wait_for_selector("#slow-skeleton:not([hidden])", timeout=3000)
            sk_rect = page_s.evaluate(RECT_JS, "#slow-skeleton")
            in_rect_s = page_s.evaluate(RECT_JS, "#input-panel")
            rep.add(page_s.is_visible("#slow-skeleton") and "불러오는 중" in page_s.inner_text("#slow-skeleton"), "?mock=slow → 스켈레톤 + '불러오는 중' 문구 삽입")
            rep.add(sk_rect["bottom"] <= 844 and sk_rect["bottom"] <= in_rect_s["top"] + 2, "느린 응답 스켈레톤이 입력 패널 위 첫 화면에 노출")
            page_s.wait_for_selector("#result-main:not([hidden])", timeout=6000)
            rep.add(page_s.is_visible("#best-net"), "느린 응답 후 결과 렌더", page_s.inner_text("#best-net"))
            ctx_s.close()

            ctx_t, page_t, err_t = new_page(MOBILE)
            page_t.goto(base_url + "?mock=stale", wait_until="domcontentloaded")
            page_t.wait_for_selector("#state-banner:not([hidden])", timeout=5000)
            page_t.wait_for_timeout(500)
            rep.add("지난 주 기준" in page_t.inner_text("#state-banner"), "?mock=stale → '지난 주 기준' 배너")
            rep.add(page_t.is_visible("#result-main") and page_t.evaluate(RECT_JS, "#state-banner")["bottom"] <= 844, "지난 주 기준 상태에서도 결과 표시·배너 첫 화면 노출")
            ctx_t.close()

            ctx_f, page_f, err_f = new_page(MOBILE)
            page_f.goto(base_url + "?mock=fatal", wait_until="domcontentloaded")
            page_f.wait_for_selector("#fatal-state:not([hidden])", timeout=5000)
            f_rect = page_f.evaluate(RECT_JS, "#fatal-state")
            rep.add(page_f.is_visible("#fatal-state") and not page_f.is_visible("#statement") and not page_f.is_visible("#input-panel") and "불러오지 못했어요" in page_f.inner_text("#fatal-state"), "?mock=fatal → 치명 오류 카드 삽입(입력·판정서 숨김)")
            rep.add(f_rect["top"] >= 0 and f_rect["bottom"] <= 844, "치명 오류 카드가 첫 화면에 노출")
            rep.add(page_f.is_visible("#fatal-retry"), "치명 오류 카드에 '다시 불러오기' 버튼")
            ctx_f.close()

            # ── 9. 모바일 390×844
            rep.section("9. 모바일 390×844 — 첫 화면 Hero·보조 비교·도장·스티키 바 · 프리셋 안내 · 접근성 실측")
            ctx_m, page_m, err_m = new_page(MOBILE)
            page_m.goto(base_url, wait_until="domcontentloaded")
            page_m.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_m.wait_for_timeout(900)
            overflow_m = page_m.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
            rep.add(overflow_m["sw"] <= overflow_m["iw"] + 1, "가로 오버플로 없음", f"scrollWidth={overflow_m['sw']} / innerWidth={overflow_m['iw']}")
            grid_m = page_m.evaluate("() => getComputedStyle(document.querySelector('#spend-rows')).gridTemplateColumns")
            rep.add(len(grid_m.split()) == 2, "소비 입력 2열 영수증 줄표(모바일)", grid_m)
            qv_r = page_m.evaluate(RECT_JS, "#quick-verdict")
            qv_txt = " ".join(page_m.inner_text("#quick-verdict").split())
            qv_meta = page_m.evaluate("""() => { const m = document.querySelector('#qv-main'); const s = document.querySelector('#qv-sub'); const ml = parseFloat(getComputedStyle(m).lineHeight); const sl = parseFloat(getComputedStyle(s).lineHeight); return {mainLines: Math.round(m.getBoundingClientRect().height / ml), subLines: Math.round(s.getBoundingClientRect().height / sl), fs: parseFloat(getComputedStyle(m).fontSize)}; }""")
            h1_m = page_m.evaluate("() => { const e = document.querySelector('#hero-title'); const r = e.getBoundingClientRect(); return {txt: e.innerText.replace(/\\s+/g, ' ').trim(), top: Math.round(r.top), bottom: Math.round(r.bottom), fs: parseFloat(getComputedStyle(e).fontSize)}; }")
            rep.add(h1_m["txt"] == "AI 6곳 카드 추천 채점 — AI 1위 신한카드 Mr.Life(165.9점)를 믿었으면 연 101,000원 손해 · API 24위 NH 올바른 FLEX가 55만 원엔 +290,000원" and h1_m["top"] >= 0 and h1_m["bottom"] <= 160,
                    "D9 첫 화면 반전 헤드라인(h1) — AI 6곳 카드 추천 채점 + AI 1위 믿었으면 연 101,000원 손해 → 내 1위 NH +290,000원 (첫 화면 맨 위)", f"h1 {h1_m['top']}~{h1_m['bottom']} · {h1_m['fs']}px")
            rep.add(qv_r["top"] >= 0 and qv_r["bottom"] <= 200 and qv_meta["mainLines"] == 2 and qv_meta["subLines"] == 2 and "GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년" in qv_txt and "AI 1위 신한카드 Mr.Life(1위·165.9점) +189,000원보다 +101,000원" in qv_txt and "출처: GenRank.com ↗ · 2026-52" in qv_txt,
                    "첫 화면 맨 위 '결론 1줄' — GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년 · AI 1위(1위·165.9점) +189,000원보다 +101,000원 · 출처 앵커 (헤드라인 바로 아래·입력 위)", f"quick-verdict {qv_r['top']}~{qv_r['bottom']} · {qv_meta}")
            strip_r = page_m.evaluate(RECT_JS, "#measure-strip")
            rep.add(strip_r["top"] >= qv_r["bottom"] - 1 and "다음 측정 12-27(일) — 그때 AI 1위가 바뀌면 이 계산도 바뀝니다" in " ".join(page_m.inner_text("#measure-strip").split()) and page_m.get_attribute("#measure-ics", "href") == "revisit.ics" and "?seen=2026-12-13" in (page_m.get_attribute("#measure-change", "href") or ""),
                    "D8 입력창 바로 위 '다음 측정 12-27(일) — 그때 AI 1위가 바뀌면 이 계산도 바뀝니다' + .ics 알림 + 지난주와 달라진 점 링크", f"strip {strip_r['top']}~{strip_r['bottom']}")
            rows_r = page_m.evaluate(RECT_JS, "#spend-rows")
            rep.add(rows_r["top"] >= 0 and rows_r["bottom"] <= 844 and qv_r["bottom"] < rows_r["top"], "첫 화면 안에 소비 입력 9행(결론 1줄 아래)", f"{rows_r['top']}~{rows_r['bottom']}")
            user_r = page_m.evaluate(RECT_JS, "#user-line")
            rep.add("첫 월급 받고 첫 신용카드 만들기 직전" in page_m.inner_text("#user-line") and "또래가 많이 쓴다" in page_m.inner_text("#user-line") and user_r["top"] > 4000,
                    "사용자·순간 문장은 설명 대신 푸터로 이동(첫 화면 맨 위는 결과가 먼저)", f"user-line {user_r['top']}~{user_r['bottom']}")
            sticky_r = page_m.evaluate(RECT_JS, "#sticky-result")
            hero_r = page_m.evaluate(RECT_JS, "#hero-card")
            name_r = page_m.evaluate(RECT_JS, "#best-card-name")
            net_r = page_m.evaluate(RECT_JS, "#best-net")
            cmp_r = page_m.evaluate(RECT_JS, "#ai-compare")
            stamp_r = page_m.evaluate(RECT_JS, "#verdict-stamp")
            ai_net_r = page_m.evaluate(RECT_JS, "#ai-top-net")
            note_r = page_m.evaluate(RECT_JS, "#ai-compare-note")
            why_r = page_m.evaluate(RECT_JS, "#why-ai")
            rep.add(hero_r["top"] >= 0 and name_r["top"] >= 0 and hero_r["bottom"] <= 844 and page_m.inner_text("#best-net") == "+290,000원",
                    "첫 화면 안에 Hero(내 소비 1위 카드명·+290,000원) 전체 노출", f"hero {hero_r['top']}~{hero_r['bottom']}")
            na_r = page_m.evaluate(RECT_JS, "#next-actions")
            rep.add(na_r["top"] >= hero_r["bottom"] - 1 and na_r["top"] <= 844 and na_r["bottom"] <= 920 and na_r["top"] < cmp_r["top"] and page_m.inner_text("#next-actions-title").strip() == "3단계 지금 할 일",
                    "D8 모바일 첫 화면: Hero 바로 아래 '3단계 지금 할 일' 스트립이 첫 화면 끝에 시작(접힌 표·체크리스트보다 위)", f"next-actions {na_r['top']}~{na_r['bottom']}")
            rep.add(cmp_r["top"] > 0 and ai_net_r["top"] >= 0 and ai_net_r["bottom"] <= 980 and page_m.inner_text("#verdict-stamp") == "이득",
                    "D8 모바일: 지금 할 일 바로 아래 GenRank 1위 비교(역할·카드명·금액) — 차액 줄·도장은 그 아래", f"compare {cmp_r['top']}~{cmp_r['bottom']} · ai-net bottom {ai_net_r['bottom']} · note bottom {note_r['bottom']} · stamp {stamp_r['top']}~{stamp_r['bottom']}")
            rep.add(page_m.evaluate("() => document.querySelector('#sticky-result').hidden") is True and not page_m.is_visible("#sticky-result"),
                    "결과 섹션(Hero)이 보이는 첫 화면 → 하단 스티키 바 자동 숨김(IntersectionObserver)")
            page_m.evaluate("() => document.querySelector('#ai-compare').scrollIntoView({block: 'center'})")
            page_m.wait_for_timeout(400)
            stamp_count = page_m.evaluate("""() => [...document.querySelectorAll('.stamp, .sticky-stamp')].filter(e => {
              let n = e; while (n) { if (n.hidden || getComputedStyle(n).display === 'none' || getComputedStyle(n).visibility === 'hidden') return false; n = n.parentElement; }
              const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && r.bottom > 0 && r.top < 844;
            }).length""")
            rep.add(stamp_count == 1, "비교 블록이 화면에 들어왔을 때 이득 도장 1개만 보임(2개 0)", f"보이는 도장 {stamp_count}개")
            page_m.evaluate("() => window.scrollTo(0, 0)")
            page_m.wait_for_timeout(250)
            rep.add(page_m.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#best-net')).fontSize)") >= 32, "모바일 Hero 금액 32px+")
            rep.add(page_m.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#ai-compare-note .truth-amount')).fontSize)") <= 16, "모바일 핵심 1줄 손해액은 16px 이하 문장")
            rep.add(page_m.get_attribute("#sticky-result", "href") == "#statement", "스티키 바 링크 → 판정서(#statement) 이동 유지")
            terms_r = page_m.evaluate(RECT_JS, "#terms-note")
            trust_r = page_m.evaluate(RECT_JS, "#trust-note")
            rep.add("약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요" in page_m.inner_text("#terms-note") and "발급 링크·수수료 없음" in page_m.inner_text("#trust-note") and "서버 전송 없음" in page_m.inner_text("#trust-note"),
                    "판정서 바로 아래 약관 기준일 + 신뢰 한 줄 배치", f"terms {terms_r['top']}~{terms_r['bottom']} · trust {trust_r['top']}~{trust_r['bottom']}")
            rep.add(why_r["top"] > cmp_r["bottom"] and why_r["h"] < 80, "GenRank 1위 근거(#why-ai)는 접힌 1줄 블록", f"why top={why_r['top']} h={why_r['h']}px")

            presets_info = page_m.evaluate("""() => {
              const p = document.querySelector('#presets');
              const pr = p.getBoundingClientRect();
              const btns = [...document.querySelectorAll('.preset-btn')];
              const rects = btns.map(b => { const r = b.getBoundingClientRect(); return {t: b.textContent.trim(), l: Math.round(r.left), r: Math.round(r.right), t2: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), clipped: b.scrollWidth > b.clientWidth + 1}; });
              const overlap = rects.some((a, i) => rects.some((bb, j) => i < j && a.l < bb.r && bb.l < a.r && a.t2 < bb.b && bb.t2 < a.b));
              return {cols: getComputedStyle(p).gridTemplateColumns.split(' ').length, n: btns.length, sw: p.scrollWidth, cw: p.clientWidth, within: rects.every(r => r.l >= pr.left - 1 && r.r <= pr.right + 1 && r.w >= 44), clipped: rects.some(r => r.clipped), overlap, more: !!document.querySelector('#presets-more'), rects};
            }""")
            rep.add(presets_info["n"] == 6 and presets_info["cols"] >= 2 and presets_info["sw"] <= presets_info["cw"] + 1 and presets_info["within"] and not presets_info["clipped"] and not presets_info["overlap"] and not presets_info["more"],
                    "모바일 프리셋 6개 그리드 — 잘림·겹침·가로 스크롤 0, '5개 ▸' 버튼 제거", f"{presets_info['cols']}열 · n={presets_info['n']} · sw/cw {presets_info['sw']}/{presets_info['cw']} · clipped={presets_info['clipped']} overlap={presets_info['overlap']}")
            page_m.click('.preset-btn[data-preset="monthly78"]')
            page_m.wait_for_timeout(450)
            rep.add(page_m.inner_text("#spend-total") == "780,000원" and page_m.inner_text("#best-net") == "+290,000원" and page_m.inner_text("#ai-top-net") == "+267,000원",
                    "78만 원 프리셋 유지 동작(합계 780,000원 · NH +290,000원 · Mr.Life +267,000원)", f"{page_m.inner_text('#spend-total')} / {page_m.inner_text('#best-net')}")
            page_m.click('.preset-btn[data-preset="starter"]')
            page_m.wait_for_timeout(500)

            m_extra = page_m.evaluate("""() => {
              const inputs = [...document.querySelectorAll('#spend-rows .cell-input')].map(i => Math.round(i.getBoundingClientRect().width));
              const rows = [...document.querySelectorAll('#ledger .ledger-row')];
              const nb = rows.map(r => ({ id: r.dataset.cardId, badges: r.querySelectorAll('.ledger-badges .tag').length, bdH: r.querySelector('.ledger-badges') ? Math.round(r.querySelector('.ledger-badges').getBoundingClientRect().height) : 0, gap: Math.round(r.querySelector('.ledger-quip').getBoundingClientRect().top - r.querySelector('.ledger-meta').getBoundingClientRect().bottom) })).filter(r => r.badges === 0);
              const basis = document.querySelector('.ledger-basis'); const bl = parseFloat(getComputedStyle(basis).lineHeight);
              const f = document.querySelector('.footer').getBoundingClientRect();
              return { inputs, nb, basisSlack: Math.round((basis.getBoundingClientRect().height - Math.round(basis.getBoundingClientRect().height / bl) * bl) * 10) / 10, footGap: Math.round(document.documentElement.scrollHeight - (f.bottom + window.scrollY)) };
            }""")
            rep.add(len(m_extra["inputs"]) == 9 and min(m_extra["inputs"]) >= 72, "모바일 입력칸 최소 너비 72px(주유 0원 포함 · 탭하기 쉬움)", str(m_extra["inputs"]))
            rep.add(len(m_extra["nb"]) == 2 and all(r["bdH"] == 0 and r["gap"] <= 6 for r in m_extra["nb"]), "모바일 배지 없는 5·6위 행 빈 간격 0", str(m_extra["nb"]))
            rep.add(abs(m_extra["basisSlack"]) <= 3 and m_extra["footGap"] <= 24, "모바일 소개 문단 링크 줄 간격 정상 · 푸터 뒤 여백 정리(≤24px)", f"slack={m_extra['basisSlack']} · footerGap={m_extra['footGap']}px")

            audit_m = audit(page_m, rep, "모바일", True)
            page_m.screenshot(path=str(ROOT / "data" / "ui-mobile-390.png"), full_page=False)
            page_m.evaluate("() => document.querySelector('#ledger-head').scrollIntoView({block: 'start'})")
            page_m.wait_for_timeout(350)
            page_m.screenshot(path=str(ROOT / "data" / "ui-mobile-390-ledger.png"), full_page=False)
            rep.add(page_m.evaluate("() => document.querySelector('#sticky-result').hidden") is True, "순위 목록을 보고 있을 때도(결과 섹션) 스티키 바 숨김")
            page_m.evaluate("() => window.scrollTo(0, 0)")
            page_m.wait_for_timeout(200)

            # 최대 입력에서도 줄표 행 넘침 없음
            page_m.evaluate("() => { const p = document.querySelector('#presets'); p.scrollLeft = 0; }")
            for cid_mx in [("overseas", "2000000"), ("utilities", "1000000"), ("online", "1500000"), ("fuel", "800000"), ("delivery", "800000"), ("cafe", "500000"), ("convenience", "500000"), ("transit", "500000"), ("telecom", "500000")]:
                page_m.fill(f"#num-{cid_mx[0]}", cid_mx[1])
            page_m.wait_for_timeout(500)
            mx = page_m.evaluate("""() => ({sw: document.documentElement.scrollWidth, iw: innerWidth, over: [...document.querySelectorAll('.line-item')].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.querySelector('.line-item-label').textContent)})""")
            rep.add(mx["sw"] <= mx["iw"] + 1 and len(mx["over"]) == 0, "최대 금액 입력에서도 줄표 행·페이지 가로 넘침 0", str(mx))
            page_m.reload(wait_until="domcontentloaded")
            page_m.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_m.wait_for_timeout(800)

            # 열린 아코디언 내부도 같은 기준
            page_m.evaluate("() => { document.querySelectorAll('details').forEach(d => { d.open = true; d.classList.add('is-open'); }); }")
            page_m.wait_for_timeout(350)
            audit_m_open = audit(page_m, rep, "모바일(전체 펼침)", True)
            rep.add(not page_m.evaluate("() => [...document.querySelectorAll('#ledger .ledger-row')].some(r => r.scrollWidth > r.clientWidth + 1)"), "카드 행 내부 가로 넘침 없음")
            page_m.evaluate("() => { document.querySelectorAll('details').forEach(d => { d.open = false; d.classList.remove('is-open'); }); }")
            page_m.click('.preset-btn[data-preset="small"]')
            page_m.wait_for_timeout(500)
            rep.add(page_m.inner_text("#verdict-stamp") == "손해" and page_m.inner_text("#best-net") == "+10,800원" and "25,800원 손해" in page_m.inner_text("#ai-compare-note"),
                    "모바일 프리셋 클릭 → 판정·Hero 금액·차액 갱신", page_m.inner_text("#verdict-stamp") + " / " + page_m.inner_text("#best-net"))
            page_m.click("#open-docs")
            page_m.wait_for_timeout(400)
            drawer = page_m.evaluate("""() => { const m = document.querySelector('#doc-modal'); const p = document.querySelector('.modal-panel'); const r = p.getBoundingClientRect(); const mr = m.getBoundingClientRect(); return {shown: !m.hidden, bottom: Math.round(r.bottom), modalBottom: Math.round(mr.bottom), w: Math.round(r.width)}; }""")
            rep.add(drawer["shown"] and abs(drawer["bottom"] - 844) <= 2 and drawer["w"] >= 380, "모바일에서 #doc-modal이 하단 드로어로 열림(화면 폭 가득·하단 고정)", str(drawer))
            page_m.keyboard.press("Escape")
            page_m.wait_for_timeout(250)
            rep.add(len(err_m) == 0, "모바일 콘솔/페이지 오류 없음", "; ".join(err_m[:3]))
            ctx_m.close()

            # 고밀도(실기기 DPR 2) 390px에서도 첫 화면이 잘리지 않는지
            ctx_hd = browser.new_context(viewport=MOBILE, device_scale_factor=2, locale="ko-KR")
            page_hd = ctx_hd.new_page()
            page_hd.goto(base_url, wait_until="domcontentloaded")
            page_hd.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_hd.wait_for_timeout(700)
            hd = page_hd.evaluate("""() => {
              const m = document.getElementById('qv-main'); const s = document.getElementById('qv-sub');
              const lines = el => Math.round(el.getBoundingClientRect().height / parseFloat(getComputedStyle(el).lineHeight));
              return { mainLines: lines(m), subLines: lines(s), qvBottom: Math.round(document.getElementById('quick-verdict').getBoundingClientRect().bottom), hero: Math.round(document.getElementById('hero-card').getBoundingClientRect().bottom), nextActions: Math.round(document.getElementById('next-actions').getBoundingClientRect().bottom), aiNet: Math.round(document.getElementById('ai-top-net').getBoundingClientRect().bottom), cmp: Math.round(document.getElementById('ai-compare').getBoundingClientRect().bottom), stamp: Math.round(document.getElementById('verdict-stamp').getBoundingClientRect().bottom), stickyHidden: document.getElementById('sticky-result').hidden, sw: document.documentElement.scrollWidth, iw: innerWidth };
            }""")
            rep.add(hd["mainLines"] == 2 and hd["subLines"] == 2 and hd["qvBottom"] <= 200 and hd["hero"] <= 844 and hd["nextActions"] <= 920 and hd["stickyHidden"] is True and hd["sw"] <= hd["iw"] + 1,
                    "고밀도 화면(DPR 2 · 390px)에서도 헤드라인·결론 1줄 2+2줄 유지 · Hero 전체 844px 안 · 지금 할 일 시작 + 스티키 숨김", str(hd))
            ctx_hd.close()

            # 스티키 바는 입력 구간만 보일 때(짧은 화면)에만 나타나고, 결과가 보이면 다시 숨는다
            ctx_sv = browser.new_context(viewport={"width": 390, "height": 500}, locale="ko-KR")
            page_sv = ctx_sv.new_page()
            page_sv.goto(base_url, wait_until="domcontentloaded")
            page_sv.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_sv.wait_for_timeout(600)
            sv = page_sv.evaluate("""() => {
              const r = s => { const e = document.querySelector(s); const b = e.getBoundingClientRect(); return {top: Math.round(b.top), bottom: Math.round(b.bottom), shown: e.getClientRects().length > 0}; };
              return {inp: r('#input-panel'), st: r('#statement'), hero: r('#hero-card'), sticky: r('#sticky-result'), stickyHidden: document.getElementById('sticky-result').hidden, ih: innerHeight};
            }""")
            rep.add(sv["stickyHidden"] is False and sv["sticky"]["shown"] and sv["sticky"]["bottom"] <= 500 + 1 and sv["hero"]["top"] >= 500,
                    "짧은 화면(390×500): 입력 구간만 보일 때 하단 스티키 바 자동 노출", str(sv))
            page_sv.evaluate("() => window.scrollTo(0, document.querySelector('#statement').offsetTop)")
            page_sv.wait_for_timeout(500)
            sv2 = page_sv.evaluate("() => ({stickyHidden: document.getElementById('sticky-result').hidden, shown: document.getElementById('sticky-result').getClientRects().length > 0, y: Math.round(scrollY)})")
            rep.add(sv2["stickyHidden"] is True and sv2["shown"] is False, "같은 화면에서 판정서로 스크롤 → 스티키 바 자동 숨김", str(sv2))
            page_sv.evaluate("() => window.scrollTo(0, 0)")
            page_sv.wait_for_timeout(400)
            sv3 = page_sv.evaluate("() => ({stickyHidden: document.getElementById('sticky-result').hidden, shown: document.getElementById('sticky-result').getClientRects().length > 0})")
            rep.add(sv3["stickyHidden"] is False and sv3["shown"] is True, "다시 위 입력 구간으로 돌아오면 스티키 바 다시 노출(결과 없음)", str(sv3))
            ctx_sv.close()

            # ── 10. 데스크톱 1280×800
            rep.section("10. 데스크톱 1280×800 — 2단 문서·첫 화면 Hero·접근성 실측")
            ctx_d, page_d, err_d = new_page(DESKTOP)
            page_d.goto(base_url, wait_until="domcontentloaded")
            page_d.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_d.wait_for_timeout(900)
            overflow_d = page_d.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
            rep.add(overflow_d["sw"] <= overflow_d["iw"] + 1, "가로 오버플로 없음", f"scrollWidth={overflow_d['sw']} / innerWidth={overflow_d['iw']}")
            doc_cols = page_d.evaluate("() => getComputedStyle(document.querySelector('.doc-body')).gridTemplateColumns")
            rep.add(len(doc_cols.split()) == 2, "데스크톱 2단 문서(입력 좌 · 판정서 우)", doc_cols)
            grid_d = page_d.evaluate("() => getComputedStyle(document.querySelector('#spend-rows')).gridTemplateColumns")
            rep.add(len(grid_d.split()) == 2, "입력 2열 영수증 줄표", grid_d)
            inp_r = page_d.evaluate(RECT_JS, "#input-panel")
            st_r = page_d.evaluate(RECT_JS, "#statement")
            hero_d = page_d.evaluate(RECT_JS, "#hero-card")
            cmp_d = page_d.evaluate(RECT_JS, "#ai-compare")
            stamp_d = page_d.evaluate(RECT_JS, "#verdict-stamp")
            ledger_head_d = page_d.evaluate(RECT_JS, ".ledger-head")
            rep.add(st_r["left"] >= inp_r["right"] - 1 and st_r["top"] <= 300, "좌 입력·우 판정서가 첫 화면에 나란히", f"input right={inp_r['right']} · statement left={st_r['left']}")
            rep.add(hero_d["bottom"] <= 800 and cmp_d["bottom"] <= 800 and stamp_d["bottom"] <= 800, "데스크톱 첫 화면(1280×800)에 Hero·GenRank 1위 비교·도장", f"hero {hero_d['bottom']} · compare {cmp_d['bottom']} · stamp {stamp_d['bottom']}")
            traps_d = page_d.evaluate(RECT_JS, "#traps")
            rep.add(traps_d["top"] < 2600 and ledger_head_d["top"] < 3400 and traps_d["top"] > 900, "데스크톱: AI 6곳 채점표(D9) 아래에 약관 교차 숨은 함정(D4) → 8장 손익계산서 시작 노출", f"traps top={traps_d['top']} · ledger-head top={ledger_head_d['top']}")
            rep.add(page_d.evaluate("() => getComputedStyle(document.querySelector('#input-panel')).position") == "sticky", "데스크톱 입력 패널 sticky")
            why_d = page_d.evaluate(RECT_JS, "#why-ai")
            rep.add(why_d["h"] < 80 and page_d.evaluate("() => document.querySelector('#why-ai').open") is False, "데스크톱 #why-ai 접힘 1줄", f"h={why_d['h']}px")
            rep.add(page_d.evaluate("() => getComputedStyle(document.querySelector('h1')).fontSize") == "24px", "h1 24px(데스크톱)")
            sizes_d = page_d.evaluate("""() => ({hero: parseFloat(getComputedStyle(document.querySelector('#best-net')).fontSize), delta: parseFloat(getComputedStyle(document.querySelector('#ai-compare-note .truth-amount')).fontSize)})""")
            rep.add(sizes_d["hero"] >= 38 and sizes_d["hero"] >= sizes_d["delta"] * 2.2, "데스크톱 Hero 금액 40px · 차액 문장과 2배+ 차이", f"hero {sizes_d['hero']}px · delta {sizes_d['delta']}px")
            rep.add(page_d.evaluate("() => getComputedStyle(document.querySelector('.sticky-result')).display") == "none", "데스크톱에서 모바일 스티키 바 숨김")
            rep.add(page_d.evaluate("() => document.querySelector('#doc-modal').hidden") is True, "데스크톱에서 #doc-modal 기본 숨김")
            rep.add(page_d.query_selector(".fold") is not None and page_d.query_selector(".dog-ear") is not None and page_d.query_selector(".tear") is not None and page_d.query_selector(".crease") is not None, "해진 명세서 흔적 요소(접힘선·귀퉁이·톱니·세로접힘) 존재")
            rep.add(page_d.evaluate("() => !!document.querySelector('#ink-bleed') && getComputedStyle(document.querySelector('#verdict-stamp')).filter.indexOf('ink-bleed') >= 0"), "인주 도장 번짐 SVG 필터(#ink-bleed) 인라인 적용")
            presets_d = page_d.evaluate("""() => {
              const p = document.querySelector('#presets'); const pr = p.getBoundingClientRect();
              const btns = [...document.querySelectorAll('.preset-btn')];
              const rects = btns.map(b => { const r = b.getBoundingClientRect(); return {l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), clipped: b.scrollWidth > b.clientWidth + 1}; });
              const overlap = rects.some((a, i) => rects.some((bb, j) => i < j && a.l < bb.r && bb.l < a.r && a.t < bb.b && bb.t < a.b));
              return {cols: getComputedStyle(p).gridTemplateColumns.split(' ').length, n: btns.length, sw: p.scrollWidth, cw: p.clientWidth, within: rects.every(r => r.l >= pr.left - 1 && r.r <= pr.right + 1 && r.w >= 44), clipped: rects.some(r => r.clipped), overlap};
            }""")
            rep.add(presets_d["n"] == 6 and presets_d["cols"] >= 2 and presets_d["sw"] <= presets_d["cw"] + 1 and presets_d["within"] and not presets_d["clipped"] and not presets_d["overlap"],
                    "데스크톱 프리셋 6개 그리드 — 잘림·겹침·가로 스크롤 0", str(presets_d))
            rep.add(page_d.get_attribute('.sort-btn[data-sort="net"]', "aria-pressed") == "true" and page_d.query_selector('#sort-toggle') is not None, "데스크톱 정렬 토글(내 소비 순혜택순 기본) 존재")
            page_d.screenshot(path=str(ROOT / "data" / "ui-desktop-1280.png"), full_page=False)
            # 영수증 결과 PNG 저장
            page_d.click('.preset-btn[data-preset="starter"]')
            page_d.wait_for_timeout(600)
            png_out = ROOT / "data" / "ui-receipt-sample.png"
            with page_d.expect_download(timeout=6000) as dl_info:
                page_d.click("#save-png")
            dl = dl_info.value
            dl.save_as(str(png_out))
            png_bytes = png_out.read_bytes()
            png_size = (0, 0)
            try:
                from PIL import Image
                import io as _io
                png_size = Image.open(_io.BytesIO(png_bytes)).size
            except Exception:
                pass
            rep.add(png_bytes[:8] == b"\x89PNG\r\n\x1a\n" and png_size == (1080, 1520) and len(png_bytes) > 20000,
                    "‘영수증 결과 한 장 저장(PNG)’ 버튼 → 1080×1520 PNG 다운로드", f"{dl.suggested_filename} · {png_size} · {len(png_bytes):,} bytes")
            rep.add("저장했어요" in page_d.inner_text("#save-png"), "PNG 저장 후 버튼 안내 문구 표시")
            page_d.wait_for_timeout(1900)
            rep.add(page_d.inner_text("#save-png").strip() == "영수증 결과 한 장 저장(PNG)", "PNG 저장 안내 문구가 잠시 뒤 원래대로 복귀")
            audit_d = audit(page_d, rep, "데스크톱", False)
            rep.add(len(err_d) == 0, "데스크톱 콘솔/페이지 오류 없음", "; ".join(err_d[:3]))

            # ── 11. 모션·P1
            rep.section("11. 모션·P1 — 값이 바뀐 순간에만 · 아코디언 상태 유지 · 막대 재애니메이션 0 · 커서 보존")
            page_d.click('.preset-btn[data-preset="starter"]')
            page_d.wait_for_timeout(600)
            page_d.click('.preset-btn[data-preset="small"]')
            immediate = page_d.evaluate("""() => ({
              stampAnim: document.querySelector('#verdict-stamp').classList.contains('is-stamping'),
              underlineAnim: document.querySelector('#best-underline').classList.contains('is-drawing'),
              circleAnim: document.querySelector('#ledger .ledger-row.is-best .pencil-circle').classList.contains('is-drawing'),
              midText: document.querySelector('#best-net').textContent
            })""")
            page_d.wait_for_timeout(55)
            mid = page_d.evaluate("() => document.querySelector('#best-net').textContent")
            page_d.wait_for_timeout(950)
            settled = page_d.evaluate("""() => ({
              stampAnim: document.querySelector('#verdict-stamp').classList.contains('is-stamping'),
              underlineAnim: document.querySelector('#best-underline').classList.contains('is-drawing'),
              circleAnim: document.querySelector('#ledger .ledger-row.is-best .pencil-circle').classList.contains('is-drawing'),
              finalText: document.querySelector('#best-net').textContent,
              deltaText: document.querySelector('#ai-compare-note .truth-amount').textContent,
              stampText: document.querySelector('#verdict-stamp').textContent
            })""")
            rep.add(immediate["stampAnim"] and settled["stampAnim"] is False, "판정이 바뀐 순간에만 원형 도장 '쾅' 모션 1회(종료 후 클래스 제거)")
            rep.add(immediate["underlineAnim"] and settled["underlineAnim"] is False, "1위 변경 시 연필 밑줄 드로잉 재생")
            rep.add(immediate["circleAnim"] and settled["circleAnim"] is False, "1위 변경 시 원장 순번 연필 동그라미(.pencil-circle) 드로잉 재생")
            rep.add(mid != "+10,800원" and settled["finalText"] == "+10,800원", "카운트업 easeOutCubic 후 최종 금액 수렴(+10,800원)", f"중간 {mid} → 최종 {settled['finalText']}")
            rep.add(settled["deltaText"] == "25,800원" and settled["stampText"] == "손해", "차액·도장 최종값 수렴(25,800원 손해 · 손해)", f"{settled['deltaText']} / {settled['stampText']}")
            running = page_d.evaluate("() => document.getAnimations().filter(a => a.playState === 'running').length")
            rep.add(running == 0, "모션 종료 후 실행 중인 애니메이션 0", f"running={running}")
            page_d.click('.preset-btn[data-preset="starter"]')
            page_d.wait_for_timeout(800)
            page_d.click('.preset-btn[data-preset="driver"]')
            same = page_d.evaluate("""() => ({stamp: document.querySelector('#verdict-stamp').classList.contains('is-stamping'), underline: document.querySelector('#best-underline').classList.contains('is-drawing'), word: document.querySelector('#verdict-stamp').textContent})""")
            rep.add(same["stamp"] is False and same["underline"] is False and same["word"] == "이득", "같은 판정 반복(사회초년생→주유)에는 도장·밑줄 재생 안 함", str(same))
            page_d.click('.preset-btn[data-preset="starter"]')
            page_d.wait_for_timeout(700)

            page_d.click("#why-ai > summary")
            page_d.wait_for_timeout(330)
            opened = page_d.evaluate("() => ({open: document.querySelector('#why-ai').open, cls: document.querySelector('#why-ai').className, h: Math.round(document.querySelector('#why-ai').getBoundingClientRect().height)})")
            rep.add(opened["open"] and "is-open" in opened["cls"] and opened["h"] > 300, "아코디언 클릭 펼침(0fr→1fr)", f"h={opened['h']}px")
            page_d.click("#why-ai > summary")
            page_d.wait_for_timeout(420)
            closed = page_d.evaluate("() => ({open: document.querySelector('#why-ai').open, h: Math.round(document.querySelector('#why-ai').getBoundingClientRect().height)})")
            rep.add(closed["open"] is False and closed["h"] < 80, "아코디언 클릭 닫힘", f"open={closed['open']} h={closed['h']}px")
            page_d.focus("#why-ai > summary")
            page_d.keyboard.press("Enter")
            page_d.wait_for_timeout(330)
            rep.add(page_d.evaluate("() => document.querySelector('#why-ai').open") is True, "아코디언 키보드 Enter 동작")
            page_d.keyboard.press("Enter")
            page_d.wait_for_timeout(420)
            rep.add(page_d.evaluate("() => document.querySelector('#why-ai').open") is False, "아코디언 키보드 Enter 닫힘")

            # 계산 과정 펼친 상태 유지 + 막대 재애니메이션 0
            page_d.click('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details > summary')
            page_d.wait_for_timeout(400)
            open_before = page_d.evaluate("""() => { const d = document.querySelector('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details'); return {open: d.open, cls: d.className, h: Math.round(d.getBoundingClientRect().height)}; }""")
            page_d.fill("#num-cafe", "60000")
            page_d.wait_for_timeout(80)
            bar_now = page_d.evaluate("""() => { const r = document.querySelector('#ledger .ledger-row[data-card-id="nh-bareun-flex"]'); const f = r.querySelector('.bar-fill'); const m = getComputedStyle(f).transform.match(/matrix\\(([^,]+)/); return {scale: Number(f.dataset.scale), m: m ? parseFloat(m[1]) : 0, anims: document.getAnimations().filter(a => a.playState === 'running' && (a.effect && a.effect.target && a.effect.target.classList && a.effect.target.classList.contains('bar-fill'))).length}; }""")
            page_d.wait_for_timeout(350)
            open_after = page_d.evaluate("""() => { const d = document.querySelector('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details'); return {open: d.open, cls: d.className, h: Math.round(d.getBoundingClientRect().height)}; }""")
            rep.add(open_before["open"] and open_after["open"] and "is-open" in open_after["cls"] and open_after["h"] > 250, "‘계산 과정’을 펼친 채 입력을 바꿔도 닫히지 않고 유지", f"before {open_before['h']}px → after {open_after['h']}px")
            rep.add(abs(bar_now["m"] - bar_now["scale"]) < 0.02 and bar_now["anims"] == 0, "입력 변경 시 막대 8개가 0으로 되돌아가 재애니메이션되지 않음", f"scale={bar_now['scale']:.3f} 즉시렌더={bar_now['m']:.3f} running={bar_now['anims']}")
            page_d.click('#ledger .ledger-row[data-card-id="shinhan-mr-life"] details > summary')
            page_d.wait_for_timeout(350)

            # 커서 보존(중간 자리수 편집)
            page_d.fill("#num-convenience", "40000")
            page_d.wait_for_timeout(200)
            page_d.evaluate("() => { const i = document.getElementById('num-convenience'); i.focus(); i.setSelectionRange(0, 1); }")
            page_d.keyboard.type("5")
            page_d.wait_for_timeout(250)
            caret = page_d.evaluate("() => { const i = document.getElementById('num-convenience'); return {v: i.value, s: i.selectionStart}; }")
            rep.add(caret["v"] == "50,000" and caret["s"] == 1, "천 단위 콤마 재삽입 시 커서 위치 보존(4→5 교체 후 커서 1)", str(caret))
            page_d.click('.preset-btn[data-preset="starter"]')
            page_d.wait_for_timeout(500)

            tab = page_d.evaluate("() => getComputedStyle(document.querySelector('#best-net')).fontVariantNumeric")
            rep.add(tab != "normal", "Hero 금액 고정폭 숫자(tabular-nums) 유지")

            ctx_rm, page_rm, err_rm = new_page(MOBILE, reduced="reduce")
            page_rm.goto(base_url, wait_until="domcontentloaded")
            page_rm.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_rm.wait_for_timeout(150)
            rm_first = page_rm.evaluate("""() => ({
              net: document.querySelector('#best-net').textContent,
              stampAnim: document.querySelector('#verdict-stamp').classList.contains('is-stamping'),
              anim: getComputedStyle(document.querySelector('#verdict-stamp')).animationName,
              trans: getComputedStyle(document.querySelector('#why-ai .acc')).transitionDuration,
              barTrans: getComputedStyle(document.querySelector('#ledger .bar-fill')).transitionDuration
            })""")
            rep.add(rm_first["net"] == "+290,000원" and rm_first["stampAnim"] is False, "prefers-reduced-motion: 즉시 최종 상태", str(rm_first))
            page_rm.click('.preset-btn[data-preset="small"]')
            immediate_rm = page_rm.evaluate("() => document.querySelector('#best-net').textContent")
            rep.add(immediate_rm == "+10,800원", "prefers-reduced-motion: 프리셋 전환도 즉시 최종 금액", immediate_rm)
            page_rm.click("#why-ai > summary")
            page_rm.wait_for_timeout(80)
            rm_open = page_rm.evaluate("() => ({open: document.querySelector('#why-ai').open, h: Math.round(document.querySelector('#why-ai').getBoundingClientRect().height)})")
            rep.add(rm_open["open"] is True and rm_open["h"] > 300, "prefers-reduced-motion: 아코디언 즉시 펼침", str(rm_open))
            rep.add(len(err_rm) == 0, "reduced-motion 콘솔/페이지 오류 없음", "; ".join(err_rm[:3]))
            ctx_rm.close()

            # ── 12. localStorage
            rep.section("12. 저장(localStorage) — 천 단위 표시·클램프·다시 열기")
            page_d.click('.preset-btn[data-preset="driver"]')
            page_d.wait_for_timeout(350)
            page_d.fill("#num-fuel", "450000")
            page_d.wait_for_timeout(350)
            rep.add(page_d.input_value("#num-fuel") == "450,000", "숫자 입력 천 단위 표시(450000 → 450,000)", page_d.input_value("#num-fuel"))
            page_d.fill("#num-convenience", "9999999")
            page_d.wait_for_timeout(250)
            rep.add(page_d.input_value("#num-convenience") == "500,000", "입력 중 최대값 클램프(편의점 최대 500,000)", page_d.input_value("#num-convenience"))
            page_d.check('input[name="performance"][value="half"]')
            page_d.wait_for_timeout(350)
            page_d.reload(wait_until="domcontentloaded")
            page_d.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_d.wait_for_timeout(700)
            kept_fuel = page_d.input_value("#num-fuel")
            kept_conv = page_d.input_value("#num-convenience")
            kept_perf = page_d.evaluate("() => document.querySelector('input[name=\"performance\"]:checked').value")
            rep.add(kept_fuel.replace(",", "") == "450000" and kept_conv.replace(",", "") == "500000" and kept_perf == "half", "새로고침 뒤 저장한 소비·전월실적 유지", f"fuel={kept_fuel}, convenience={kept_conv}, performance={kept_perf}")
            page_d.click("#open-docs")
            page_d.wait_for_timeout(300)
            rep.add("저장한 소비" in page_d.inner_text("#saved-note"), "저장된 입력 안내 문구 표시(모달)")
            rep.add(len(page_d.query_selector_all("#movers .mover-item")) >= 1 and "26→15" in page_d.inner_text("#movers"), "이번 주 후보 변동 표시")
            page_d.keyboard.press("Escape")
            page_d.wait_for_timeout(250)
            saved_spend = {c["id"]: (500000 if c["id"] == "convenience" else (450000 if c["id"] == "fuel" else presets["driver"]["spend"].get(c["id"], 0))) for c in rules["input_categories"]}
            exp_rows = {cid: compute_card(c, saved_spend, "half", assumptions) for cid, c in cards.items()}
            rows = read_ledger(page_d)
            rep.add(all(rows[cid]["net"] == exp_rows[cid]["net"] for cid in cards), "저장된 소비로 다시 계산된 원장 값 일치")

            # ── 12b. 공유·북마크 URL 상태 · 실사용 문구
            rep.section("12b. 공유·북마크 URL 상태 — 주소창에 내 소비 담기 · 첫 방문은 깨끗한 URL · 링크 복사")
            shared_csv = "50000,80000,120000,60000,60000,180000,40000,0,150000"
            shared_spend = {"convenience": 50000, "cafe": 80000, "delivery": 120000, "transit": 60000, "telecom": 60000, "online": 180000, "fuel": 40000, "overseas": 0, "utilities": 150000}
            ctx_u, page_u, err_u = new_page(MOBILE)
            page_u.goto(base_url, wait_until="domcontentloaded")
            page_u.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_u.wait_for_timeout(500)
            clean_url = page_u.evaluate("() => location.search")
            rep.add(clean_url == "" and page_u.input_value("#num-convenience") == "30,000" and page_u.inner_text("#spend-total") == "550,000원", "첫 방문·기본 URL은 파라미터 없이 55만 원 스타터 프리셋으로 즉시 렌더", repr(clean_url))
            page_u.goto(base_url + "?spend=" + shared_csv + "&perf=half", wait_until="domcontentloaded")
            page_u.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_u.wait_for_timeout(700)
            got_inputs = {c["id"]: page_u.input_value(f"#num-{c['id']}") for c in rules["input_categories"]}
            perf_val = page_u.evaluate("() => document.querySelector('input[name=\"performance\"]:checked').value")
            rep.add(all(got_inputs[k] == f"{v:,}" for k, v in shared_spend.items()) and perf_val == "half", "URL 파라미터(?spend=…&perf=half)로 내 소비·전월실적 그대로 복원", f"perf={perf_val} · {list(got_inputs.values())[:4]}")
            rows_u = read_ledger(page_u)
            exp_u = {cid: compute_card(c, shared_spend, "half", assumptions) for cid, c in cards.items()}
            rep.add(all(rows_u[cid]["net"] == exp_u[cid]["net"] for cid in cards), "공유 URL의 소비로 계산한 원장 값 일치", f"best={max(exp_u.values(), key=lambda r: r['net'])['net']}원")
            page_u.fill("#num-cafe", "90000")
            page_u.wait_for_timeout(400)
            q_after = page_u.evaluate("() => new URLSearchParams(location.search).get('spend')")
            rep.add(q_after is not None and q_after.split(",")[1] == "90000" and "perf=half" in page_u.evaluate("() => location.search"), "입력 변경 시 주소창 링크(?spend=…&perf=…) 자동 갱신", str(q_after))
            page_u.evaluate("() => localStorage.clear()")
            page_u.reload(wait_until="domcontentloaded")
            page_u.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_u.wait_for_timeout(600)
            rep.add(page_u.input_value("#num-cafe") == "90,000" and page_u.evaluate("() => document.querySelector('input[name=\"performance\"]:checked').value") == "half", "localStorage를 비워도 URL만으로 같은 소비 상태 유지(북마크·공유)")
            rep.add("예시" not in page_u.inner_text("body") and "샘플" not in page_u.inner_text("body") and "데모" not in page_u.inner_text("body") and "준비 중" not in page_u.inner_text("body"), "실사용 문구 — ‘예시·샘플·데모·준비 중’ 가짜 문구 0")
            rep.add(len(err_u) == 0, "URL 상태 세션 콘솔/페이지 오류 없음", "; ".join(err_u[:3]))
            ctx_u.close()

            ctx_c, page_c, err_c = new_page(DESKTOP)
            ctx_c.grant_permissions(["clipboard-read", "clipboard-write"])
            page_c.goto(base_url, wait_until="domcontentloaded")
            page_c.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_c.wait_for_timeout(500)
            page_c.click('.preset-btn[data-preset="foodie"]')
            page_c.wait_for_timeout(400)
            rep.add(page_c.inner_text("#copy-link").strip() == "이 소비 링크 복사", "푸터 ‘이 소비 링크 복사’ 버튼 노출")
            rep.add("주소엔 내 소비 금액만 담겨요" in page_c.inner_text("#copy-note"), "링크 복사 옆 짧은 안내('주소엔 내 소비 금액만 담겨요') 노출")
            page_c.click("#copy-link")
            page_c.wait_for_timeout(500)
            copied = page_c.evaluate("() => navigator.clipboard.readText()")
            rep.add(page_c.inner_text("#copy-link").strip() == "링크를 복사했어요" and "spend=" in copied and "perf=" in copied, "링크 복사 클릭 → 현재 소비가 담긴 주소를 클립보드에 복사", copied[copied.find("?"):copied.find("?") + 60] if "?" in copied else copied[:60])
            page_c.wait_for_timeout(1700)
            rep.add(page_c.inner_text("#copy-link").strip() == "이 소비 링크 복사", "복사 안내 문구가 잠시 뒤 원래대로 복귀")
            rep.add(len(err_c) == 0, "링크 복사 세션 콘솔/페이지 오류 없음", "; ".join(err_c[:3]))
            ctx_c.close()


            # ── 13. SEO 하위 페이지
            rep.section("13. SEO 하위 페이지 — 카드 8·질문 8·카테고리 1 = 17페이지 · sitemap.xml · robots.txt · og.png")
            rb_status, rb_txt = fetch(base_url + "robots.txt")
            rep.add(rb_status == 200 and "Disallow: /\n" not in rb_txt and "Allow: /" in rb_txt and "Sitemap:" in rb_txt, "robots.txt 허용 + sitemap 안내", f"HTTP {rb_status}")
            sm_status, sm_txt = fetch(base_url + "sitemap.xml")
            locs = re.findall(r"<loc>([^<]+)</loc>", sm_txt)
            rep.add(sm_status == 200 and len(locs) == 18 and locs[0] == BASE, "sitemap.xml 18개 URL(홈 + 17페이지)", f"HTTP {sm_status} · {len(locs)}개")
            try:
                from PIL import Image
                import io
                with urllib.request.urlopen(base_url + "og.png", timeout=20) as r:
                    im = Image.open(io.BytesIO(r.read()))
                og_size = im.size
            except Exception as e:  # pragma: no cover
                og_size = (0, 0)
            rep.add(og_size == (1200, 630), "og.png 1200×630 공유 그림", str(og_size))

            brand_pages = []
            for cid, card in cards.items():
                slug = tracked[cid]["slug"]
                brand_pages.append((cid, card, slug, BASE + "cards/" + q(slug) + "/", base_url + "cards/" + q(slug) + "/"))
            b_ok = {"status": True, "title": True, "desc": True, "og": True, "canonical": True, "twitter": True, "h1": True, "content": True, "genrank": True, "home": True, "num": True}
            b_detail = []
            for cid, card, slug, canon, url in brand_pages:
                st, page_html = fetch(url)
                b_text = html_to_text(page_html)
                tr = tracked[cid]
                b_ok["status"] &= st == 200
                m_title = re.search(r"<title>(.*?)</title>", page_html, re.S)
                b_ok["title"] &= bool(m_title) and card["name"] in html_lib.unescape(m_title.group(1)) and week_label in m_title.group(1)
                m_desc = re.search(r'name="description" content="([^"]*)"', page_html)
                b_ok["desc"] &= bool(m_desc) and card["name"] in html_lib.unescape(m_desc.group(1))
                card_og = BASE + "og/cards/" + q(slug) + ".png"
                b_ok["og"] &= ('property="og:image" content="' + card_og + '"') in page_html and ('name="twitter:image" content="' + card_og + '"') in page_html and 'name="twitter:card"' in page_html and 'property="og:image:alt"' in page_html and 'name="twitter:image:alt"' in page_html
                b_ok["canonical"] &= f'<link rel="canonical" href="{canon}"' in page_html
                b_ok["twitter"] &= 'name="twitter:image"' in page_html
                b_ok["h1"] &= page_html.count("<h1") == 1 and html_lib.escape(card["name"], quote=False) in page_html
                b_ok["content"] &= f"GenRank {week_label}" in b_text and f"종합 {tr['rank']}위" in b_text and "1년 순혜택" in b_text and f"프리셋 {len(presets)}종" in b_text
                b_ok["genrank"] &= f"{GENRANK}/e/{q(slug)}" in page_html and f"{GENRANK}/c/{q(cat_key)}" in page_html
                b_ok["home"] &= f'href="{BASE}"' in page_html
                b_ok["num"] &= bool(re.search(r"[+\-−]?[\d,]+원", b_text))
                if st != 200:
                    b_detail.append(f"{slug}: HTTP {st}")
            rep.add(b_ok["status"], "카드별 페이지 8개 모두 200", "; ".join(b_detail) or "8/8")
            rep.add(b_ok["title"] and b_ok["desc"], "카드별 페이지마다 고유 title·meta description(카드명·2026-52)")
            rep.add(b_ok["og"] and b_ok["twitter"] and b_ok["canonical"], "카드별 페이지마다 개별 og:image(og/cards/*.png)·twitter·canonical")
            rep.add(b_ok["h1"] and b_ok["home"], "카드별 페이지 h1 1개 + 계산기 홈 링크")
            rep.add(b_ok["content"] and b_ok["num"], "카드별 페이지 첫 HTML에 실제 순위·계산 결과 수치 포함")
            rep.add(b_ok["genrank"], "카드별 페이지에 GenRank 브랜드·카테고리 원문 링크")
            st_nh, nh_page = fetch(base_url + "cards/" + q("nh-올바른-flex") + "/")
            nh_txt = html_to_text(nh_page)
            rep.add(st_nh == 200 and "+290,000원" in nh_txt and "종합 24위" in nh_txt and "33.9점" in nh_txt, "NH 카드 페이지: 사회초년생 +290,000원 · 종합 24위 · 33.9점", f"HTTP {st_nh}")
            st_ml, ml_page = fetch(base_url + "cards/" + q(tracked["shinhan-mr-life"]["slug"]) + "/")
            rep.add(st_ml == 200 and "+189,000원" in html_to_text(ml_page) and "165.9점" in html_to_text(ml_page) and "종합 1위" in html_to_text(ml_page), "Mr.Life 카드 페이지: 55만 스타터 +189,000원 · 165.9점 · 종합 1위")

            q_ok = {"status": True, "meta": True, "content": True, "links": True, "h1": True}
            for qq in snap["questions"]:
                st, page_html = fetch(base_url + "questions/" + q(qq["slug"]) + "/")
                q_text = html_to_text(page_html)
                canon = BASE + "questions/" + q(qq["slug"]) + "/"
                q_ok["status"] &= st == 200
                q_og = BASE + "og/questions/" + q(qq["slug"]) + ".png"
                q_ok["meta"] &= f'<link rel="canonical" href="{canon}"' in page_html and ('property="og:image" content="' + q_og + '"') in page_html and ('name="twitter:image" content="' + q_og + '"') in page_html and 'name="twitter:card"' in page_html and 'property="og:image:alt"' in page_html and 'name="twitter:image:alt"' in page_html and (f"<title>" in page_html and week_label in re.search(r"<title>(.*?)</title>", page_html, re.S).group(1))
                q_ok["h1"] &= page_html.count("<h1") == 1 and html_lib.escape(qq["text"], quote=False) in page_html
                q_ok["content"] &= all(t["name"] in q_text for t in qq["top"][:3]) and f"{qq['top'][0]['mentions_4w']}회" in q_text
                q_ok["links"] &= f"{GENRANK}/q/{q(qq['slug'])}" in page_html and f'href="{BASE}"' in page_html
            rep.add(q_ok["status"], "질문별 페이지 8개 모두 200")
            rep.add(q_ok["meta"] and q_ok["h1"], "질문별 페이지마다 canonical·개별 og:image(og/questions/*.png)·twitter·title·h1")
            rep.add(q_ok["content"], "질문별 페이지 첫 HTML에 질문 원문·상위 3개 카드·언급 횟수 포함")
            rep.add(q_ok["links"], "질문별 페이지에 GenRank 질문 원문 링크 + 계산기 홈 링크")
            st_fq, fq_page = fetch(base_url + "questions/" + q(fq_slug) + "/")
            fq_txt2 = html_to_text(fq_page)
            rep.add(st_fq == 200 and "사회초년생 첫 신용카드 뭐가 좋아?" in fq_txt2 and "NH 올바른 FLEX" in fq_txt2 and "10회" in fq_txt2, "사회초년생 질문 페이지: 원문 + NH 10회 포함")

            st_cat, cat_page = fetch(base_url + "categories/" + q(cat_key) + "/")
            cat_text = html_to_text(cat_page)
            cat_og_url = BASE + "og/" + q(cat_key) + ".png"
            rep.add(st_cat == 200 and f'<link rel="canonical" href="{BASE}categories/{q(cat_key)}/"' in cat_page and ('property="og:image" content="' + cat_og_url + '"') in cat_page and ('name="twitter:image" content="' + cat_og_url + '"') in cat_page and 'property="og:image:alt"' in cat_page, "카테고리 페이지 200 + canonical·개별 og:image(og/*.png)", f"HTTP {st_cat}")
            rep.add("신한카드 Mr.Life" in cat_text and "165.9" in cat_text and "179개" in cat_text and "26→15" in cat_text, "카테고리 페이지: 1위 Mr.Life·165.9점·179개·변동 26→15")
            rep.add(f"{GENRANK}/c/{q(cat_key)}" in cat_page and cat_page.count('questions/') >= 8, "카테고리 페이지: GenRank 카테고리 원문 링크 + 질문 8개 링크")
            missing = []
            for loc in locs:
                rel = loc[len(BASE):] if loc.startswith(BASE) else None
                if rel is None:
                    missing.append(loc)
                    continue
                st, _ = fetch(base_url + rel)
                if st != 200:
                    missing.append(f"{rel} HTTP {st}")
            rep.add(not missing, "sitemap.xml 18개 URL 모두 200(라이브·로컬 기준)", "; ".join(missing[:4]) or "18/18")
            home_missing = []
            for href in set(re.findall(r'href="((?:cards|questions|categories)/[^"]+)"', raw_html)):
                st, _ = fetch(base_url + href)
                if st != 200:
                    home_missing.append(f"{href} HTTP {st}")
            rep.add(not home_missing, "홈에서 링크한 17개 하위 페이지 모두 200", "; ".join(home_missing[:4]) or "전부 200")

            # ── 13b. D3(0051 벤치마킹) 보강 — 발견 3 · 공식 약관 링크 · 다음 주에 다시 보기 · 개별 OG
            rep.section("13b. D3 보강 — 발견 3 · 체크리스트 행동 링크·저장 · 다음 주에 다시 보기(.ics) · 개별 OG PNG · 인라인 CSS")
            fc = snap.get("first_choices") or {}
            rep.add(len(fc.get("distinct_first", [])) == 4 and len(fc.get("surfaces", [])) == 6 and fc.get("question") == "사회초년생 첫 신용카드 뭐가 좋아?",
                    "스냅샷에 AI 6곳 1순위(first_choices)가 응답 원문에서 추출됨(4갈래·6표면)", str(fc.get("distinct_first")))
            rep.add('<style id="critical-css">' in raw_html and "@media (max-width:760px)" in raw_html and "@media (min-width:761px)" in raw_html and "--paper:#F4EFE6" in raw_html,
                    "홈 첫 HTML에 핵심 반응형 CSS 인라인(토큰·@media 761/760/380·reduced-motion)")
            rep.add('<style id="critical-css">' in nh_page and "@media (max-width:760px)" in nh_page and "--stamp:#B3261E" in nh_page,
                    "하위 페이지 첫 HTML에도 핵심 반응형 CSS 인라인")
            all_og_ok = True
            all_og_detail = []
            og_paths = ["og.png", "og/" + q(cat_key) + ".png"]
            og_paths += ["og/cards/" + q(tracked[cid]["slug"]) + ".png" for cid in cards]
            og_paths += ["og/questions/" + q(qq["slug"]) + ".png" for qq in snap["questions"]]
            og_urls = [base_url + rel for rel in og_paths]
            for og_url in og_urls:
                try:
                    with urllib.request.urlopen(og_url, timeout=20) as r:
                        og_bytes = r.read()
                    im = Image.open(io.BytesIO(og_bytes))
                    if im.size != (1200, 630) or len(og_bytes) < 20000:
                        all_og_ok = False
                        all_og_detail.append(f"{og_url.rsplit('/', 1)[-1]} {im.size} {len(og_bytes)}")
                except Exception as e:
                    all_og_ok = False
                    all_og_detail.append(f"{og_url.rsplit('/', 1)[-1]} {type(e).__name__}")
            rep.add(len(og_urls) == 18 and all_og_ok, "개별 OG PNG 18장(홈 1·카드 8·질문 8·카테고리 1) 모두 1200×630·20KB+", "; ".join(all_og_detail[:4]) or f"{len(og_urls)}-{len(og_urls)}")
            try:
                with urllib.request.urlopen(base_url + "revisit.ics", timeout=20) as r:
                    ics_st, ics_ct, ics_body = r.status, r.headers.get("Content-Type", ""), r.read().decode("utf-8")
            except Exception:
                ics_st, ics_ct, ics_body = 0, "", ""
            rep.add(ics_st == 200 and "BEGIN:VCALENDAR" in ics_body and "RRULE:FREQ=WEEKLY" in ics_body and "DTSTART;TZID=Asia/Seoul:20261228T080000" in ics_body,
                    "revisit.ics 200 — 매주 월요일 08:00 KST 반복 일정", f"HTTP {ics_st} · {ics_ct}")

            ctx_n, page_n, err_n = new_page(DESKTOP)
            page_n.goto(base_url, wait_until="domcontentloaded")
            page_n.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_n.wait_for_timeout(800)
            fnd = page_n.evaluate("""() => ({
              title: document.querySelector('#findings-title').innerText,
              h1: document.querySelector('#finding-1-line').innerText,
              h1full: document.querySelector('#finding-1').innerText.replace(/\\s+/g, ' ').trim(),
              c1: document.querySelector('#finding-1-case').innerText,
              h2: document.querySelector('#finding-2-line').innerText,
              c2: document.querySelector('#finding-2-case').innerText,
              h3: document.querySelector('#finding-3-line').innerText,
              c3: document.querySelector('#finding-3-case').innerText,
              links: [...document.querySelectorAll('#findings a')].map(a => a.href),
              count: document.querySelectorAll('#findings .finding').length
            })""")
            rep.add(fnd["title"] == "이번 주 AI 카드 추천 판정 · 발견 3" and fnd["count"] == 3, "첫 화면 '발견 3' 블록 — 제목·3항목 렌더", fnd["title"])
            rep.add("AI가 인용한 127건 중 카드사 공식은 13건(10.2%)" in fnd["h1"] and "89.8%" in fnd["c1"] and "61.4%" in fnd["c1"] and "28.3%" in fnd["c1"] and "blog.naver.com 20회" in fnd["c1"] and "출처: GenRank.com ↗ · 2026-52" in fnd["h1full"],
                    "발견 01 (D8 재편) — AI 인용 127건 중 카드사 공식 13건(10.2%)·비중 3종 데이터와 일치 + 숫자 옆 출처 앵커", fnd["h1"])
            rep.add("AI 6곳의 1순위가 4갈래" in fnd["h2"] and "Claude → 롯데카드 LOCA LIKIT 1.2" in fnd["c2"] and "Gemini → 신한카드 Mr.Life" in fnd["c2"] and "GPT-6 → 신한카드 처음 (Chum)" in fnd["c2"] and "네이버 AI탭 → NH농협 NH20 해봄카드" in fnd["c2"] and "네이버 AI 브리핑 → 카드 이름 없음" in fnd["c2"] and "1순위로 부른 AI 0곳" in fnd["c2"],
                    "발견 02 (D8 재편) — '사회초년생 첫 신용카드' AI 6곳 1순위 4갈래 + 우리 1위를 부른 AI 0곳", fnd["h2"])
            rep.add("혜택이 가장 좋은 신용카드는?" in fnd["h3"] and "4주 언급 1위" in fnd["h3"] and "신한카드 Mr.Life 24회" in fnd["h3"] and "이번 주 1순위 4회" in fnd["h3"] and "8개 AI 표면" in fnd["c3"] and "2위 삼성 iD SELECT ALL 카드 14회" in fnd["c3"] and "3위 신한카드 Deep Oil 11회" in fnd["c3"] and "101,000원 적어요" in fnd["c3"],
                    "발견 03 (D8 재편) — '혜택이 가장 좋은 신용카드는?' 4주 언급 1위 Mr.Life 24회·8개 AI 표면·이번 주 1순위 4회 (GenRank questions[].top)", fnd["h3"])
            rep.add(sum("genrank.com" in u for u in fnd["links"]) >= 3, "발견 3항목 모두 GenRank.com API 원문 근거 링크", f"{sum('genrank.com' in u for u in fnd['links'])}개")
            rep.add(any("/c/services-financial-creditcards" in u for u in fnd["links"]) and any("/q/financial-creditcards-best-general-6" in u for u in fnd["links"]) and any("/q/credit-cards-offer-rewards-ko" in u for u in fnd["links"]) and any("/e/" in u and "mr-life" in u for u in fnd["links"]),
                    "근거 링크가 인용(/c/)·질문 응답(/q/)·종합 순위(/e/) 원문으로 각각 연결")
            page_n.click('.preset-btn[data-preset="small"]')
            page_n.wait_for_timeout(450)
            fnd_small = page_n.evaluate("() => ({h1: document.querySelector('#hero-title').innerText.replace(/\\s+/g, ' ').trim(), c1: document.querySelector('#finding-1-case').innerText, c3: document.querySelector('#finding-3-case').innerText, best: document.querySelector('#best-card-name').innerText})")
            rep.add("연 25,800원 손해" in fnd_small["h1"] and "우리 카드의정석 2 SUPER" in fnd_small["h1"] and "25,800원 적어요" in fnd_small["c3"] and fnd_small["best"] == "우리 카드의정석 2 SUPER",
                    "소비를 바꾸면(소액 소비) 반전 헤드라인·발견 03 문장의 차액·1위 카드명이 즉시 다시 계산됨", fnd_small["h1"])
            page_n.click('.preset-btn[data-preset="starter"]')
            page_n.wait_for_timeout(450)

            # 체크리스트 → 공식 약관 링크 · localStorage 저장 · 3/3
            nh_url = cards["nh-bareun-flex"]["sources"][0]["url"]
            chk = page_n.evaluate("""() => ({links: [...document.querySelectorAll('#precheck .precheck-link')].map(a => a.getAttribute('href')), off: (document.querySelector('#precheck-official-link') || {}).getAttribute ? document.querySelector('#precheck-official-link').getAttribute('href') : '', offTxt: (document.querySelector('#precheck-official-link') || {}).innerText || '', note: document.querySelector('#precheck .precheck-official-note').innerText, status: document.querySelector('#precheck-status').innerText})""")
            rep.add(len(chk["links"]) == 3 and all(h == nh_url for h in chk["links"]) and chk["off"] == nh_url,
                    "체크리스트 3줄마다 '공식 약관에서 확인' 링크 + 카드사 공식 페이지 버튼(1위 NH 공식 URL)", nh_url[:60])
            rep.add("NH농협카드 공식 페이지에서 발급 전 확인하기" in chk["offTxt"] and "제휴 링크 아님" in chk["note"] and "수수료 0원" in chk["note"],
                    "공식 페이지 버튼에 카드사·제휴 링크 아님·수수료 0원 명시")
            for k_i in range(3):
                page_n.click(f"#precheck .precheck-item >> nth={k_i}")
                page_n.wait_for_timeout(120)
            st3 = page_n.evaluate("() => ({txt: document.querySelector('#precheck-status').innerText, cnt: document.querySelector('#precheck-status').dataset.count, ls: localStorage.getItem('fcc.precheck.v1')})")
            rep.add(st3["cnt"] == "3" and "3/3 완료" in st3["txt"] and st3["ls"] is not None and "nh-bareun-flex" in st3["ls"], "체크 3개 → '발급 전 확인 3/3 완료' + localStorage(fcc.precheck.v1) 저장", st3["txt"][:40])
            page_n.reload(wait_until="domcontentloaded")
            page_n.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_n.wait_for_timeout(700)
            kept = page_n.evaluate("() => ({checked: [...document.querySelectorAll('#precheck .precheck-input')].map(i => i.checked), txt: document.querySelector('#precheck-status').innerText})")
            rep.add(kept["checked"] == [True, True, True] and "3/3 완료" in kept["txt"], "새로고침 뒤에도 체크 상태 유지(localStorage)", str(kept["checked"]))

            # 다음 주에 다시 보기: 첫 방문 · 같은 주 재방문 · ?seen= 비교 · .ics
            rv = page_n.evaluate("""() => ({title: document.querySelector('#revisit-title').innerText, cmp: document.querySelector('#revisit-compare').innerText, ics: document.querySelector('#ics-link').getAttribute('href'), icsTxt: document.querySelector('#ics-link').innerText, badge: document.querySelector('#saved-badge').innerText, next: document.querySelector('#revisit-next').innerText, seenHref: document.querySelector('#revisit-seen-link').getAttribute('href'), seenTxt: document.querySelector('#revisit-seen-link').innerText, h: Math.round(document.querySelector('#revisit').getBoundingClientRect().height)})""")
            rep.add(rv["title"] == "다음 주에 다시 보기" and rv["h"] > 40 and "지난 방문(2026-12-20)과 같은 측정 주" in rv["cmp"], "판정서 아래 '다음 주에 다시 보기' 패널 — 같은 주 재방문 안내(지난 방문 localStorage)", rv["cmp"][:50])
            rep.add(rv["ics"] == "revisit.ics" and "매주 월요일 오전 8시" in rv["icsTxt"] and "이 브라우저에 저장됨" in rv["badge"] and "2026-12-27" in rv["next"],
                    "주간 알림(.ics) 버튼 · '이 브라우저에 저장됨' 배지 · 다음 측정 주 2026-12-27 표기")
            rep.add("?seen=2026-12-13" in rv["seenHref"] and "지난주(2026-12-13)와 비교해 보기" in rv["seenTxt"], "지난주 비교 링크(?seen=2026-12-13)")
            page_n.goto(base_url + "?seen=2026-12-13", wait_until="domcontentloaded")
            page_n.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_n.wait_for_timeout(700)
            rv_seen = page_n.evaluate("() => document.querySelector('#revisit-compare').innerText")
            rep.add("지난번 2026-12-13 → 이번 주 2026-52 (2026-12-20)" in rv_seen and "신한 SOL트래블 체크 7→6위" in rv_seen and "우리 카드의정석 2 SUPER 6→7위" in rv_seen,
                    "?seen=2026-12-13 비교 — 지난주 대비 바뀐 카드 순위(7→6 ▲1 · 6→7 ▼1) 표시", rv_seen[:90])
            ov_n = page_n.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            rep.add(ov_n["sw"] <= ov_n["iw"] + 1, "D3 보강 섹션 포함 데스크톱 가로 넘침 0", f"{ov_n['sw']}/{ov_n['iw']}")
            rep.add(len(err_n) == 0, "D3 보강 세션 콘솔·페이지 오류 없음", "; ".join(err_n[:3]))
            ctx_n.close()

            ctx_nm, page_nm, err_nm = new_page(MOBILE)
            page_nm.goto(base_url, wait_until="domcontentloaded")
            page_nm.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_nm.wait_for_timeout(800)
            ov_nm = page_nm.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth, f: document.querySelector('#findings').getBoundingClientRect().height, r: document.querySelector('#revisit').getBoundingClientRect().height, cl: [...document.querySelectorAll('#precheck .precheck-link')].map(a => Math.round(a.getBoundingClientRect().height)), ics: Math.round(document.querySelector('#ics-link').getBoundingClientRect().height)})")
            rep.add(ov_nm["sw"] <= ov_nm["iw"] + 1 and ov_nm["f"] > 100 and ov_nm["r"] > 40 and min(ov_nm["cl"]) >= 44 and ov_nm["ics"] >= 44,
                    "모바일 390에서 발견 3·다음 주 패널 노출 · 가로 넘침 0 · 링크 터치 44px+", str(ov_nm))
            audit_nm = audit(page_nm, rep, "모바일(D3 보강)", True)
            rep.add(len(err_nm) == 0, "D3 보강 모바일 세션 콘솔·페이지 오류 없음", "; ".join(err_nm[:3]))
            ctx_nm.close()

            # ── 13c. D4 약관 교차로 찾은 숨은 함정 2 (GenRank 순위 × 카드사 공식 약관 8종 × 내 소비)
            rep.section("13c. D4 약관 교차 숨은 함정 — 전월 실적 절벽·손익분기 · 표기 vs 실효 할인율 · 동적 재계산 · README 근거")
            ai_id0 = next(cid for cid in cards if (tracked.get(cid) or {}).get("rank") == 1)
            m0 = mirror_traps(rules, cards, presets["starter"]["spend"], tracked)
            cliff0 = js_cliff(cards[ai_id0], presets["starter"]["spend"], assumptions)
            be_ai0 = js_break_even(cards[ai_id0], presets["starter"]["spend"], assumptions)
            be_best0 = js_break_even(cards[m0["best_id"]], presets["starter"]["spend"], assumptions)
            row_ai0 = m0["row_by_id"][ai_id0]
            row_best0 = m0["row_by_id"][m0["best_id"]]
            best0_card = cards[m0["best_id"]]
            best0_excl = best0_card["performance"].get("excluded_categories", [])
            best0_excl_spend = sum_cat(presets["starter"]["spend"], best0_excl)
            ai_url0 = f"{GENRANK}/e/{q(tracked[ai_id0]['slug'])}"

            rep.add('id="traps"' in raw_html and "약관 교차로 찾은 숨은 함정 2" in plain,
                    "생 HTML에 '약관 교차로 찾은 숨은 함정 2' 블록 베이크(JS 꺼진 크롤러도 읽음)")
            rep.add(raw_html.find('id="ai-compare"') < raw_html.find('id="traps"') < raw_html.find('id="findings"') < raw_html.find('id="ledger"'),
                    "숨은 함정 블록이 계산기 상단(보조 비교 아래·발견 3 위·원장 위)에 배치")
            rep.add(f"전월 실적 절벽 · AI 1위 {cards[ai_id0]['name']}, {fmt_won(cliff0['total'])} 밑이면 혜택 0원 · 1년 {signed_won(cliff0['beforeNet'])}" in plain,
                    "생 HTML 함정 01 — AI 1위 Mr.Life 전월 실적 절벽(문턱 밑 → 혜택 0원·−15,000원)")
            rep.add(f"딱 {fmt_won(cliff0['total'])}이면 1년 {signed_won(cliff0['atNet'])}" in plain and f"1원 모자란 {fmt_won(cliff0['total'] - 1)}이면 혜택 0원에 연회비만 나가 1년 {signed_won(cliff0['beforeNet'])}(낙차 {fmt_won(cliff0['drop'])})" in plain,
                    "생 HTML 함정 01 — 300,000원 +86,460원 vs 299,999원 −15,000원(낙차 101,460원)")
            rep.add(f"내 1위 {best0_card['name']} · 손익분기 월 소비액 {fmt_won(be_best0)}" in plain and f"관리비·공과금 {fmt_won(best0_excl_spend)}({pct1(best0_excl_spend / m0['total'])})이 실적에서 빠져서예요" in plain,
                    "생 HTML 함정 01 — 내 1위 NH 손익분기 434,211원(공과금 170,000원·30.9% 실적 제외 반영)")
            rep.add(f"표기 할인율 착시 · AI 1위 {cards[ai_id0]['name']} 표기 {pct1(row_ai0['head'])} → 내 소비 실효 {pct1(row_ai0['eff'])}" in plain,
                    "생 HTML 함정 02 — 표기 10.0% → 내 소비 실효 3.1%")
            rep.add(f"할인 대상 항목에 다 넣으면 {pct1(row_ai0['uncapped'])}" in plain and f"월 한도에 {fmt_won(row_ai0['loss'])}이 잘려 내 소비 {fmt_won(m0['total'])} 기준 실효 {pct1(row_ai0['eff'])}예요" in plain and f"한도에 월 {fmt_won(row_best0['loss'])} 잘려 실효 {pct1(row_best0['eff'])}" in plain,
                    "생 HTML 함정 02 — 대상 항목 5.8%·한도 잘림 15,000원 → 실효 3.1% · NH 50.0% → 4.5%(한도 15,900원)")
            mtbl = re.search(r'<table class="trap-table" id="trap-2-table">(.*?)</table>', raw_html, flags=re.S)
            tbl_html = mtbl.group(1) if mtbl else ""
            rep.add(tbl_html.count("<tr") == 9 and tbl_html.count("data-card-id=") == 8 and "한도 잘림(월)" in plain and "50.0%" in tbl_html and "15,900원" in tbl_html and "삼성 MILEAGE" in tbl_html,
                    "생 HTML 함정 02 교차표 — 카드 8장(표기·실효·한도 잘림) 베이크", f"rows={tbl_html.count('data-card-id=')}")
            traps_html = raw_html[raw_html.find('id="traps"'):raw_html.find('id="findings"')]
            traps_html_text = html_lib.unescape(traps_html)
            rep.add(ai_url0 in traps_html_text and cards[ai_id0]["sources"][0]["url"] in traps_html_text and cards[m0["best_id"]]["sources"][0]["url"] in traps_html_text and traps_html.count("<a ") >= 3,
                    "숨은 함정 블록에 GenRank 원문 + 양쪽 카드사 공식 약관 링크 3개", f"links={traps_html.count('<a ')}")

            ctx_t, page_t, err_t = new_page(DESKTOP)
            page_t.goto(base_url, wait_until="domcontentloaded")
            page_t.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_t.wait_for_timeout(900)
            gap_exp0 = " · ".join(f"{r['short']} {pct1(r['head'])}→{pct1(r['eff'])}" for r in [x for x in m0['rows'] if x['id'] not in (ai_id0, m0['best_id'])][:2])
            d0 = page_t.evaluate("""() => ({
              open: document.querySelector('#trap-2-more').open,
              summary: document.querySelector('#trap-2-more > summary').innerText.replace(/\\s+/g, ' ').trim(),
              summaryH: Math.round(document.querySelector('#trap-2-more > summary').getBoundingClientRect().height),
              accH: Math.round(document.querySelector('#trap-2-more > .acc').getBoundingClientRect().height),
              top: document.querySelector('#trap-2-top').textContent.trim(),
              h: Math.round(document.querySelector('#traps').getBoundingClientRect().height)
            })""")
            rep.add(d0["open"] is False and d0["accH"] <= 2 and d0["summaryH"] >= 44 and "카드 8장 표기·실효 전체 표 보기" in d0["summary"] and d0["top"] == gap_exp0,
                    "함정 02 교차표 8장은 기본 접힘(<details>) — 요약 줄 터치 44px+ · 격차 큰 카드 2장(미리보기) 즉시 노출", f"summaryH={d0['summaryH']} · accH={d0['accH']} · top={d0['top']} · traps h={d0['h']}")
            page_t.click('#trap-2-more > summary')
            page_t.wait_for_timeout(520)
            d1 = page_t.evaluate("""() => ({open: document.querySelector('#trap-2-more').open, accH: Math.round(document.querySelector('#trap-2-more > .acc').getBoundingClientRect().height), tblH: Math.round(document.querySelector('#trap-2-table').getBoundingClientRect().height), footVis: document.querySelector('#trap-2-foot').getBoundingClientRect().height > 0})""")
            rep.add(d1["open"] is True and d1["accH"] > 200 and d1["tblH"] > 200 and d1["footVis"],
                    "'카드 8장 표기·실효 전체 표 보기' 클릭 → 교차표 8행 + 각주가 펼쳐짐", str(d1))
            tr0 = page_t.evaluate("""() => ({
              title: document.querySelector('#traps-title').innerText,
              count: document.querySelectorAll('#traps .trap').length,
              l1: document.querySelector('#trap-1-line').innerText,
              c1: document.querySelector('#trap-1-case').innerText,
              s1: document.querySelector('#trap-1-second').innerText,
              meta: document.querySelector('#trap-1-meta').innerText,
              src1: [...document.querySelectorAll('#trap-1-src a')].map(a => a.href),
              l2: document.querySelector('#trap-2-line').innerText,
              c2: document.querySelector('#trap-2-case').innerText,
              foot: document.querySelector('#trap-2-foot').innerText,
              src2: document.querySelector('#trap-2-src').innerText,
              tbl: [...document.querySelectorAll('#trap-2-table tbody tr')].map(r => ({id: r.dataset.cardId, cls: r.className, cells: [...r.children].map(c => c.textContent.trim())})),
              h: Math.round(document.querySelector('#traps').getBoundingClientRect().height)
            })""")
            exp_l1 = f"전월 실적 절벽 · AI 1위 {cards[ai_id0]['name']}, {fmt_won(cliff0['total'])} 밑이면 혜택 0원 · 1년 {signed_won(cliff0['beforeNet'])}"
            exp_c1 = (f"약관 전월 실적 {fmt_won(cards[ai_id0]['performance']['threshold'])} · 연회비 {fmt_won(cards[ai_id0]['annual_fee'])}. "
                      f"딱 {fmt_won(cliff0['total'])}이면 1년 {signed_won(cliff0['atNet'])}, 1원 모자란 {fmt_won(cliff0['total'] - 1)}이면 혜택 0원에 연회비만 나가 1년 {signed_won(cliff0['beforeNet'])}(낙차 {fmt_won(cliff0['drop'])}). "
                      f"내 소비 {fmt_won(m0['total'])}은 손익분기 {fmt_won(be_ai0)}보다 {fmt_won(m0['total'] - be_ai0)} 위(실적 충족)예요.")
            rep.add(tr0["title"] == "약관 교차로 찾은 숨은 함정 2" and tr0["count"] == 2 and tr0["h"] > 300,
                    "첫 화면 '약관 교차로 찾은 숨은 함정 2' 블록 — 제목·함정 2항목 렌더", f"h={tr0['h']}px")
            rep.add(tr0["l1"] == exp_l1 and tr0["c1"] == exp_c1,
                    "함정 01 — 전월 실적 절벽 문장·사례(300,000원 +86,460원 / 299,999원 −15,000원 / 낙차 101,460원)가 독립 미러와 일치", tr0["l1"])
            rep.add(f"손익분기 월 소비액 {fmt_won(be_best0)}" in tr0["s1"] and f"관리비·공과금 {fmt_won(best0_excl_spend)}({pct1(best0_excl_spend / m0['total'])})이 실적에서 빠져서예요" in tr0["s1"] and "지금 실적 380,000원(80,000원 여유)" in tr0["s1"],
                    "함정 01 — 내 1위 NH 손익분기 434,211원·공과금 30.9% 실적 제외·80,000원 여유가 미러와 일치", tr0["s1"])
            rep.add("실적 절벽 카드 4장(신한카드 Mr.Life · 신한카드 Deep Oil · 신한 SOL트래블 체크 · NH 올바른 FLEX)" in tr0["meta"] and "무실적 4장" in tr0["meta"],
                    "함정 01 — 실적 절벽 카드 4장·무실적 4장 분류(약관 threshold 기준)", tr0["meta"])
            exp_l2 = f"표기 할인율 착시 · AI 1위 {cards[ai_id0]['name']} 표기 {pct1(row_ai0['head'])} → 내 소비 실효 {pct1(row_ai0['eff'])}"
            exp_c2 = (f"AI 1위 {cards[ai_id0]['name']} · 약관 표기 최고 {pct1(row_ai0['head'])}여도 할인 대상 항목에 다 넣으면 {pct1(row_ai0['uncapped'])}, "
                      f"월 한도에 {fmt_won(row_ai0['loss'])}이 잘려 내 소비 {fmt_won(m0['total'])} 기준 실효 {pct1(row_ai0['eff'])}예요. "
                      f"내 1위 {best0_card['name']} · 표기 {pct1(row_best0['head'])} → 대상 항목 {pct1(row_best0['uncapped'])} → 한도에 월 {fmt_won(row_best0['loss'])} 잘려 실효 {pct1(row_best0['eff'])}.")
            rep.add(tr0["l2"] == exp_l2 and tr0["c2"] == exp_c2,
                    "함정 02 — 표기 10.0% → 대상 항목 5.8% → 한도 15,000원 잘림 → 실효 3.1% · NH 50.0% → 4.5% 문장이 미러와 일치", tr0["l2"])
            exp_rows = [{"id": r["id"], "cells": [r["short"], pct1(r["head"]), pct1(r["eff"]), fmt_won(int(r["loss"]))]} for r in m0["rows"]]
            got_rows = [{"id": r["id"], "cells": r["cells"]} for r in tr0["tbl"]]
            rep.add(len(got_rows) == 8 and got_rows == exp_rows,
                    "동적 교차표 8행 — 카드별 표기·실효·한도 잘림이 독립 미러와 일치(격차 큰 순)", str(got_rows[:2]))
            rep.add([r["id"] for r in tr0["tbl"] if "is-ai" in r["cls"]] == [ai_id0] and [r["id"] for r in tr0["tbl"] if "is-best" in r["cls"]] == [m0["best_id"]],
                    "교차표에서 GenRank AI 1위 행(빨강)·내 소비 1위 행(밑줄) 표시", f"ai={ai_id0} best={m0['best_id']}")
            rep.add(ai_url0 in tr0["src1"] and cards[ai_id0]["sources"][0]["url"] in tr0["src1"] and cards[m0["best_id"]]["sources"][0]["url"] in tr0["src1"],
                    "함정 01 출처 링크 3개 — GenRank 종합 순위·Mr.Life 공식 약관·NH 공식 약관", f"{len(tr0['src1'])}개")
            rep.add("출처: 카드사 공식 약관 8종" in tr0["src2"] and "격차 큰 순" in tr0["foot"] and "빨간 카드명 = GenRank AI 1위" in tr0["foot"] and "밑줄 카드명 = 내 소비 1위" in tr0["foot"],
                    "함정 02 각주 — 표기·실효·한도 잘림 정의와 행 표시 범례")

            # 동적: 소액 소비 프리셋 → 절벽 아래(−15,000원) · 실효 0.0%
            page_t.click('.preset-btn[data-preset="small"]')
            page_t.wait_for_timeout(500)
            ms = mirror_traps(rules, cards, presets["small"]["spend"], tracked)
            cliffs = js_cliff(cards[ai_id0], presets["small"]["spend"], assumptions)
            bes = js_break_even(cards[ai_id0], presets["small"]["spend"], assumptions)
            trs = page_t.evaluate("""() => ({l1: document.querySelector('#trap-1-line').innerText, c1: document.querySelector('#trap-1-case').innerText, s1: document.querySelector('#trap-1-second').innerText, l2: document.querySelector('#trap-2-line').innerText, c2: document.querySelector('#trap-2-case').innerText, tbl: [...document.querySelectorAll('#trap-2-table tbody tr')].map(r => ({id: r.dataset.cardId, cells: [...r.children].map(c => c.textContent.trim())}))})""")
            exp_c1s = (f"약관 전월 실적 {fmt_won(cards[ai_id0]['performance']['threshold'])} · 연회비 {fmt_won(cards[ai_id0]['annual_fee'])}. "
                       f"딱 {fmt_won(cliffs['total'])}이면 1년 {signed_won(cliffs['atNet'])}, 1원 모자란 {fmt_won(cliffs['total'] - 1)}이면 혜택 0원에 연회비만 나가 1년 {signed_won(cliffs['beforeNet'])}(낙차 {fmt_won(cliffs['drop'])}). "
                       f"지금 내 소비 {fmt_won(ms['total'])}은 손익분기 {fmt_won(bes)}에 {fmt_won(bes - ms['total'])} 부족해 1년 {signed_won(ms['det'][ai_id0]['net'])}이에요.")
            rep.add(trs["c1"] == exp_c1s and ms["det"][ai_id0]["net"] == -15000 and cliffs["total"] == 300000,
                    "소액 소비(260,000원)로 바꾸면 함정 01 — 40,000원 부족 · 1년 −15,000원으로 즉시 다시 판정", trs["c1"][-60:])
            exp_rows_s = [{"id": r["id"], "cells": [r["short"], pct1(r["head"]), pct1(r["eff"]), fmt_won(int(r["loss"]))]} for r in ms["rows"]]
            rep.add(trs["l2"] == f"표기 할인율 착시 · AI 1위 {cards[ai_id0]['name']} 표기 {pct1(ms['row_by_id'][ai_id0]['head'])} → 내 소비 실효 0.0%" and trs["tbl"] == exp_rows_s and "실적을 못 채워 이번 계산에선 혜택 0원 · 실효 0.0%" in trs["c2"],
                    "소액 소비 — 실적 미달로 AI 1위 실효 0.0% · 교차표 8행(미러와 일치) 즉시 갱신", trs["l2"])

            # 동적: 주유 많은 직장인 → Deep Oil 효율 변화 · NH 손익분기 405,634원
            page_t.click('.preset-btn[data-preset="driver"]')
            page_t.wait_for_timeout(500)
            md = mirror_traps(rules, cards, presets["driver"]["spend"], tracked)
            cliffd = js_cliff(cards[ai_id0], presets["driver"]["spend"], assumptions)
            be_bestd = js_break_even(cards[md["best_id"]], presets["driver"]["spend"], assumptions)
            trd = page_t.evaluate("""() => ({c1: document.querySelector('#trap-1-case').innerText, s1: document.querySelector('#trap-1-second').innerText, l2: document.querySelector('#trap-2-line').innerText, tbl: [...document.querySelectorAll('#trap-2-table tbody tr')].map(r => ({id: r.dataset.cardId, cells: [...r.children].map(c => c.textContent.trim())}))})""")
            rep.add(f"딱 {fmt_won(cliffd['total'])}이면 1년 {signed_won(cliffd['atNet'])}" in trd["c1"] and f"(낙차 {fmt_won(cliffd['drop'])})" in trd["c1"] and "내 소비 960,000원은 손익분기 300,000원보다 660,000원 위" in trd["c1"],
                    "주유 많은 직장인(960,000원) — 실적 절벽 직후 +82,968원·낙차 97,968원으로 즉시 갱신", trd["c1"][:80])
            bestd_card = cards[md["best_id"]]
            bestd_excl = sum_cat(presets["driver"]["spend"], bestd_card["performance"].get("excluded_categories", []))
            rep.add(f"손익분기 월 소비액 {fmt_won(be_bestd)}" in trd["s1"] and f"관리비·공과금 {fmt_won(bestd_excl)}({pct1(bestd_excl / md['total'])})이 실적에서 빠져서예요" in trd["s1"] and be_bestd == 405634,
                    "주유 많은 직장인 — 관리비·공과금 250,000원(26.0%) 제외 반영해 NH 손익분기 405,634원으로 갱신", trd["s1"][:70])
            exp_rows_d = [{"id": r["id"], "cells": [r["short"], pct1(r["head"]), pct1(r["eff"]), fmt_won(int(r["loss"]))]} for r in md["rows"]]
            rep.add(trd["tbl"] == exp_rows_d and trd["l2"] == f"표기 할인율 착시 · AI 1위 {cards[ai_id0]['name']} 표기 {pct1(md['row_by_id'][ai_id0]['head'])} → 내 소비 실효 {pct1(md['row_by_id'][ai_id0]['eff'])}" and md["row_by_id"]["shinhan-deep-oil"]["eff"] > md["row_by_id"]["shinhan-deep-oil"]["head"] * 0.2,
                    "주유 많은 직장인 — 교차표 8행·실효 2.5%(독립 미러 일치) 즉시 갱신", trd["l2"])

            # 동적: 입력 1칸 수정(관리비·공과금 0원) → NH 손익분기 300,000원·실적 380,000원
            page_t.click('.preset-btn[data-preset="starter"]')
            page_t.wait_for_timeout(400)
            page_t.fill("#num-utilities", "0")
            page_t.wait_for_timeout(600)
            spend_custom = dict(presets["starter"]["spend"])
            spend_custom["utilities"] = 0
            mc = mirror_traps(rules, cards, spend_custom, tracked)
            bec = js_break_even(cards[mc["best_id"]], spend_custom, assumptions)
            trc = page_t.evaluate("""() => ({total: document.querySelector('#spend-total').innerText, c1: document.querySelector('#trap-1-case').innerText, s1: document.querySelector('#trap-1-second').innerText, l2: document.querySelector('#trap-2-line').innerText, tbl: [...document.querySelectorAll('#trap-2-table tbody tr')].map(r => ({id: r.dataset.cardId, cells: [...r.children].map(c => c.textContent.trim())}))})""")
            exp_rows_c = [{"id": r["id"], "cells": [r["short"], pct1(r["head"]), pct1(r["eff"]), fmt_won(int(r["loss"]))]} for r in mc["rows"]]
            rep.add(trc["total"] == "380,000원" and f"내 소비 380,000원은 손익분기 {fmt_won(bec)}보다 {fmt_won(380000 - bec)} 위(실적 충족)예요" in trc["c1"] and f"손익분기 월 소비액 {fmt_won(bec)}" in trc["s1"] and "지금 실적 380,000원(80,000원 여유)" in trc["s1"] and bec == 300000,
                    "관리비·공과금 0원으로 고치면 NH 손익분기 434,211 → 300,000원 · 실적 380,000원으로 즉시 재계산", trc["s1"][:70])
            rep.add(trc["tbl"] == exp_rows_c and trc["l2"] == f"표기 할인율 착시 · AI 1위 {cards[ai_id0]['name']} 표기 {pct1(mc['row_by_id'][ai_id0]['head'])} → 내 소비 실효 {pct1(mc['row_by_id'][ai_id0]['eff'])}",
                    "입력 1칸 수정에도 교차표 8행·표기/실효 할인율이 독립 미러와 같이 갱신", trc["l2"])
            page_t.reload(wait_until="domcontentloaded")
            page_t.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_t.wait_for_timeout(700)
            page_t.click('.preset-btn[data-preset="starter"]')
            page_t.wait_for_timeout(450)

            # 동적: 전월실적 '거의 못 채움' → 실적 카드 실효 0.0%
            page_t.check('input[name="performance"][value="no"]')
            page_t.wait_for_timeout(500)
            m_no = mirror_traps(rules, cards, presets["starter"]["spend"], tracked, mode="no")
            trno = page_t.evaluate("""() => ({l2: document.querySelector('#trap-2-line').innerText, tbl: [...document.querySelectorAll('#trap-2-table tbody tr')].map(r => ({id: r.dataset.cardId, cells: [...r.children].map(c => c.textContent.trim())}))})""")
            exp_rows_no = [{"id": r["id"], "cells": [r["short"], pct1(r["head"]), pct1(r["eff"]), fmt_won(int(r["loss"]))]} for r in m_no["rows"]]
            rep.add(trno["tbl"] == exp_rows_no and pct1(m_no["row_by_id"][ai_id0]["eff"]) == "0.0%" and "표기 10.0% → 내 소비 실효 0.0%" in trno["l2"],
                    "전월실적 '거의 못 채움' 선택 → 실적 카드 실효 0.0%로 교차표·문장 즉시 갱신", trno["l2"])
            page_t.check('input[name="performance"][value="yes"]')
            page_t.wait_for_timeout(300)
            ov_t = page_t.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: innerWidth})")
            rep.add(ov_t["sw"] <= ov_t["iw"] + 1, "D4 숨은 함정 블록 포함 데스크톱 가로 넘침 0", f"{ov_t['sw']}/{ov_t['iw']}")
            rep.add(len(err_t) == 0, "D4 숨은 함정 데스크톱 세션 콘솔·페이지 오류 없음", "; ".join(err_t[:3]))
            ctx_t.close()

            # 모바일 390×844: 숨은 함정 블록 가독성·넘침·터치 + 스크린샷 갱신(숨은 함정·발견 3·다음 주)
            ctx_tm, page_tm, err_tm = new_page(MOBILE)
            page_tm.goto(base_url, wait_until="domcontentloaded")
            page_tm.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_tm.wait_for_timeout(900)
            pc = page_tm.evaluate("""() => {
              const tr = document.querySelector('#traps').getBoundingClientRect();
              const sm = document.querySelector('#trap-2-more > summary');
              const fonts = [...document.querySelectorAll('#traps *')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).map(e => parseFloat(getComputedStyle(e).fontSize));
              const links = [...document.querySelectorAll('#traps a')].map(a => Math.round(a.getBoundingClientRect().height));
              return {sw: document.documentElement.scrollWidth, iw: innerWidth, h: Math.round(tr.height), w: Math.round(tr.width), open: document.querySelector('#trap-2-more').open, accH: Math.round(document.querySelector('#trap-2-more > .acc').getBoundingClientRect().height), summaryH: Math.round(sm.getBoundingClientRect().height), minFont: Math.min(...fonts), links, rows: document.querySelectorAll('#trap-2-table tbody tr').length};
            }""")
            rep.add(pc["sw"] <= pc["iw"] + 1 and 300 < pc["h"] < 700 and pc["open"] is False and pc["accH"] <= 2 and pc["summaryH"] >= 44 and pc["minFont"] >= 13 and min(pc["links"]) >= 44 and pc["rows"] == 8,
                    "모바일 390 — 숨은 함정 블록은 함정 2 + 접힌 표(기본 접힘) → 높이 700px 미만 · 가로 넘침 0 · 최소 글자 13px · 링크 터치 44px+", f"h={pc['h']} accH={pc['accH']} summaryH={pc['summaryH']} minFont={pc['minFont']} minLink={min(pc['links'])}")
            page_tm.click('#trap-2-more > summary')
            page_tm.wait_for_timeout(520)
            mo = page_tm.evaluate("""() => {
              const tr = document.querySelector('#traps').getBoundingClientRect();
              const tbl = document.querySelector('#trap-2-table').getBoundingClientRect();
              const cells = [...document.querySelectorAll('#trap-2-table th, #trap-2-table td')];
              const clipped = cells.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.innerText);
              return {open: document.querySelector('#trap-2-more').open, tblH: Math.round(tbl.height), h: Math.round(tr.height), w: Math.round(tr.width), tw: Math.round(tbl.width), right: Math.round(tbl.right), clipped, sw: document.documentElement.scrollWidth, iw: innerWidth};
            }""")
            rep.add(mo["open"] is True and mo["tblH"] > 200 and mo["tw"] <= mo["w"] and mo["right"] <= mo["iw"] and len(mo["clipped"]) == 0 and mo["sw"] <= mo["iw"] + 1,
                    "모바일 390 — 요약 줄을 누르면 교차표 8행이 펼쳐지고 가로 넘침·잘림 0", f"h={mo['h']} tw={mo['tw']} clipped={len(mo['clipped'])}")
            aref = page_tm.evaluate("() => [...document.querySelectorAll('#traps .finding-src')].map(a => Math.round(a.getBoundingClientRect().height))")
            rep.add(min(aref) >= 44, "모바일 숨은 함정 출처 링크 터치 높이 44px+", str(aref))
            page_tm.evaluate("() => document.querySelector('#traps').scrollIntoView({block: 'start'})")
            page_tm.wait_for_timeout(350)
            page_tm.screenshot(path=str(ROOT / "data" / "ui-mobile-390-traps-open.png"), full_page=False)
            page_tm.click('#trap-2-more > summary')
            page_tm.wait_for_timeout(520)
            page_tm.evaluate("() => document.querySelector('#traps').scrollIntoView({block: 'start'})")
            page_tm.wait_for_timeout(350)
            page_tm.screenshot(path=str(ROOT / "data" / "ui-mobile-390-traps.png"), full_page=False)
            page_tm.evaluate("() => document.querySelector('#findings').scrollIntoView({block: 'start'})")
            page_tm.wait_for_timeout(350)
            page_tm.screenshot(path=str(ROOT / "data" / "ui-mobile-390-findings.png"), full_page=False)
            page_tm.evaluate("() => document.querySelector('#revisit').scrollIntoView({block: 'center'})")
            page_tm.wait_for_timeout(350)
            page_tm.screenshot(path=str(ROOT / "data" / "ui-mobile-390-revisit.png"), full_page=False)
            rep.add(len(err_tm) == 0, "D4 숨은 함정 모바일 세션 콘솔·페이지 오류 없음", "; ".join(err_tm[:3]))
            ctx_tm.close()

            # README 최상단 '심사위원 5초 확인' 근거(실제 코드·파일과 대조)
            readme = (ROOT / "README.md").read_text(encoding="utf-8")
            head_part = readme[:32000]
            rep.add("심사위원 5초 확인" in head_part and readme.find("심사위원 5초 확인") < readme.find("## 사용 도구와 실행 방법"),
                    "README 최상단에 '심사위원 5초 확인' 절이 실행 방법 절보다 먼저 배치")
            rep.add("index.html" in head_part and "python3 -m http.server 8000" in head_part and "python3 scripts/verify_ui.py" in head_part and head_part.count("```") >= 6,
                    "README 5초 확인 — 정적 HTML 열기·로컬 서버(python3 -m http.server 8000)·Playwright 검증 3줄 명령 코드블록")
            app_lines = (ROOT / "app.js").read_text(encoding="utf-8").splitlines()
            refs = re.findall(r"app\.js:(\d+)\s+function\s+([A-Za-z_][A-Za-z0-9_]*)", readme)
            refs_ok = len(refs) >= 6 and all(0 < int(ln) <= len(app_lines) and ("function " + fn) in app_lines[int(ln) - 1] for ln, fn in refs)
            rep.add(refs_ok and all(fn in {r[1] for r in refs} for fn in ["setBanner", "showSkeleton", "showEmpty", "showFatal", "isStaleSnapshot", "refresh"]),
                    "README 상태 UI 근거 — app.js 실제 줄 번호·함수명 일치(setBanner·showSkeleton·showEmpty·showFatal·isStaleSnapshot·refresh)", f"{len(refs)}개 인용")
            rep.add(all(t in head_part for t in ["showSkeleton", "showEmpty", "showFatal", "isStaleSnapshot", "refresh", "?mock=empty", "?mock=slow", "?mock=error", "?mock=fatal", "?mock=stale"]) and "인라인 스냅샷" in head_part,
                    "README 5초 확인 — 빈 결과·느린 응답·오류·폴백 함수/줄과 ?mock= 테스트 항목 인용")
            wf = (ROOT / ".github" / "workflows" / "refresh.yml").read_text(encoding="utf-8")
            rep.add('- cron: "15 15 * * 0"' in readme and '- cron: "15 15 * * 0"' in wf and "schedule:" in wf and "workflow_dispatch:" in wf and "on:" in wf,
                    "README 5초 확인 — refresh.yml on.schedule.cron \"15 15 * * 0\" 원문 코드블록 인용(파일과 일치)")
            card_og_lines = []
            for cid in cards:
                html_c = (ROOT / "cards" / tracked[cid]["slug"] / "index.html").read_text(encoding="utf-8")
                mm = re.search(r'<meta property="og:image" content="[^"]+">', html_c)
                if mm:
                    card_og_lines.append(mm.group(0))
            q_og_lines = []
            for qq in snap["questions"]:
                html_q = (ROOT / "questions" / qq["slug"] / "index.html").read_text(encoding="utf-8")
                mm = re.search(r'<meta property="og:image" content="[^"]+">', html_q)
                if mm:
                    q_og_lines.append(mm.group(0))
            card_og_quoted = next((ln for ln in card_og_lines if ln in readme and "/og/cards/" in ln), None)
            q_og_quoted = next((ln for ln in q_og_lines if ln in readme and "/og/questions/" in ln), None)
            rep.add(len(card_og_lines) == 8 and card_og_quoted is not None,
                    "README 5초 확인 — 카드 하위 페이지 실제 og:image 메타 태그 원문 인용(og/cards/*.png)", (card_og_quoted or "")[:96])
            rep.add(len(q_og_lines) == 8 and q_og_quoted is not None,
                    "README 5초 확인 — 질문 하위 페이지 실제 og:image 메타 태그 원문 인용(og/questions/*.png)", (q_og_quoted or "")[:96])
            rep.add(readme.count("og/cards/") >= 8 and readme.count("og/questions/") >= 8, "README에 카드 8·질문 8 개별 OG 경로 모두 기재", f"cards={readme.count('og/cards/')} questions={readme.count('og/questions/')}")
            rep.add("약관 교차로 찾은 숨은 함정" in readme and "손익분기" in readme and "434,211" in readme and "101,460" in readme,
                    "README에 D4 약관 교차 숨은 함정(손익분기 434,211원·낙차 101,460원) 반영")
            rep.add("D4 · 2026-12-22" in readme or "D4" in head_part, "README 상단에 D4 보강 절 표기")

            # ── 13d. D5 보강 — 맨 위 결론 1줄 · 함정 02 접힘 · 출처 링크 스타일 · README 5초 확인 API 9종
            rep.section("13d. D5 보강 — 맨 위 결론 1줄 · 함정 02 접힘 · 출처 링크 테라코타 · README 5초 확인 API 9종")
            rep.add('id="quick-verdict"' in raw_html and 'id="qv-main"' in raw_html and "GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년" in plain and "+290,000원/년" in plain and "AI 1위 신한카드 Mr.Life(1위·165.9점) +189,000원보다 +101,000원" in plain,
                    "생 HTML 맨 위 '결론 1줄' 베이크 — GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년 · AI 1위(1위·165.9점)보다 +101,000원")
            rep.add(raw_html.find('id="hero-title"') < raw_html.find('id="quick-verdict"') < raw_html.find('id="input-panel"') < raw_html.find('id="hero-card"'),
                    "결론 1줄은 제목 바로 아래 · 소비 입력 · Hero 보다 먼저(첫 화면 맨 위)")
            rep.add(raw_html.find('id="quick-verdict"') < raw_html.find('id="user-line"') and "첫 월급 받고 첫 신용카드 만들기 직전" in plain,
                    "사용자·순간 설명 문장은 첫 화면 위가 아니라 뒤(푸터)로 이동 — 문장은 그대로 유지")

            ctx_q, page_q, err_q = new_page(DESKTOP)
            page_q.goto(base_url, wait_until="domcontentloaded")
            page_q.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_q.wait_for_timeout(800)
            qv0 = page_q.evaluate("""() => { const r = s => document.querySelector(s).getBoundingClientRect(); return {main: document.querySelector('#qv-main').innerText.replace(/\\s+/g, ' ').trim(), sub: document.querySelector('#qv-sub').innerText.replace(/\\s+/g, ' ').trim(), top: Math.round(r('#quick-verdict').top), inputTop: Math.round(r('#input-panel').top), heroTop: Math.round(r('#hero-card').top), links: document.querySelectorAll('#quick-verdict a').length}; }""")
            rep.add(qv0["main"] == "GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년" and qv0["sub"].startswith("AI 1위 신한카드 Mr.Life(1위·165.9점) +189,000원보다 +101,000원") and qv0["top"] < qv0["inputTop"] < qv0["heroTop"],
                    "데스크톱 결론 1줄 — GenRank API 순위·점수 포함 문구 일치 · 제목 아래·입력·Hero 위에 렌더", f"{qv0['main']} / {qv0['sub']}")
            page_q.click('.preset-btn[data-preset="small"]')
            page_q.wait_for_timeout(450)
            qv1 = page_q.evaluate("""() => ({main: document.querySelector('#qv-main').innerText.replace(/\\s+/g, ' ').trim(), sub: document.querySelector('#qv-sub').innerText.replace(/\\s+/g, ' ').trim()})""")
            b_small = compute_card(cards["woori-jeongseok2-super"], presets["small"]["spend"], "yes", assumptions)
            a_small = compute_card(cards["shinhan-mr-life"], presets["small"]["spend"], "yes", assumptions)
            exp_q1 = f"GenRank API 7위·77.5점 × 내 소비 {int(sum(presets['small']['spend'].values()) // 10000)}만 원 → 1위 우리 카드의정석 2 SUPER {signed_won(b_small['net'])}/년"
            rep.add(qv1["main"] == exp_q1 and f"AI 1위 신한카드 Mr.Life(1위·165.9점) {signed_won(a_small['net'])}보다 {signed_won(b_small['net'] - a_small['net'])}" in qv1["sub"],
                    "소액 소비(26만 원)로 바꾸면 결론 1줄 즉시 갱신 — GenRank API 7위·77.5점 → 1위 우리 카드의정석 2 SUPER +10,800원/년 · AI 1위 −15,000원보다 +25,800원", f"{qv1['main']} / {qv1['sub']}")
            page_q.click('.preset-btn[data-preset="starter"]')
            page_q.wait_for_timeout(400)
            page_q.fill("#num-utilities", "0")
            page_q.wait_for_timeout(500)
            qv2 = page_q.evaluate("""() => ({main: document.querySelector('#qv-main').innerText.replace(/\\s+/g, ' ').trim(), total: document.querySelector('#spend-total').innerText.trim()})""")
            rep.add(qv2["total"] == "380,000원" and qv2["main"].startswith("GenRank API 24위·33.9점 × 내 소비 38만 원 → 1위 "),
                    "입력 1칸(관리비·공과금 0원)을 고치면 결론 1줄의 내 소비 금액·1위도 함께 갱신", f"{qv2['main']} ({qv2['total']})")
            page_q.reload(wait_until="domcontentloaded")
            page_q.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_q.wait_for_timeout(700)

            # 출처 링크 스타일 — 테라코타 밑줄 + ↗, 파랑 0, 실제 href
            linkst = page_q.evaluate("""() => {
              const info = a => { const s = getComputedStyle(a); return {href: a.href, color: s.color, deco: s.textDecorationLine, txt: a.innerText.trim(), h: Math.round(a.getBoundingClientRect().height)}; };
              const info2 = sel => { const a = document.querySelector(sel); const s = getComputedStyle(a); return {href: a.closest('a') ? a.closest('a').href : '', color: s.color, deco: s.textDecorationLine, txt: a.innerText.trim()}; };
              return {traps: [...document.querySelectorAll('#traps .trap-src a')].map(info), heroSrc: info(document.querySelector('#hero-src-genrank')), aiRole: info2('#ai-compare-role'), aiName: info2('#ai-top-name'), bestRank: info2('#best-rank-link'), css: getComputedStyle(document.documentElement).getPropertyValue('--terra').trim()};
            }""")
            terra = "rgb(138, 58, 28)"
            rep.add(linkst["css"].lower() == "#8a3a1c" and all(x["color"] == terra and "underline" in x["deco"] and x["txt"].endswith("↗") and x["h"] >= 44 for x in linkst["traps"]),
                    "함정 블록 출처 링크 — --terra #8A3A1C 테라코타 밑줄 + ↗ · 터치 44px+ (파랑 0)", f"{len(linkst['traps'])}개 · {linkst['traps'][0]['color'] if linkst['traps'] else '-'}")
            rep.add(linkst["heroSrc"]["href"] == f"{GENRANK}/e/{q(tracked[ai_id0]['slug'])}" and linkst["heroSrc"]["color"] == terra and "underline" in linkst["heroSrc"]["deco"] and linkst["heroSrc"]["txt"].endswith("↗") and linkst["heroSrc"]["h"] >= 44,
                    "보조 비교 바로 아래 #hero-src — GenRank 원문 <a href> 링크(테라코타 밑줄 + ↗ · 터치 44px)", f"{linkst['heroSrc']['txt']} → {linkst['heroSrc']['href'][-40:]}")
            rep.add(linkst["aiName"]["href"] == f"{GENRANK}/e/{q(tracked[ai_id0]['slug'])}" and "underline" in linkst["aiName"]["deco"] and "underline" in linkst["aiRole"]["deco"] and linkst["bestRank"]["txt"].endswith("↗") and "underline" in linkst["bestRank"]["deco"] and linkst["bestRank"]["color"] == terra,
                    "비교 카드명(#ai-top-name)·역할 줄·Hero 순위(#best-rank-link)도 테라코타 밑줄 링크로 보이게", f"{linkst['aiName']['deco']} / {linkst['bestRank']['deco']}")
            rep.add("--terra" in css and ".finding-src" in css and "var(--terra)" in css,
                    "styles.css에 테라코타 링크 토큰(--terra)과 .finding-src 밑줄 규칙 존재")
            rep.add(len(err_q) == 0, "D5 결론 1줄 세션 콘솔·페이지 오류 없음", "; ".join(err_q[:3]))
            ctx_q.close()

            # README 5초 확인 2절 — fetch_genrank.py 가 실제 호출하는 GenRank API v2 전체 URL 9종
            api_pos = readme.find("### 2. 호출하는 GenRank API v2 전체 URL")
            api_end = readme.find("### 3. 빈 결과")
            api_sec = readme[api_pos:api_end] if 0 <= api_pos < api_end else ""
            fetch_src = (ROOT / "scripts" / "fetch_genrank.py").read_text(encoding="utf-8")
            api_pairs = [
                ("categories?language=ko&q=신용카드&limit=10", 'client.get("categories"'),
                ("categories/services-financial-creditcards?language=ko", '"categories/" + cat_key'),
                ("categories/services-financial-creditcards/questions?language=ko&limit=100", 'f"categories/{cat_key}/questions"'),
                ("questions/{slug}/results?language=ko", "f\"questions/{q['slug']}/results\""),
                ("categories/services-financial-creditcards/rankings?language=ko&limit=100&offset=0", 'f"categories/{cat_key}/rankings"'),
                ("categories/services-financial-creditcards/matrix?language=ko&limit=15", 'f"categories/{cat_key}/matrix"'),
                ("categories/services-financial-creditcards/citations?language=ko&limit=50&urls=2", 'f"categories/{cat_key}/citations"'),
                ("categories/services-financial-creditcards/history?language=ko&weeks=8&top=10", 'f"categories/{cat_key}/history"'),
                ("runs?language=ko&weeks=4", 'client.get("runs"'),
            ]
            api_ok = len(api_sec) > 0 and all(("`https://www.genrank.com/api/v2/" + u + "`") in api_sec and lit in fetch_src for u, lit in api_pairs)
            rep.add(api_ok and api_sec.count("`https://www.genrank.com/api/v2/") >= 9,
                    "README 5초 확인 2절에 fetch_genrank.py 실제 호출 GenRank API v2 전체 URL 9종 — 각 URL ↔ 실제 호출 코드 대조", f"{api_sec.count('https://www.genrank.com/api/v2/')}개")
            rep.add(0 <= readme.find("## 심사위원 5초 확인") < api_pos < api_end < readme.find("## 사용 도구와 실행 방법") and readme.find("### 1. 실행 방법") < api_pos,
                    "API 9종 절이 실행 방법 바로 다음(2절)에 배치 — README 최상단 5초 확인 블록 안", f"pos={api_pos}")
            rep.add("### 호출하는 GenRank API v2 전체 URL" not in readme[api_end:],
                    "API 목록은 5초 확인 블록 한 곳에만(아래쪽 중복 목록 제거)")
            rep.add("D5 보강" in head_part and "결론 1줄" in head_part and "593px" in head_part,
                    "README 상단에 D5 보강 절(결론 1줄·함정 접힘 857→593px·API 9종) 표기")

            # ── 13e. D6 보강 — 데이터 옆 문장형 GenRank.com 링크 · 지금 할 일 3단계 · README 링크 표
            rep.section("13e. D6 보강 — 데이터 옆 문장형 GenRank.com 링크(정적·동적) · 지금 할 일 3단계 · README 링크 표 ↔ HTML 줄 대조")
            hero_g = f"{GENRANK}/e/{q(tracked['nh-bareun-flex']['slug'])}"
            ai_g = f"{GENRANK}/e/{q(tracked['shinhan-mr-life']['slug'])}"
            cat_g = cat_url_gr
            fq_slug_d6 = next(x["slug"] for x in snap["questions"] if "사회초년생" in x["text"])
            q_g = f"{GENRANK}/q/{fq_slug_d6}"
            q_mention_g = f"{GENRANK}/q/credit-cards-offer-rewards-ko"
            static_links = [
                ("hero-genrank-page", hero_g, "GenRank 2026-52 NH 올바른 FLEX 페이지 ↗"),
                ("ai-genrank-page", ai_g, "GenRank 2026-52 신한카드 Mr.Life 페이지 ↗"),
                ("finding-1-genrank", cat_g, "GenRank 신용카드 카테고리 페이지 보기 ↗"),
                ("finding-2-genrank", q_g, "GenRank 질문 페이지 보기 ↗"),
                ("finding-3-genrank", q_mention_g, "GenRank 질문 페이지 보기 ↗"),
            ]
            static_hits = 0
            for aid, ahref, atext in static_links:
                if re.search(r'<a id="' + re.escape(aid) + r'"[^>]*href="' + re.escape(ahref) + r'"[^>]*>' + re.escape(atext), raw_html):
                    static_hits += 1
            rep.add(static_hits == 5, "생 HTML에 데이터 옆 문장형 GenRank.com 링크 5개 — <a href> + 문장형 문구(Hero·비교·발견 3)", f"{static_hits}/5")
            allowed_g = {f"{GENRANK}/e/{q(v['slug'])}" for v in tracked.values()} | {f"{GENRANK}/q/{qq['slug']}" for qq in snap["questions"]} | {cat_g}
            d6_hrefs = [ah for _, ah, _ in static_links]
            rep.add(all(h in allowed_g for h in d6_hrefs), "D6 문장형 링크 5개 URL 모두 data/week-latest.json 실제 slug 로 만든 GenRank URL(발명 URL 0)", f"{len(set(d6_hrefs))}개 URL")
            hc_html = raw_html[raw_html.find('id="hero-card"'):raw_html.find('id="next-actions"')]
            ac_html = raw_html[raw_html.find('id="ai-compare"'):raw_html.find('id="result-notes"')]
            fd_html = raw_html[raw_html.find('id="findings"'):raw_html.find('id="why-ai"')]
            rep.add('id="hero-genrank-page"' in hc_html and 'id="ai-genrank-page"' in ac_html and all(('id="finding-%d-genrank"' % n) in fd_html for n in (1, 2, 3)),
                    "문장형 링크 실제 위치: Hero(#hero-card) 옆 · 비교(#ai-compare) 옆 · 발견 3 각 항목 안")
            na_html = raw_html[raw_html.find('id="next-actions"'):raw_html.find('id="ai-compare"')]
            rep.add(raw_html.find('id="hero-card"') < raw_html.find('id="next-actions"') < raw_html.find('id="ai-compare"') < raw_html.find('id="traps"') < raw_html.find('id="precheck"') and '<details' not in na_html,
                    "생 HTML: #next-actions 는 Hero 바로 아래 · 비교·접힌 함정 표·체크리스트보다 위(접힘 아님)")
            rep.add('id="next-actions-title"' in na_html and "지금 할 일" in plain and "카드사 공식 약관 확인 ↗" in plain and "체크리스트 3 시작" in plain and "내 소비 링크 저장" in plain,
                    "생 HTML에 '지금 할 일:' 3단계 라벨(카드사 공식 약관 확인 ↗ · 체크리스트 3 시작 · 내 소비 링크 저장) 포함")
            rep.add('id="checklist"' in raw_html and 'href="#checklist"' in raw_html, "체크리스트 앵커 #checklist + 스트립 링크 href=\"#checklist\"")
            # 정적 cross-table 접힘 유지(D5 승계) + 결론 1줄 유지
            rep.add('id="trap-2-more"' in raw_html and 'id="quick-verdict"' in raw_html and raw_html.find('id="quick-verdict"') < raw_html.find('id="hero-card"'), "D5 승계: 맨 위 결론 1줄(#quick-verdict) + 접힌 8장 교차표(#trap-2-more) 유지")

            # 동적: 데스크톱 — 문장형 링크 5개 렌더·href, 지금 할 일 3단계 클릭 동작, 프리셋 변경 시 Hero 링크·공식 URL 갱신
            ctx_x, page_x, err_x = new_page(DESKTOP)
            ctx_x.grant_permissions(["clipboard-read", "clipboard-write"])
            page_x.goto(base_url, wait_until="domcontentloaded")
            page_x.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_x.wait_for_timeout(700)
            dyn = page_x.evaluate("""() => {
              const a = id => { const e = document.getElementById(id); return e ? {href: e.getAttribute('href'), text: (e.innerText || '').trim().replace(/\\s+/g, ' '), target: e.getAttribute('target'), h: Math.round(e.getBoundingClientRect().height)} : null; };
              return {hero: a('hero-genrank-page'), ai: a('ai-genrank-page'), f1: a('finding-1-genrank'), f2: a('finding-2-genrank'), f3: a('finding-3-genrank'), nextOff: a('next-official'), nextChk: a('next-checklist'), nextSave: a('next-save-link'), naTop: Math.round(document.getElementById('next-actions').getBoundingClientRect().top), heroBottom: Math.round(document.getElementById('hero-card').getBoundingClientRect().bottom), cmpTop: Math.round(document.getElementById('ai-compare').getBoundingClientRect().top)};
            }""")
            rep.add(all(dyn[k] and dyn[k]["href"] and dyn[k]["h"] >= 44 and dyn[k]["text"].endswith("↗") for k in ["hero", "ai", "f1", "f2", "f3"]),
                    "문장형 링크 5개 실제 렌더 · 터치 44px+ · 문구 '… 페이지 ↗' 로 끝남", " / ".join(dyn[k]["text"] for k in ["hero", "ai", "f1", "f2", "f3"] if dyn[k]))
            rep.add(dyn["hero"]["href"] == hero_g and dyn["ai"]["href"] == ai_g and dyn["f1"]["href"] == cat_g and dyn["f2"]["href"] == q_g and dyn["f3"]["href"] == q_mention_g,
                    "문장형 링크 5개 href = 실제 GenRank 페이지(스냅샷 slug 기준값과 일치)")
            rep.add(dyn["heroBottom"] <= dyn["naTop"] and dyn["naTop"] < dyn["cmpTop"], "데스크톱: #next-actions 가 Hero 바로 아래·비교 위", f"hero {dyn['heroBottom']} → next {dyn['naTop']} → cmp {dyn['cmpTop']}")
            rep.add(dyn["nextOff"]["href"] == nh_url and "카드사 공식 약관 확인" in dyn["nextOff"]["text"] and dyn["nextOff"]["target"] == "_blank" and dyn["nextOff"]["h"] >= 44,
                    "지금 할 일 ① 카드사 공식 약관 확인 ↗ = 1위 NH 카드사 공식 URL(새 창·44px)", (dyn["nextOff"]["href"] or "")[:64])
            rep.add(dyn["nextChk"]["href"] == "#checklist" and "체크리스트 3 시작" in dyn["nextChk"]["text"] and dyn["nextChk"]["h"] >= 44, "지금 할 일 ② 체크리스트 3 시작 → #checklist 앵커(44px)")
            rep.add("내 소비 링크 저장" in dyn["nextSave"]["text"] and dyn["nextSave"]["h"] >= 44, "지금 할 일 ③ 내 소비 링크 저장 버튼(44px)")
            page_x.click("#next-save-link")
            page_x.wait_for_timeout(400)
            cp = page_x.evaluate("() => navigator.clipboard.readText()")
            toast_txt = page_x.inner_text("#next-save-toast")
            rep.add("spend=" in cp and "perf=" in cp and ("seen=" + week_start) in cp and ("링크를" in toast_txt) and page_x.inner_text("#next-save-link").strip() == "링크를 저장했어요",
                    "③ 클릭 → ?spend·perf·seen=2026-12-20 담긴 공유 URL 클립보드 복사 + 즉시 토스트 피드백", cp[cp.find("?"):cp.find("?") + 74] if "?" in cp else cp[:64])
            page_x.wait_for_timeout(2000)
            rep.add(page_x.inner_text("#next-save-link").strip() == "내 소비 링크 저장", "링크 저장 버튼 문구가 잠시 뒤 원래대로 복귀")
            page_x.click("#next-checklist")
            page_x.wait_for_timeout(1800)
            chk = page_x.evaluate("() => ({hash: location.hash, top: Math.round(document.querySelector('#precheck').getBoundingClientRect().top), h: innerHeight})")
            rep.add(chk["hash"] == "#checklist" and -20 <= chk["top"] <= 200, "② 클릭 → 체크리스트(#precheck)로 스크롤 이동", str(chk))
            page_x.click('.preset-btn[data-preset="small"]')
            page_x.wait_for_timeout(500)
            sm = page_x.evaluate("""() => ({heroHref: document.getElementById('hero-genrank-page').getAttribute('href'), heroText: document.getElementById('hero-genrank-page').innerText.trim().replace(/\\s+/g, ' '), offHref: document.getElementById('next-official').getAttribute('href')})""")
            woori = tracked["woori-jeongseok2-super"]
            rep.add(sm["heroHref"] == f"{GENRANK}/e/{q(woori['slug'])}" and sm["heroText"] == f"GenRank {week_label} 우리 카드의정석 2 SUPER 페이지 ↗" and sm["offHref"].startswith("https://m.wooricard.com/"),
                    "소액 프리셋(1위 우리 카드의정석 2 SUPER) → Hero 문장 링크 문구·href 와 ① 공식 약관 URL 즉시 갱신", f"{sm['heroText']} · {sm['offHref'][:40]}")
            page_x.click('.preset-btn[data-preset="starter"]')
            page_x.wait_for_timeout(400)

            # 모바일 390: #next-actions 터치 44px·넘침 0·첫 화면 안
            ctx_xm, page_xm, err_xm = new_page(MOBILE)
            page_xm.goto(base_url, wait_until="domcontentloaded")
            page_xm.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_xm.wait_for_timeout(700)
            nam = page_xm.evaluate("""() => { const box = document.getElementById('next-actions'); const br = box.getBoundingClientRect(); const acts = ['next-official','next-checklist','next-save-link'].map(id => { const e = document.getElementById(id); const r = e.getBoundingClientRect(); return {id: id, h: Math.round(r.height), w: Math.round(r.width), clipped: e.scrollWidth > e.clientWidth + 1}; }); return {top: Math.round(br.top), bottom: Math.round(br.bottom), sw: box.scrollWidth, cw: box.clientWidth, acts: acts, title: document.getElementById('next-actions-title').innerText.trim()}; }""")
            rep.add(nam["bottom"] <= 920 and nam["top"] <= 844 and nam["top"] >= 0 and nam["sw"] <= nam["cw"] + 1 and all(a["h"] >= 44 and a["w"] >= 44 and not a["clipped"] for a in nam["acts"]) and nam["title"] == "3단계 지금 할 일",
                    "모바일 390×844: '3단계 지금 할 일' 스트립이 첫 화면 끝에 시작 · 3버튼 각 44px+ · 잘림·가로 넘침 0", f"{nam['top']}~{nam['bottom']} · {[a['w'] for a in nam['acts']]}")
            rep.add(len(err_x) == 0 and len(err_xm) == 0, "D6 문장형 링크·지금 할 일 세션 콘솔·페이지 오류 없음", "; ".join((err_x + err_xm)[:3]))
            ctx_xm.close()
            ctx_x.close()

            # README 5초 확인 — 'GenRank 링크·정적 HTML 위치' 표(줄 번호 ↔ index.html 실제 줄 대조) · D6 보강 절 · API 9종 유지
            readme_all = (ROOT / "README.md").read_text(encoding="utf-8")
            idx_lines = (ROOT / "index.html").read_text(encoding="utf-8").splitlines()
            t_pos = readme_all.find("GenRank 링크·정적 HTML 위치")
            t_end = readme_all.find("### 3. 빈 결과", t_pos) if t_pos >= 0 else -1
            d6_tbl = readme_all[t_pos:t_end] if 0 <= t_pos < t_end else ""
            rows = [ln for ln in d6_tbl.splitlines() if ln.strip().startswith("|") and "index.html:" in ln]
            pairs = []
            for ln in rows:
                mi = re.search(r"#([a-z0-9-]+)", ln)
                ml = re.search(r"`index\.html:(\d+)`", ln)
                if mi and ml:
                    pairs.append((mi.group(1), int(ml.group(1)), ln))
            rows_ok = len(pairs) >= 5 and all(0 < n <= len(idx_lines) and ('id="' + aid + '"') in idx_lines[n - 1] for aid, n, _ in pairs)
            rep.add(rows_ok, "README 5초 확인 'GenRank 링크·정적 HTML 위치' 표 — 인용 index.html 줄 번호가 실제 줄(id=\"…\")과 일치", f"{len(pairs)}행")
            tbl_lines = d6_tbl.splitlines()
            tbl_urls_ok = all(any(("#" + aid) in ln and ah in ln for ln in tbl_lines) for aid, ah, _ in static_links)
            rep.add(tbl_urls_ok and ("/e/nh-" in d6_tbl) and ("/e/" in d6_tbl) and ("/q/" in d6_tbl) and ("/c/" in d6_tbl),
                    "README 링크 표에 실제 GenRank URL(/e/ · /q/ · /c/) 병기 — 표 행 ↔ URL 일치")
            rep.add(0 <= readme_all.find("## 심사위원 5초 확인") < t_pos < t_end < readme_all.find("## 사용 도구와 실행 방법") and readme_all.find("### 2. 호출하는 GenRank API v2 전체 URL") < t_pos,
                    "README 링크 표가 5초 확인 블록 안 · API 9종 절 바로 다음(2b) — API 9종 목록은 그대로 유지")
            rep.add(("D6 보강" in head_part) and ("지금 할 일" in head_part) and ("#next-actions" in head_part) and ("#hero-genrank-page" in head_part),
                    "README 상단에 D6 보강 절(명시적 문장형 GenRank 링크 · 지금 할 일 3단계) 표기")

            # ── 13f. D7 보강 — GenRank API 지표를 Hero·#quick-verdict에 직접 · 링크 옆 1줄 미리보기 · README 상단 실제 화면
            rep.section("13f. D7 보강 — GenRank API 순위·점수·질문 언급을 Hero·#quick-verdict에 직접 · 링크 옆 1줄 미리보기 · README 상단 실제 화면")
            nh_o = tracked["nh-bareun-flex"]
            ml_o = tracked["shinhan-mr-life"]
            wo_o = tracked["woori-jeongseok2-super"]

            def _sc(o):
                return f"{float(o['score']):.1f}"

            def _top_mentions(card_name):
                best_m = None
                for qq in snap["questions"]:
                    for tt in qq.get("top", []):
                        if tt.get("name") == card_name and int(tt.get("mentions_4w", 0)) > 0:
                            if best_m is None or int(tt["mentions_4w"]) > int(best_m["mentions_4w"]):
                                best_m = tt
                return best_m

            def _norm(s):
                return " ".join(s.split())

            nh_m = _top_mentions("NH 올바른 FLEX")
            wo_m = _top_mentions("우리 카드의정석 2 SUPER")
            exp_role = f"GenRank API {nh_o['rank']}위·{_sc(nh_o)}점 × 내 소비 1년 순혜택 1위"
            exp_pair = f"GenRank API 종합 {nh_o['rank']}위·{_sc(nh_o)}점 · 질문 {nh_m['mentions_4w']}회({nh_m['models']}개 AI) × AI 1위 {_sc(ml_o)}점 · 카드사 약관 실손익 +290,000원"
            exp_hprev = f"이 페이지: NH 올바른 FLEX · 종합 {nh_o['rank']}위 · {_sc(nh_o)}점 (GenRank {week_label} API)"
            exp_aprev = f"이 페이지: 신한카드 Mr.Life · 종합 {ml_o['rank']}위 · {_sc(ml_o)}점 (GenRank {week_label} API)"
            pair_slice = raw_html[raw_html.find('<p id="hero-api-pair"'):raw_html.find('<p class="hero-genrank-line"')]
            pair_plain = _norm(html_to_text(pair_slice))
            rep.add('id="hero-api-pair"' in raw_html and pair_plain == exp_pair,
                    "생 HTML Hero 안 'GenRank API 지표 × 약관 실손익' 두 줄 베이크 — 순위·점수·질문 언급 전부 week-latest.json 실제 값", pair_plain[:96])
            rep.add(f'<p id="hero-role" class="hero-role">{exp_role}</p>' in raw_html,
                    "생 HTML Hero 첫 줄 = GenRank API 순위·점수 × 내 소비 1년 순혜택 1위", exp_role)
            rep.add(f'id="hero-genrank-preview" class="genrank-page-preview">{exp_hprev}</span>' in raw_html and f'id="ai-genrank-preview" class="genrank-page-preview">{exp_aprev}</span>' in raw_html,
                    "생 HTML 문장형 링크 옆 1줄 미리보기 2개 — 이 페이지의 실제 카드명·종합 순위·점수(GenRank API 값)", f"{exp_hprev} / {exp_aprev}")
            rep.add("GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위" in plain,
                    "생 HTML 맨 위 결론 1줄에도 GenRank API 순위·점수 포함 — 크롤러·JS 꺼짐 상태에서도 읽힘")

            ctx_7, page_7, err_7 = new_page(DESKTOP)
            page_7.goto(base_url, wait_until="domcontentloaded")
            page_7.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_7.wait_for_timeout(700)
            d7 = page_7.evaluate("""() => {
              const t = s => { const e = document.querySelector(s); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
              const hl = document.querySelector('#hero-genrank-page'); const al = document.querySelector('#ai-genrank-page');
              const el = document.querySelector('#hero-api-pair');
              return {
                role: t('#hero-role'), pair: t('#hero-api-pair'), hprev: t('#hero-genrank-preview'), aprev: t('#ai-genrank-preview'),
                qmain: t('#qv-main'), qsub: t('#qv-sub'),
                heroLinkNext: hl.nextElementSibling ? hl.nextElementSibling.id : null,
                aiLinkNext: al.nextElementSibling ? al.nextElementSibling.id : null,
                pairRows: el.querySelectorAll('.hap-row').length,
                pairFsz: parseFloat(getComputedStyle(el).fontSize),
                prevFsz: parseFloat(getComputedStyle(document.querySelector('#hero-genrank-preview')).fontSize),
                pairInHero: document.querySelector('#hero-card').contains(el),
              };
            }""")
            rep.add(d7["role"] == exp_role and d7["pair"] == exp_pair,
                    "데스크톱 동적 — Hero 첫 줄·API 지표×약관 실손익 두 줄이 week-latest.json 값과 문자 단위 일치", f"{d7['role']} / {d7['pair'][:80]}")
            rep.add(d7["hprev"] == exp_hprev and d7["aprev"] == exp_aprev and d7["heroLinkNext"] == "hero-genrank-preview" and d7["aiLinkNext"] == "ai-genrank-preview",
                    "동적 1줄 미리보기 2개 — Hero·비교 문장형 링크 바로 옆(같은 <p> 다음 요소)에 실제 페이지 내용 + (GenRank 2026-52 API)")
            rep.add(d7["pairInHero"] and d7["pairRows"] == 2 and d7["pairFsz"] >= 13 and d7["prevFsz"] >= 13,
                    "Hero 안 #hero-api-pair 두 줄(GenRank API 지표 / × AI 1위 점수 · 카드사 약관 실손익) · 글자 13px+", f"rows {d7['pairRows']} · fs {d7['pairFsz']}/{d7['prevFsz']}")
            rep.add("GenRank API 24위·33.9점 × 내 소비 55만 원 → 1위 NH 올바른 FLEX +290,000원/년" in d7["qmain"] and "AI 1위 신한카드 Mr.Life(1위·165.9점)" in d7["qsub"],
                    "데스크톱 #quick-verdict — GenRank API 순위·점수가 주 문장 + AI 1위 점수 문장에 직접", d7["qmain"])

            page_7.click('.preset-btn[data-preset="small"]')
            page_7.wait_for_timeout(500)
            d7s = page_7.evaluate("""() => { const t = s => { const e = document.querySelector(s); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }; return {role: t('#hero-role'), pair: t('#hero-api-pair'), hprev: t('#hero-genrank-preview'), aprev: t('#ai-genrank-preview'), qmain: t('#qv-main')}; }""")
            exp_role_s = f"GenRank API {wo_o['rank']}위·{_sc(wo_o)}점 × 내 소비 1년 순혜택 1위"
            exp_pair_s = f"GenRank API 종합 {wo_o['rank']}위·{_sc(wo_o)}점 · 질문 {wo_m['mentions_4w']}회({wo_m['models']}개 AI) × AI 1위 {_sc(ml_o)}점 · 카드사 약관 실손익 +10,800원"
            exp_hprev_s = f"이 페이지: 우리 카드의정석 2 SUPER · 종합 {wo_o['rank']}위 · {_sc(wo_o)}점 (GenRank {week_label} API)"
            rep.add(d7s["role"] == exp_role_s and d7s["pair"] == exp_pair_s and d7s["hprev"] == exp_hprev_s and d7s["aprev"] == exp_aprev and d7s["qmain"].startswith(f"GenRank API {wo_o['rank']}위·{_sc(wo_o)}점 × 내 소비 26만 원 → 1위 우리 카드의정석 2 SUPER"),
                    "소액 프리셋 → Hero 첫 줄·API 지표 줄·미리보기·결론 1줄이 우리 카드의정석 2 SUPER(7위·77.5점 · 질문 18회)로 즉시 갱신", f"{d7s['role']} / {d7s['hprev']}")
            page_7.click('.preset-btn[data-preset="starter"]')
            page_7.wait_for_timeout(400)
            rep.add(page_7.inner_text("#hero-genrank-preview").strip() == exp_hprev and page_7.inner_text("#hero-role").strip() == exp_role,
                    "스타터 프리셋으로 되돌리면 Hero API 지표·미리보기가 NH 올바른 FLEX 값으로 복귀")
            rep.add(len(err_7) == 0, "D7 데스크톱 세션 콘솔·페이지 오류 없음", "; ".join(err_7[:3]))
            ctx_7.close()

            ctx_7m, page_7m, err_7m = new_page(MOBILE)
            page_7m.goto(base_url, wait_until="domcontentloaded")
            page_7m.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_7m.wait_for_timeout(700)
            m7 = page_7m.evaluate("""() => {
              const el = document.querySelector('#hero-api-pair');
              const r = el.getBoundingClientRect();
              const rows = [...el.querySelectorAll('.hap-row')].map(x => { const b = x.getBoundingClientRect(); return {t: Math.round(b.top), b: Math.round(b.bottom), w: Math.round(b.width), sw: x.scrollWidth, cw: x.clientWidth}; });
              const pv = document.querySelector('#hero-genrank-preview');
              const qm = document.querySelector('#qv-main');
              const lines = e => Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight));
              const hl = document.querySelector('#hero-genrank-page').getBoundingClientRect();
              const pr = pv.getBoundingClientRect();
              return {h: Math.round(r.height), w: Math.round(r.width), sw: el.scrollWidth, cw: el.clientWidth, rows: rows, pvSw: pv.scrollWidth, pvCw: pv.clientWidth, pvLines: lines(pv), qmLines: lines(qm), pvBelowLink: Math.round(pr.top) >= Math.round(hl.bottom) - 18, heroRoleSw: document.querySelector('#hero-role').scrollWidth, heroRoleCw: document.querySelector('#hero-role').clientWidth};
            }""")
            rep.add(m7["sw"] <= m7["cw"] + 1 and len(m7["rows"]) == 2 and all(x["sw"] <= x["cw"] + 1 and x["w"] <= m7["w"] + 1 for x in m7["rows"]) and m7["heroRoleSw"] <= m7["heroRoleCw"] + 1,
                    "모바일 390: Hero API 지표×약관 실손익 두 줄 모두 카드 안 · 가로 넘침 0", f"h={m7['h']} · rows={[x['w'] for x in m7['rows']]}")
            rep.add(m7["pvSw"] <= m7["pvCw"] + 1 and m7["pvLines"] == 2 and m7["qmLines"] == 2 and m7["pvBelowLink"],
                    "모바일 390: 미리보기 1문장(2줄 자연 줄바꿈) · 결론 1줄 본문 2줄 + AI 1위 점수 1줄", f"pv {m7['pvLines']}줄 · qv-main {m7['qmLines']}줄")
            rep.add(len(err_7m) == 0, "D7 모바일 세션 콘솔·페이지 오류 없음", "; ".join(err_7m[:3]))
            ctx_7m.close()

            # README — D7 보강 절 · 상단 5초 확인 블록에 D7 실제 화면 캡처(390×844 · 1280×800 · 터치 44px)
            top_pos = readme_all.find("## 심사위원 5초 확인")
            top_end = readme_all.find("## 사용 도구와 실행 방법")
            top_block = readme_all[top_pos:top_end] if 0 <= top_pos < top_end else ""
            rep.add(("D7 보강" in readme_all) and ("#hero-api-pair" in readme_all) and ("hero-genrank-preview" in readme_all) and ("AI 1위 165.9점" in readme_all),
                    "README에 D7 보강 절 — Hero GenRank API 지표×약관 실손익 · 링크 옆 1줄 미리보기 표기")
            rep.add('<img src="data/ui-mobile-390.png"' in top_block and '<img src="data/ui-desktop-1280.png"' in top_block and "390×844" in top_block and "1280×800" in top_block and "터치 44px" in top_block,
                    "README 상단 5초 확인 블록에 D7 실제 화면 캡처 2장(모바일 390×844 · 데스크톱 1280×800) + 터치 대상 44px 이상 캡션")
            rep.add(0 <= top_pos < readme_all.find('<img src="data/ui-mobile-390.png"') < top_end,
                    "README 상단 실제 화면 캡처가 '심사위원 5초 확인' 블록 안 — 디자인과 만듦새 반응형 근거를 첫 화면에서 확인")
            rep.add(("API 9종" in top_block) and ("GenRank 링크·정적 HTML 위치" in top_block) and ("index.html:" in top_block),
                    "D7에서도 README 5초 확인의 GenRank API v2 URL 9종 절·링크 위치 표 그대로 유지")

            # ── 13g. D8 — 반전 헤드라인 · 발견 3 API 재편 · 다음 측정 알림 줄 · 출처 앵커 · 휴대폰 실측 증거
            rep.section("13g. D8 — 반전 헤드라인(h1) · 발견 3 GenRank API 재편 · 다음 측정 알림 줄 · 출처 앵커 · 휴대폰 실측 증거")
            rep.add('id="context-line"' in raw_html and "첫 월급 받은 날 밤, 카드 발급 전" in plain,
                    "맥락 한 줄 '첫 월급 받은 날 밤, 카드 발급 전' — 헤드라인 바로 위")
            rep.add('<h1 id="hero-title" class="reversal-title">AI 6곳 카드 추천 채점 — AI 1위 신한카드 Mr.Life(165.9점)를 믿었으면 연 101,000원 손해 · API 24위 NH 올바른 FLEX가 55만 원엔 +290,000원</h1>' in raw_html,
                    "생 HTML h1 = D9 반전 헤드라인 한 문장(AI 6곳 카드 추천 채점 — AI 1위 165.9점 믿었으면 101,000원 손해 → API 24위 NH +290,000원)")
            rep.add('id="measure-strip"' in raw_html and "다음 측정" in plain and "그때 AI 1위가 바뀌면 이 계산도 바뀝니다" in plain and 'id="measure-ics"' in raw_html and 'id="measure-change"' in raw_html and "?seen=2026-12-13" in raw_html,
                    "입력창 위 다음 측정 알림 줄(12-27 · 바뀌면 이 계산도 바뀝니다) + .ics + 지난주와 달라진 점 링크")
            rep.add('id="pages-strip"' in raw_html and raw_html.find('id="pages-strip"') < raw_html.find('id="pages-nav"'),
                    "접힌 <details> 밖에 하위 페이지 바로 가기(#pages-strip) — 푸터 접힌 목록보다 먼저")
            rep.add('id="phone-rules"' in raw_html and raw_html.count('<pre class="phone-rules-css">') == 1 and 'id="phone-rules-audit"' in raw_html,
                    "첫 HTML 안 접힌 <details id=\"phone-rules\"> — 핵심 CSS 코드 원문 + 실측 요약 줄")
            rep.add('id="qv-src"' in raw_html and "출처: GenRank.com ↗ · 2026-52" in plain,
                    "결론 숫자 옆 짧은 출처 앵커 '출처: GenRank.com ↗ · 2026-52' (#qv-src)")

            ctx_g, page_g, err_g = new_page(MOBILE)
            page_g.goto(base_url, wait_until="domcontentloaded")
            page_g.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_g.wait_for_timeout(700)
            d8g = page_g.evaluate("""() => {
              const t = s => { const e = document.querySelector(s); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
              const links = [...document.querySelectorAll('#pages-strip a')].map(a => ({h: Math.round(a.getBoundingClientRect().height), href: a.getAttribute('href'), txt: a.innerText.trim()}));
              const pr = document.querySelector('#phone-rules');
              const pre = pr.querySelector('.phone-rules-css');
              const holder = pr.closest('details');
              let hiddenByDetails = false; { let n = pre; while (n) { if (n.tagName === 'DETAILS' && !n.open) hiddenByDetails = true; n = n.parentElement; } }
              return {
                strip: t('#measure-strip'), ics: document.getElementById('measure-ics').getAttribute('href'), chg: document.getElementById('measure-change').getAttribute('href'),
                qvSrc: (document.getElementById('qv-src') || {}).getAttribute ? {href: document.getElementById('qv-src').getAttribute('href'), h: Math.round(document.getElementById('qv-src').getBoundingClientRect().height), txt: document.getElementById('qv-src').innerText.trim()} : null,
                links: links, stripVisibleOutsideDetails: !document.querySelector('#pages-strip').closest('details'),
                phoneOpen: pr.open, phoneSummaryH: Math.round(pr.querySelector('summary').getBoundingClientRect().height), preFont: parseFloat(getComputedStyle(pre).fontSize), preHidden: hiddenByDetails,
                sw: document.documentElement.scrollWidth, iw: innerWidth
              };
            }""")
            rep.add("다음 측정 12-27(일) — 그때 AI 1위가 바뀌면 이 계산도 바뀝니다" in d8g["strip"] and d8g["ics"] == "revisit.ics" and d8g["chg"] == "?seen=2026-12-13",
                    "모바일 실측: 알림 줄 문구·href 일치 (revisit.ics · ?seen=2026-12-13)", d8g["strip"])
            rep.add(d8g["qvSrc"] is not None and d8g["qvSrc"]["txt"] == "출처: GenRank.com ↗ · 2026-52" and d8g["qvSrc"]["href"] == cat_url_gr and d8g["qvSrc"]["h"] >= 44,
                    "출처 앵커 #qv-src — 실측 터치 44px+ · GenRank 카테고리 원문 링크", str(d8g["qvSrc"]))
            rep.add(len(d8g["links"]) == 4 and all(l["h"] >= 44 for l in d8g["links"]) and d8g["stripVisibleOutsideDetails"] and any("cards/" in l["href"] for l in d8g["links"]) and any("questions/" in l["href"] for l in d8g["links"]) and any("categories/" in l["href"] for l in d8g["links"]),
                    "접힘 밖 하위 페이지 링크 4개(cards·questions·categories) 터치 44px+", "; ".join(l["txt"] for l in d8g["links"]))
            rep.add(d8g["phoneOpen"] is False and d8g["phoneSummaryH"] >= 44 and d8g["preFont"] >= 13 and d8g["preHidden"] is True and d8g["sw"] <= d8g["iw"] + 1,
                    "휴대폰 규칙 <details> 기본 접힘 · 요약 줄 44px+ · 코드 글자 13px+ · 가로 넘침 0", f"summary {d8g['phoneSummaryH']}px · pre {d8g['preFont']}px")
            rep.add(len(err_g) == 0, "D8 모바일 세션 콘솔·페이지 오류 없음", "; ".join(err_g[:3]))
            ctx_g.close()

            pa_path = ROOT / "docs" / "phone-audit.md"
            pa_txt = pa_path.read_text(encoding="utf-8") if pa_path.exists() else ""
            rep.add(pa_path.exists() and "390×844" in pa_txt and "360×740" in pa_txt and "0px" in pa_txt and "44px" in pa_txt and ("통과" in pa_txt) and "FAIL" not in pa_txt,
                    "docs/phone-audit.md — 390×844·360×740 실측표(가로 넘침 0px · 터치 44px · 전부 통과)", f"{len(pa_txt)}자")
            rep.add((ROOT / "scripts" / "phone_audit.py").exists() and "phone_audit.py" in readme_all and "docs/phone-audit.md" in readme_all and "390×844 · 360×740" in readme_all,
                    "scripts/phone_audit.py + README 최상단 1b 휴대폰 실측표")
            rep.add("D8 보강" in readme_all and "reversal-title" in readme_all and "citations.source_mix" in readme_all and "questions[].top" in readme_all,
                    "README에 D8 보강 절 — 반전 헤드라인 · 발견 3 API 필드 재편 기록")

            # ── 13h. D9 — AI 6곳 카드 추천 채점표 · 실시간 재채점 · 4주 추이
            rep.section("13h. D9 — AI 6곳 카드 추천 채점표(first_choices × matrix × 약관 × 내 소비) · 실시간 재채점 · 4주 추이")
            rep.add('id="ai-grade"' in raw_html and 'id="ai-grade-title"' in raw_html and "AI 6곳 카드 추천 채점표" in plain and 'id="ai-grade-body">' in raw_html,
                    "생 HTML에 'AI 6곳 카드 추천 채점표' 섹션 + 베이크된 본문(#ai-grade-body)")
            rep.add(raw_html.find('id="ai-compare"') < raw_html.find('id="ai-grade"') < raw_html.find('id="traps"'),
                    "채점표 위치 — Hero·GenRank 1위 비교 바로 아래(2번째 화면), 약관 교차 함정(#traps) 위")
            rep.add(raw_html.count('class="ai-grade-row"') == 6,
                    "생 HTML에 AI 6곳 채점 행 6개", f"{raw_html.count('class=\"ai-grade-row\"')}행")
            rep.add(all(n_ in plain for n_ in ["Claude Haiku 5.5", "Gemini 3.5 Flash-Lite", "GPT-6 Luna", "Google AI Overviews", "Naver AI Briefing", "Naver AI Tab"]),
                    "AI 6곳 이름 — GenRank API matrix.surfaces 원문 이름 그대로(발명 0)")
            rep.add("사회초년생 월 55만 원 원픽 1등: 신한카드 Mr.Life (+189,000원 · AI 4곳 Claude·Gemini·Google AI 개요·네이버 AI 브리핑)" in plain
                    and "꼴찌: 네이버 AI탭 삼성카드 & MILEAGE PLATINUM (스카이패스) (+21,400원)" in plain
                    and "내 지갑 1위 NH 올바른 FLEX (+290,000원)를 픽한 AI 0곳" in plain,
                    "베이크된 1등 AI 한 문장 — 사회초년생 55만 원: Mr.Life 픽 AI 4곳 1등 +189,000원 · 꼴찌 네이버 AI탭 삼성 MILEAGE +21,400원 · 내 1위 픽 AI 0곳")
            rep.add("AI 합의도 — 1순위를 낸 4곳이 4갈래로 분열(합의도 17%)" in plain and "우리 8장 4주 최다 언급은 3갈래(신한카드 Mr.Life 4곳 · 합의도 67%)" in plain,
                    "AI 합의도/분열 지수 — 1순위 4갈래(17%) · 우리 8장 최다 언급 3갈래(Mr.Life 4곳·67%)")
            rep.add("A 정답 근접" in plain and "B 보통" in plain and "C 어긋남" in plain and "GenRank 1위 → 내 지갑 2위" in plain and "Δ +1" in plain and "Δ +3" in plain and "Δ +5" in plain,
                    "등급 배지 A 정답 근접 / B 보통 / C 어긋남 + 순위 격차 Δ(+1 · +3 · +5) 베이크")
            rep.add("4주 최다 언급 12/32" in plain and "4주 최다 언급 6/32" in plain and "4주 최다 언급 7/32" in plain and "1순위 픽 그대로 · 4주 12/32" in plain,
                    "AI별 채점 카드 — first_choices 1순위(우리 8장 안=Gemini Mr.Life) · matrix 4주 언급(12/32·6/32·7/32)")
            rep.add("롯데카드 LOCA LIKIT 1.2" in plain and "신한카드 처음 (Chum)" in plain and "NH농협 NH20 해봄카드" in plain and "청춘대로 톡톡카드" in plain
                    and "카드 이름 없음" in plain and "계산 범위 밖" in plain and "우리 8장 안" in plain,
                    "1순위 픽 4곳은 '계산 범위 밖'으로 정직하게 표시 · Gemini 1순위 Mr.Life만 '우리 8장 안'")
            rep.add("4주 추이 — 어떤 AI 추천이 흔들렸나" in plain and "159.2 → 161.6 → 172.8 → 165.9점" in plain and "115.7 → 109.1 → 106.7 → 99.8점" in plain
                    and "가장 크게 흔들린 추천: 삼성카드 & MILEAGE PLATINUM (스카이패스)" in plain and "−15.9점" in plain,
                    "4주 추이 — GenRank API history.series 최근 4주(11-29→12-20) · 가장 흔들린 추천 삼성 MILEAGE −15.9점")
            rep.add("최근 4주(2026-11-29~2026-12-20)" in plain and "4주 창(2026-11-29~2026-12-20)" in plain
                    and all((fld in raw_html) for fld in ["first_choices.surfaces[].first", "matrix.rows[].cells[].mentions", "tracked_overall[].rank", "questions[].top[].mentions_4w", "history.series", "citations.source_mix"]),
                    "GenRank API 필드 6종 명시(first_choices·matrix.rows[].cells[].mentions·tracked_overall·questions[].top·history.series·citations.source_mix) + 4주 날짜")
            q_links = raw_html.count("/q/financial-creditcards-best-general-6")
            e_links = raw_html.count("genrank.com/ko-kr/e/")
            cat_links = raw_html.count("genrank.com/ko-kr/c/services-financial-creditcards")
            rep.add(q_links >= 7 and cat_links >= 3 and 'id="ai-grade-q-link"' in raw_html and 'id="ai-grade-cat-link"' in raw_html,
                    "GenRank.com 링크 — 질문 원문(채점표 안 6행+1) · 실시간 벤치마크(/c/) · 카드별 /e/ 페이지", f"q={q_links} cat={cat_links} e={e_links}")
            rep.add("D9 보강" in readme_all and "AI 6곳 카드 추천 채점표" in readme_all and "matrix.rows[].cells[].mentions" in readme_all and "history.series" in readme_all,
                    "README에 D9 보강 절 — AI 6곳 채점표·API 필드·4주 추이 기록")
            rep.add('type="application/ld+json"' in raw_html and '"@type":"FAQPage"' in raw_html and "AI 6곳 카드 추천 채점표란 무엇인가요?" in raw_html and "소비가 적으면 결과가 어떻게 바뀌나요?" in raw_html,
                    "검색 노출 — FAQPage JSON-LD 구조화 데이터 5문항(GenRank API·AI 6곳 채점·4주 추이) + semantic h1·h2")
            rep.add('<title>AI 6곳 카드 추천 채점기 · 내 소비 55만 원엔 어느 AI가 맞았나 — 첫 카드 손익계산서</title>' in raw_html
                    and 'property="og:title" content="AI 6곳 카드 추천 채점기' in raw_html and 'property="og:description" content="AI 6곳 카드 추천 채점기' in raw_html
                    and 'name="description" content="첫 월급 받고 첫 신용카드를 만들기 직전, AI 6곳 카드 추천 채점기' in raw_html,
                    "검색 노출 — <title>·meta description·og:title·og:description 모두 D9 AI 6곳 채점기 문구")
            pa_txt2 = (ROOT / "docs" / "phone-audit.md").read_text(encoding="utf-8") if (ROOT / "docs" / "phone-audit.md").exists() else ""
            rep.add("AI 6곳 카드 추천 채점" in pa_txt2 and "55만 원엔 +290,000원" in pa_txt2,
                    "docs/phone-audit.md h1 문장이 D9 헤드라인과 일치")

            ctx_h, page_h, err_h = new_page(DESKTOP)
            page_h.goto(base_url, wait_until="domcontentloaded")
            page_h.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_h.wait_for_timeout(800)
            D9_JS = """() => {
              const t = s => { const e = document.querySelector(s); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
              const rows = [...document.querySelectorAll('#ai-grade-list .ai-grade-row')].map(li => ({
                model: li.dataset.modelId, card: li.dataset.gradedCard, grade: li.dataset.grade, net: Number(li.dataset.net),
                txt: li.innerText.replace(/\\s+/g, ' ').trim(),
                links: [...li.querySelectorAll('a')].map(a => ({h: a.href, hh: Math.round(a.getBoundingClientRect().height)}))
              }));
              return {winner: t('#ai-grade-winner'), consensus: t('#ai-grade-consensus'), rows: rows, trend: t('#ai-grade-trend'),
                      fields: t('#ai-grade-fields'), nLinks: document.querySelectorAll('#ai-grade a').length};
            }"""
            d9_0 = page_h.evaluate(D9_JS)
            rep.add(len(d9_0["rows"]) == 6 and [r_["net"] for r_ in d9_0["rows"]] == [189000, 189000, 189000, 189000, 32000, 21400]
                    and [r_["grade"] for r_ in d9_0["rows"]] == ["A", "A", "A", "A", "B", "C"],
                    "동적 채점표 6행 — 스타터 55만 원: Mr.Life 4곳 +189,000원 A · Deep Oil +32,000원 B · 삼성 MILEAGE +21,400원 C",
                    str([(r_["model"], r_["net"], r_["grade"]) for r_ in d9_0["rows"]]))
            rep.add(all(len(r_["links"]) == 2 and all("genrank.com" in l_["h"] for l_ in r_["links"]) and all(l_["hh"] >= 44 for l_ in r_["links"]) for r_ in d9_0["rows"]) and d9_0["nLinks"] >= 15,
                    "채점 행마다 GenRank.com 링크 2개(질문 응답 원문 · 카드 페이지) + 모두 터치 44px+", f"{d9_0['nLinks']}링크")
            rep.add("원픽 1등: 신한카드 Mr.Life (+189,000원 · AI 4곳" in (d9_0["winner"] or ""),
                    "동적 1등 AI 문장 — 스타터 프리셋", (d9_0["winner"] or "")[:90])
            page_h.click('.preset-btn[data-preset="small"]')
            page_h.wait_for_timeout(500)
            d9_1 = page_h.evaluate(D9_JS)
            small_nets = sorted([r_["net"] for r_ in d9_1["rows"]])
            rep.add("AI 6곳 채점 카드가 전부 손해" in (d9_1["winner"] or "") and "1등: 신한카드 Deep Oil (−10,000원 · AI 1곳 GPT-6)" in (d9_1["winner"] or "")
                    and "꼴찌: 신한카드 Mr.Life (−15,000원 · AI 4곳" in (d9_1["winner"] or "") and "내 지갑 1위 우리 카드의정석 2 SUPER (+10,800원)를 픽한 AI 0곳" in (d9_1["winner"] or ""),
                    "소액 소비(26만 원)로 바꾸면 즉시 재채점 — AI 6곳 채점 카드 전부 손해 · 1등 GPT-6 Luna(Deep Oil −10,000원)", (d9_1["winner"] or "")[:120])
            rep.add(d9_1["rows"][0]["model"] == "openai/gpt-6-luna" and d9_1["rows"][0]["net"] == -10000 and small_nets == [-15000, -15000, -15000, -15000, -14600, -10000]
                    and all(r_["grade"] == "C" for r_ in d9_1["rows"]),
                    "실시간 AI 순위 교체 — 소액 소비에선 GPT-6 Luna가 1위(공동 아님) · 전원 C 어긋남",
                    str([(r_["model"], r_["net"], r_["grade"]) for r_ in d9_1["rows"]]))
            rep.add(any("Δ +7" in r_["txt"] for r_ in d9_1["rows"]) and any("GenRank 1위 → 내 지갑 8위" in r_["txt"] for r_ in d9_1["rows"]),
                    "소액 소비에서 Mr.Life Δ +7(GenRank 1위 → 내 지갑 8위) 재계산")
            page_h.click('.preset-btn[data-preset="driver"]')
            page_h.wait_for_timeout(500)
            d9_2 = page_h.evaluate(D9_JS)
            rep.add("원픽 1등: 신한카드 Mr.Life (+267,300원 · AI 4곳" in (d9_2["winner"] or "") and "꼴찌: 네이버 AI탭 삼성카드 & MILEAGE PLATINUM (스카이패스) (+143,800원)" in (d9_2["winner"] or "")
                    and [r_["net"] for r_ in d9_2["rows"]] == [267300, 267300, 267300, 267300, 224000, 143800] and all(r_["grade"] == "A" for r_ in d9_2["rows"]),
                    "주유 많은 직장인(96만 원) — Mr.Life +267,300원 1등 · Deep Oil +224,000원 · 삼성 MILEAGE +143,800원, 3갈래 모두 A 정답 근접",
                    str([(r_["model"], r_["net"], r_["grade"]) for r_ in d9_2["rows"]]))
            page_h.click('.preset-btn[data-preset="starter"]')
            page_h.wait_for_timeout(400)
            page_h.evaluate("() => document.querySelector('#ai-grade').scrollIntoView({block: 'start'})")
            page_h.wait_for_timeout(400)
            page_h.screenshot(path=str(ROOT / "data" / "ui-desktop-1280-aigrade.png"), full_page=False)
            rep.add(len(err_h) == 0, "D9 채점표 데스크톱 세션 콘솔·페이지 오류 없음", "; ".join(err_h[:3]))
            ctx_h.close()

            ctx_i, page_i, err_i = new_page(MOBILE)
            page_i.goto(base_url, wait_until="domcontentloaded")
            page_i.wait_for_selector("#result-main:not([hidden])", timeout=8000)
            page_i.wait_for_timeout(800)
            mi = page_i.evaluate("""() => {
              const el = document.querySelector('#ai-grade');
              const r = el.getBoundingClientRect();
              const all = [...el.querySelectorAll('*')].filter(e => e.getClientRects().length);
              let minFs = 99; all.forEach(e => { if ([...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) { const fs = parseFloat(getComputedStyle(e).fontSize); if (fs < minFs) minFs = fs; } });
              const links = [...el.querySelectorAll('a')].map(a => ({h: Math.round(a.getBoundingClientRect().height), w: Math.round(a.getBoundingClientRect().width)}));
              return {sw: document.documentElement.scrollWidth, iw: innerWidth, top: Math.round(r.top), bottom: Math.round(r.bottom), minFs: minFs, minLink: Math.min(...links.map(l => l.h)), nLinks: links.length,
                      wide: all.map(e => e.getBoundingClientRect().right).reduce((a, b) => Math.max(a, b), 0)};
            }""")
            rep.add(mi["sw"] <= mi["iw"] + 1 and mi["wide"] <= mi["iw"] + 1, "모바일 390 채점표 가로 넘침 0px", f"scrollWidth {mi['sw']}/{mi['iw']} · maxRight {mi['wide']:.0f}")
            rep.add(mi["minFs"] >= 13 and mi["minLink"] >= 44, "모바일 390 채점표 최소 글자 13px+ · 링크 터치 44px+", f"minFont {mi['minFs']}px · minLink {mi['minLink']}px · {mi['nLinks']}링크")
            rep.add(mi["top"] > 844 and mi["top"] < 1700, "모바일 390: 채점표가 2번째 화면에 시작(첫 화면 Hero 아래)", f"{mi['top']}~{mi['bottom']}")
            page_i.evaluate("() => document.querySelector('#ai-grade').scrollIntoView({block: 'start'})")
            page_i.wait_for_timeout(400)
            page_i.screenshot(path=str(ROOT / "data" / "ui-mobile-390-aigrade.png"), full_page=False)
            rep.add(len(err_i) == 0, "D9 채점표 모바일 세션 콘솔·페이지 오류 없음", "; ".join(err_i[:3]))
            ctx_i.close()

            # ── 14. 내부 검증 숫자 비노출 정합 · 페이지 오류
            rep.section("14. 본문 내부 검증 숫자 비노출 · 출처 표기 · 페이지 오류")
            rep.add(len(errors) == 0 and len(err_d) == 0, "콘솔·페이지 오류 없음(전체 세션)", "; ".join((errors + err_d)[:4]))
            btn_label = page_d.inner_text("#open-docs").strip()
            rep.add(btn_label == "출처·근거 보기" and re.search(r"검증 \d+/\d+", page_d.inner_text("body")) is None,
                    "푸터 버튼·본문에 내부 검증 숫자(검증 N/N) 0", btn_label)
            verify_line_dom = page_d.evaluate("() => document.getElementById('verify-line').textContent")
            rep.add("GenRank.com" in verify_line_dom and "2026-52" in verify_line_dom and "검증 " not in verify_line_dom and "SHA-256" not in verify_line_dom,
                    "모달 출처 줄에 내부 검증 수치 0 · GenRank 스냅샷 표기", verify_line_dom)
            rep.add("피드백" not in page_d.inner_text("body") and "검증 통과" not in page_d.inner_text("body"), "보고서식 문구('피드백'·'검증 통과') 본문 0")

            ctx_d.close()
            browser.close()
    finally:
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rep.text(), encoding="utf-8")
    print(f"\n리포트 저장: {out_path}")
    print(f"결과: {rep.passed}/{rep.passed + rep.failed} 통과, {rep.failed} 실패")
    return 0 if rep.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
