#!/usr/bin/env python3
"""공유 그림(og.png, 1200×630)을 만든다.

Playwright Chromium으로 영수증 명세서 스타일의 1200×630 HTML을 렌더해 PNG로 저장한다.
외부 이미지·폰트·로그인·비용 없음.

    LD_LIBRARY_PATH=... python3 scripts/make_og.py
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "og.png"

HTML = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1200px; height: 630px; overflow: hidden;
    font-family: Pretendard, "Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
    background: #F4EFE6; color: #1F1B16;
    background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='180' height='180' filter='url(%23n)' opacity='.06'/></svg>");
    display: flex; flex-direction: column;
  }
  .top { border-top: 6px solid #1F1B16; border-bottom: 1px solid #D8CFBE; padding: 16px 44px 12px; display: flex; justify-content: space-between; align-items: baseline; }
  .brand { font-size: 26px; font-weight: 800; letter-spacing: -.01em; }
  .meta { font-family: "SF Mono", ui-monospace, Menlo, monospace; font-size: 20px; color: #5B5245; }
  .tear { height: 12px; background: #F8F5EE;
    -webkit-mask-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='20' height='12'><path d='M0 12 L10 0 L20 12 Z' fill='%23000'/></svg>");
    -webkit-mask-size: 20px 12px; -webkit-mask-repeat: repeat-x; }
  .sheet { flex: 1; margin: 0 28px; background: #F8F5EE; border: 1px solid #D8CFBE; border-top: 0; border-bottom: 0; padding: 18px 44px 18px; display: flex; flex-direction: column; gap: 10px; }
  .kicker { font-size: 22px; font-weight: 800; color: #423B32; }
  .hero { border: 3px solid #1F1B16; padding: 16px 22px 14px; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; }
  .hero-left { display: flex; flex-direction: column; gap: 2px; }
  .role { font-size: 22px; font-weight: 800; color: #423B32; }
  .name { font-size: 44px; font-weight: 800; letter-spacing: -.02em; line-height: 1.15; }
  .net { font-size: 82px; font-weight: 800; letter-spacing: -.03em; line-height: 1.02; font-variant-numeric: tabular-nums; }
  .sub { font-size: 22px; color: #5B5245; font-variant-numeric: tabular-nums; }
  .sub b { color: #1F1B16; }
  .rank { text-align: right; font-size: 20px; color: #5B5245; line-height: 1.4; max-width: 300px; }
  .compare { display: flex; align-items: center; justify-content: space-between; border-bottom: 1px dashed #A79B87; padding: 6px 4px 8px; }
  .compare-lines { display: flex; flex-direction: column; gap: 2px; }
  .compare-role { font-size: 20px; font-weight: 700; color: #5B5245; }
  .compare-main { font-size: 30px; font-weight: 800; letter-spacing: -.01em; }
  .compare-main span { font-size: 26px; font-weight: 800; color: #423B32; margin-left: 8px; font-variant-numeric: tabular-nums; }
  .compare-note { font-size: 21px; color: #423B32; font-weight: 600; }
  .stamp { width: 104px; height: 104px; border-radius: 50%; border: 4px solid #B3261E; color: #B3261E; display: flex; align-items: center; justify-content: center; font-size: 34px; font-weight: 800; letter-spacing: .08em; transform: rotate(-9deg); position: relative; }
  .stamp::after { content: ""; position: absolute; inset: 6px; border: 2px solid #B3261E; border-radius: 50%; opacity: .55; }
  .foot { margin-top: auto; display: flex; justify-content: space-between; align-items: baseline; font-size: 20px; color: #5B5245; border-top: 1px solid #D8CFBE; padding-top: 10px; }
  .foot b { color: #1F1B16; }
</style></head>
<body>
  <div class="top">
    <span class="brand">첫 카드 손익계산서</span>
    <span class="meta">NO. 2026-52-1220 · 측정 주 2026-52 (2026-12-20) · 출처: GenRank.com</span>
  </div>
  <div class="tear"></div>
  <div class="sheet">
    <p class="kicker">02 내 소비 판정서 · 첫 월급 받고 첫 신용카드를 만들기 직전, 전날 밤 내 소비로 직접 따져보는 계산</p>
    <div class="hero">
      <div class="hero-left">
        <span class="role">내 소비 기준 1년 순혜택 1위</span>
        <span class="name">NH 올바른 FLEX</span>
        <span class="net">+290,000원</span>
        <span class="sub">연간 혜택 <b>300,000원</b> − 연회비 <b>10,000원</b> · 커피 50% 할인 월 10,000원</span>
      </div>
      <div class="rank">GenRank 2026-52<br>신용카드 종합 24위<br>질문 4주 언급 2위</div>
    </div>
    <div class="compare">
      <div class="compare-lines">
        <span class="compare-role">GenRank 2026-52 종합 1위 · 내 소비에선</span>
        <span class="compare-main">신한카드 Mr.Life <span>+267,000원</span></span>
        <span class="compare-note">같은 소비로 내 1위 쪽이 +23,000원 더 남아요</span>
      </div>
      <span class="stamp">이득</span>
    </div>
    <div class="foot">
      <span>GenRank 신용카드 8장 × 카드사 공식 약관 기준 계산 · 금융 조언·광고 아님</span>
      <span><b>내 소비 넣고 1분 만에 확인</b></span>
    </div>
  </div>
  <div class="tear" style="transform: scaleY(-1);"></div>
</body></html>
"""


def main() -> int:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1200, "height": 630}, device_scale_factor=1, locale="ko-KR")
        page = ctx.new_page()
        page.set_content(HTML, wait_until="load")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT), clip={"x": 0, "y": 0, "width": 1200, "height": 630})
        ctx.close()
        b.close()
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
