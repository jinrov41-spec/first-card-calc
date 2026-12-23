#!/usr/bin/env python3
"""첫 카드 손익계산서 — 상태 UI 4장 스크린샷 캡처.

Playwright Chromium(390×844 모바일)으로 다음 네 상태를 실제로 열어
`data/ui-state-*.png` 로 저장한다(README·제출 설명 근거).

    ① 빈 결과        ?mock=empty           → data/ui-state-empty.png
    ② 느린 응답      ?mock=slow            → data/ui-state-slow.png
    ③ API 오류 배너  ?mock=error           → data/ui-state-error.png
    ④ 오프라인 폴백  week-latest.json 차단 → data/ui-state-offline.png

    python3 scripts/capture_states.py
    python3 scripts/capture_states.py --url https://jinrov41-spec.github.io/first-card-calc/

종료 코드: 모두 저장 0. API 키·로그인·비용 없음.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import pathlib
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
VIEWPORT = {"width": 390, "height": 844}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server(directory: pathlib.Path):
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(directory)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="상태 UI 4장 스크린샷 캡처")
    ap.add_argument("--url", default="", help="대상 URL (없으면 로컬 정적 서버)")
    ap.add_argument("--out-dir", default=str(ROOT / "data"))
    args = ap.parse_args(argv)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    httpd = None
    base = args.url
    if not base:
        httpd, base = start_server(ROOT)
    if not base.endswith("/"):
        base += "/"

    saved = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])

            def shot(path, wait_sel, route=None):
                ctx = browser.new_context(viewport=VIEWPORT, locale="ko-KR")
                page = ctx.new_page()
                if route:
                    page.route(route, lambda r: r.abort("internetdisconnected"))
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_selector(wait_sel, timeout=8000)
                page.wait_for_timeout(350 if "slow" not in path else 120)
                return ctx, page

            ctx, page = shot("?mock=empty", "#empty-state:not([hidden])")
            page.screenshot(path=str(out_dir / "ui-state-empty.png"))
            saved.append("ui-state-empty.png"); ctx.close()

            ctx, page = shot("?mock=slow", "#slow-skeleton:not([hidden])")
            page.screenshot(path=str(out_dir / "ui-state-slow.png"))
            saved.append("ui-state-slow.png"); ctx.close()

            ctx, page = shot("?mock=error", "#state-banner:not([hidden])")
            page.screenshot(path=str(out_dir / "ui-state-error.png"))
            saved.append("ui-state-error.png"); ctx.close()

            ctx = browser.new_context(viewport=VIEWPORT, locale="ko-KR")
            page = ctx.new_page()
            page.route("**/data/week-latest.json*", lambda r: r.abort("internetdisconnected"))
            page.goto(base, wait_until="domcontentloaded")
            page.wait_for_selector("#state-banner:not([hidden])", timeout=8000)
            page.wait_for_timeout(400)
            page.screenshot(path=str(out_dir / "ui-state-offline.png"))
            saved.append("ui-state-offline.png"); ctx.close()
            browser.close()
    finally:
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
    print("captured:", ", ".join(saved), "@", base)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
