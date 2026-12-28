(function () {
  // Mobile navigation drawer
  const navToggle = document.getElementById("nav-toggle");
  const primaryNav = document.getElementById("primary-nav");
  if (navToggle && primaryNav) {
    navToggle.addEventListener("click", () => {
      const open = primaryNav.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(open));
    });
    primaryNav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        primaryNav.classList.remove("open");
        navToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  // 1-click Copy button handler (used on /host/<app>/ quickstart blocks)
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.getAttribute("data-copy-target"));
      if (!target) return;
      navigator.clipboard.writeText(target.textContent.trim()).then(() => {
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        setTimeout(() => { btn.textContent = orig; }, 1600);
      }).catch(() => {});
    });
  });

  // Directory tabs + live search filter
  const dirTabs = document.querySelectorAll("[data-dir-tab]");
  const dirPanels = {
    apps: document.getElementById("dir-panel-apps"),
    comparisons: document.getElementById("dir-panel-comparisons"),
  };
  const dirFilter = document.getElementById("directory-filter");
  const dirEmpty = document.getElementById("dir-empty");
  let activeDirTab = "apps";

  function applyDirFilter() {
    const panel = dirPanels[activeDirTab];
    if (!panel) return;
    const q = (dirFilter ? dirFilter.value : "").trim().toLowerCase();
    let visibleCount = 0;
    panel.querySelectorAll(".dir-item").forEach((item) => {
      const text = item.getAttribute("data-search") || item.textContent.toLowerCase();
      const match = !q || text.includes(q);
      item.hidden = !match;
      if (match) visibleCount += 1;
    });
    if (dirEmpty) dirEmpty.hidden = visibleCount > 0;
  }

  function setDirTab(tabName) {
    if (!dirPanels[tabName]) return;
    activeDirTab = tabName;
    dirTabs.forEach((btn) => {
      const isCurrent = btn.getAttribute("data-dir-tab") === tabName;
      btn.classList.toggle("active", isCurrent);
      btn.setAttribute("aria-selected", String(isCurrent));
    });
    Object.keys(dirPanels).forEach((key) => {
      if (dirPanels[key]) dirPanels[key].hidden = key !== tabName;
    });
    applyDirFilter();
  }

  if (dirTabs.length > 0) {
    dirTabs.forEach((btn) => {
      btn.addEventListener("click", () => setDirTab(btn.getAttribute("data-dir-tab")));
    });
    if (dirFilter) {
      dirFilter.addEventListener("input", applyDirFilter);
    }
    const syncHashTab = () => {
      if (window.location.hash === "#comparisons") setDirTab("comparisons");
      else if (window.location.hash === "#apps") setDirTab("apps");
    };
    window.addEventListener("hashchange", syncHashTab);
    syncHashTab();
  }

  const dataEl = document.getElementById("catalog-data");
  if (!dataEl) return;

  const catalog = JSON.parse(dataEl.textContent);
  const selectedSlugs = new Set(["n8n"]);
  let latestMatches = [];

  const chipContainer = document.getElementById("app-chips");
  const ramInput = document.getElementById("min-ram");
  const ramNumInput = document.getElementById("min-ram-num");
  const vcpuInput = document.getElementById("min-vcpu");
  const storageInput = document.getElementById("min-storage");
  const backupsInput = document.getElementById("include-backups");
  const typeSelect = document.getElementById("provider-type");
  const typeButtons = document.querySelectorAll("[data-type-val]");
  const resetBtn = document.getElementById("reset-calc");
  const copyLinkBtn = document.getElementById("copy-calc-link");
  const copyMdBtn = document.getElementById("copy-md");

  const ramVal = document.getElementById("ram-val");
  const vcpuVal = document.getElementById("vcpu-val");
  const storageVal = document.getElementById("storage-val");
  const savingsEl = document.getElementById("savings-banner");
  const verdictEl = document.getElementById("verdict-cards");
  const curveCard = document.getElementById("curve-card");
  const curveLegend = document.getElementById("curve-legend");
  const curveSvgWrap = document.getElementById("curve-svg-wrap");
  const tbody = document.getElementById("results-body");

  const goHref = (m) => (window.location.protocol === "file:" ? m.aff.url : `/go/${m.provider.id}`);

  function syncUrlState() {
    if (!window.history || !window.history.replaceState) return;
    const params = new URLSearchParams();
    if (selectedSlugs.size > 0) params.set("apps", [...selectedSlugs].join(","));
    params.set("ram", ramInput.value);
    params.set("vcpu", vcpuInput.value);
    params.set("storage", storageInput.value);
    if (typeSelect.value !== "all") params.set("type", typeSelect.value);
    const nextUrl = `${window.location.pathname}?${params.toString()}${window.location.hash || ""}`;
    window.history.replaceState(null, "", nextUrl);
  }

  function applyUrlParams() {
    const params = new URLSearchParams(window.location.search);
    if (!params.toString()) return false;
    let applied = false;
    const clamp = (val, min, max) => Math.max(min, Math.min(max, val));
    if (params.has("apps")) {
      const valid = new Set(catalog.apps.map((a) => a.slug));
      const slugs = params.get("apps").split(",").map((s) => s.trim()).filter((s) => valid.has(s));
      selectedSlugs.clear();
      slugs.forEach((s) => selectedSlugs.add(s));
      if (selectedSlugs.size > 0) {
        computeFromApps();
        applied = true;
      }
    }
    if (params.has("ram")) {
      const n = Number(params.get("ram"));
      if (!Number.isNaN(n)) {
        ramInput.value = String(clamp(Math.round(n), 1, 32));
        applied = true;
      }
    }
    if (params.has("vcpu")) {
      const n = Number(params.get("vcpu"));
      if (!Number.isNaN(n)) {
        vcpuInput.value = String(clamp(Math.round(n), 1, 8));
        applied = true;
      }
    }
    if (params.has("storage")) {
      const n = Number(params.get("storage"));
      if (!Number.isNaN(n)) {
        storageInput.value = String(clamp(Math.round(n / 10) * 10, 10, 200));
        applied = true;
      }
    }
    if (params.has("type")) {
      const t = params.get("type");
      if ([...typeSelect.options].some((o) => o.value === t)) {
        typeSelect.value = t;
        typeButtons.forEach((btn) => btn.classList.toggle("active", btn.getAttribute("data-type-val") === t));
        applied = true;
      }
    }
    return applied;
  }

  function computeFromApps() {
    if (selectedSlugs.size === 0) return;
    let totalRam = 0.5;
    let maxVcpu = 1;
    let totalStorage = 10;

    catalog.apps.forEach((app) => {
      if (selectedSlugs.has(app.slug)) {
        totalRam += app.recRamGb;
        maxVcpu = Math.max(maxVcpu, app.minVcpu);
        totalStorage += app.minStorageGb;
      }
    });

    const ramPreset = [1, 2, 4, 8, 12, 16, 24, 32].find((v) => v >= totalRam) || 32;
    ramInput.value = String(ramPreset);
    vcpuInput.value = String(Math.min(8, maxVcpu));
    storageInput.value = String(Math.min(200, Math.ceil(totalStorage / 10) * 10));
  }

  function renderCurveChart(matches, minRam) {
    if (!curveCard || !curveSvgWrap || !curveLegend) return;
    if (matches.length < 2) {
      curveCard.hidden = true;
      return;
    }
    curveCard.hidden = false;

    const milestones = [2, 4, 8, 16, 32];
    const xLabels = ["2 GB", "4 GB", "8 GB", "16 GB", "32 GB"];

    const selected = [];
    const seen = new Set();
    const pick = (m) => {
      if (!m || seen.has(m.provider.id) || selected.length >= 5) return;
      seen.add(m.provider.id);
      selected.push(m.provider);
    };
    pick(matches[0]);
    pick(matches.find((m) => m.provider.id === "hetzner"));
    pick(matches.find((m) => m.provider.id === "hostinger"));
    pick(matches.find((m) => m.provider.id === "contabo"));
    pick(matches.find((m) => m.provider.id === "vultr"));
    pick(matches.find((m) => m.provider.id === "digitalocean"));
    pick(matches.find((m) => m.provider.id === "railway"));
    matches.forEach((m) => pick(m));

    const series = selected.map((prov) => {
      const pts = milestones.map((ram) => {
        const qualifying = prov.plans
          .filter((p) => p.ramGb >= ram)
          .map((p) => p.priceMonthly)
          .sort((a, b) => a - b);
        return qualifying.length ? qualifying[0] : null;
      });
      return { prov, pts };
    });

    let maxVal = 20;
    series.forEach((s) => s.pts.forEach((v) => { if (v !== null && v > maxVal) maxVal = v; }));
    const yMax = Math.ceil(maxVal / 10) * 10;

    const W = 640;
    const H = 200;
    const padL = 52;
    const padR = 20;
    const padT = 16;
    const padB = 30;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const xFor = (idx) => padL + (idx / (milestones.length - 1)) * plotW;
    const yFor = (val) => padT + plotH - (val / yMax) * plotH;

    let gridSvg = "";
    const yTicks = 4;
    for (let i = 0; i <= yTicks; i++) {
      const val = Math.round((yMax / yTicks) * i);
      const y = yFor(val);
      gridSvg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="#e7e5e4" stroke-width="1" />`;
      gridSvg += `<text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#71717a" font-family="ui-monospace,monospace">$${val}</text>`;
    }

    let xAxisSvg = "";
    milestones.forEach((ms, i) => {
      const x = xFor(i);
      xAxisSvg += `<text x="${x.toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="#52525b" font-family="ui-monospace,monospace">${xLabels[i]}</text>`;
    });

    let markerSvg = "";
    if (minRam >= 2 && minRam <= 32) {
      let idxPos = 0;
      for (let i = 0; i < milestones.length - 1; i++) {
        if (minRam >= milestones[i] && minRam <= milestones[i + 1]) {
          idxPos = i + (minRam - milestones[i]) / (milestones[i + 1] - milestones[i]);
          break;
        }
      }
      const mx = padL + (idxPos / (milestones.length - 1)) * plotW;
      markerSvg = `<line x1="${mx.toFixed(1)}" y1="${padT}" x2="${mx.toFixed(1)}" y2="${padT + plotH}" stroke="#0f766e" stroke-width="1.2" stroke-dasharray="4 3" opacity="0.65" />`;
    }

    let linesSvg = "";
    series.forEach(({ prov, pts }) => {
      const coords = [];
      pts.forEach((v, i) => {
        if (v !== null) coords.push(`${xFor(i).toFixed(1)},${yFor(v).toFixed(1)}`);
      });
      if (coords.length >= 2) {
        linesSvg += `<polyline fill="none" stroke="${prov.accent}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" points="${coords.join(" ")}" />`;
      }
      pts.forEach((v, i) => {
        if (v !== null) {
          linesSvg += `<circle cx="${xFor(i).toFixed(1)}" cy="${yFor(v).toFixed(1)}" r="3.2" fill="${prov.accent}" stroke="#ffffff" stroke-width="1.2"><title>${prov.name} at ${xLabels[i]}: $${v.toFixed(2)}/mo</title></circle>`;
        }
      });
    });

    curveSvgWrap.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Monthly VPS cost scaling from 2 GB to 32 GB RAM">${gridSvg}${markerSvg}${linesSvg}${xAxisSvg}</svg>`;
    curveLegend.innerHTML = series
      .map(({ prov }) => `<span class="legend-item"><span class="legend-dot" style="background:${prov.accent}"></span>${prov.name}</span>`)
      .join("");
  }

  function renderChips() {
    chipContainer.innerHTML = "";
    catalog.apps.forEach((app) => {
      const isActive = selectedSlugs.has(app.slug);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "app-chip" + (isActive ? " active" : "");
      btn.innerHTML = `<span>${app.name}</span><span class="chip-ram">${app.recRamGb}G</span>`;
      btn.addEventListener("click", () => {
        if (selectedSlugs.has(app.slug)) {
          selectedSlugs.delete(app.slug);
        } else {
          selectedSlugs.add(app.slug);
        }
        computeFromApps();
        renderChips();
        renderResults();
        syncUrlState();
      });
      chipContainer.appendChild(btn);
    });
  }

  function renderVerdictCard(labelText, match, featured, backupMult) {
    if (!match) return "";
    const btnClass = featured ? "btn-primary" : "btn-secondary";
    const effPrice = match.plan.priceMonthly * backupMult;
    return `
      <div class="verdict-card${featured ? " featured" : ""}">
        <div>
          <span class="verdict-label">${labelText}</span>
          <div class="verdict-top">
            <div class="prov-cell">
              <span class="prov-badge" style="background:${match.provider.accent}">${match.provider.badge}</span>
              <div>
                <strong>${match.provider.name}</strong>
                <div class="prov-sub">${match.plan.name}</div>
              </div>
            </div>
            <div class="verdict-price">$${effPrice.toFixed(2)}<span>/mo</span></div>
          </div>
          <div class="verdict-specs">
            ${match.plan.ramGb} GB RAM &middot; ${match.plan.vcpu} vCPU &middot; $${(effPrice / Math.max(1, match.plan.ramGb)).toFixed(2)}/GB
          </div>
          <div class="verdict-perk">${match.provider.perk || match.provider.bestFor}</div>
        </div>
        <a class="${btnClass}" href="${goHref(match)}" target="_blank" rel="nofollow sponsored noopener noreferrer">${match.aff.ctaLabel}</a>
      </div>
    `;
  }

  function renderResults() {
    const minRam = Number(ramInput.value);
    const minVcpu = Number(vcpuInput.value);
    const minStorage = Number(storageInput.value);
    const typeFilter = typeSelect.value;
    const backupMult = backupsInput && backupsInput.checked ? 1.2 : 1.0;

    if (ramNumInput && document.activeElement !== ramNumInput) ramNumInput.value = String(minRam);
    ramVal.textContent = `${minRam} GB`;
    vcpuVal.textContent = `${minVcpu} vCPU`;
    storageVal.textContent = `${minStorage} GB`;
    ramInput.setAttribute("aria-valuetext", `${minRam} GB RAM`);
    vcpuInput.setAttribute("aria-valuetext", `${minVcpu} vCPU`);
    storageInput.setAttribute("aria-valuetext", `${minStorage} GB SSD`);

    const matches = [];
    catalog.providers.forEach((prov) => {
      if (typeFilter !== "all" && prov.type !== typeFilter) return;
      const aff = catalog.affiliates[prov.id] || { url: "#", ctaLabel: "View Plan →" };

      const qualifying = prov.plans
        .filter((p) => {
          const storageOk = prov.type === "Managed PaaS" ? true : p.storageGb >= minStorage;
          return p.ramGb >= minRam && p.vcpu >= minVcpu && storageOk;
        })
        .sort((a, b) => a.priceMonthly - b.priceMonthly);

      if (qualifying.length > 0) {
        const best = qualifying[0];
        matches.push({ provider: prov, plan: best, aff });
      }
    });

    matches.sort((a, b) => a.plan.priceMonthly - b.plan.priceMonthly);
    latestMatches = matches;

    const selectedApps = catalog.apps.filter((a) => selectedSlugs.has(a.slug));
    const appNames = selectedApps.length ? selectedApps.map((a) => a.name).join(" + ") : "Custom Stack";
    const saasMonthly = selectedApps.reduce((sum, a) => sum + (Number(a.saasRefMonthly) || 0), 0);
    const lowestMonthly = matches.length ? matches[0].plan.priceMonthly * backupMult : 0;

    if (saasMonthly > lowestMonthly && matches.length > 0) {
      const annualSavings = Math.round((saasMonthly - lowestMonthly) * 12);
      savingsEl.innerHTML = `
        <div>
          <div class="summary-main"><strong>${appNames}</strong> &rarr; <span class="mono">${minRam} GB RAM / ${minVcpu} vCPU / ${minStorage} GB SSD${backupMult > 1 ? " (+20% backups)" : ""}</span></div>
          <div class="summary-sub">Managed SaaS equivalent (~$${saasMonthly}/mo) vs self-hosting from $${lowestMonthly.toFixed(2)}/mo</div>
        </div>
        <div class="savings-pill">Save ~$${annualSavings.toLocaleString()}/yr</div>
      `;
    } else {
      savingsEl.innerHTML = `
        <div>
          <div class="summary-main"><strong>${appNames}</strong> &rarr; <span class="mono">${minRam} GB RAM / ${minVcpu} vCPU / ${minStorage} GB SSD${backupMult > 1 ? " (+20% backups)" : ""}</span></div>
          <div class="summary-sub">${matches.length} qualifying providers ranked by monthly price</div>
        </div>
      `;
    }

    if (matches.length > 0) {
      const cheapest = matches[0];
      const beginner = matches.find((m) => m.provider.id === "hostinger") || matches.find((m) => (m.provider.setupEffort || "").includes("1-Click"));
      const paas = matches.find((m) => m.provider.type === "Managed PaaS");

      const picks = [
        renderVerdictCard("Lowest Raw Cost", cheapest, true, backupMult),
        beginner && beginner.provider.id !== cheapest.provider.id
          ? renderVerdictCard("Easiest 1-Click VPS", beginner, false, backupMult)
          : "",
        paas && paas.provider.id !== cheapest.provider.id
          ? renderVerdictCard("Zero-SSH Managed PaaS", paas, false, backupMult)
          : "",
      ].filter(Boolean);
      verdictEl.innerHTML = picks.join("");
    } else {
      verdictEl.innerHTML = "";
    }

    renderCurveChart(matches, minRam);

    if (matches.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--muted);padding:24px;">No single plan matches those exact sliders. Try lowering storage or switching Hosting Type to All.</td></tr>`;
      return;
    }

    tbody.innerHTML = matches
      .map((m, idx) => {
        const effPrice = m.plan.priceMonthly * backupMult;
        const badge =
          idx === 0
            ? `<span class="tag tag-best">Lowest Cost</span>`
            : m.provider.setupEffort === "1-Click Template"
            ? `<span class="tag tag-accent">1-Click</span>`
            : m.provider.type === "Managed PaaS"
            ? `<span class="tag">Zero-SSH</span>`
            : "";
        const noteTag = m.plan.note ? `<span class="tag">${m.plan.note}</span>` : "";
        return `
          <tr>
            <td class="col-prov">
              <div class="prov-cell">
                <span class="prov-badge" style="background:${m.provider.accent}">${m.provider.badge}</span>
                <div>
                  <strong>${m.provider.name}</strong>${badge}
                  <div class="prov-sub">${m.provider.perk || m.provider.regions}</div>
                </div>
              </div>
            </td>
            <td class="mono td-plan">${m.plan.name}${noteTag}</td>
            <td class="num mono">${m.plan.ramGb}G / ${m.plan.vcpu}c</td>
            <td class="num mono">$${(effPrice / Math.max(1, m.plan.ramGb)).toFixed(2)}</td>
            <td style="font-size:0.8rem;color:var(--muted)">${m.provider.setupEffort || m.provider.type}</td>
            <td class="price">$${effPrice.toFixed(2)}<span class="price-unit">/mo</span></td>
            <td>
              <a class="btn-row" href="${goHref(m)}" target="_blank" rel="nofollow sponsored noopener noreferrer">${m.aff.ctaLabel}</a>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  typeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = btn.getAttribute("data-type-val");
      typeSelect.value = val;
      typeButtons.forEach((b) => b.classList.toggle("active", b === btn));
      renderResults();
      syncUrlState();
    });
  });

  if (copyLinkBtn) {
    copyLinkBtn.addEventListener("click", () => {
      syncUrlState();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(window.location.href).then(() => {
          copyLinkBtn.textContent = "Copied";
          copyLinkBtn.classList.add("copy-feedback");
          setTimeout(() => {
            copyLinkBtn.textContent = "Copy Link";
            copyLinkBtn.classList.remove("copy-feedback");
          }, 1800);
        }).catch(() => {});
      }
    });
  }

  if (copyMdBtn) {
    copyMdBtn.addEventListener("click", () => {
      syncUrlState();
      const rows = latestMatches.slice(0, 5).map(
        (m) => `| ${m.provider.name} | ${m.plan.name} | ${m.plan.ramGb} GB / ${m.plan.vcpu} vCPU | $${m.plan.priceMonthly.toFixed(2)}/mo |`
      );
      const md = [
        `### SelfHostCost Stack (${ramInput.value} GB RAM, ${vcpuInput.value} vCPU, ${storageInput.value} GB SSD)`,
        `| Provider | Plan | Specs | Price |`,
        `| :--- | :--- | :--- | ---: |`,
        ...rows,
        ``,
        `Compare live: ${window.location.href}`,
      ].join("\n");
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(md).then(() => {
          copyMdBtn.textContent = "Copied MD";
          copyMdBtn.classList.add("copy-feedback");
          setTimeout(() => {
            copyMdBtn.textContent = "Copy MD";
            copyMdBtn.classList.remove("copy-feedback");
          }, 1800);
        }).catch(() => {});
      }
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      selectedSlugs.clear();
      selectedSlugs.add("n8n");
      typeSelect.value = "all";
      typeButtons.forEach((b) => b.classList.toggle("active", b.getAttribute("data-type-val") === "all"));
      computeFromApps();
      renderChips();
      renderResults();
      syncUrlState();
    });
  }

  if (ramNumInput) {
    ramNumInput.addEventListener("input", () => {
      const n = Math.max(1, Math.min(32, Number(ramNumInput.value) || 4));
      ramInput.value = String(n);
      renderResults();
      syncUrlState();
    });
  }
  if (backupsInput) {
    backupsInput.addEventListener("change", renderResults);
  }

  [ramInput, vcpuInput, storageInput, typeSelect].forEach((el) => {
    el.addEventListener("input", () => {
      renderResults();
      syncUrlState();
    });
    el.addEventListener("change", () => {
      renderResults();
      syncUrlState();
    });
  });

  if (!applyUrlParams()) {
    computeFromApps();
  }
  renderChips();
  renderResults();
})();
