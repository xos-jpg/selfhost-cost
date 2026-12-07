# SelfHostCost — \$0 Hands-Free Affiliate Comparison Microsite

Static, zero-dependency VPS & PaaS cost comparison microsite for self-hosting popular open-source tools (`n8n`, `Coolify`, `Dokploy`, `Open WebUI`, `Supabase`, `PocketBase`, `Ghost`, `Dify`, `Flowise`, `Uptime Kuma`).

## Why Zero-Dependency Python + Cloudflare Pages?
- **\$0 Forever**: Cloudflare Pages Free explicitly permits commercial affiliate sites with unlimited bandwidth.
- **Zero Maintenance Rot**: No `node_modules`, no breaking framework upgrades, builds all 35+ SEO pages in <0.5 seconds using Python 3 stdlib.
- **Hands-Free Daily Updates**: `.github/workflows/sync-data.yml` polls official GitHub Releases + Akamai/Linode's public pricing API daily and pushes only when real changes occur, auto-rebuilding Cloudflare Pages.

## 1. Deploy Free on Cloudflare Pages (5 Minutes)
1. Create a free public GitHub repo (e.g., `selfhost-cost`) and push this folder:
   ```powershell
   git init
   git add .
   git commit -m "feat: initial SelfHostCost microsite"
   git branch -M main
   git remote add origin https://github.com/<your-username>/selfhost-cost.git
   git push -u origin main
   ```
2. Log into [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**.
3. Select your repo and set:
   - **Build command**: `python3 build.py`
   - **Build output directory**: `dist`
   - **Environment variable (optional)**: `SITE_URL=https://<your-project>.pages.dev` (later swap to `https://yourdomain.com` if you ever buy a custom domain).
4. Enable **Cloudflare Web Analytics** (free, cookieless) in Pages settings.

## 2. Plug In Your Affiliate Links (1 File)
Once live on `*.pages.dev`, apply to these **\$0 PH-accessible programs** and paste your tracking URLs into `data/affiliates.json` (set `"isAffiliate": true`):

1. **Hostinger Affiliate** (`https://www.hostinger.com/affiliates`) — 40%+ commission, PayPal (\$100 min, 3 conversions before 1st payout).
2. **Vultr Affiliate** (`https://www.vultr.com/affiliate/`) — CPA bounty up to \$100/qualified signup, PayPal.
3. **Railway Referral** (`https://docs.railway.com/reference/affiliate-program`) — 15% recurring for 12 months, instant link from free account.
4. **DigitalOcean** (`https://www.digitalocean.com/affiliates`) — 10% recurring for 12 months via CJ/Impact.
5. **Contabo / Akamai-Linode** — via Impact/CJ once indexed.

## 3. Optional: Enable Live Vultr Pricing Sync
Add a free read-only `VULTR_API_KEY` under GitHub Repo → **Settings → Secrets and variables → Actions** to sync Vultr plans automatically alongside Linode and GitHub Releases.
