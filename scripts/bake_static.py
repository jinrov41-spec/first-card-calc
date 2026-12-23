#!/usr/bin/env python3
"""사회초년생 프리셋의 실제 렌더 결과를 index.html에 구워 넣는다(JS 꺼진 크롤러 방어).

로컬 정적 서버를 띄워 Playwright Chromium으로 페이지를 한 번 렌더한 뒤,
동적 컨테이너들의 innerHTML을 index.html의 같은 id 안에 교체한다.

    LD_LIBRARY_PATH=... python3 scripts/bake_static.py
"""
from __future__ import annotations

import functools
import http.server
import pathlib
import re
import socketserver
import threading

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"

IDS = [
    "spend-rows", "spend-total",
    "hero-title", "quick-verdict", "illusion-amount", "ill-chips", "illusion-result", "cliff-cards", "cliff-amount", "cliff-track", "cliff-result", "cliff-choose", "sources-body",
    "hero-card", "traps", "why-ai",
    "ledger-head", "ledger-legend", "ledger", "precheck-title", "precheck-list", "precheck-official", "precheck-status", "pages-nav", "pages-strip",
    "movers", "revisit-compare", "revisit-next", "source-list", "assumption-list",
    "rules-basis", "basis-disclaimer", "verify-line",
    "issue-week", "footer-week", "saved-note",
    "sticky-result", "open-docs",
]


def find_span(html: str, el_id: str):
    m = re.search(r"<([a-zA-Z0-9]+)\b[^>]*\bid=\"" + re.escape(el_id) + r"\"[^>]*>", html)
    if not m:
        return None
    tag = m.group(1)
    open_end = m.end()
    depth = 1
    pattern = re.compile(r"<(/?)" + tag + r"\b([^>]*)>", re.IGNORECASE)
    pos = open_end
    while depth > 0:
        mm = pattern.search(html, pos)
        if not mm:
            raise ValueError("unclosed " + el_id)
        if mm.group(1) == "/":
            depth -= 1
            if depth == 0:
                return open_end, mm.start()
        else:
            if not mm.group(2).rstrip().endswith("/"):
                depth += 1
        pos = mm.end()
    return None


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main() -> int:
    from playwright.sync_api import sync_playwright

    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    captured: dict[str, str | None] = {}
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = b.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
            p = ctx.new_page()
            p.goto(url, wait_until="domcontentloaded")
            p.wait_for_selector("#result-main:not([hidden])", timeout=10000)
            p.wait_for_timeout(900)
            p.evaluate(
                """() => {
                  document.querySelectorAll('#spend-rows input').forEach(i => i.setAttribute('value', i.value));
                  document.querySelectorAll('.is-stamping, .is-drawing').forEach(e => e.classList.remove('is-stamping', 'is-drawing'));
                  document.querySelectorAll('#ledger details').forEach(d => { d.open = false; d.classList.remove('is-open', 'is-closing'); });
                }"""
            )
            for el_id in IDS:
                captured[el_id] = p.evaluate("(id) => { const e = document.getElementById(id); return e ? e.innerHTML : null; }", el_id)
                if captured[el_id] is None:
                    raise SystemExit("missing id in page: " + el_id)
            ctx.close()
            b.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    html = INDEX.read_text(encoding="utf-8")
    for el_id in IDS:
        span = find_span(html, el_id)
        if span is None:
            raise SystemExit("id not found in index.html: " + el_id)
        start, end = span
        html = html[:start] + captured[el_id] + html[end:]
    INDEX.write_text(html, encoding="utf-8")
    print(f"baked {len(IDS)} containers into {INDEX} ({len(html):,} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
