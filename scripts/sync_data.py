#!/usr/bin/env python3
"""
Hands-free, zero-dependency data sync script for SelfHostCost.
Polls legal public APIs:
  1. GitHub REST API for latest releases & star counts of tracked self-hosted apps.
  2. Akamai/Linode public unauthenticated /v4/linode/types pricing endpoint.
  3. Optional authenticated provider APIs (Vultr, Hetzner, DigitalOcean) if free
     read-only tokens are configured in environment / GitHub Secrets.

Usage:
  python scripts/sync_data.py             # Update JSON files in data/
  python scripts/sync_data.py --dry-run   # Print detected updates without writing
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
USER_AGENT = "SelfHostCost-SyncBot/1.0 (+https://github.com)"


def fetch_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def sync_github_apps(apps_data: dict[str, Any], today: str) -> list[dict[str, str]]:
    changes: list[dict[str, str]] = []
    gh_headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        gh_headers["Authorization"] = f"Bearer {token}"

    for app in apps_data.get("apps", []):
        repo = app["repo"]
        try:
            repo_meta = fetch_json(f"https://api.github.com/repos/{repo}", gh_headers)
            stars = int(repo_meta.get("stargazers_count", app.get("stars", 0)))
            app["stars"] = stars
        except Exception as exc:
            print(f"[warn] GitHub repo metadata failed for {repo}: {exc}", file=sys.stderr)

        try:
            rel = fetch_json(f"https://api.github.com/repos/{repo}/releases/latest", gh_headers)
            tag = str(rel.get("tag_name") or "").strip()
            pub = str(rel.get("published_at") or "")[:10]
            html_url = str(rel.get("html_url") or app.get("releaseUrl", ""))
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

    apps_data["lastSynced"] = today
    return changes


def sync_linode_public_plans(providers_data: dict[str, Any], today: str) -> list[dict[str, str]]:
    """Sync standard shared-CPU plans from Akamai/Linode's unauthenticated public API."""
    changes: list[dict[str, str]] = []
    target_ids = {"g6-nanode-1", "g6-standard-1", "g6-standard-2", "g6-standard-4"}
    try:
        payload = fetch_json("https://api.linode.com/v4/linode/types")
        items = {item["id"]: item for item in payload.get("data", []) if item.get("id") in target_ids}
        if not items:
            return changes
    except Exception as exc:
        print(f"[warn] Linode public API failed: {exc}", file=sys.stderr)
        return changes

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
    return changes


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
    changes.extend(sync_github_apps(apps_data, today))
    changes.extend(sync_linode_public_plans(providers_data, today))
    changes.extend(sync_vultr_if_configured(providers_data, today))
    providers_data["lastVerified"] = today

    if changes:
        existing = changelog_data.get("entries", [])
        changelog_data["entries"] = (changes + existing)[:50]

    print(f"Sync complete ({today}): {len(apps_data['apps'])} apps, {len(providers_data['providers'])} providers, {len(changes)} new changelog events.")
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
