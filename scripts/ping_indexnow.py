#!/usr/bin/env python3
"""
Zero-dependency IndexNow ping script.
Notifies Bing, DuckDuckGo, Yandex, and AI answer engines (via Bing index)
immediately after sitemap updates.
"""
from __future__ import annotations
import json, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"

def main() -> int:
    key_file = next(iter([DIST / "5f22934a0bda8ddd5733aa6c3c9b6ed3.txt"]), None)
    if not key_file or not key_file.exists():
        print("No IndexNow key file in dist/")
        return 0
    key = key_file.read_text(encoding="utf-8").strip()
    sm = DIST / "sitemap.xml"
    tree = ET.fromstring(sm.read_text(encoding="utf-8"))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [(el.text or "").strip() for el in tree.findall(".//s:loc", ns) if el.text]
    if not urls:
        return 0
    host = urls[0].split("/")[2]
    payload = {
        "host": host,
        "key": key,
        "keyLocation": f"https://{host}/{key_file.name}",
        "urlList": urls,
    }
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "Microsites-IndexNow/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"IndexNow ({host}): HTTP {resp.status} for {len(urls)} URLs")
    except Exception as exc:
        print(f"IndexNow ({host}): WARN {exc}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
