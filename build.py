#!/usr/bin/env python3
"""
Zero-dependency Static Site Generator for SelfHostCost.
Builds clean static HTML, sitemap.xml, robots.txt, and Cloudflare _headers into dist/.

Cloudflare Pages settings:
  Build command: python3 build.py
  Build output directory: dist
  Optional env var: SITE_URL (default: https://selfhost-cost.pages.dev)
"""

from __future__ import annotations

import html
import itertools
import json
import os
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"

SITE_NAME = "SelfHostCost"
SITE_URL = os.environ.get("SITE_URL", "https://selfhost-cost.pages.dev").rstrip("/")
GOOGLE_SITE_VERIFICATION = os.environ.get(
    "GOOGLE_SITE_VERIFICATION", "aP_2zYNYJBff1dwqJyeQqQfZZq56hZFyhSS7xeX3CPY"
).strip()


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def load_data() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    providers = json.loads((DATA_DIR / "providers.json").read_text(encoding="utf-8"))
    apps = json.loads((DATA_DIR / "apps.json").read_text(encoding="utf-8"))
    affiliates = json.loads((DATA_DIR / "affiliates.json").read_text(encoding="utf-8"))
    changelog = json.loads((DATA_DIR / "changelog.json").read_text(encoding="utf-8"))
    return providers, apps, affiliates, changelog


def render_layout(
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    last_verified: str,
    extra_head: str = "",
) -> str:
    canonical = f"{SITE_URL}{canonical_path}"
    gsc_meta = (
        f'<meta name="google-site-verification" content="{esc(GOOGLE_SITE_VERIFICATION)}" />'
        if GOOGLE_SITE_VERIFICATION
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:type" content="website" />
  <meta property="og:url" content="{esc(canonical)}" />
  {gsc_meta}
  <link rel="stylesheet" href="/assets/styles.css" />
  {extra_head}
</head>
<body>
  <div class="disclosure-bar">
    <div class="container">
      <strong>Affiliate Disclosure:</strong> Some outbound links on {SITE_NAME} are affiliate links—if you sign up, we may earn a commission at zero extra cost to you. Rankings are sorted strictly by specs &amp; price. <a href="/disclosure/">Read full disclosure</a>.
    </div>
  </div>
  <header class="site-header">
    <div class="container nav-row">
      <a class="brand" href="/"><span class="brand-dot"></span>{SITE_NAME}</a>
      <nav class="nav-links" aria-label="Primary">
        <a href="/#calculator">Calculator</a>
        <a href="/#apps">App Guides</a>
        <a href="/#comparisons">Comparisons</a>
        <a href="/updates/">Live Updates</a>
        <a href="/disclosure/">Disclosure</a>
      </nav>
    </div>
  </header>
  <main class="container">
    {body_html}
  </main>
  <footer class="site-footer">
    <div class="container footer-row">
      <div>
        <strong>{SITE_NAME}</strong> &middot; Independent VPS &amp; Self-Hosting Cost Index &middot; Last verified: <span class="mono">{esc(last_verified)}</span><br />
        Prices and specs are informational; always verify final billing terms on the provider's official checkout page.
      </div>
      <div class="footer-links">
        <a href="/updates/">Changelog</a>
        <a href="/disclosure/">Affiliate Disclosure</a>
        <a href="/privacy/">Privacy (No Cookies)</a>
        <a href="/sitemap.xml">Sitemap</a>
      </div>
    </div>
  </footer>
  <script src="/assets/calculator.js" defer></script>
</body>
</html>
"""


def cheapest_plan_for(prov: dict[str, Any], min_ram: float, min_vcpu: int, min_storage: int) -> dict[str, Any] | None:
    qualifying = [
        p
        for p in prov["plans"]
        if p["ramGb"] >= min_ram
        and p["vcpu"] >= min_vcpu
        and (prov["type"] == "Managed PaaS" or p["storageGb"] >= min_storage)
    ]
    if not qualifying:
        return None
    return min(qualifying, key=lambda x: x["priceMonthly"])


def build_index(
    providers_data: dict[str, Any],
    apps_data: dict[str, Any],
    affiliates: dict[str, Any],
    changelog: dict[str, Any],
) -> str:
    providers = providers_data["providers"]
    apps = apps_data["apps"]
    last_verified = providers_data["lastVerified"]

    catalog_json = json.dumps(
        {"providers": providers, "apps": apps, "affiliates": affiliates},
        separators=(",", ":"),
    )

    app_cards = "\n".join(
        f"""<a class="link-card" href="/host/{esc(a['slug'])}/">
          <div>
            <h3>Best VPS for {esc(a['name'])}</h3>
            <p>{esc(a['summary'])}</p>
          </div>
          <div class="link-meta">Rec: {esc(a['recRamGb'])} GB RAM &middot; {esc(a['latestVersion'])}</div>
        </a>"""
        for a in apps
    )

    pairs = list(itertools.combinations(providers, 2))[:12]
    compare_cards = "\n".join(
        f"""<a class="link-card" href="/compare/{esc(a['id'])}-vs-{esc(b['id'])}/">
          <div>
            <h3>{esc(a['name'])} vs {esc(b['name'])}</h3>
            <p>{esc(a['bestFor'])} vs {esc(b['bestFor'])}.</p>
          </div>
          <div class="link-meta">From ${min(p['priceMonthly'] for p in a['plans']):.2f}/mo vs ${min(p['priceMonthly'] for p in b['plans']):.2f}/mo</div>
        </a>"""
        for a, b in pairs
    )

    recent_updates = "\n".join(
        f"<li><span class='mono'>{esc(e['date'])}</span> &mdash; <strong>{esc(e['title'])}</strong>: {esc(e['details'])}</li>"
        for e in changelog.get("entries", [])[:5]
    )

    schema = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": f"{SITE_NAME} Self-Hosting VPS Calculator",
            "url": f"{SITE_URL}/",
            "applicationCategory": "DeveloperApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        }
    )

    body = f"""
    <section class="hero">
      <div class="eyebrow">&#9679; Auto-Synced Daily &middot; {esc(last_verified)}</div>
      <h1>Cut Your SaaS Bill by Self-Hosting on the Right VPS</h1>
      <p>Select the open-source apps you want to run—like <strong>n8n, Coolify, Dokploy, Open WebUI, or Supabase</strong>—to see exact RAM sizing, annual savings vs cloud SaaS, and the best-value hosts in seconds.</p>
      <div class="meta-pills">
        <span class="pill">Providers: <strong>{len(providers)}</strong></span>
        <span class="pill">Tracked Apps: <strong>{len(apps)}</strong></span>
        <span class="pill">GitHub &amp; Public API Synced</span>
        <span class="pill">Zero Cookies</span>
      </div>
    </section>

    <section class="section" id="calculator">
      <div class="card calc-grid">
        <div>
          <h2 class="section-title" style="margin-bottom:4px;">1. Pick Your Self-Hosted Stack</h2>
          <div class="section-sub">Click one or more apps to auto-size RAM (+0.5 GB OS buffer), vCPU, and SSD—or tune the sliders below.</div>
          <div class="chip-grid" id="app-chips"></div>
        </div>
        <div class="controls-row">
          <div class="control">
            <label for="min-ram">Min RAM <span id="ram-val">4 GB</span></label>
            <input id="min-ram" type="range" min="1" max="32" step="1" value="4" />
          </div>
          <div class="control">
            <label for="min-vcpu">Min vCPU <span id="vcpu-val">2 vCPU</span></label>
            <input id="min-vcpu" type="range" min="1" max="8" step="1" value="2" />
          </div>
          <div class="control">
            <label for="min-storage">Min Storage <span id="storage-val">30 GB</span></label>
            <input id="min-storage" type="range" min="10" max="200" step="10" value="30" />
          </div>
          <div class="control">
            <label for="provider-type">Hosting Type</label>
            <select id="provider-type">
              <option value="all">All (VPS + Managed PaaS)</option>
              <option value="VPS">Self-Managed VPS Only</option>
              <option value="Managed PaaS">Zero-SSH Managed PaaS</option>
            </select>
          </div>
        </div>
      </div>

      <div class="savings-banner" id="savings-banner">Calculating savings...</div>
      <div class="verdict-grid" id="verdict-cards"></div>

      <div class="section-header" style="margin-top:8px;">
        <h2 class="section-title">Full Qualifying Plan Matrix</h2>
        <span class="section-sub">Sorted strictly by lowest qualifying monthly entry</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Plan</th>
              <th>RAM / CPU</th>
              <th>Disk / Traffic</th>
              <th>Setup</th>
              <th>Est. Price</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody id="results-body"></tbody>
        </table>
      </div>
    </section>

    <section class="section" id="apps">
      <div class="section-header">
        <h2 class="section-title">App-Specific Hosting &amp; Deploy Guides</h2>
        <span class="section-sub">Includes sizing specs, savings &amp; copy-paste quickstart commands</span>
      </div>
      <div class="grid-cards">{app_cards}</div>
    </section>

    <section class="section" id="comparisons">
      <div class="section-header">
        <h2 class="section-title">Head-to-Head Provider Comparisons</h2>
        <span class="section-sub">Objective $/GB RAM, billing models &amp; tradeoffs</span>
      </div>
      <div class="grid-cards">{compare_cards}</div>
    </section>

    <section class="section">
      <div class="card">
        <h2 class="section-title">Latest Automated Ecosystem Updates</h2>
        <ul style="margin:0;padding-left:18px;color:var(--muted);">{recent_updates}</ul>
        <p style="margin:12px 0 0;"><a href="/updates/">View full changelog &rarr;</a></p>
      </div>
    </section>

    <script id="catalog-data" type="application/json">{catalog_json}</script>
    """
    return render_layout(
        title=f"{SITE_NAME} — Cheapest VPS & Cloud Calculator for Self-Hosting (n8n, Coolify, Open WebUI)",
        description="Compare the cheapest VPS and PaaS plans for self-hosting n8n, Coolify, Dokploy, Open WebUI, Supabase, and more. Auto-updated daily from public APIs.",
        canonical_path="/",
        body_html=body,
        last_verified=last_verified,
        extra_head=f'<script type="application/ld+json">{schema}</script>',
    )


def build_app_page(
    app: dict[str, Any],
    providers: list[dict[str, Any]],
    affiliates: dict[str, Any],
    last_verified: str,
) -> str:
    rows = []
    for prov in providers:
        plan = cheapest_plan_for(prov, app["recRamGb"], app["minVcpu"], app["minStorageGb"])
        if not plan:
            continue
        aff = affiliates.get(prov["id"], {"url": "#", "ctaLabel": "View Plan →"})
        rows.append((plan["priceMonthly"], prov, plan, aff))
    rows.sort(key=lambda x: x[0])

    lowest_price = rows[0][0] if rows else 0.0
    saas_ref = float(app.get("saasRefMonthly") or 0)
    saas_name = app.get("saasRefName") or "Managed Cloud"
    savings_html = ""
    if saas_ref > lowest_price and lowest_price > 0:
        annual_save = round((saas_ref - lowest_price) * 12)
        savings_html = f"""
        <div class="savings-banner">
          <div>
            <strong>Why self-host {esc(app['name'])}?</strong><br />
            <span style="font-size:0.86rem;color:var(--muted);">{esc(saas_name)} starts around ~${saas_ref:.0f}/mo vs self-hosting from ${lowest_price:.2f}/mo.</span>
          </div>
          <div class="savings-amount">Save ~${annual_save:,}/year</div>
        </div>
        """

    quickstart = app.get("quickstartCmd") or ""
    quickstart_html = ""
    if quickstart:
        quickstart_html = f"""
        <div class="code-box">
          <div class="code-bar">
            <span>Quickstart Command ({esc(app['deployMethod'])})</span>
            <button type="button" class="copy-btn" data-copy-target="qs-cmd">Copy</button>
          </div>
          <pre id="qs-cmd">{esc(quickstart)}</pre>
        </div>
        """

    tr_html = "\n".join(
        f"""<tr>
          <td>
            <div class="prov-cell">
              <span class="prov-badge" style="background:{esc(prov['accent'])}">{esc(prov['badge'])}</span>
              <div><strong>{esc(prov['name'])}</strong>{'<span class="tag tag-best">Lowest Cost</span>' if i == 0 else ('<span class="tag tag-easy">1-Click Setup</span>' if prov.get('setupEffort') == '1-Click Template' else '')}<div style="font-size:0.78rem;color:var(--muted)">{esc(prov.get('perk') or prov['regions'])}</div></div>
            </div>
          </td>
          <td class="mono">{esc(plan['name'])}</td>
          <td class="mono">{esc(plan['ramGb'])} GB / {esc(plan['vcpu'])} vCPU</td>
          <td class="mono">{esc(plan['storageGb'])} GB / {esc(plan['bandwidthTb'])} TB</td>
          <td style="font-size:0.82rem;color:var(--muted)">{esc(prov.get('setupEffort') or prov['type'])}</td>
          <td class="price">${plan['priceMonthly']:.2f}/mo</td>
          <td><a class="cta-btn" href="{esc(aff['url'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff['ctaLabel'])}</a></td>
        </tr>"""
        for i, (_, prov, plan, aff) in enumerate(rows)
    )

    stars_str = f"{app['stars']:,} stars" if app.get("stars") else "Open Source"
    body = f"""
    <section class="hero">
      <p style="margin:0 0 10px;"><a href="/">&larr; Back to Stack Calculator</a></p>
      <div class="eyebrow">Latest Release: {esc(app['latestVersion'])} &middot; {esc(stars_str)}</div>
      <h1>Cheapest VPS to Self-Host {esc(app['name'])} (2026)</h1>
      <p>{esc(app['summary'])}</p>
      <div class="meta-pills">
        <span class="pill">Minimum: <strong>{esc(app['minRamGb'])} GB RAM</strong></span>
        <span class="pill">Recommended: <strong>{esc(app['recRamGb'])} GB RAM / {esc(app['minVcpu'])} vCPU</strong></span>
        <span class="pill">Storage: <strong>{esc(app['minStorageGb'])} GB SSD</strong></span>
        <span class="pill">Released: <strong>{esc(app['releasedAt'])}</strong></span>
      </div>
    </section>

    <section class="section">
      {savings_html}
      <div class="card" style="margin-bottom:22px;">
        <h2 class="section-title" style="margin-bottom:8px;">Sizing &amp; 5-Minute Setup for {esc(app['name'])}</h2>
        <p style="margin:0;color:var(--muted);">{esc(app['sizingNotes'])}</p>
        {quickstart_html}
        <p style="margin:12px 0 0;font-size:0.84rem;color:var(--muted);">
          Always check official docs before production deploys &middot; <a href="{esc(app['releaseUrl'])}" target="_blank" rel="noopener noreferrer">Official GitHub Releases &nearr;</a>
        </p>
      </div>

      <h2 class="section-title">Best Qualifying Providers for {esc(app['name'])}</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Plan</th>
              <th>RAM / CPU</th>
              <th>Disk / Traffic</th>
              <th>Setup</th>
              <th>Est. Price</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>{tr_html}</tbody>
        </table>
      </div>
    </section>
    """
    return render_layout(
        title=f"Cheapest VPS for {app['name']} — Specs, Savings & Live Pricing ({SITE_NAME})",
        description=f"Compare the cheapest VPS and PaaS plans to self-host {app['name']} ({app['latestVersion']}). Recommended {app['recRamGb']} GB RAM, annual savings, and quickstart command.",
        canonical_path=f"/host/{app['slug']}/",
        body_html=body,
        last_verified=last_verified,
    )


def build_compare_page(
    a: dict[str, Any],
    b: dict[str, Any],
    affiliates: dict[str, Any],
    last_verified: str,
) -> str:
    aff_a = affiliates.get(a["id"], {"url": "#", "ctaLabel": f"Visit {a['name']} →"})
    aff_b = affiliates.get(b["id"], {"url": "#", "ctaLabel": f"Visit {b['name']} →"})

    min_a = min(p["priceMonthly"] for p in a["plans"])
    min_b = min(p["priceMonthly"] for p in b["plans"])
    val_a = min(p["priceMonthly"] / p["ramGb"] for p in a["plans"])
    val_b = min(p["priceMonthly"] / p["ramGb"] for p in b["plans"])
    cheaper_ram = a["name"] if val_a <= val_b else b["name"]

    def plan_rows(prov: dict[str, Any]) -> str:
        return "\n".join(
            f"<tr><td class='mono'>{esc(p['name'])}</td><td class='mono'>{esc(p['ramGb'])} GB</td><td class='mono'>{esc(p['vcpu'])}</td><td class='mono'>{esc(p['storageGb'])} GB</td><td class='price'>${p['priceMonthly']:.2f}</td></tr>"
            for p in prov["plans"]
        )

    body = f"""
    <section class="hero">
      <p style="margin:0 0 10px;"><a href="/">&larr; Back to Stack Calculator</a></p>
      <div class="eyebrow">Head-to-Head Comparison &middot; Verified {esc(last_verified)}</div>
      <h1>{esc(a['name'])} vs {esc(b['name'])} for Self-Hosting</h1>
      <p>Side-by-side comparison of entry pricing, price per GB of RAM, setup effort, and regions. <strong>{esc(cheaper_ram)}</strong> currently delivers the lower price per GB of RAM.</p>
    </section>

    <section class="section">
      <div class="table-wrap" style="margin-bottom:22px;">
        <table>
          <thead>
            <tr>
              <th>Metric</th>
              <th>{esc(a['name'])}</th>
              <th>{esc(b['name'])}</th>
            </tr>
          </thead>
          <tbody>
            <tr><td><strong>Setup Experience</strong></td><td>{esc(a.get('setupEffort') or a['type'])}</td><td>{esc(b.get('setupEffort') or b['type'])}</td></tr>
            <tr><td><strong>Highlight</strong></td><td>{esc(a.get('perk') or a['bestFor'])}</td><td>{esc(b.get('perk') or b['bestFor'])}</td></tr>
            <tr><td><strong>Billing Model</strong></td><td>{esc(a['billingModel'])}</td><td>{esc(b['billingModel'])}</td></tr>
            <tr><td><strong>Regions</strong></td><td>{esc(a['regions'])}</td><td>{esc(b['regions'])}</td></tr>
            <tr><td><strong>Lowest Entry Plan</strong></td><td class="price">${min_a:.2f}/mo</td><td class="price">${min_b:.2f}/mo</td></tr>
            <tr><td><strong>Best Price / GB RAM</strong></td><td class="mono">${val_a:.2f}/GB</td><td class="mono">${val_b:.2f}/GB</td></tr>
            <tr>
              <td><strong>Official Plans</strong></td>
              <td><a class="cta-btn" href="{esc(aff_a['url'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff_a['ctaLabel'])}</a></td>
              <td><a class="cta-btn" href="{esc(aff_b['url'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff_b['ctaLabel'])}</a></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="two-col">
        <div class="card">
          <h2 class="section-title">{esc(a['name'])} Plans</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Plan</th><th>RAM</th><th>vCPU</th><th>Disk</th><th>$/mo</th></tr></thead>
              <tbody>{plan_rows(a)}</tbody>
            </table>
          </div>
          <h3 style="margin:16px 0 6px;font-size:0.95rem;">Strengths</h3>
          <ul style="margin:0;padding-left:18px;color:var(--muted);">{''.join(f'<li>{esc(x)}</li>' for x in a['pros'])}</ul>
          <h3 style="margin:12px 0 6px;font-size:0.95rem;">Tradeoffs</h3>
          <ul style="margin:0;padding-left:18px;color:var(--muted);">{''.join(f'<li>{esc(x)}</li>' for x in a['cons'])}</ul>
        </div>
        <div class="card">
          <h2 class="section-title">{esc(b['name'])} Plans</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Plan</th><th>RAM</th><th>vCPU</th><th>Disk</th><th>$/mo</th></tr></thead>
              <tbody>{plan_rows(b)}</tbody>
            </table>
          </div>
          <h3 style="margin:16px 0 6px;font-size:0.95rem;">Strengths</h3>
          <ul style="margin:0;padding-left:18px;color:var(--muted);">{''.join(f'<li>{esc(x)}</li>' for x in b['pros'])}</ul>
          <h3 style="margin:12px 0 6px;font-size:0.95rem;">Tradeoffs</h3>
          <ul style="margin:0;padding-left:18px;color:var(--muted);">{''.join(f'<li>{esc(x)}</li>' for x in b['cons'])}</ul>
        </div>
      </div>
    </section>
    """
    return render_layout(
        title=f"{a['name']} vs {b['name']} — Self-Hosting VPS Pricing & Specs ({SITE_NAME})",
        description=f"Compare {a['name']} (${min_a:.2f}/mo) vs {b['name']} (${min_b:.2f}/mo) for self-hosting Docker, n8n, Coolify, and AI apps.",
        canonical_path=f"/compare/{a['id']}-vs-{b['id']}/",
        body_html=body,
        last_verified=last_verified,
    )


def build_updates_page(changelog: dict[str, Any], last_verified: str) -> str:
    items = "\n".join(
        f"""<div class="card" style="margin-bottom:12px;">
          <div class="mono" style="font-size:0.78rem;color:#a5b4fc;">{esc(e['date'])} &middot; {esc(e['type'].upper())}</div>
          <h2 style="margin:4px 0 6px;font-size:1.05rem;">{esc(e['title'])}</h2>
          <p style="margin:0;color:var(--muted);font-size:0.9rem;">{esc(e['details'])}</p>
        </div>"""
        for e in changelog.get("entries", [])
    )
    body = f"""
    <section class="hero">
      <p style="margin:0 0 8px;"><a href="/">&larr; Back to Stack Calculator</a></p>
      <h1>Automated Ecosystem &amp; Pricing Changelog</h1>
      <p>Every day, our open sync job checks public GitHub releases for tracked self-hosted apps and public cloud pricing feeds, logging verified changes below.</p>
    </section>
    <section class="section">{items}</section>
    """
    return render_layout(
        title=f"Live Updates & Changelog — {SITE_NAME}",
        description="Automated log of new self-hosted app releases and VPS pricing updates tracked by SelfHostCost.",
        canonical_path="/updates/",
        body_html=body,
        last_verified=last_verified,
    )


def build_disclosure_page(last_verified: str) -> str:
    body = f"""
    <section class="hero">
      <p style="margin:0 0 8px;"><a href="/">&larr; Back to Stack Calculator</a></p>
      <h1>Affiliate Disclosure &amp; Editorial Independence</h1>
    </section>
    <section class="section">
      <div class="prose-card">
        <p><strong>{SITE_NAME}</strong> is an independent, free comparison tool funded through affiliate partnerships. In accordance with U.S. FTC 16 CFR Part 255 guidelines and Philippine consumer transparency standards:</p>
        <ul>
          <li>Some outbound links to cloud and VPS providers are affiliate or referral links. If you click through and purchase a qualifying plan, we may earn a commission at <strong>zero extra cost to you</strong>.</li>
          <li>All outbound provider links carry <code>rel="nofollow sponsored noopener noreferrer"</code>.</li>
          <li><strong>No pay-to-rank:</strong> Calculator tables are sorted strictly by objective numerical criteria (monthly price, RAM, vCPU, storage). We intentionally include providers that do not pay cash commissions (such as Hetzner Cloud) so comparisons remain honest and complete.</li>
          <li><strong>Pricing accuracy:</strong> Cloud pricing, promotional terms, and VAT/taxes change frequently. Always confirm final terms on the provider's official checkout page before purchasing.</li>
          <li>All trademarks, service marks, and brand names are the property of their respective owners and are used strictly for nominative comparison.</li>
        </ul>
      </div>
    </section>
    """
    return render_layout(
        title=f"Affiliate Disclosure — {SITE_NAME}",
        description="Transparent FTC-compliant affiliate disclosure and editorial independence policy for SelfHostCost.",
        canonical_path="/disclosure/",
        body_html=body,
        last_verified=last_verified,
    )


def build_privacy_page(last_verified: str) -> str:
    body = f"""
    <section class="hero">
      <p style="margin:0 0 8px;"><a href="/">&larr; Back to Stack Calculator</a></p>
      <h1>Privacy Policy (Zero Cookies, Zero PII)</h1>
    </section>
    <section class="section">
      <div class="prose-card">
        <p><strong>{SITE_NAME}</strong> is a static website engineered to collect as little data as possible:</p>
        <ul>
          <li><strong>No accounts or forms:</strong> We do not collect names, email addresses, payment details, or personal identifiers.</li>
          <li><strong>No tracking cookies:</strong> This site sets zero first-party advertising or behavioral tracking cookies. All calculator filtering runs locally inside your browser.</li>
          <li><strong>Cookieless aggregate analytics:</strong> We may use Cloudflare Web Analytics to count aggregate pageviews without tracking individual users across sites.</li>
          <li><strong>Third-party links:</strong> When you click an outbound provider link, that provider's own privacy policy and cookie practices apply.</li>
        </ul>
      </div>
    </section>
    """
    return render_layout(
        title=f"Privacy Policy — {SITE_NAME}",
        description="Zero-cookie, zero-PII privacy policy for SelfHostCost.",
        canonical_path="/privacy/",
        body_html=body,
        last_verified=last_verified,
    )


def write_page(rel_path: str, content: str) -> None:
    target = DIST_DIR / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def main() -> int:
    providers_data, apps_data, affiliates, changelog = load_data()
    providers = providers_data["providers"]
    apps = apps_data["apps"]
    last_verified = providers_data["lastVerified"]

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ASSETS_DIR, DIST_DIR / "assets")

    urls: list[str] = ["/"]
    write_page("index.html", build_index(providers_data, apps_data, affiliates, changelog))

    for app in apps:
        path = f"/host/{app['slug']}/"
        urls.append(path)
        write_page(f"host/{app['slug']}/index.html", build_app_page(app, providers, affiliates, last_verified))

    for a, b in itertools.combinations(providers, 2):
        path = f"/compare/{a['id']}-vs-{b['id']}/"
        urls.append(path)
        write_page(f"compare/{a['id']}-vs-{b['id']}/index.html", build_compare_page(a, b, affiliates, last_verified))

    for static_path, builder in [
        ("/updates/", build_updates_page(changelog, last_verified)),
        ("/disclosure/", build_disclosure_page(last_verified)),
        ("/privacy/", build_privacy_page(last_verified)),
    ]:
        urls.append(static_path)
        write_page(f"{static_path.strip('/')}/index.html", builder)

    sitemap_items = "\n".join(
        f"  <url><loc>{esc(SITE_URL + u)}</loc><lastmod>{esc(last_verified)}</lastmod></url>"
        for u in urls
    )
    write_page(
        "sitemap.xml",
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sitemap_items}\n</urlset>\n',
    )
    write_page("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    write_page(
        "_headers",
        """/*
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
/assets/*
  Cache-Control: public, max-age=86400
""",
    )

    print(f"Built {len(urls)} pages into {DIST_DIR} (SITE_URL={SITE_URL})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
