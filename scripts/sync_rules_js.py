#!/usr/bin/env python3
"""data/card-rules.json 을 동기 로딩용 data/card-rules.js 로 미러링한다(0ms 첫 화면)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = ROOT / "data" / "card-rules.json"
rules = json.loads(src.read_text(encoding="utf-8"))
payload = json.dumps(rules, ensure_ascii=False, separators=(",", ":"))
dst = ROOT / "data" / "card-rules.js"
dst.write_text("window.__FIRST_CARD_RULES__ = " + payload + ";\n", encoding="utf-8")
print(f"wrote {dst} ({len(payload)} chars, {len(rules['cards'])} cards)")
