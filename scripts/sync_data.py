#!/usr/bin/env python3
"""
Hands-free, zero-dependency data sync script for SelfHostCost.
Polls legal public APIs & official pricing pages:
  1. GitHub REST API for latest releases & star counts of tracked self-hosted apps.
  2. Akamai/Linode public unauthenticated /v4/linode/types pricing endpoint.
  3. Optional authenticated Vultr API v2 if VULTR_API_KEY is configured.
  4. Public pricing page HTTP reachability & dollar-price token fingerprints.

Usage:
  python scripts/sync_data.py             # Update JSON files in data/
  python scripts/sync_data.py --dry-run   # Print detected updates without writing
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
USER_AGENT = "SelfHostCost-SyncBot/1.0 (+https://selfhost-cost.pages.dev)"
PRICE_RE = re.compile(r"\$\d+(?:\.\d{1,2})?")


def fetch_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_price_fingerprint(url: str, timeout: int = 15) -> tuple[int, str, list[str]]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(250_000).decode("utf-8", errors="ignore")
        prices = sorted(set(PRICE_RE.findall(raw)))[:30]
        digest = hashlib.sha256(",".join(prices).encode("utf-8")).hexdigest()[:12]
        return resp.status, digest, prices


def sync_github_apps(apps_data: dict[str, Any], today: str) -> tuple[list[dict[str, str]], int, int]:
    changes: list[dict[str, str]] = []
    gh_headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        gh_headers["Authorization"] = f"Bearer {token}"

    apps = apps_data.get("apps", [])
    ok_count = 0
    for app in apps:
        repo = app["repo"]
        repo_ok = False
        try:
            repo_meta = fetch_json(f"https://api.github.com/repos/{repo}", gh_headers)
            stars = int(repo_meta.get("stargazers_count", app.get("stars", 0)))
            app["stars"] = stars
            repo_ok = True
        except Exception as exc:
            print(f"[warn] GitHub repo metadata failed for {repo}: {exc}", file=sys.stderr)

        try:
            rel = fetch_json(f"https://api.github.com/repos/{repo}/releases/latest", gh_headers)
            tag = str(rel.get("tag_name") or "").strip()
            pub = str(rel.get("published_at") or "")[:10]
            html_url = str(rel.get("html_url") or app.get("releaseUrl", ""))
            repo_ok = True
            if tag and tag != app.get("latestVersion"):
                old_v = app.get("latestVersion", "unknown")
                app["latestVersion"] = tag
                if pub:
                    app["releasedAt"] = pub
                if html_url:
                    app["releaseUrl"] = html_url
                changes.append(
                    {
                        "date": today,
                        "type": "app_release",
                        "title": f"{app['name']} updated to {tag}",
                        "details": f"Detected new GitHub release for {repo} ({old_v} -> {tag}).",
                    }
                )
            elif pub:
                app["releasedAt"] = pub
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                print(f"[info] No latest release tag for {repo}", file=sys.stderr)
            else:
                print(f"[warn] GitHub release failed for {repo}: {exc}", file=sys.stderr)
        except Exception as exc:
            print(f"[warn] GitHub release failed for {repo}: {exc}", file=sys.stderr)

        if repo_ok:
            ok_count += 1

    if ok_count >= max(1, len(apps) // 2):
        apps_data["lastSynced"] = today
    return changes, ok_count, len(apps)


def sync_linode_public_plans(providers_data: dict[str, Any], today: str) -> tuple[list[dict[str, str]], bool]:
    """Sync standard shared-CPU plans from Akamai/Linode's unauthenticated public API."""
    changes: list[dict[str, str]] = []
    target_ids = {"g6-nanode-1", "g6-standard-1", "g6-standard-2", "g6-standard-4"}
    try:
        payload = fetch_json("https://api.linode.com/v4/linode/types")
        items = {item["id"]: item for item in payload.get("data", []) if item.get("id") in target_ids}
        if not items:
            return changes, False
    except Exception as exc:
        print(f"[warn] Linode public API failed: {exc}", file=sys.stderr)
        return changes, False

    for prov in providers_data.get("providers", []):
        if prov.get("id") != "linode":
            continue
        for plan in prov.get("plans", []):
            live = items.get(plan["id"])
            if not live:
                continue
            new_price = float(live.get("price", {}).get("monthly", plan["priceMonthly"]))
            new_ram = round(float(live.get("memory", plan["ramGb"] * 1024)) / 1024, 2)
            new_vcpu = int(live.get("vcpus", plan["vcpu"]))
            new_disk = round(float(live.get("disk", plan["storageGb"] * 1024)) / 1024)
            new_bw = round(float(live.get("transfer", plan["bandwidthTb"] * 1000)) / 1000, 2)

            if new_price != plan["priceMonthly"]:
                old_p = plan["priceMonthly"]
                plan["priceMonthly"] = new_price
                changes.append(
                    {
                        "date": today,
                        "type": "price_change",
                        "title": f"Akamai/Linode {plan['name']} price changed",
                        "details": f"Monthly price updated from ${old_p:.2f} to ${new_price:.2f} via Linode public API.",
                    }
                )
            plan["ramGb"] = int(new_ram) if new_ram.is_integer() else new_ram
            plan["vcpu"] = new_vcpu
            plan["storageGb"] = int(new_disk)
            plan["bandwidthTb"] = int(new_bw) if new_bw.is_integer() else new_bw
        prov["pricingSource"] = "linode_public_api_live"
    return changes, True


def sync_vultr_if_configured(providers_data: dict[str, Any], today: str) -> list[dict[str, str]]:
    """Optional live sync when free VULTR_API_KEY is set in GitHub Secrets."""
    token = os.environ.get("VULTR_API_KEY")
    if not token:
        return []
    changes: list[dict[str, str]] = []
    try:
        payload = fetch_json(
            "https://api.vultr.com/v2/plans?type=vc2",
            headers={"Authorization": f"Bearer {token}"},
        )
        items = {p["id"]: p for p in payload.get("plans", [])}
    except Exception as exc:
        print(f"[warn] Vultr API failed: {exc}", file=sys.stderr)
        return []

    for prov in providers_data.get("providers", []):
        if prov.get("id") != "vultr":
            continue
        for plan in prov.get("plans", []):
            live = items.get(plan["id"])
            if not live:
                continue
            new_price = float(live.get("monthly_cost", plan["priceMonthly"]))
            if new_price != plan["priceMonthly"]:
                old_p = plan["priceMonthly"]
                plan["priceMonthly"] = new_price
                changes.append(
                    {
                        "date": today,
                        "type": "price_change",
                        "title": f"Vultr {plan['name']} price changed",
                        "details": f"Monthly price updated from ${old_p:.2f} to ${new_price:.2f} via Vultr API v2.",
                    }
                )
        prov["pricingSource"] = "vultr_api_v2_live"
    return changes


def sync_provider_pricing_pages(providers_data: dict[str, Any], today: str) -> tuple[list[dict[str, str]], list[str], int, int]:
    changes: list[dict[str, str]] = []
    summary_rows: list[str] = []
    total = 0
    valid = 0
    for prov in providers_data.get("providers", []):
        url = prov.get("pricingUrl")
        if not url:
            continue
        total += 1
        try:
            status, digest, prices = fetch_price_fingerprint(url)
            prov["lastHttpStatus"] = status
            prov["priceTokenCount"] = len(prices)
            if len(prices) < 3:
                summary_rows.append(f"| `{prov['id']}` | HTTP {status} | {len(prices)} tokens (skipped JS/thin) |")
                continue
            valid += 1
            prov["lastVerified"] = today
            old_digest = prov.get("priceFingerprint")
            if old_digest and old_digest != digest:
                changes.append(
                    {
                        "date": today,
                        "type": "pricing_diff",
                        "title": f"{prov['name']} pricing page tokens changed",
                        "details": f"Detected updated public price tokens on {url} (HTTP {status}). Review plans if needed.",
                    }
                )
            prov["priceFingerprint"] = digest
            summary_rows.append(f"| `{prov['id']}` | HTTP {status} | {len(prices)} tokens (`{digest}`) |")
        except Exception as exc:
            prov["lastHttpStatus"] = 0
            summary_rows.append(f"| `{prov['id']}` | ERR | `{exc}` |")
            print(f"[warn] {prov['id']} pricing check ({url}): {exc}", file=sys.stderr)
    return changes, summary_rows, valid, total


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync SelfHostCost public data feeds.")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and print summary without saving files.")
    args = parser.parse_args()

    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    apps_path = DATA_DIR / "apps.json"
    providers_path = DATA_DIR / "providers.json"
    changelog_path = DATA_DIR / "changelog.json"

    apps_data = json.loads(apps_path.read_text(encoding="utf-8"))
    providers_data = json.loads(providers_path.read_text(encoding="utf-8"))
    changelog_data = json.loads(changelog_path.read_text(encoding="utf-8"))

    changes: list[dict[str, str]] = []
    app_changes, apps_ok, apps_total = sync_github_apps(apps_data, today)
    changes.extend(app_changes)
    linode_changes, linode_ok = sync_linode_public_plans(providers_data, today)
    changes.extend(linode_changes)
    changes.extend(sync_vultr_if_configured(providers_data, today))
    page_changes, summary_rows, valid_pages, total_pages = sync_provider_pricing_pages(providers_data, today)
    changes.extend(page_changes)

    if linode_ok or (total_pages > 0 and valid_pages >= max(1, total_pages // 2)):
        providers_data["lastVerified"] = today

    if changes:
        existing = changelog_data.get("entries", [])
        changelog_data["entries"] = (changes + existing)[:50]

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(f"### SelfHostCost Sync ({today})\n\n")
            fh.write(f"- GitHub apps synced: **{apps_ok}/{apps_total}**\n")
            fh.write(f"- Linode public API: **{'OK' if linode_ok else 'WARN'}**\n")
            fh.write(f"- Pricing pages verified: **{valid_pages}/{total_pages}**\n")
            fh.write(f"- Changelog events: **{len(changes)}**\n\n")
            if summary_rows:
                fh.write("| Provider | Status | Details |\n| :--- | :--- | :--- |\n")
                fh.write("\n".join(summary_rows) + "\n")

    print(
        f"Sync complete ({today}): apps={apps_ok}/{apps_total}, linode_ok={linode_ok}, "
        f"pages={valid_pages}/{total_pages}, changes={len(changes)}."
    )
    for c in changes:
        print(f"  - [{c['type']}] {c['title']}: {c['details']}")

    if not args.dry_run:
        apps_path.write_text(json.dumps(apps_data, indent=2) + "\n", encoding="utf-8")
        providers_path.write_text(json.dumps(providers_data, indent=2) + "\n", encoding="utf-8")
        changelog_path.write_text(json.dumps(changelog_data, indent=2) + "\n", encoding="utf-8")
        print("Saved updated JSON files to data/.")
    else:
        print("Dry run enabled: no files modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
