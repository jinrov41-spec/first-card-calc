#!/usr/bin/env python3
"""공유 그림(1200×630)을 만든다 — 홈 og.png + 하위 17페이지 개별 og/*.png.

Playwright Chromium으로 영수증 명세서 스타일의 1200×630 HTML을 렌더해 PNG로 저장한다.
외부 이미지·폰트·로그인·비용 없음. 페이지 그림에는 그 페이지의 실제 숫자(순위·점수·순혜택·언급)가 들어간다.

    LD_LIBRARY_PATH=... python3 scripts/make_og.py
"""
from __future__ import annotations

import html
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "og.png"
OG_DIR = ROOT / "og"

spec = importlib.util.spec_from_file_location("build_pages", str(pathlib.Path(__file__).resolve().parent / "build_pages.py"))
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)


def esc(s) -> str:
    return html.escape(str(s), quote=True)


BASE_CSS = """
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
  .sheet { flex: 1; margin: 0 28px; background: #F8F5EE; border: 1px solid #D8CFBE; border-top: 0; border-bottom: 0; padding: 16px 44px 16px; display: flex; flex-direction: column; gap: 10px; }
  .kicker { font-size: 22px; font-weight: 800; color: #423B32; }
  .big { font-weight: 800; letter-spacing: -.03em; line-height: 1.08; font-variant-numeric: tabular-nums; }
  .sub { font-size: 22px; color: #5B5245; font-variant-numeric: tabular-nums; line-height: 1.35; }
  .sub b { color: #1F1B16; }
  .foot { margin-top: auto; display: flex; justify-content: space-between; align-items: baseline; font-size: 20px; color: #5B5245; border-top: 1px solid #D8CFBE; padding-top: 10px; }
  .foot b { color: #1F1B16; }
  .stamp { width: 104px; height: 104px; border-radius: 50%; border: 4px solid #B3261E; color: #B3261E; display: flex; align-items: center; justify-content: center; font-size: 34px; font-weight: 800; letter-spacing: .08em; transform: rotate(-9deg); position: relative; flex: none; }
  .stamp::after { content: ""; position: absolute; inset: 6px; border: 2px solid #B3261E; border-radius: 50%; opacity: .55; }
"""

# ── 홈 (기존 og.png) ───────────────────────────────────────────────
HOME_CSS = """
  .hero { border: 3px solid #1F1B16; padding: 16px 22px 14px; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; }
  .hero-left { display: flex; flex-direction: column; gap: 2px; }
  .role { font-size: 22px; font-weight: 800; color: #423B32; }
  .name { font-size: 44px; font-weight: 800; letter-spacing: -.02em; line-height: 1.15; }
  .net { font-size: 82px; font-weight: 800; letter-spacing: -.03em; line-height: 1.02; font-variant-numeric: tabular-nums; color: #B3261E; }
  .rank { text-align: right; font-size: 20px; color: #5B5245; line-height: 1.4; max-width: 300px; }
  .compare { display: flex; align-items: center; justify-content: space-between; border-bottom: 1px dashed #A79B87; padding: 6px 4px 8px; }
  .compare-lines { display: flex; flex-direction: column; gap: 2px; }
  .compare-role { font-size: 20px; font-weight: 700; color: #5B5245; }
  .compare-main { font-size: 30px; font-weight: 800; letter-spacing: -.01em; }
  .compare-main span { font-size: 26px; font-weight: 800; color: #423B32; margin-left: 8px; font-variant-numeric: tabular-nums; }
  .compare-note { font-size: 21px; color: #423B32; font-weight: 600; }
"""
HOME_BODY = """
  <div class="top">
    <span class="brand">첫 카드 손익계산서</span>
    <span class="meta">NO. 2026-52-1220 · 측정 주 2026-52 (2026-12-20) · 출처: GenRank.com</span>
  </div>
  <div class="tear"></div>
  <div class="sheet">
    <p class="kicker">01 인기 착시 판독기 · GenRank AI 인기 순위 vs 내 지갑 순위</p>
    <div class="hero">
      <div class="hero-left">
        <span class="role">최대 착시 — 남들은 3위, 내 지갑은 8위</span>
        <span class="name">삼성카드 &amp; MILEAGE PLATINUM</span>
        <span class="net">▼5계단</span>
        <span class="sub">GenRank 3위 → 내 지갑 8위 · 내 월 550,000원 소비 · 1년 <b>+21,400원</b></span>
      </div>
      <div class="rank">GenRank 2026-52<br>신용카드 종합 3위 → 내 8위<br>최대 역전 24위 NH → 1위 ▲23계단</div>
    </div>
    <div class="compare">
      <div class="compare-lines">
        <span class="compare-role">GenRank 2026-52 종합 1위 · 내 지갑에선</span>
        <span class="compare-main">신한카드 Mr.Life <span>▼1계단 · +189,000원</span></span>
        <span class="compare-note">GenRank 24위 NH 올바른 FLEX는 내 지갑 1위 ▲23계단 · 결과 카드 PNG 저장</span>
      </div>
      <span class="stamp">착시</span>
    </div>
    <div class="foot">
      <span>GenRank API 종합 순위 × 카드사 공식 약관 8장 · 금융 조언·광고 아님</span>
      <span><b>내 소비 넣고 1분 만에 확인</b></span>
    </div>
  </div>
  <div class="tear" style="transform: scaleY(-1);"></div>
"""

# ── 카드별 ─────────────────────────────────────────────────────────
CARD_CSS = """
  .name { font-size: 56px; font-weight: 800; letter-spacing: -.03em; line-height: 1.08; }
  .name.sm { font-size: 42px; }
  .rankline { display: flex; align-items: baseline; gap: 14px; font-size: 26px; font-weight: 800; color: #423B32; font-variant-numeric: tabular-nums; }
  .rankline .score { color: #5B5245; font-weight: 600; font-size: 22px; }
  .hero { border: 3px solid #1F1B16; padding: 14px 22px 12px; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; }
  .role { font-size: 20px; font-weight: 800; color: #423B32; }
  .net { font-size: 72px; font-weight: 800; letter-spacing: -.03em; line-height: 1.02; font-variant-numeric: tabular-nums; }
  .net.neg { color: #B3261E; }
"""

# ── 질문별 ─────────────────────────────────────────────────────────
QUESTION_CSS = """
  .qtext { font-size: 46px; font-weight: 800; letter-spacing: -.03em; line-height: 1.2; word-break: keep-all; }
  .qtext.long { font-size: 38px; }
  .rank1 { border: 3px solid #1F1B16; padding: 12px 22px 12px; display: flex; align-items: baseline; justify-content: space-between; gap: 20px; }
  .rank1 .who { font-size: 34px; font-weight: 800; letter-spacing: -.02em; }
  .rank1 .cnt { font-size: 30px; font-weight: 800; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .top3 { display: flex; flex-direction: column; gap: 4px; font-size: 21px; color: #423B32; font-variant-numeric: tabular-nums; }
  .top3 b { font-weight: 800; }
"""

# ── 카테고리 ───────────────────────────────────────────────────────
CATEGORY_CSS = """
  .name { font-size: 64px; font-weight: 800; letter-spacing: -.03em; line-height: 1.05; }
  .score { font-size: 68px; font-weight: 800; letter-spacing: -.03em; font-variant-numeric: tabular-nums; line-height: 1.05; }
  .hero { border: 3px solid #1F1B16; padding: 14px 22px 12px; display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; }
"""


def page_html(css_extra: str, body: str) -> str:
    return (
        '<!doctype html>\n<html lang="ko"><head><meta charset="utf-8">\n<style>'
        + BASE_CSS
        + css_extra
        + "</style></head>\n<body>\n"
        + body
        + '\n</body></html>\n'
    )


def render(page, html_text: str, out_path: pathlib.Path) -> None:
    page.set_content(html_text, wait_until="load")
    page.wait_for_timeout(120)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out_path), clip={"x": 0, "y": 0, "width": 1200, "height": 630})


def main() -> int:
    from playwright.sync_api import sync_playwright

    snap = json.loads((ROOT / "data" / "week-latest.json").read_text(encoding="utf-8"))
    rules = json.loads((ROOT / "data" / "card-rules.json").read_text(encoding="utf-8"))
    week = snap["week"]
    label, start = week["week_label"], week["week_start"]
    cat_key, cat_name = snap["category"]["key"], snap["category"]["name"]
    tracked = snap["tracked_overall"]
    cards = rules["cards"]
    by_name = {c["name"]: c for c in cards}
    assumptions = dict(rules["meta"].get("assumptions", {}))
    presets = rules["presets"]
    starter = presets[0]
    starter_res = {c["id"]: bp.compute_card(c, starter["spend"], starter.get("performance", "yes"), assumptions) for c in cards}
    order = sorted(starter_res.values(), key=lambda r: (-r["net"], -r["annual"], tracked.get(r["id"], {}).get("rank", 999)))
    for i, r in enumerate(order):
        r["order"] = i + 1
    matrix_rows = {r["name"]: r for r in snap.get("matrix", {}).get("rows", [])}

    jobs: list[tuple[pathlib.Path, str]] = []

    # 홈
    jobs.append((OUT, page_html(HOME_CSS, HOME_BODY)))

    # 카드별 8
    for c in cards:
        tr = tracked.get(c["id"])
        if not tr or not tr.get("slug"):
            continue
        slug = tr["slug"]
        name = c["name"]
        sr = starter_res[c["id"]]
        row = matrix_rows.get(name)
        name_cls = "name sm" if len(name) > 14 else "name"
        mention_txt = (f"4주 언급 {row['total']['mentions']}회 / {row['total']['trials']}답변" if row and row.get("total") else "4주 언급 데이터 없음")
        body = f"""
  <div class="top">
    <span class="brand">첫 카드 손익계산서</span>
    <span class="meta">카드별 페이지 · 측정 주 {esc(label)} ({esc(start)}) · 출처: GenRank.com</span>
  </div>
  <div class="tear"></div>
  <div class="sheet">
    <p class="kicker">{esc(c.get('issuer',''))} · {esc(c.get('kind',''))} · GenRank {esc(label)} {esc(cat_name)} 종합 {tr['rank']}위</p>
    <div class="{name_cls}">{esc(name)}</div>
    <div class="rankline">종합 {tr['rank']}위 · {float(tr['score']):.1f}점 <span class="score">{esc(mention_txt)}</span></div>
    <div class="hero">
      <div>
        <div class="role">{esc(starter['label'])} 소비에서 1년 순혜택</div>
        <div class="net{' neg' if sr['net'] < 0 else ''}">{esc(bp.signed(sr['net']))}</div>
        <div class="sub">연간 혜택 <b>{esc(bp.won(sr['annual']))}</b> − 연회비 <b>{esc(bp.won(sr['fee']))}</b> · 8장 중 {sr['order']}위</div>
      </div>
      <span class="stamp">{'이득' if sr['net'] > 0 else ('손해' if sr['net'] < 0 else '본전')}</span>
    </div>
    <div class="foot">
      <span>카드 혜택은 카드사 공식 약관 수치로 계산 · 금융 조언·광고 아님</span>
      <span><b>내 소비로 직접 계산하기</b></span>
    </div>
  </div>
  <div class="tear" style="transform: scaleY(-1);"></div>
"""
        jobs.append((OG_DIR / "cards" / f"{slug}.png", page_html(CARD_CSS, body)))

    # 질문별 8
    for qq in snap.get("questions", []):
        top = qq.get("top", [])
        if not top:
            continue
        t1 = top[0]
        long_cls = "qtext long" if len(qq["text"]) > 16 else "qtext"
        top_rows = "".join(
            f'<div>{i+1}. <b>{esc(t["name"])}</b> — {t["mentions_4w"]}회 · AI {t["models"]}곳</div>'
            for i, t in enumerate(top[:3])
        )
        body = f"""
  <div class="top">
    <span class="brand">첫 카드 손익계산서</span>
    <span class="meta">질문별 페이지 · 측정 주 {esc(label)} ({esc(start)}) · 출처: GenRank.com</span>
  </div>
  <div class="tear"></div>
  <div class="sheet">
    <p class="kicker">GenRank {esc(label)} · 질문별 4주 언급 순위</p>
    <div class="{long_cls}">“{esc(qq['text'])}”</div>
    <div class="rank1">
      <span class="who">4주 언급 1위 {esc(t1['name'])}</span>
      <span class="cnt">{t1['mentions_4w']}회 · AI {t1['models']}곳</span>
    </div>
    <div class="top3">{top_rows}</div>
    <div class="foot">
      <span>AI 6곳 응답 {esc(qq.get('answers_measured','-'))}개 · 응답에서 카드 이름을 센 결과 · 출처: GenRank.com</span>
      <span><b>내 소비에 맞는 1위 카드 계산하기</b></span>
    </div>
  </div>
  <div class="tear" style="transform: scaleY(-1);"></div>
"""
        jobs.append((OG_DIR / "questions" / f"{qq['slug']}.png", page_html(QUESTION_CSS, body)))

    # 카테고리 1
    r1 = snap["rankings_top"][0]
    r2 = snap["rankings_top"][1] if len(snap["rankings_top"]) > 1 else None
    r3 = snap["rankings_top"][2] if len(snap["rankings_top"]) > 2 else None
    runners = " · ".join(f"{r['rank']}위 {r['name']} {float(r['score']):.1f}점" for r in (r2, r3) if r)
    body = f"""
  <div class="top">
    <span class="brand">첫 카드 손익계산서</span>
    <span class="meta">카테고리 페이지 · 측정 주 {esc(label)} ({esc(start)}) · 출처: GenRank.com</span>
  </div>
  <div class="tear"></div>
  <div class="sheet">
    <p class="kicker">GenRank {esc(label)} {esc(cat_name)} 종합 순위 · {snap['category'].get('brands','')}개 브랜드</p>
    <div class="hero">
      <div>
        <div class="kicker" style="font-size:24px">종합 1위</div>
        <div class="name">{esc(r1['name'])}</div>
      </div>
      <div class="score">{float(r1['score']):.1f}점</div>
    </div>
    <div class="sub">2·3위: {esc(runners)}</div>
    <div class="sub">질문 {snap['category'].get('questions','')}개 · AI 6곳 4주 응답 기준 · 측정 주 {esc(label)} ({esc(start)})</div>
    <div class="foot">
      <span>GenRank.com 신용카드 카테고리 순위 · AI 추천은 품질·판매 순위가 아님</span>
      <span><b>내 소비 기준 1위 카드 계산하기</b></span>
    </div>
  </div>
  <div class="tear" style="transform: scaleY(-1);"></div>
"""
    jobs.append((OG_DIR / f"{cat_key}.png", page_html(CATEGORY_CSS, body)))

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1200, "height": 630}, device_scale_factor=1, locale="ko-KR")
        page = ctx.new_page()
        for out_path, html_text in jobs:
            render(page, html_text, out_path)
            print(f"wrote {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")
        ctx.close()
        b.close()
    print(f"{len(jobs)} og images")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
