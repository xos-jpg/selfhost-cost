#!/usr/bin/env python3
"""
Zero-dependency Static Site Generator for SelfHostCost.
Builds clean static HTML, sitemap.xml, robots.txt, 404.html, and Cloudflare _headers/_redirects into dist/.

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
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"

SITE_NAME = "SelfHostCost"
SITE_URL = os.environ.get("SITE_URL", "https://selfhost-cost.pages.dev").rstrip("/")
GOOGLE_SITE_VERIFICATION = os.environ.get(
    "GOOGLE_SITE_VERIFICATION", "aP_2zYNYJBff1dwqJyeQqQfZZq56hZFyhSS7xeX3CPY"
).strip()

BRAND_SVG = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true">'
    '<rect x="2" y="2.5" width="12" height="4" rx="1" stroke="currentColor" stroke-width="1.6"/>'
    '<rect x="2" y="9.5" width="12" height="4" rx="1" stroke="currentColor" stroke-width="1.6"/>'
    '<circle cx="4.5" cy="4.5" r="0.8" fill="currentColor"/>'
    '<circle cx="4.5" cy="11.5" r="0.8" fill="currentColor"/>'
    "</svg>"
)

MENU_SVG = (
    '<svg width="18" height="18" viewBox="0 0 20 20" fill="none" aria-hidden="true">'
    '<path d="M3 5.5h14M3 10h14M3 14.5h14" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>'
    "</svg>"
)


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def json_ld(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>'


def breadcrumb_schema(items: list[tuple[str, str]]) -> str:
    return json_ld(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx,
                    "name": name,
                    "item": f"{SITE_URL}{path}",
                }
                for idx, (name, path) in enumerate(items, start=1)
            ],
        }
    )


def faq_schema_block(faqs: list[tuple[str, str]]) -> str:
    return json_ld(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": ans},
                }
                for q, ans in faqs
            ],
        }
    )


def render_faq_section(faqs: list[tuple[str, str]]) -> str:
    items = "\n".join(
        f"""<div class="faq-item">
          <h3>{esc(q)}</h3>
          <p>{esc(ans)}</p>
        </div>"""
        for q, ans in faqs
    )
    return f"""
      <section class="faq-section">
        <h2 class="section-title" style="margin-bottom:12px;">Frequently Asked Questions</h2>
        <div class="faq-list">{items}</div>
      </section>
    """


def render_related_section(title: str, links: list[tuple[str, str, str]]) -> str:
    cards = "\n".join(
        f'<a class="related-card" href="{esc(href)}"><strong>{esc(label)}</strong><span>{esc(meta)}</span></a>'
        for label, meta, href in links
    )
    return f"""
      <section class="related-section">
        <h2 class="section-title">{esc(title)}</h2>
        <div class="related-grid">{cards}</div>
      </section>
    """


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
    og_image = f"{SITE_URL}/assets/og-card.png"
    gsc_meta = (
        f'<meta name="google-site-verification" content="{esc(GOOGLE_SITE_VERIFICATION)}" />'
        if GOOGLE_SITE_VERIFICATION
        else ""
    )

    def nav_attr(href: str) -> str:
        if href == "/#calculator" and canonical_path == "/":
            return ' aria-current="page"'
        if href == canonical_path:
            return ' aria-current="page"'
        return ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <link rel="icon" type="image/svg+xml" href="/assets/favicon.svg" />
  <meta property="og:site_name" content="{esc(SITE_NAME)}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:type" content="website" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:image" content="{esc(og_image)}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(description)}" />
  <meta name="twitter:image" content="{esc(og_image)}" />
  {gsc_meta}
  <link rel="stylesheet" href="/assets/styles.css" />
  {extra_head}
</head>
<body>
  <header class="site-header">
    <div class="container nav-row">
      <a class="brand" href="/">
        <span class="brand-mark">{BRAND_SVG}</span>
        <span>{SITE_NAME}</span>
      </a>
      <button type="button" class="nav-toggle" id="nav-toggle" aria-expanded="false" aria-controls="primary-nav" aria-label="Toggle navigation">
        {MENU_SVG}
      </button>
      <nav class="nav-links" id="primary-nav" aria-label="Primary">
        <a href="/#calculator"{nav_attr('/#calculator')}>Calculator</a>
        <a href="/#apps">App Guides</a>
        <a href="/#comparisons">Comparisons</a>
        <a href="/about/"{nav_attr('/about/')}>About</a>
        <a href="/updates/"{nav_attr('/updates/')}>Updates</a>
        <a href="/disclosure/"{nav_attr('/disclosure/')}>Disclosure</a>
      </nav>
    </div>
  </header>
  <main class="container">
    {body_html}
  </main>
  <footer class="site-footer">
    <div class="container">
      <div class="footer-row">
        <div>
          <strong>{SITE_NAME}</strong> &middot; Independent VPS &amp; Self-Hosting Cost Index &middot; Verified <span class="mono">{esc(last_verified)}</span><br />
          Prices and specs are informational; always confirm final billing terms on the provider's official checkout page.
        </div>
        <div class="footer-links">
          <a href="/about/">About &amp; Methodology</a>
          <a href="/contact/">Contact</a>
          <a href="/updates/">Changelog</a>
          <a href="/disclosure/">Affiliate Disclosure</a>
          <a href="/privacy/">Privacy (No Cookies)</a>
          <a href="/sitemap.xml">Sitemap</a>
        </div>
      </div>
      <div class="network-strip" aria-label="Sister Cost Calculators">
        <span class="network-label">Sister Calculators:</span>
        <span class="network-current">SelfHostCost (VPS &amp; Cloud)</span>
        <a href="https://creator-stack-cost.pages.dev/" target="_blank" rel="noopener">CreatorStackCost (Email &amp; Courses)</a>
        <a href="https://voice-cost.pages.dev/" target="_blank" rel="noopener">VoiceCalc (AI Voice &amp; Video)</a>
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
    ).replace("</", "<\\/")

    app_items = "\n".join(
        f"""<a class="dir-item" href="/host/{esc(a['slug'])}/" data-search="{esc((a['name'] + ' ' + a['summary'] + ' ' + a['category']).lower())}">
          <div>
            <div class="dir-item-title">Best VPS for {esc(a['name'])}</div>
            <div class="dir-item-desc">{esc(a['summary'])}</div>
          </div>
          <div class="dir-item-meta">{esc(a['recRamGb'])} GB &middot; {esc(a['latestVersion'])}</div>
        </a>"""
        for a in apps
    )

    pairs = list(itertools.combinations(providers, 2))
    compare_items = "\n".join(
        f"""<a class="dir-item" href="/compare/{esc(a['id'])}-vs-{esc(b['id'])}/" data-search="{esc((a['name'] + ' vs ' + b['name'] + ' ' + a['bestFor'] + ' ' + b['bestFor']).lower())}">
          <div>
            <div class="dir-item-title">{esc(a['name'])} vs {esc(b['name'])}</div>
            <div class="dir-item-desc">{esc(a['bestFor'])} vs {esc(b['bestFor'])}</div>
          </div>
          <div class="dir-item-meta">${min(p['priceMonthly'] for p in a['plans']):.2f} vs ${min(p['priceMonthly'] for p in b['plans']):.2f}/mo</div>
        </a>"""
        for a, b in pairs
    )

    recent_updates = "\n".join(
        f"""<li>
          <span class="updates-date">{esc(e['date'])}</span>
          <span><strong>{esc(e['title'])}</strong> &mdash; {esc(e['details'])}</span>
        </li>"""
        for e in changelog.get("entries", [])[:3]
    )

    # SSR default stack (n8n: 4 GB RAM / 2 vCPU / 30 GB SSD) so Googlebot & no-JS see live pricing immediately
    ssr_matches = []
    for prov in providers:
        pl = cheapest_plan_for(prov, 4, 2, 30)
        if pl:
            ssr_matches.append((pl["priceMonthly"], prov, pl, affiliates.get(prov["id"], {"url": "#", "ctaLabel": "View Plan →"})))
    ssr_matches.sort(key=lambda x: x[0])
    ssr_low = ssr_matches[0] if ssr_matches else None
    n8n_saas = float(next((a.get("saasRefMonthly", 24) for a in apps if a["slug"] == "n8n"), 24))
    ssr_save_yr = round((n8n_saas - ssr_low[0]) * 12) if (ssr_low and n8n_saas > ssr_low[0]) else 0
    ssr_banner = (
        f'<div><div class="summary-main"><strong>n8n</strong> &rarr; <span class="mono">4 GB RAM / 2 vCPU / 30 GB SSD</span></div>'
        f'<div class="summary-sub">Managed SaaS (~${n8n_saas:.0f}/mo) vs self-hosting from ${ssr_low[0]:.2f}/mo</div></div>'
        f'<div class="savings-pill">Save ~${ssr_save_yr:,}/yr</div>'
        if ssr_low
        else "Calculating savings..."
    )
    ssr_mobile_jump = (
        f'<a class="mobile-jump" href="#results-anchor"><span>Cheapest: <strong>{esc(ssr_low[1]["name"])}</strong> ${ssr_low[0]:.2f}/mo</span><span class="mj-cta">Jump to Verdict &darr;</span></a>'
        if ssr_low
        else ""
    )
    ssr_rows_html = "\n".join(
        f"""<tr>
          <td class="col-prov">
            <div class="prov-cell">
              <span class="prov-badge" style="background:{esc(prov['accent'])}">{esc(prov['badge'])}</span>
              <div>
                <strong>{esc(prov['name'])}</strong>{'<span class="tag tag-best">Lowest Cost</span>' if i == 0 else ('<span class="tag tag-accent">1-Click</span>' if prov.get('setupEffort') == '1-Click Template' else '')}
                <div class="prov-sub">{esc(prov.get('perk') or prov['regions'])}</div>
              </div>
            </div>
          </td>
          <td class="mono td-plan">{esc(pl['name'])}</td>
          <td class="num mono">{esc(pl['ramGb'])}G / {esc(pl['vcpu'])}c</td>
          <td class="num mono">${(price / max(1, pl['ramGb'])):.2f}</td>
          <td style="font-size:0.8rem;color:var(--muted)">{esc(prov.get('setupEffort') or prov['type'])}</td>
          <td class="price">${price:.2f}<span class="price-unit">/mo</span></td>
          <td><a class="btn-row" href="/go/{esc(prov['id'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff['ctaLabel'])}</a></td>
        </tr>"""
        for i, (price, prov, pl, aff) in enumerate(ssr_matches)
    )

    home_faqs = [
        (
            "What is the cheapest VPS to self-host n8n or Coolify in 2026?",
            f"For a 4 GB RAM / 2 vCPU stack, {ssr_low[1]['name']} ({ssr_low[2]['name']}) starts at ${ssr_low[0]:.2f}/mo. Hostinger KVM offers beginner-friendly 1-click templates for n8n and Coolify, while Railway removes SSH setup entirely."
            if ssr_low
            else "Budget European VPS hosts start around $4–$6/mo for 4 GB RAM.",
        ),
        (
            "How much RAM do Docker self-hosted apps actually need?",
            "Add a 0.5 GB OS + Docker overhead buffer on top of your app requirements. Lightweight tools like Uptime Kuma or PocketBase run on 1–2 GB RAM, n8n and Coolify prefer 4 GB RAM, and AI/RAG stacks like Dify or Immich need 6–8+ GB RAM.",
        ),
        (
            "Are automated VPS backups included in headline monthly prices?",
            "Usually no. Most cloud hosts (DigitalOcean, Vultr, Linode, Hetzner) charge an extra ~20% of the base monthly droplet price for automated daily/weekly backups. Toggle 'Include Backups (+20%)' in our calculator to see true all-in bills.",
        ),
        (
            "Should I choose a self-managed VPS or a Managed PaaS like Railway or Render?",
            "Choose a VPS (Hetzner, Hostinger, Contabo, Vultr) for lowest cost per GB of RAM and predictable flat bills. Choose Railway or Render if you want zero Linux/SSH patching and instant Git-push deploys.",
        ),
    ]

    schema = json_ld(
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": f"{SITE_NAME} Self-Hosting VPS Calculator",
            "url": f"{SITE_URL}/",
            "applicationCategory": "DeveloperApplication",
            "operatingSystem": "Web",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        }
    ) + faq_schema_block(home_faqs)

    body = f"""
    <section class="hero hero-compact">
      <div class="kicker">Verified {esc(last_verified)} &middot; {len(providers)} Providers &middot; {len(apps)} Tracked Apps &middot; {len(pairs)} Comparisons</div>
      <h1>Self-Hosting VPS &amp; Cloud Cost Calculator</h1>
      <p>Select open-source apps like <strong>n8n, Coolify, Dokploy, Open WebUI, Supabase, or Immich</strong> to size RAM, vCPU, and SSD and compare the lowest-cost hosts.</p>
      {ssr_mobile_jump}
    </section>

    <section class="section" id="calculator">
      <div class="calc-layout">
        <aside class="calc-panel" aria-label="Workload configuration">
          <div class="panel-head">
            <h2 class="panel-title">1. Your Stack</h2>
            <div class="panel-actions">
              <button type="button" class="reset-btn" id="copy-md">Copy MD</button>
              <button type="button" class="reset-btn" id="copy-calc-link">Copy Link</button>
              <button type="button" class="reset-btn" id="reset-calc">Reset</button>
            </div>
          </div>
          <p class="panel-sub">Select apps to auto-size RAM (+0.5 GB OS buffer), or tune sliders.</p>
          <div class="chip-grid" id="app-chips"></div>

          <div class="controls-stack">
            <div class="control">
              <label for="min-ram">Min RAM <span class="num-input-wrap"><input id="min-ram-num" class="num-input" type="number" min="1" max="32" step="1" value="4" aria-label="Min RAM in GB" /><span id="ram-val" style="display:none">4 GB</span><small style="color:var(--muted)">GB</small></span></label>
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
            <label class="check-row" for="include-backups">
              <span>Include Auto-Backups (+20%)</span>
              <input id="include-backups" type="checkbox" />
            </label>
            <div class="control">
              <label for="provider-type">Hosting Type</label>
              <div class="segmented" role="group" aria-label="Hosting Type">
                <button type="button" class="seg-btn active" data-type-val="all">All</button>
                <button type="button" class="seg-btn" data-type-val="VPS">VPS</button>
                <button type="button" class="seg-btn" data-type-val="Managed PaaS">PaaS</button>
              </div>
              <select id="provider-type" hidden>
                <option value="all">All (VPS + Managed PaaS)</option>
                <option value="VPS">Self-Managed VPS Only</option>
                <option value="Managed PaaS">Zero-SSH Managed PaaS</option>
              </select>
            </div>
          </div>
        </aside>

        <div class="results-panel" id="results-anchor">
          <div class="summary-strip" id="savings-banner" aria-live="polite">{ssr_banner}</div>
          <div class="verdict-grid" id="verdict-cards"></div>

          <div class="curve-card" id="curve-card" aria-label="RAM scaling cost curve">
            <div class="curve-head">
              <div>
                <h2 class="section-title">RAM Scaling Cost Curve</h2>
                <span class="section-sub">Lowest qualifying monthly plan from 2 GB to 32 GB RAM</span>
              </div>
              <div class="curve-legend" id="curve-legend"></div>
            </div>
            <div class="curve-wrap" id="curve-svg-wrap"></div>
          </div>

          <div class="section-header">
            <h2 class="section-title">Qualifying Plan Matrix</h2>
            <span class="section-sub">Sorted strictly by lowest monthly entry</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>Plan</th>
                  <th class="num">RAM/CPU</th>
                  <th class="num">$/GB</th>
                  <th>Setup</th>
                  <th class="price">Est. Price</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody id="results-body">{ssr_rows_html}</tbody>
            </table>
          </div>
          <p class="disclosure-note">
            <strong>Affiliate Disclosure:</strong> Some outbound links earn a commission at zero extra cost to you. Rankings are sorted strictly by specs &amp; price. <a href="/disclosure/">Read full disclosure</a>.
          </p>
        </div>
      </div>
    </section>

    <section class="dir-section" id="directory">
      <span id="apps"></span>
      <span id="comparisons"></span>
      <div class="dir-toolbar">
        <div class="dir-tabs" role="tablist" aria-label="Browse guides and comparisons">
          <button type="button" class="dir-tab active" role="tab" aria-selected="true" data-dir-tab="apps">App Hosting Guides ({len(apps)})</button>
          <button type="button" class="dir-tab" role="tab" aria-selected="false" data-dir-tab="comparisons">Provider Comparisons ({len(pairs)})</button>
        </div>
        <input type="search" class="dir-search" id="directory-filter" placeholder="Filter guides or providers..." aria-label="Filter guides and comparisons" />
      </div>

      <div id="dir-panel-apps" role="tabpanel">
        <div class="dir-grid">{app_items}</div>
      </div>
      <div id="dir-panel-comparisons" role="tabpanel" hidden>
        <div class="dir-grid">{compare_items}</div>
      </div>
      <div class="dir-empty" id="dir-empty" hidden>No matching guides or comparisons found.</div>
    </section>

    <section class="updates-strip">
      <div class="section-header">
        <h2 class="section-title">Latest Automated Ecosystem Updates</h2>
        <a href="/updates/" style="font-size:0.84rem;">View full changelog &rarr;</a>
      </div>
      <ul class="updates-list">{recent_updates}</ul>
    </section>

    {render_faq_section(home_faqs)}

    <script id="catalog-data" type="application/json">{catalog_json}</script>
    """
    return render_layout(
        title=f"VPS Cost Calculator: Self-Host from $4.35/mo (2026)",
        description="Compare cheapest VPS & PaaS hosts for n8n, Coolify, Open WebUI, Supabase & Immich. Includes $/GB RAM, backup costs & live scaling curves.",
        canonical_path="/",
        body_html=body,
        last_verified=last_verified,
        extra_head=schema,
    )


def build_app_page(
    app: dict[str, Any],
    all_apps: list[dict[str, Any]],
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
    winner_name = rows[0][1]["name"] if rows else "a Linux VPS"
    winner_plan = rows[0][2]["name"] if rows else "4 GB plan"
    saas_ref = float(app.get("saasRefMonthly") or 0)
    saas_name = app.get("saasRefName") or "Managed Cloud"
    annual_save = round((saas_ref - lowest_price) * 12) if (saas_ref > lowest_price and lowest_price > 0) else 0

    savings_html = ""
    if annual_save > 0:
        savings_html = f"""
        <div class="summary-strip">
          <div>
            <div class="summary-main"><strong>Why self-host {esc(app['name'])}?</strong></div>
            <div class="summary-sub">{esc(saas_name)} starts around ~${saas_ref:.0f}/mo vs self-hosting from ${lowest_price:.2f}/mo.</div>
          </div>
          <div class="savings-pill">Save ~${annual_save:,}/yr</div>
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
          <td class="col-prov">
            <div class="prov-cell">
              <span class="prov-badge" style="background:{esc(prov['accent'])}">{esc(prov['badge'])}</span>
              <div>
                <strong>{esc(prov['name'])}</strong>{'<span class="tag tag-best">Lowest Cost</span>' if i == 0 else ('<span class="tag tag-accent">1-Click Setup</span>' if prov.get('setupEffort') == '1-Click Template' else '')}
                <div class="prov-sub">{esc(prov.get('perk') or prov['regions'])}</div>
              </div>
            </div>
          </td>
          <td class="mono td-plan">{esc(plan['name'])}</td>
          <td class="num mono">{esc(plan['ramGb'])}G / {esc(plan['vcpu'])}c</td>
          <td class="num mono">${(plan['priceMonthly'] / max(1, plan['ramGb'])):.2f}</td>
          <td style="font-size:0.8rem;color:var(--muted)">{esc(prov.get('setupEffort') or prov['type'])}</td>
          <td class="price">${plan['priceMonthly']:.2f}<span class="price-unit">/mo</span></td>
          <td><a class="btn-row" href="/go/{esc(prov['id'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff['ctaLabel'])}</a></td>
        </tr>"""
        for i, (_, prov, plan, aff) in enumerate(rows)
    )

    faqs = [
        (
            f"How much RAM and CPU do I need to self-host {app['name']}?",
            f"{app['name']} requires a minimum of {app['minRamGb']} GB RAM, but we recommend {app['recRamGb']} GB RAM, {app['minVcpu']} vCPU, and {app['minStorageGb']} GB SSD for reliable production operation.",
        ),
        (
            f"What is the cheapest VPS for {app['name']} in 2026?",
            f"At {app['recRamGb']} GB RAM, {winner_name} ({winner_plan}) currently starts at ${lowest_price:.2f}/mo, making it the lowest-cost qualifying host in our index.",
        ),
        (
            f"How much does self-hosting {app['name']} save vs {saas_name}?",
            f"Compared to {saas_name} (~${saas_ref:.0f}/mo), self-hosting {app['name']} from ${lowest_price:.2f}/mo saves roughly ${annual_save:,}/year."
            if annual_save > 0
            else f"Self-hosting {app['name']} gives you full data ownership and predictable flat monthly VPS billing starting at ${lowest_price:.2f}/mo.",
        ),
    ]

    # Related links: 3 sibling apps + 3 top comparisons
    siblings = [a for a in all_apps if a["slug"] != app["slug"]][:3]
    top_ids = [prov["id"] for _, prov, _, _ in rows[:3]]
    pair_links: list[tuple[str, str, str]] = []
    for a_p, b_p in itertools.combinations(providers, 2):
        if a_p["id"] in top_ids or b_p["id"] in top_ids:
            pair_links.append((f"{a_p['name']} vs {b_p['name']}", "Head-to-head VPS pricing", f"/compare/{a_p['id']}-vs-{b_p['id']}/"))
        if len(pair_links) >= 3:
            break
    related_links = [
        (f"Best VPS for {s['name']}", f"{s['recRamGb']} GB RAM · {s['category']}", f"/host/{s['slug']}/")
        for s in siblings
    ] + pair_links

    calc_qs = urlencode({"apps": app["slug"]})
    stars_str = f"{app['stars']:,} stars" if app.get("stars") else "Open Source"
    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <a href="/#apps">App Guides</a>
        <span>/</span>
        <span>{esc(app['name'])}</span>
      </nav>
      <div class="kicker">Latest Release: {esc(app['latestVersion'])} &middot; {esc(stars_str)}</div>
      <h1>Cheapest VPS to Self-Host {esc(app['name'])} (2026)</h1>
      <p>{esc(app['summary'])}</p>
      <div class="hero-actions">
        <a class="btn-secondary" href="/?{esc(calc_qs)}#calculator">Customize {esc(app['name'])} in Calculator &rarr;</a>
      </div>
      <div class="stat-strip">
        <div class="stat-cell"><span class="stat-label">Minimum RAM</span><span class="stat-val">{esc(app['minRamGb'])} GB</span></div>
        <div class="stat-cell"><span class="stat-label">Recommended</span><span class="stat-val">{esc(app['recRamGb'])} GB / {esc(app['minVcpu'])} vCPU</span></div>
        <div class="stat-cell"><span class="stat-label">Storage</span><span class="stat-val">{esc(app['minStorageGb'])} GB SSD</span></div>
        <div class="stat-cell"><span class="stat-label">Released</span><span class="stat-val">{esc(app['releasedAt'])}</span></div>
      </div>
    </section>

    <section class="section">
      {savings_html}
      <div class="card" style="margin-bottom:20px;">
        <h2 class="section-title" style="margin-bottom:6px;">Sizing &amp; 5-Minute Setup</h2>
        <p style="margin:0;color:var(--ink-secondary);font-size:0.9rem;">{esc(app['sizingNotes'])}</p>
        {quickstart_html}
        <p style="margin:12px 0 0;font-size:0.82rem;color:var(--muted);">
          Always check official docs before production deploys &middot; <a href="{esc(app['releaseUrl'])}" target="_blank" rel="noopener noreferrer">Official GitHub Releases &nearr;</a>
        </p>
      </div>

      <div class="section-header">
        <h2 class="section-title">Best Qualifying Providers for {esc(app['name'])}</h2>
        <span class="section-sub">Sorted by lowest monthly price</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Provider</th>
              <th>Plan</th>
              <th class="num">RAM/CPU</th>
              <th class="num">$/GB</th>
              <th>Setup</th>
              <th class="price">Est. Price</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>{tr_html}</tbody>
        </table>
      </div>
      {render_faq_section(faqs)}
      {render_related_section("Related Hosting Guides & Comparisons", related_links)}
      <p class="disclosure-note">
        <strong>Affiliate Disclosure:</strong> Some outbound links earn a commission at zero extra cost to you. <a href="/disclosure/">Read full disclosure</a>.
      </p>
    </section>
    """
    extra = breadcrumb_schema([("Calculator", "/"), ("App Guides", "/#apps"), (app["name"], f"/host/{app['slug']}/")]) + faq_schema_block(faqs)
    return render_layout(
        title=f"Cheapest VPS for {app['name']} (${lowest_price:.2f}/mo, 2026)",
        description=f"Self-host {app['name']} from ${lowest_price:.2f}/mo ({app['recRamGb']} GB RAM rec). Compare 8 hosts, annual SaaS savings & copy quickstart Docker command.",
        canonical_path=f"/host/{app['slug']}/",
        body_html=body,
        last_verified=last_verified,
        extra_head=extra,
    )


def build_compare_page(
    a: dict[str, Any],
    b: dict[str, Any],
    providers: list[dict[str, Any]],
    apps: list[dict[str, Any]],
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
    cheaper_entry = a["name"] if min_a <= min_b else b["name"]

    faqs = [
        (
            f"Is {a['name']} or {b['name']} cheaper for self-hosting?",
            f"{a['name']} starts at ${min_a:.2f}/mo (best rate ${val_a:.2f}/GB RAM), while {b['name']} starts at ${min_b:.2f}/mo (${val_b:.2f}/GB RAM). {cheaper_ram} delivers the lower cost per GB of RAM, and {cheaper_entry} has the lower entry price.",
        ),
        (
            f"Which is easier to set up: {a['name']} or {b['name']}?",
            f"{a['name']} uses {a.get('setupEffort') or a['type']} ({a['bestFor']}), whereas {b['name']} uses {b.get('setupEffort') or b['type']} ({b['bestFor']}).",
        ),
        (
            f"Where are {a['name']} and {b['name']} datacenters located?",
            f"{a['name']} operates in {a['regions']}. {b['name']} operates in {b['regions']}.",
        ),
    ]

    def plan_rows(prov: dict[str, Any]) -> str:
        return "\n".join(
            f"<tr><td class='mono'>{esc(p['name'])}</td><td class='num mono'>{esc(p['ramGb'])} GB</td><td class='num mono'>{esc(p['vcpu'])}</td><td class='num mono'>{esc(p['storageGb'])} GB</td><td class='price'>${p['priceMonthly']:.2f}</td></tr>"
            for p in prov["plans"]
        )

    other_pairs: list[tuple[str, str, str]] = []
    for p1, p2 in itertools.combinations(providers, 2):
        if {p1["id"], p2["id"]} == {a["id"], b["id"]}:
            continue
        if a["id"] in (p1["id"], p2["id"]) or b["id"] in (p1["id"], p2["id"]):
            other_pairs.append((f"{p1['name']} vs {p2['name']}", "VPS price comparison", f"/compare/{p1['id']}-vs-{p2['id']}/"))
        if len(other_pairs) >= 4:
            break
    guide_links = [
        (f"Best VPS for {ap['name']}", f"{ap['recRamGb']} GB RAM · {ap['category']}", f"/host/{ap['slug']}/")
        for ap in apps[:2]
    ]

    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <a href="/#comparisons">Comparisons</a>
        <span>/</span>
        <span>{esc(a['name'])} vs {esc(b['name'])}</span>
      </nav>
      <div class="kicker">Head-to-Head Comparison &middot; Verified {esc(last_verified)}</div>
      <h1>{esc(a['name'])} vs {esc(b['name'])} for Self-Hosting</h1>
      <p>Side-by-side comparison of entry pricing, price per GB of RAM, setup effort, and regions. <strong>{esc(cheaper_ram)}</strong> currently delivers the lower price per GB of RAM.</p>
      <div class="compare-verdict">
        <div class="cv-card{' winner' if val_a <= val_b else ''}">
          <div>
            <div class="cv-head"><strong>{esc(a['name'])}{' <span class="tag tag-best">Better $/GB</span>' if val_a <= val_b else ''}</strong><span class="cv-price">${min_a:.2f}<small>/mo</small></span></div>
            <div class="cv-meta">${val_a:.2f}/GB RAM &middot; {esc(a.get('setupEffort') or a['type'])}</div>
          </div>
          <a class="{'btn-primary' if val_a <= val_b else 'btn-secondary'}" href="/go/{esc(a['id'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff_a['ctaLabel'])}</a>
        </div>
        <div class="cv-card{' winner' if val_b < val_a else ''}">
          <div>
            <div class="cv-head"><strong>{esc(b['name'])}{' <span class="tag tag-best">Better $/GB</span>' if val_b < val_a else ''}</strong><span class="cv-price">${min_b:.2f}<small>/mo</small></span></div>
            <div class="cv-meta">${val_b:.2f}/GB RAM &middot; {esc(b.get('setupEffort') or b['type'])}</div>
          </div>
          <a class="{'btn-primary' if val_b < val_a else 'btn-secondary'}" href="/go/{esc(b['id'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff_b['ctaLabel'])}</a>
        </div>
      </div>
      <div class="hero-actions">
        <a class="btn-secondary" href="/?ram=4&amp;vcpu=2&amp;storage=40#calculator">Compare your exact RAM &amp; SSD in Calculator &rarr;</a>
      </div>
    </section>

    <section class="section">
      <div class="table-wrap" style="margin-bottom:20px;">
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
            <tr><td><strong>Lowest Entry Plan</strong></td><td class="mono"><strong>${min_a:.2f}/mo</strong></td><td class="mono"><strong>${min_b:.2f}/mo</strong></td></tr>
            <tr><td><strong>Best Price / GB RAM</strong></td><td class="mono">${val_a:.2f}/GB</td><td class="mono">${val_b:.2f}/GB</td></tr>
            <tr>
              <td><strong>Official Plans</strong></td>
              <td><a class="btn-row" href="/go/{esc(a['id'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff_a['ctaLabel'])}</a></td>
              <td><a class="btn-row" href="/go/{esc(b['id'])}" target="_blank" rel="nofollow sponsored noopener noreferrer">{esc(aff_b['ctaLabel'])}</a></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="two-col">
        <div class="card">
          <h2 class="section-title" style="margin-bottom:12px;">{esc(a['name'])} Plans</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Plan</th><th class="num">RAM</th><th class="num">vCPU</th><th class="num">Disk</th><th class="price">$/mo</th></tr></thead>
              <tbody>{plan_rows(a)}</tbody>
            </table>
          </div>
          <h3 style="margin:16px 0 6px;font-size:0.9rem;">Strengths</h3>
          <ul style="margin:0;padding-left:18px;color:var(--ink-secondary);font-size:0.86rem;">{''.join(f'<li>{esc(x)}</li>' for x in a['pros'])}</ul>
          <h3 style="margin:12px 0 6px;font-size:0.9rem;">Tradeoffs</h3>
          <ul style="margin:0;padding-left:18px;color:var(--ink-secondary);font-size:0.86rem;">{''.join(f'<li>{esc(x)}</li>' for x in a['cons'])}</ul>
        </div>
        <div class="card">
          <h2 class="section-title" style="margin-bottom:12px;">{esc(b['name'])} Plans</h2>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Plan</th><th class="num">RAM</th><th class="num">vCPU</th><th class="num">Disk</th><th class="price">$/mo</th></tr></thead>
              <tbody>{plan_rows(b)}</tbody>
            </table>
          </div>
          <h3 style="margin:16px 0 6px;font-size:0.9rem;">Strengths</h3>
          <ul style="margin:0;padding-left:18px;color:var(--ink-secondary);font-size:0.86rem;">{''.join(f'<li>{esc(x)}</li>' for x in b['pros'])}</ul>
          <h3 style="margin:12px 0 6px;font-size:0.9rem;">Tradeoffs</h3>
          <ul style="margin:0;padding-left:18px;color:var(--ink-secondary);font-size:0.86rem;">{''.join(f'<li>{esc(x)}</li>' for x in b['cons'])}</ul>
        </div>
      </div>

      {render_faq_section(faqs)}
      {render_related_section("Related Comparisons & App Guides", other_pairs + guide_links)}

      <p class="disclosure-note">
        <strong>Affiliate Disclosure:</strong> Some outbound links earn a commission at zero extra cost to you. <a href="/disclosure/">Read full disclosure</a>.
      </p>
    </section>
    """
    extra = breadcrumb_schema([("Calculator", "/"), ("Comparisons", "/#comparisons"), (f"{a['name']} vs {b['name']}", f"/compare/{a['id']}-vs-{b['id']}/")]) + faq_schema_block(faqs)
    return render_layout(
        title=f"{a['name']} vs {b['name']} (2026): ${min_a:.0f} vs ${min_b:.0f}/mo",
        description=f"{a['name']} (${min_a:.2f}/mo, ${val_a:.2f}/GB) vs {b['name']} (${min_b:.2f}/mo, ${val_b:.2f}/GB) for Docker, n8n & self-hosting. Winner: {cheaper_ram}.",
        canonical_path=f"/compare/{a['id']}-vs-{b['id']}/",
        body_html=body,
        last_verified=last_verified,
        extra_head=extra,
    )


def build_about_page(last_verified: str, provider_count: int, app_count: int) -> str:
    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <span>About &amp; Methodology</span>
      </nav>
      <h1>About {SITE_NAME} &amp; Sizing Methodology</h1>
      <p>How we size RAM, vCPU, and SSD requirements across {app_count} open-source apps and rank {provider_count} VPS &amp; PaaS providers without pay-to-rank bias.</p>
    </section>
    <section class="section">
      <div class="prose">
        <h2>Why We Built This Index</h2>
        <p>Self-hosting tools like n8n, Coolify, Open WebUI, and Immich can save hundreds to thousands of dollars a year over SaaS subscriptions, but picking the wrong VPS tier leads to OOM crashes or overpaying for unused capacity. <strong>{SITE_NAME}</strong> is an independent, static pricing index built to size real Docker stacks in seconds.</p>
        <h2>Stack Sizing &amp; Ranking Formula</h2>
        <ul>
          <li><strong>OS + Docker Buffer:</strong> Selecting one or more apps adds a <code>0.5 GB RAM</code> and <code>10 GB SSD</code> baseline buffer for Linux, Docker Engine, and reverse proxy logs.</li>
          <li><strong>Strict Qualification:</strong> A VPS plan only qualifies if its RAM, vCPU, and NVMe/SSD storage all meet or exceed your selected sliders.</li>
          <li><strong>Objective Sorting:</strong> Qualifying plans are sorted strictly by lowest monthly cost. We include non-affiliate editorial benchmarks (such as Hetzner Cloud) so comparisons stay honest.</li>
        </ul>
        <h2>Automated Daily Verification</h2>
        <ul>
          <li><strong>GitHub Releases &amp; Public APIs:</strong> Our automated sync job polls official GitHub Releases for tracked apps and Akamai/Linode's public pricing API, logging verified updates on the <a href="/updates/">Changelog</a>.</li>
          <li><strong>Spot a Pricing Change?</strong> Reach out via our <a href="/contact/">Contact &amp; Corrections</a> page.</li>
        </ul>
      </div>
    </section>
    """
    return render_layout(
        title=f"About & Methodology — {SITE_NAME}",
        description=f"Independent VPS sizing methodology, Docker overhead assumptions, and editorial standards behind {SITE_NAME}.",
        canonical_path="/about/",
        body_html=body,
        last_verified=last_verified,
        extra_head=breadcrumb_schema([("Calculator", "/"), ("About & Methodology", "/about/")]),
    )


def build_contact_page(last_verified: str) -> str:
    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <span>Contact</span>
      </nav>
      <h1>Contact &amp; Pricing Corrections</h1>
      <p>Report a VPS plan update, request a new self-hosted app guide, or inquire about cloud provider partnerships.</p>
    </section>
    <section class="section">
      <div class="prose">
        <h2>Pricing Updates &amp; App Requests</h2>
        <p>Cloud providers periodically adjust entry RAM tiers, regional traffic caps, and intro promo rates. If you notice a discrepancy, please include:</p>
        <ul>
          <li>The provider name, plan ID, and region (e.g., EU vs. Singapore/US).</li>
          <li>A link to the official public pricing page or release announcement.</li>
        </ul>
        <h2>How to Reach Us</h2>
        <ul>
          <li><strong>Email:</strong> <a href="mailto:tan.vincentchristian@gmail.com">tan.vincentchristian@gmail.com</a></li>
          <li><strong>Response Window:</strong> Verified pricing corrections are typically published within 48 hours and logged on the <a href="/updates/">Changelog</a>.</li>
          <li><strong>Editorial Policy:</strong> We do not accept paid placements or sponsored rankings. Read our <a href="/disclosure/">Affiliate Disclosure</a>.</li>
        </ul>
      </div>
    </section>
    """
    return render_layout(
        title=f"Contact & Corrections — {SITE_NAME}",
        description=f"Contact {SITE_NAME} for VPS pricing corrections, self-hosted app requests, or cloud affiliate partnerships.",
        canonical_path="/contact/",
        body_html=body,
        last_verified=last_verified,
        extra_head=breadcrumb_schema([("Calculator", "/"), ("Contact", "/contact/")]),
    )


def build_updates_page(changelog: dict[str, Any], last_verified: str) -> str:
    items = "\n".join(
        f"""<div class="timeline-item">
          <div class="timeline-meta">{esc(e['date'])} &middot; {esc(e['type'].upper())}</div>
          <h2>{esc(e['title'])}</h2>
          <p>{esc(e['details'])}</p>
        </div>"""
        for e in changelog.get("entries", [])
    )
    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <span>Updates</span>
      </nav>
      <h1>Automated Ecosystem &amp; Pricing Changelog</h1>
      <p>Every day, our open sync job checks public GitHub releases for tracked self-hosted apps and public cloud pricing feeds, logging verified changes below.</p>
    </section>
    <section class="section">
      <div class="timeline">{items}</div>
    </section>
    """
    return render_layout(
        title=f"Pricing Changelog — {SITE_NAME}",
        description="Automated log of new self-hosted app releases and VPS pricing updates tracked by SelfHostCost.",
        canonical_path="/updates/",
        body_html=body,
        last_verified=last_verified,
        extra_head=breadcrumb_schema([("Calculator", "/"), ("Updates", "/updates/")]),
    )


def build_disclosure_page(last_verified: str) -> str:
    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <span>Affiliate Disclosure</span>
      </nav>
      <h1>Affiliate Disclosure &amp; Editorial Independence</h1>
    </section>
    <section class="section">
      <div class="prose">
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
        extra_head=breadcrumb_schema([("Calculator", "/"), ("Affiliate Disclosure", "/disclosure/")]),
    )


def build_privacy_page(last_verified: str) -> str:
    body = f"""
    <section class="hero">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Calculator</a>
        <span>/</span>
        <span>Privacy Policy</span>
      </nav>
      <h1>Privacy Policy</h1>
    </section>
    <section class="section">
      <div class="prose">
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
        extra_head=breadcrumb_schema([("Calculator", "/"), ("Privacy Policy", "/privacy/")]),
    )


def build_404_page(last_verified: str) -> str:
    body = """
    <section class="error-page">
      <div class="kicker">404 &middot; Page Not Found</div>
      <h1>That VPS guide or comparison moved</h1>
      <p>Use the interactive calculator to size your self-hosted stack, or browse all tracked apps and provider comparisons.</p>
      <div class="hero-actions">
        <a class="btn-primary" style="width:auto;" href="/#calculator">Open Calculator</a>
        <a class="btn-secondary" href="/#apps">App Guides</a>
        <a class="btn-secondary" href="/#comparisons">Comparisons</a>
      </div>
    </section>
    """
    return render_layout(
        title=f"Page Not Found — {SITE_NAME}",
        description=f"The requested page could not be found on {SITE_NAME}.",
        canonical_path="/404.html",
        body_html=body,
        last_verified=last_verified,
        extra_head='<meta name="robots" content="noindex" />',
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
        write_page(f"host/{app['slug']}/index.html", build_app_page(app, apps, providers, affiliates, last_verified))

    for a, b in itertools.combinations(providers, 2):
        path = f"/compare/{a['id']}-vs-{b['id']}/"
        urls.append(path)
        write_page(f"compare/{a['id']}-vs-{b['id']}/index.html", build_compare_page(a, b, providers, apps, affiliates, last_verified))

    for static_path, builder in [
        ("/about/", build_about_page(last_verified, len(providers), len(apps))),
        ("/contact/", build_contact_page(last_verified)),
        ("/updates/", build_updates_page(changelog, last_verified)),
        ("/disclosure/", build_disclosure_page(last_verified)),
        ("/privacy/", build_privacy_page(last_verified)),
    ]:
        urls.append(static_path)
        write_page(f"{static_path.strip('/')}/index.html", builder)

    write_page("404.html", build_404_page(last_verified))

    sitemap_items = "\n".join(
        f"  <url><loc>{esc(SITE_URL + u)}</loc><lastmod>{esc(last_verified)}</lastmod></url>"
        for u in urls
    )
    write_page(
        "sitemap.xml",
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sitemap_items}\n</urlset>\n',
    )
    write_page("5f22934a0bda8ddd5733aa6c3c9b6ed3.txt", "5f22934a0bda8ddd5733aa6c3c9b6ed3")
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
/go/*
  X-Robots-Tag: noindex, nofollow
""",
    )
    redirect_lines = [
        f"/go/{k} {v['url']} 302"
        for k, v in affiliates.items()
        if not k.startswith("_") and isinstance(v, dict) and v.get("url")
    ]
    if redirect_lines:
        write_page("_redirects", "\n".join(redirect_lines) + "\n")

    print(f"Built {len(urls)} pages into {DIST_DIR} (SITE_URL={SITE_URL})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
