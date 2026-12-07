(function () {
  const dataEl = document.getElementById("catalog-data");
  if (!dataEl) return;

  const catalog = JSON.parse(dataEl.textContent);
  const selectedSlugs = new Set(["n8n"]);

  const chipContainer = document.getElementById("app-chips");
  const ramInput = document.getElementById("min-ram");
  const vcpuInput = document.getElementById("min-vcpu");
  const storageInput = document.getElementById("min-storage");
  const typeSelect = document.getElementById("provider-type");

  const ramVal = document.getElementById("ram-val");
  const vcpuVal = document.getElementById("vcpu-val");
  const storageVal = document.getElementById("storage-val");
  const summaryEl = document.getElementById("calc-summary");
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
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "app-chip" + (selectedSlugs.has(app.slug) ? " active" : "");
      btn.innerHTML = `<span>${app.name}</span><span class="chip-ram">${app.recRamGb}GB</span>`;
      btn.addEventListener("click", () => {
        if (selectedSlugs.has(app.slug)) {
          selectedSlugs.delete(app.slug);
        } else {
          selectedSlugs.add(app.slug);
        }
        computeFromApps();
        renderChips();
        renderTable();
      });
      chipContainer.appendChild(btn);
    });
  }

  function renderTable() {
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
      const aff = catalog.affiliates[prov.id] || { url: "#", ctaLabel: "View Plan" };

      const qualifying = prov.plans
        .filter((p) => {
          const storageOk = prov.type === "Managed PaaS" ? true : p.storageGb >= minStorage;
          return p.ramGb >= minRam && p.vcpu >= minVcpu && storageOk;
        })
        .sort((a, b) => a.priceMonthly - b.priceMonthly);

      if (qualifying.length > 0) {
        const best = qualifying[0];
        matches.push({
          provider: prov,
          plan: best,
          aff,
          pricePerGb: best.priceMonthly / best.ramGb,
        });
      }
    });

    matches.sort((a, b) => a.plan.priceMonthly - b.plan.priceMonthly);

    const appList = selectedSlugs.size
      ? Array.from(selectedSlugs)
          .map((s) => (catalog.apps.find((a) => a.slug === s) || {}).name)
          .filter(Boolean)
          .join(" + ")
      : "Custom specs";

    summaryEl.innerHTML = `
      <div>Stack: <code>${appList}</code> &rarr; Target: <code>${minRam} GB RAM / ${minVcpu} vCPU / ${minStorage} GB SSD</code></div>
      <div><strong>${matches.length}</strong> qualifying providers ranked by lowest monthly entry</div>
    `;

    if (matches.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--muted);padding:24px;">No single plan matches those exact sliders. Try lowering storage or switching to All provider types.</td></tr>`;
      return;
    }

    tbody.innerHTML = matches
      .map((m, idx) => {
        const badge =
          idx === 0
            ? `<span class="tag tag-best">Lowest Cost</span>`
            : m.provider.type === "Managed PaaS"
            ? `<span class="tag tag-paas">Zero-DevOps</span>`
            : "";
        const noteTag = m.plan.note ? `<span class="tag tag-note">${m.plan.note}</span>` : "";
        return `
          <tr>
            <td>
              <div class="prov-cell">
                <span class="prov-badge" style="background:${m.provider.accent}">${m.provider.badge}</span>
                <div>
                  <strong>${m.provider.name}</strong>${badge}
                  <div style="font-size:0.78rem;color:var(--muted)">${m.provider.regions}</div>
                </div>
              </div>
            </td>
            <td class="mono">${m.plan.name}${noteTag}</td>
            <td class="mono">${m.plan.ramGb} GB</td>
            <td class="mono">${m.plan.vcpu} vCPU</td>
            <td class="mono">${m.plan.storageGb} GB / ${m.plan.bandwidthTb} TB</td>
            <td class="price">$${m.plan.priceMonthly.toFixed(2)}<span style="font-size:0.75rem;color:var(--muted)">/mo</span></td>
            <td>
              <a class="cta-btn" href="${m.aff.url}" target="_blank" rel="nofollow sponsored noopener noreferrer">${m.aff.ctaLabel}</a>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  [ramInput, vcpuInput, storageInput, typeSelect].forEach((el) => {
    el.addEventListener("input", renderTable);
    el.addEventListener("change", renderTable);
  });

  computeFromApps();
  renderChips();
  renderTable();
})();
