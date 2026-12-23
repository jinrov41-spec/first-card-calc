#!/usr/bin/env python3
"""첫 카드 손익계산서 — 휴대폰 실측 감사(phone audit · D13 인기 착시 판독기 · GenRank API 종합 순위 vs 내 지갑 순위).

Playwright Chromium으로 390×844 · 360×740 두 휴대폰 화면을 실제로 열어
가로 넘침(px) · 첫 화면에 보이는 요소(인기 착시 제목 h1 · 월 지출 슬라이더 · 최대 착시 결과 문장) ·
터치 대상 높이(px) · 글자 대비(명도비) · 최소 글자 크기(px)를 재고,
리뷰어가 그대로 읽을 수 있는 `docs/phone-audit.md`를 만든다.

    python3 scripts/phone_audit.py --out docs/phone-audit.md
    python3 scripts/phone_audit.py --url https://jinrov41-spec.github.io/first-card-calc/

종료 코드: 모두 기준 통과 0, 하나라도 미달 1. API 키·로그인·비용 없음.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import pathlib
import socketserver
import threading

try:
    from playwright.sync_api import sync_playwright
except ImportError as err:  # pragma: no cover
    raise SystemExit("error: playwright가 필요합니다 (pip install playwright && playwright install chromium)")
    raise

ROOT = pathlib.Path(__file__).resolve().parent.parent
VIEWPORTS = [(390, 844), (360, 740)]

# 휴대폰 감사 공통 JS — 보이는 텍스트 노드만 센다(숨김·sr-only 제외)
PHONE_JS = r"""
() => {
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const parse = s => { const m = String(s).match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(',').map(x => parseFloat(x)); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const contrast = (a, b) => { const L1 = lum([a.r, a.g, a.b]), L2 = lum([b.r, b.g, b.b]); const hi = Math.max(L1, L2), lo = Math.min(L1, L2); return (hi + 0.05) / (lo + 0.05); };
  const bgOf = el => { let e = el; while (e) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c.a > 0.5) return c; e = e.parentElement; } return { r: 255, g: 255, b: 255, a: 1 }; };
  const visible = el => { const s = getComputedStyle(el); if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false; if (el.closest('[hidden]')) return false; const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1; };
  const rect = el => { const r = el.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), h: Math.round(r.height) }; };
  const vh = window.innerHeight, vw = window.innerWidth;

  let minContrast = 99, minFont = 99, textCount = 0, blueCount = 0, emojiCount = 0;
  const lowContrast = [], smallFont = [];
  for (const el of document.querySelectorAll('*')) {
    if (!visible(el)) continue;
    const s = getComputedStyle(el);
    for (const key of ['color', 'backgroundColor', 'borderTopColor', 'borderBottomColor', 'borderLeftColor', 'borderRightColor']) {
      const c = parse(s[key]); if (c && c.a > 0 && c.b > c.r + 20) blueCount += 1;
    }
    const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length);
    if (!hasText || el.classList.contains('sr-only') || el.closest('.sr-only')) continue;
    textCount += 1;
    const fs = parseFloat(s.fontSize);
    if (fs < minFont) minFont = fs;
    if (fs < 13) smallFont.push(fs + 'px "' + el.textContent.trim().slice(0, 18) + '"');
    const cr = contrast(parse(s.color), bgOf(el));
    if (cr < minContrast) minContrast = cr;
    if (cr < 4.5) lowContrast.push(cr.toFixed(2) + ':1 "' + el.textContent.trim().slice(0, 18) + '"');
    if (/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(el.textContent)) emojiCount += 1;
  }

  let touchMin = 999, touchCount = 0;
  const smallTouch = [];
  for (const el of document.querySelectorAll('a, button, input, summary, label.seg-item, .sticky-result')) {
    if (!visible(el) || el.closest('.sr-only')) continue;
    const r = el.getBoundingClientRect();
    touchCount += 1;
    if (Math.round(r.height) < touchMin) touchMin = Math.round(r.height);
    if (r.height < 44) smallTouch.push(el.tagName + ' ' + Math.round(r.height) + 'px "' + (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 16) + '"');
  }

  const h1 = document.querySelector('#hero-title');
  const input = document.querySelector('#input-panel');
  const slider = document.querySelector('#illusion-slider');
  const verdict = document.querySelector('#illusion-shock');
  const sim = document.querySelector('#illusion-sim');
  const cliffSlider = document.querySelector('#cliff-slider');
  const cliffSim = document.querySelector('#cliff-sim');
  const inFirst = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.height > 1 && r.bottom > 0 && r.bottom <= vh + 1; };
  const startsInFirst = el => { if (!el) return false; const r = el.getBoundingClientRect(); return r.height > 1 && r.top >= 0 && r.top < vh; };
  const h1r = h1 ? rect(h1) : null, inputr = input ? rect(input) : null, sliderr = slider ? rect(slider) : null, verdictr = verdict ? rect(verdict) : null, simr = sim ? rect(sim) : null;
  const cliffSimr = cliffSim ? rect(cliffSim) : null;
  const bestName = document.querySelector('#best-card-name');
  const bestNet = document.querySelector('#best-net');
  const amt = document.querySelector('#illusion-amount');

  return {
    vw, vh,
    scrollWidth: document.documentElement.scrollWidth,
    overflowPx: document.documentElement.scrollWidth - vw,
    h1Text: h1 ? h1.innerText.replace(/\s+/g, ' ').trim() : '',
    h1: h1r, input: inputr, slider: sliderr, verdict: verdictr, sim: simr, cliffSim: cliffSimr,
    h1InFirst: inFirst(h1), sliderInFirst: inFirst(slider), verdictStartsInFirst: startsInFirst(verdict),
    amount: amt ? amt.innerText.trim() : '', verdictText: verdict ? verdict.innerText.replace(/\s+/g, ' ').trim() : '',
    heroName: bestName ? bestName.innerText.trim() : '', heroNet: bestNet ? bestNet.innerText.trim() : '',
    firstScreenTitle: h1 ? (h1.innerText.indexOf('착시') >= 0) : false,
    touchMin: touchCount ? touchMin : 0, touchCount, smallTouch: smallTouch.slice(0, 5),
    minContrast: Math.round(minContrast * 100) / 100, lowContrast: lowContrast.slice(0, 5),
    minFont: Math.round(minFont * 10) / 10, textCount, smallFont: smallFont.slice(0, 5),
    blueCount, emojiCount,
  };
}
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):  # noqa: D401
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def start_server(directory: pathlib.Path):
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(directory)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="첫 카드 손익계산서 휴대폰 실측 감사")
    ap.add_argument("--url", default="", help="검사할 URL (없으면 로컬 정적 서버)")
    ap.add_argument("--out", default=str(ROOT / "docs" / "phone-audit.md"), help="마크다운 출력 경로")
    args = ap.parse_args(argv)

    httpd = None
    base = args.url
    if not base:
        httpd, base = start_server(ROOT)
    if not base.endswith("/"):
        base += "/"

    results = []
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            for w, h in VIEWPORTS:
                ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ko-KR")
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.goto(base, wait_until="domcontentloaded")
                page.wait_for_selector("#result-main:not([hidden])", timeout=10000)
                page.wait_for_timeout(900)
                res = page.evaluate(PHONE_JS)
                results.append(res)
                ctx.close()
            browser.close()
    finally:
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()

    checks = []
    for r in results:
        tag = f"{r['vw']}×{r['vh']}"
        checks.append((f"{tag} 가로 넘침 0px", r["overflowPx"] <= 0, f"{r['overflowPx']}px (scrollWidth {r['scrollWidth']}/{r['vw']})"))
        checks.append((f"{tag} 첫 화면에 인기 착시 제목(h1)", r["h1InFirst"] and r["firstScreenTitle"], r["h1Text"][:60]))
        checks.append((f"{tag} 첫 화면에 인기 착시 슬라이더", r["sliderInFirst"], f"slider {r['slider']['top'] if r['slider'] else '-'}~{r['slider']['bottom'] if r['slider'] else '-'}px · {r['amount']}"))
        checks.append((f"{tag} 첫 화면에 최대 착시 결과 문장 시작", r["verdictStartsInFirst"], f"verdict top {r['verdict']['top'] if r['verdict'] else '-'}px · {r['verdictText'][:36]}"))
        checks.append((f"{tag} 터치 대상 ≥44px", r["touchMin"] >= 44, f"최소 {r['touchMin']}px · {r['touchCount']}개"))
        checks.append((f"{tag} 글자 대비 ≥4.5:1", r["minContrast"] >= 4.5, f"최저 {r['minContrast']}:1"))
        checks.append((f"{tag} 최소 글자 ≥13px", r["minFont"] >= 13, f"최저 {r['minFont']}px"))
        checks.append((f"{tag} 파랑·이모지 0", r["blueCount"] == 0 and r["emojiCount"] == 0, f"파랑 {r['blueCount']} · 이모지 {r['emojiCount']}"))

    first = results[0]
    checks.append(("390×844 첫 화면에 최대 착시 결과 문장 전체 시작", first["verdictStartsInFirst"] and "계단" in first["verdictText"], f"verdict top {first['verdict']['top'] if first['verdict'] else '-'}px · {first['verdictText'][:60]}"))

    passed = sum(1 for _, ok, _ in checks if ok)

    lines = []
    lines.append("# 휴대폰 실측 감사 — 첫 카드 손익계산서")
    lines.append("")
    lines.append(f"- 스크립트: `scripts/phone_audit.py` (Playwright Chromium 헤드리스 · API 키·로그인·비용 0)")
    lines.append(f"- 검사 대상: {'로컬 정적 서버 · index.html (scripts/phone_audit.py 로 재현)' if not args.url else args.url}")
    lines.append(f"- 결과: **{passed}/{len(checks)} 통과**")
    lines.append("")
    lines.append("## 요약")
    lines.append("")
    lines.append("| 화면 | 가로 넘침 | 첫 화면에 인기 착시 제목 | 첫 화면에 슬라이더 | 첫 화면에 최대 착시 결과 시작 | 터치 최소 | 글자 대비 최저 | 최소 글자 |")
    lines.append("|---|---:|---|---|---|---:|---:|---:|")
    for r in results:
        lines.append("| {vw}×{vh} | {ov}px | {t} {hr} | {i} {ir} | {v} {vr} | {tm}px | {mc}:1 | {mf}px |".format(
            vw=r["vw"], vh=r["vh"], ov=r["overflowPx"],
            t="✓" if (r["h1InFirst"] and r["firstScreenTitle"]) else "✗",
            hr=f"({r['h1']['top']}~{r['h1']['bottom']})" if r["h1"] else "",
            i="✓" if r["sliderInFirst"] else "△",
            ir=f"({r['slider']['top']}~{r['slider']['bottom']})" if r["slider"] else "",
            v="✓" if r["verdictStartsInFirst"] else "△",
            vr=f"(top {r['verdict']['top']})" if r["verdict"] else "",
            tm=r["touchMin"], mc=f"{r['minContrast']:.2f}", mf=r["minFont"],
        ))
    lines.append("")
    lines.append("> ✓ = 그 화면의 첫 화면(스크롤 0) 안에 완전히 들어옴 · △ = 첫 화면 아래로 이어짐(가로 넘침은 0)")
    lines.append("")
    lines.append("## 실측 표")
    lines.append("")
    lines.append("| 항목 | " + " | ".join(f"{r['vw']}×{r['vh']}" for r in results) + " |")
    lines.append("|---|" + "---|" * len(results))
    def row(label, fn):
        lines.append(f"| {label} | " + " | ".join(fn(r) for r in results) + " |")
    row("가로 넘침", lambda r: f"{r['overflowPx']}px (scrollWidth {r['scrollWidth']} / innerWidth {r['vw']})")
    row("인기 착시 제목(h1)", lambda r: f"{r['h1']['top']}~{r['h1']['bottom']}px · {r['h1']['h']}px 높이" if r["h1"] else "-")
    row("h1 문장", lambda r: "“" + r["h1Text"] + "”")
    row("인기 착시 슬라이더(#illusion-slider)", lambda r: f"{r['slider']['top']}~{r['slider']['bottom']}px · 내 월 지출 {r['amount']}" if r["slider"] else "-")
    row("최대 착시 결과 문장(#illusion-shock)", lambda r: f"top {r['verdict']['top']}px · {r['verdictText']}" if r["verdict"] else "-")
    row("인기 착시 판독기 전체(#illusion-sim)", lambda r: f"{r['sim']['top']}~{r['sim']['bottom']}px" if r["sim"] else "-")
    row("절벽 시뮬레이터 전체(#cliff-sim)", lambda r: f"{r['cliffSim']['top']}~{r['cliffSim']['bottom']}px" if r["cliffSim"] else "-")
    row("내 소비 판정서 1위(#hero-card)", lambda r: f"{r['heroName']} {r['heroNet']}")
    row("터치 대상 최소 높이", lambda r: f"{r['touchMin']}px ({r['touchCount']}개)")
    row("글자 대비 최저", lambda r: f"{r['minContrast']:.2f}:1 ({r['textCount']}개 텍스트 노드)")
    row("최소 글자 크기", lambda r: f"{r['minFont']}px")
    row("파랑 계열 · 이모지", lambda r: f"{r['blueCount']} · {r['emojiCount']}")
    lines.append("")
    lines.append("## 기준별 결과")
    lines.append("")
    for name, ok, detail in checks:
        lines.append(f"- [{'PASS' if ok else 'FAIL'}] {name} — {detail}")
    if errors:
        lines.append("")
        lines.append("## 콘솔·페이지 오류")
        for e in errors[:10]:
            lines.append(f"- {e}")
    lines.append("")
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"phone-audit: {passed}/{len(checks)} PASS · 콘솔 오류 {len(errors)} · 저장 {out}")
    for name, ok, detail in checks:
        if not ok:
            print("  FAIL", name, "—", detail)
    return 0 if passed == len(checks) and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
