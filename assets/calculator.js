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
      });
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

  const chipContainer = document.getElementById("app-chips");
  const ramInput = document.getElementById("min-ram");
  const vcpuInput = document.getElementById("min-vcpu");
  const storageInput = document.getElementById("min-storage");
  const typeSelect = document.getElementById("provider-type");
  const typeButtons = document.querySelectorAll("[data-type-val]");
  const resetBtn = document.getElementById("reset-calc");

  const ramVal = document.getElementById("ram-val");
  const vcpuVal = document.getElementById("vcpu-val");
  const storageVal = document.getElementById("storage-val");
  const savingsEl = document.getElementById("savings-banner");
  const verdictEl = document.getElementById("verdict-cards");
  const tbody = document.getElementById("results-body");

  function computeFromApps() {
    if (selectedSlugs.size === 0) return;
    let totalRam = 0.5; // OS + Docker overhead buffer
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
      });
      chipContainer.appendChild(btn);
    });
  }

  function renderVerdictCard(labelText, match, featured) {
    if (!match) return "";
    const btnClass = featured ? "btn-primary" : "btn-secondary";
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
            <div class="verdict-price">$${match.plan.priceMonthly.toFixed(2)}<span>/mo</span></div>
          </div>
          <div class="verdict-specs">
            ${match.plan.ramGb} GB RAM &middot; ${match.plan.vcpu} vCPU &middot; ${match.plan.storageGb} GB SSD
          </div>
          <div class="verdict-perk">${match.provider.perk || match.provider.bestFor}</div>
        </div>
        <a class="${btnClass}" href="${match.aff.url}" target="_blank" rel="nofollow sponsored noopener noreferrer">${match.aff.ctaLabel}</a>
      </div>
    `;
  }

  function renderResults() {
    const minRam = Number(ramInput.value);
    const minVcpu = Number(vcpuInput.value);
    const minStorage = Number(storageInput.value);
    const typeFilter = typeSelect.value;

    ramVal.textContent = `${minRam} GB`;
    vcpuVal.textContent = `${minVcpu} vCPU`;
    storageVal.textContent = `${minStorage} GB`;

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

    const selectedApps = catalog.apps.filter((a) => selectedSlugs.has(a.slug));
    const appNames = selectedApps.length ? selectedApps.map((a) => a.name).join(" + ") : "Custom Stack";
    const saasMonthly = selectedApps.reduce((sum, a) => sum + (Number(a.saasRefMonthly) || 0), 0);
    const lowestMonthly = matches.length ? matches[0].plan.priceMonthly : 0;

    if (saasMonthly > lowestMonthly && matches.length > 0) {
      const annualSavings = Math.round((saasMonthly - lowestMonthly) * 12);
      savingsEl.innerHTML = `
        <div>
          <div class="summary-main"><strong>${appNames}</strong> &rarr; <span class="mono">${minRam} GB RAM / ${minVcpu} vCPU / ${minStorage} GB SSD</span></div>
          <div class="summary-sub">Managed SaaS equivalent (~$${saasMonthly}/mo) vs self-hosting from $${lowestMonthly.toFixed(2)}/mo</div>
        </div>
        <div class="savings-pill">Save ~$${annualSavings.toLocaleString()}/yr</div>
      `;
    } else {
      savingsEl.innerHTML = `
        <div>
          <div class="summary-main"><strong>${appNames}</strong> &rarr; <span class="mono">${minRam} GB RAM / ${minVcpu} vCPU / ${minStorage} GB SSD</span></div>
          <div class="summary-sub">${matches.length} qualifying providers ranked by monthly price</div>
        </div>
      `;
    }

    if (matches.length > 0) {
      const cheapest = matches[0];
      const beginner = matches.find((m) => m.provider.id === "hostinger") || matches.find((m) => (m.provider.setupEffort || "").includes("1-Click"));
      const paas = matches.find((m) => m.provider.type === "Managed PaaS");

      const picks = [
        renderVerdictCard("Lowest Raw Cost", cheapest, true),
        beginner && beginner.provider.id !== cheapest.provider.id
          ? renderVerdictCard("Easiest 1-Click VPS", beginner, false)
          : "",
        paas && paas.provider.id !== cheapest.provider.id
          ? renderVerdictCard("Zero-SSH Managed PaaS", paas, false)
          : "",
      ].filter(Boolean);
      verdictEl.innerHTML = picks.join("");
    } else {
      verdictEl.innerHTML = "";
    }

    if (matches.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--muted);padding:24px;">No single plan matches those exact sliders. Try lowering storage or switching Hosting Type to All.</td></tr>`;
      return;
    }

    tbody.innerHTML = matches
      .map((m, idx) => {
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
            <td>
              <div class="prov-cell">
                <span class="prov-badge" style="background:${m.provider.accent}">${m.provider.badge}</span>
                <div>
                  <strong>${m.provider.name}</strong>${badge}
                  <div class="prov-sub">${m.provider.perk || m.provider.regions}</div>
                </div>
              </div>
            </td>
            <td class="mono">${m.plan.name}${noteTag}</td>
            <td class="num mono">${m.plan.ramGb} GB / ${m.plan.vcpu} vCPU</td>
            <td class="num mono">${m.plan.storageGb} GB / ${m.plan.bandwidthTb} TB</td>
            <td style="font-size:0.82rem;color:var(--muted)">${m.provider.setupEffort || m.provider.type}</td>
            <td class="price">$${m.plan.priceMonthly.toFixed(2)}<span class="price-unit">/mo</span></td>
            <td>
              <a class="btn-row" href="${m.aff.url}" target="_blank" rel="nofollow sponsored noopener noreferrer">${m.aff.ctaLabel}</a>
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
    });
  });

  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      selectedSlugs.clear();
      selectedSlugs.add("n8n");
      typeSelect.value = "all";
      typeButtons.forEach((b) => b.classList.toggle("active", b.getAttribute("data-type-val") === "all"));
      computeFromApps();
      renderChips();
      renderResults();
    });
  }

  [ramInput, vcpuInput, storageInput, typeSelect].forEach((el) => {
    el.addEventListener("input", renderResults);
    el.addEventListener("change", renderResults);
  });

  computeFromApps();
  renderChips();
  renderResults();
})();
