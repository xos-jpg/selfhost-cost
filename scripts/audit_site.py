#!/usr/bin/env python3
"""
Zero-dependency build, SEO, internal-link, and live-endpoint audit gate.
Works identically across selfhost-cost, creator-stack-cost, and voice-calc.

Usage:
  python3 scripts/audit_site.py
  python3 scripts/audit_site.py --check-live
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DIST_DIR = ROOT / "dist"
USER_AGENT = "Microsites-AuditBot/1.0 (+https://github.com/xos-jpg)"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PageAuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.title = ""
        self.description = ""
        self.canonical = ""
        self.og_image = ""
        self.hrefs: list[str] = []
        self.in_jsonld = False
        self.jsonld_buf: list[str] = []
        self.jsonld_blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            name = amap.get("name", "").lower()
            prop = amap.get("property", "").lower()
            if name == "description":
                self.description = amap.get("content", "")
            elif prop == "og:image":
                self.og_image = amap.get("content", "")
        elif tag == "link":
            if amap.get("rel", "").lower() == "canonical":
                self.canonical = amap.get("href", "")
        elif tag == "a":
            href = amap.get("href", "")
            if href:
                self.hrefs.append(href)
        elif tag == "script" and amap.get("type", "").lower() == "application/ld+json":
            self.in_jsonld = True
            self.jsonld_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        elif tag == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_blocks.append("".join(self.jsonld_buf))

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
        if self.in_jsonld:
            self.jsonld_buf.append(data)


def detect_site_url() -> str:
    env_url = os.environ.get("SITE_URL", "").strip().rstrip("/")
    if env_url:
        return env_url
    robots = DIST_DIR / "robots.txt"
    if robots.exists():
        m = re.search(r"Sitemap:\s*(https?://[^/]+)/sitemap\.xml", robots.read_text(encoding="utf-8"))
        if m:
            return m.group(1).rstrip("/")
    return ""


def parse_redirects() -> dict[str, str]:
    redirects: dict[str, str] = {}
    rpath = DIST_DIR / "_redirects"
    if not rpath.exists():
        return redirects
    for line in rpath.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[0].startswith("/go/"):
            redirects[parts[0]] = parts[1]
    return redirects


def audit_build() -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {}

    # 1. Data JSON validity
    for jf in sorted(DATA_DIR.glob("*.json")):
        try:
            json.loads(jf.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in data/{jf.name}: {exc}")

    # 2. Required build artifacts
    required_files = [
        "index.html",
        "404.html",
        "sitemap.xml",
        "robots.txt",
        "_headers",
        "_redirects",
        "assets/styles.css",
        "assets/calculator.js",
        "assets/favicon.svg",
        "assets/og-card.png",
    ]
    for rel in required_files:
        if not (DIST_DIR / rel).exists():
            errors.append(f"Missing required artifact: dist/{rel}")

    site_url = detect_site_url()
    if not site_url:
        errors.append("Could not detect SITE_URL from env or dist/robots.txt")
    stats["site_url"] = site_url

    redirects = parse_redirects()
    affiliates = json.loads((DATA_DIR / "affiliates.json").read_text(encoding="utf-8"))
    for key, val in affiliates.items():
        if key.startswith("_") or not isinstance(val, dict):
            continue
        target = redirects.get(f"/go/{key}")
        if not target or not target.startswith("https://"):
            errors.append(f"Missing or invalid /go/{key} redirect in dist/_redirects")

    # 3. Sitemap verification
    sitemap_urls: list[str] = []
    sm_path = DIST_DIR / "sitemap.xml"
    if sm_path.exists():
        try:
            tree = ET.fromstring(sm_path.read_text(encoding="utf-8"))
            ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in tree.findall(".//s:loc", ns):
                u = (loc.text or "").strip()
                sitemap_urls.append(u)
                if site_url and not u.startswith(site_url):
                    errors.append(f"Sitemap URL host mismatch: {u}")
                rel = u[len(site_url):] if site_url and u.startswith(site_url) else u
                if rel == "/":
                    expected = DIST_DIR / "index.html"
                else:
                    expected = DIST_DIR / rel.strip("/") / "index.html"
                if not expected.exists():
                    errors.append(f"Sitemap URL missing file: {u} -> {expected}")
        except Exception as exc:
            errors.append(f"Invalid sitemap.xml: {exc}")
    stats["sitemap_urls"] = len(sitemap_urls)

    # 4. HTML & internal link audit
    html_files = sorted(DIST_DIR.rglob("*.html"))
    stats["html_files"] = len(html_files)
    jsonld_count = 0
    for hf in html_files:
        rel_name = hf.relative_to(DIST_DIR).as_posix()
        parser = PageAuditParser()
        try:
            parser.feed(hf.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"HTML parse error in {rel_name}: {exc}")
            continue

        if not parser.title.strip():
            errors.append(f"Missing <title> in {rel_name}")
        if not parser.description.strip():
            errors.append(f"Missing meta description in {rel_name}")
        if not parser.canonical.strip():
            errors.append(f"Missing canonical link in {rel_name}")
        if not parser.og_image.strip():
            errors.append(f"Missing og:image in {rel_name}")

        for raw_ld in parser.jsonld_blocks:
            jsonld_count += 1
            try:
                json.loads(raw_ld)
            except Exception as exc:
                errors.append(f"Invalid JSON-LD in {rel_name}: {exc}")

        for href in parser.hrefs:
            if not href.startswith("/") or href.startswith("//"):
                continue
            clean = href.split("#", 1)[0].split("?", 1)[0]
            if not clean or clean == "/":
                continue
            if clean.startswith("/go/"):
                if clean not in redirects:
                    errors.append(f"Broken /go redirect {clean} in {rel_name}")
                continue
            target_file = DIST_DIR / clean.lstrip("/")
            target_idx = DIST_DIR / clean.strip("/") / "index.html"
            if not target_file.exists() and not target_idx.exists():
                errors.append(f"Broken internal link {clean} in {rel_name}")

    stats["jsonld_blocks"] = jsonld_count
    return errors, warnings, stats


def audit_live(site_url: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not site_url:
        return ["No SITE_URL available for live checks"], warnings

    for path in ["/", "/about/", "/contact/", "/sitemap.xml", "/robots.txt", "/assets/favicon.svg", "/assets/og-card.png"]:
        url = f"{site_url}{path}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status >= 400:
                    errors.append(f"Live {url} returned HTTP {resp.status}")
        except Exception as exc:
            errors.append(f"Live {url} failed: {exc}")

    # Verify /go/<id> returns 302 to expected affiliate URL
    opener = urllib.request.build_opener(NoRedirect)
    affiliates = json.loads((DATA_DIR / "affiliates.json").read_text(encoding="utf-8"))
    for key, val in affiliates.items():
        if key.startswith("_") or not isinstance(val, dict) or not val.get("url"):
            continue
        go_url = f"{site_url}/go/{key}"
        try:
            req = urllib.request.Request(go_url, headers={"User-Agent": USER_AGENT})
            opener.open(req, timeout=15)
            errors.append(f"Live {go_url} did not return 302 redirect")
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 307, 308):
                loc = exc.headers.get("Location", "")
                if loc != val["url"]:
                    errors.append(f"Live {go_url} redirects to {loc} instead of {val['url']}")
            else:
                errors.append(f"Live {go_url} returned HTTP {exc.code}")
        except Exception as exc:
            errors.append(f"Live {go_url} failed: {exc}")

        # Polite destination health check (only fail on 404/410/5xx)
        dest = val["url"]
        try:
            req = urllib.request.Request(dest, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status >= 400:
                    errors.append(f"Affiliate target {key} ({dest}) returned HTTP {resp.status}")
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 429, 502, 503, 504):
                warnings.append(f"Affiliate target {key} returned transient/WAF HTTP {exc.code} (ignored)")
            elif exc.code in (404, 410, 500) or exc.code >= 505:
                errors.append(f"Affiliate target {key} ({dest}) returned HTTP {exc.code}")
            else:
                warnings.append(f"Affiliate target {key} returned HTTP {exc.code}")
        except Exception as exc:
            warnings.append(f"Affiliate target {key} check warning: {exc}")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit built microsite and optional live deployment.")
    parser.add_argument("--check-live", action="store_true", help="Also verify live deployed URLs and /go redirects.")
    args = parser.parse_args()

    errors, warnings, stats = audit_build()
    if args.check_live:
        live_errs, live_warns = audit_live(stats.get("site_url", ""))
        errors.extend(live_errs)
        warnings.extend(live_warns)

    summary = (
        f"Audit ({ROOT.name}): pages={stats.get('sitemap_urls', 0)}, "
        f"html={stats.get('html_files', 0)}, jsonld={stats.get('jsonld_blocks', 0)}, "
        f"errors={len(errors)}, warnings={len(warnings)}"
    )
    print(summary)
    for w in warnings:
        print(f"  [warn] {w}")
    for e in errors:
        print(f"  [FAIL] {e}", file=sys.stderr)

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(f"### Site Audit: `{ROOT.name}`\n\n- {summary}\n")
            if errors:
                fh.write("\n**Errors:**\n" + "\n".join(f"- {e}" for e in errors) + "\n")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
