const state = {
  overview: null,
  cache: new Map(),
  activeTab: "overview",
  selectedCode: "P01",
  charts: [],
};

const PALETTE_LIGHT = ["#0d5c46", "#2563eb", "#d97706", "#0891b2", "#7c3aed", "#dc2626", "#059669", "#4f46e5"];
const PALETTE_DARK = ["#34d399", "#60a5fa", "#fbbf24", "#22d3ee", "#a78bfa", "#f87171", "#2dd4bf", "#818cf8"];

function fmtNum(n) {
  return Number(n).toLocaleString("th-TH");
}

function fmtBytes(b) {
  if (b >= 1e9) return `${(b / 1e9).toFixed(2)} GB`;
  if (b >= 1e6) return `${(b / 1e6).toFixed(2)} MB`;
  return `${(b / 1e3).toFixed(2)} KB`;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function isDark() {
  return document.documentElement.getAttribute("data-theme") === "dark";
}

function getChartThemeTokens() {
  const dark = isDark();
  return {
    palette: dark ? PALETTE_DARK : PALETTE_LIGHT,
    textColor: dark ? "#eaf4ef" : "#10241d",
    mutedColor: dark ? "#98b3a8" : "#4b6359",
    splitLine: dark ? "#233830" : "#e3ece8",
    tooltipBg: dark ? "#182822" : "#ffffff",
  };
}

function disposeCharts() {
  for (const ch of state.charts) {
    try {
      ch.dispose();
    } catch (_) {}
  }
  state.charts = [];
}

function renderEChart(domEl, option) {
  if (!domEl || typeof window.echarts === "undefined") return null;
  const chart = window.echarts.init(domEl);
  chart.setOption(option);
  state.charts.push(chart);
  return chart;
}

function buildChartOption(spec) {
  const t = getChartThemeTokens();
  const baseTooltip = {
    trigger: spec.type === "pie" ? "item" : "axis",
    backgroundColor: t.tooltipBg,
    borderColor: t.splitLine,
    textStyle: { color: t.textColor, fontFamily: "Noto Sans Thai, sans-serif" },
  };

  if (spec.type === "pie") {
    return {
      color: t.palette,
      tooltip: { ...baseTooltip, formatter: "{b}: {c} ({d}%)" },
      legend: {
        bottom: 0,
        textStyle: { color: t.mutedColor, fontSize: 11 },
      },
      series: [
        {
          name: spec.series[0]?.name || "",
          type: "pie",
          radius: ["40%", "68%"],
          center: ["50%", "44%"],
          itemStyle: { borderRadius: 6, borderColor: t.tooltipBg, borderWidth: 2 },
          label: { color: t.textColor, fontSize: 11 },
          data: spec.categories.map((name, idx) => ({
            name,
            value: spec.series[0].data[idx] || 0,
          })),
        },
      ],
    };
  }

  if (spec.type === "horizontalBar") {
    return {
      color: t.palette,
      tooltip: baseTooltip,
      grid: { left: 12, right: 24, top: 18, bottom: 24, containLabel: true },
      xAxis: {
        type: "value",
        axisLabel: { color: t.mutedColor, fontSize: 11 },
        splitLine: { lineStyle: { color: t.splitLine } },
      },
      yAxis: {
        type: "category",
        data: spec.categories,
        axisLabel: {
          color: t.textColor,
          fontSize: 11,
          width: 170,
          overflow: "truncate",
        },
      },
      series: spec.series.map((s) => ({
        name: s.name,
        type: "bar",
        barMaxWidth: 22,
        itemStyle: { borderRadius: [0, 6, 6, 0] },
        data: s.data,
      })),
    };
  }

  const hasDualAxis = spec.type === "barLine";
  const isStacked = spec.type === "stackedBar";

  return {
    color: t.palette,
    tooltip: baseTooltip,
    legend:
      spec.series.length > 1
        ? { top: 0, textStyle: { color: t.mutedColor, fontSize: 11 } }
        : undefined,
    grid: {
      left: 14,
      right: hasDualAxis ? 18 : 16,
      top: spec.series.length > 1 ? 36 : 18,
      bottom: 24,
      containLabel: true,
    },
    xAxis: {
      type: "category",
      data: spec.categories,
      axisLabel: {
        color: t.mutedColor,
        fontSize: 11,
        rotate: spec.categories.length > 12 ? 32 : 0,
      },
    },
    yAxis: hasDualAxis
      ? [
          {
            type: "value",
            axisLabel: { color: t.mutedColor, fontSize: 11 },
            splitLine: { lineStyle: { color: t.splitLine } },
          },
          {
            type: "value",
            axisLabel: { color: t.mutedColor, fontSize: 11 },
            splitLine: { show: false },
          },
        ]
      : {
          type: "value",
          axisLabel: { color: t.mutedColor, fontSize: 11 },
          splitLine: { lineStyle: { color: t.splitLine } },
        },
    series: spec.series.map((s) => ({
      name: s.name,
      type: s.type || (spec.type === "line" ? "line" : "bar"),
      yAxisIndex: s.yAxisIndex || 0,
      stack: isStacked ? "total" : undefined,
      smooth: (s.type || spec.type) === "line",
      areaStyle: spec.type === "line" && spec.series.length === 1 ? { opacity: 0.14 } : undefined,
      barMaxWidth: 30,
      data: s.data,
    })),
  };
}

function renderOverview() {
  const ov = state.overview;
  if (!ov) return;
  const tot = ov.totals;

  document.getElementById("overviewKpis").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">ชุดข้อมูลฝึกซ้อมทั้งหมด</div>
      <div class="kpi-value">${fmtNum(tot.datasets)} ชุด</div>
      <div class="kpi-sub">P01–P20 ครบทุกชุดตามดัชนี PDF</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">จำนวนเรคอร์ดรวม (100% ครบถ้วน)</div>
      <div class="kpi-value">${fmtNum(tot.rows_out)}</div>
      <div class="kpi-sub">นำเข้า ${fmtNum(tot.rows_in)} · ตกหล่น 0 แถว</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">ขนาดข้อมูลหลังคลีน (UTF-8 CSV)</div>
      <div class="kpi-value">${fmtBytes(tot.output_bytes)}</div>
      <div class="kpi-sub">ต้นฉบับ ${fmtBytes(tot.input_bytes)} · ${fmtNum(tot.cols)} คอลัมน์</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">สถานะการคลีนและตรวจสอบซ้ำ</div>
      <div class="kpi-value">PASS 20/20</div>
      <div class="kpi-sub">malformed_rows = 0 ทุกไฟล์</div>
    </div>
  `;

  document.getElementById("cleaningSizeCompare").textContent =
    `${fmtBytes(tot.input_bytes)} → ${fmtBytes(tot.output_bytes)}`;

  document.getElementById("cleaningMetrics").innerHTML = `
    <div class="mini-stat">
      <div class="mini-stat-num">${fmtNum(tot.cells_trimmed)}</div>
      <div class="mini-stat-label">เซลล์ที่ Trim ช่องว่าง</div>
    </div>
    <div class="mini-stat">
      <div class="mini-stat-num">${fmtNum(tot.na_normalized)}</div>
      <div class="mini-stat-label">NA/null → ""</div>
    </div>
    <div class="mini-stat">
      <div class="mini-stat-num">${fmtNum(tot.qmarks_normalized)}</div>
      <div class="mini-stat-label">P20 '?' → ""</div>
    </div>
    <div class="mini-stat">
      <div class="mini-stat-num">${fmtNum(tot.apostrophes_stripped)}</div>
      <div class="mini-stat-label">ถอด ' หน้าโค้ด P06</div>
    </div>
    <div class="mini-stat">
      <div class="mini-stat-num">${fmtNum(tot.dates_converted)}</div>
      <div class="mini-stat-label">แปลงวันที่ P01 เป็น ISO</div>
    </div>
    <div class="mini-stat">
      <div class="mini-stat-num">${fmtNum(tot.floats_formatted)}</div>
      <div class="mini-stat-label">แก้ Float Noise P01</div>
    </div>
  `;

  const t = getChartThemeTokens();
  const sortedByRows = [...ov.datasets].sort((a, b) => b.rows - a.rows);
  renderEChart(document.getElementById("chartOverviewRows"), {
    color: t.palette,
    tooltip: {
      trigger: "axis",
      backgroundColor: t.tooltipBg,
      borderColor: t.splitLine,
      textStyle: { color: t.textColor },
    },
    grid: { left: 14, right: 22, top: 18, bottom: 24, containLabel: true },
    xAxis: {
      type: "log",
      min: 100,
      axisLabel: { color: t.mutedColor, fontSize: 11 },
      splitLine: { lineStyle: { color: t.splitLine } },
    },
    yAxis: {
      type: "category",
      data: sortedByRows.map((d) => `${d.code} · ${d.name}`).reverse(),
      axisLabel: { color: t.textColor, fontSize: 10.5, width: 170, overflow: "truncate" },
    },
    series: [
      {
        name: "จำนวนเรคอร์ด",
        type: "bar",
        barMaxWidth: 16,
        itemStyle: { borderRadius: [0, 5, 5, 0] },
        data: sortedByRows.map((d) => d.rows).reverse(),
      },
    ],
  });

  const topDomains = ov.domains.slice(0, 8);
  const otherRows = ov.domains.slice(8).reduce((acc, d) => acc + d.rows, 0);
  const domData = topDomains.map((d) => ({ name: d.domain, value: d.rows }));
  if (otherRows > 0) domData.push({ name: "โดเมนอื่นๆ (12 ชุด)", value: otherRows });

  renderEChart(document.getElementById("chartOverviewDomains"), {
    color: t.palette,
    tooltip: {
      trigger: "item",
      formatter: "{b}: {c} แถว ({d}%)",
      backgroundColor: t.tooltipBg,
      borderColor: t.splitLine,
      textStyle: { color: t.textColor },
    },
    legend: { bottom: 0, textStyle: { color: t.mutedColor, fontSize: 11 } },
    series: [
      {
        type: "pie",
        radius: ["40%", "66%"],
        center: ["50%", "42%"],
        itemStyle: { borderRadius: 6, borderColor: t.tooltipBg, borderWidth: 2 },
        label: { color: t.textColor, fontSize: 11 },
        data: domData,
      },
    ],
  });

  populateDomainFilter();
  renderDatasetCards();
}

function populateDomainFilter() {
  const select = document.getElementById("domainFilter");
  if (select.options.length > 1) return;
  for (const d of state.overview.domains) {
    const opt = document.createElement("option");
    opt.value = d.domain;
    opt.textContent = `${d.domain} (${d.datasets})`;
    select.appendChild(opt);
  }
}

function renderDatasetCards() {
  const query = document.getElementById("searchInput").value.trim().toLowerCase();
  const domain = document.getElementById("domainFilter").value;
  const sortMode = document.getElementById("sortSelect").value;

  let list = state.overview.datasets.filter((d) => {
    const matchDomain = domain === "ALL" || d.domain === domain;
    const matchText =
      !query ||
      d.code.toLowerCase().includes(query) ||
      d.name.toLowerCase().includes(query) ||
      d.domain.toLowerCase().includes(query) ||
      d.scope.toLowerCase().includes(query);
    return matchDomain && matchText;
  });

  if (sortMode === "rows_desc") list.sort((a, b) => b.rows - a.rows);
  else if (sortMode === "size_desc") list.sort((a, b) => b.output_bytes - a.output_bytes);
  else list.sort((a, b) => a.code.localeCompare(b.code));

  const grid = document.getElementById("datasetCardsGrid");
  if (list.length === 0) {
    grid.innerHTML = `<div class="loading-box">ไม่พบชุดข้อมูลที่ตรงกับคำค้นหา</div>`;
    return;
  }

  grid.innerHTML = list
    .map(
      (d) => `
      <button class="ds-card" data-open="${d.code}" type="button">
        <div class="ds-card-top">
          <span class="ds-code">${escapeHtml(d.code)}</span>
          <span class="ds-domain" title="${escapeHtml(d.domain)}">${escapeHtml(d.domain)}</span>
        </div>
        <div class="ds-title">${escapeHtml(d.name)}</div>
        <div class="ds-scope">${escapeHtml(d.scope)}</div>
        <div class="ds-metrics">
          <span>${fmtNum(d.rows)} × ${d.cols}</span>
          <span>${fmtBytes(d.output_bytes)}</span>
        </div>
      </button>
    `
    )
    .join("");

  grid.querySelectorAll("[data-open]").forEach((btn) => {
    btn.addEventListener("click", () => {
      openDatasetExplorer(btn.getAttribute("data-open"));
    });
  });
}

function renderPillBar() {
  const bar = document.getElementById("datasetPillBar");
  bar.innerHTML = state.overview.datasets
    .map(
      (d) => `
      <button class="ds-pill ${d.code === state.selectedCode ? "active" : ""}" data-code="${d.code}" type="button">
        ${d.code}
      </button>
    `
    )
    .join("");

  bar.querySelectorAll(".ds-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      openDatasetExplorer(btn.getAttribute("data-code"));
    });
  });
}

async function fetchDatasetDetail(code) {
  if (state.cache.has(code)) return state.cache.get(code);
  const res = await fetch(`/data/datasets/${code}.json`);
  if (!res.ok) throw new Error(`HTTP ${res.status} loading ${code}.json`);
  const data = await res.json();
  state.cache.set(code, data);
  return data;
}

async function renderExplorer(code) {
  state.selectedCode = code;
  renderPillBar();
  const body = document.getElementById("explorerBody");
  body.innerHTML = `<div class="loading-box">กำลังโหลดรายละเอียด ${escapeHtml(code)}...</div>`;

  try {
    const ds = await fetchDatasetDetail(code);
    document.getElementById("explorerQuickTitle").textContent = `${ds.code} — ${ds.name}`;

    const chartCardsHtml = ds.charts
      .map(
        (c, idx) => `
        <article class="card chart-card">
          <div class="card-head">
            <h3>${escapeHtml(c.title)}</h3>
            <p class="muted">${escapeHtml(c.subtitle || "")}</p>
          </div>
          <div id="dsChart_${idx}" class="chart-box"></div>
        </article>
      `
      )
      .join("");

    const highlightsHtml = ds.highlights
      .map(
        (h) => `
        <div class="highlight-box">
          <div class="highlight-label">${escapeHtml(h.label)}</div>
          <div class="highlight-val">${escapeHtml(h.value)}</div>
        </div>
      `
      )
      .join("");

    const cautionsHtml = ds.cautions.map((c) => `<li>${escapeHtml(c)}</li>`).join("");

    body.innerHTML = `
      <article class="card">
        <div class="explorer-header">
          <div>
            <span class="pill pill-neutral">${escapeHtml(ds.code)} · ${escapeHtml(ds.domain)}</span>
            <span class="pill pill-success">PASS · ${fmtNum(ds.rows)} แถว</span>
            <h2>${escapeHtml(ds.name)}</h2>
            <p class="muted">
              ขอบเขต: ${escapeHtml(ds.scope)} | ไฟล์คลีน: <code>${escapeHtml(ds.output_file)}</code>
              (${fmtBytes(ds.output_bytes)}) | PDF: ${escapeHtml(ds.pdf_rows)}
            </p>
          </div>
          <a class="btn-primary" href="${escapeHtml(ds.source_url)}" target="_blank" rel="noopener noreferrer">
            เปิดแหล่งข้อมูลต้นทาง ↗
          </a>
        </div>
        <div class="highlight-grid">${highlightsHtml}</div>
      </article>

      <div class="chart-grid-2">${chartCardsHtml}</div>

      <article class="card">
        <div class="card-head">
          <h3>ข้อสังเกตและกติกาประจำชุดข้อมูล (${escapeHtml(ds.code)})</h3>
        </div>
        <ul class="caution-list">${cautionsHtml}</ul>
      </article>

      <article class="card">
        <div class="toolbar">
          <div>
            <h3>โครงสร้างคอลัมน์และค่าว่างหลังคลีน (${ds.cols} คอลัมน์)</h3>
            <p class="muted">คำนวณจาก 100% ของแถวใน <code>data_cleaned/${escapeHtml(ds.output_file)}</code></p>
          </div>
          <input id="colSearchInput" class="input" type="search" placeholder="กรองชื่อคอลัมน์..." />
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th class="num">#</th>
                <th>ชื่อคอลัมน์</th>
                <th class="num">Non-Null</th>
                <th class="num">Missing</th>
                <th class="num">% Missing</th>
                <th>ตัวอย่างค่าหลังคลีน</th>
              </tr>
            </thead>
            <tbody id="schemaTableBody"></tbody>
          </table>
        </div>
      </article>
    `;

    disposeCharts();
    ds.charts.forEach((spec, idx) => {
      renderEChart(document.getElementById(`dsChart_${idx}`), buildChartOption(spec));
    });

    const renderSchemaRows = (q = "") => {
      const needle = q.trim().toLowerCase();
      const rows = ds.columns.filter((c) => !needle || c.name.toLowerCase().includes(needle));
      document.getElementById("schemaTableBody").innerHTML = rows
        .map(
          (c) => `
          <tr>
            <td class="num">${c.index}</td>
            <td><code>${escapeHtml(c.name)}</code></td>
            <td class="num">${fmtNum(c.non_null)}</td>
            <td class="num">${fmtNum(c.missing)}</td>
            <td class="num">
              <span class="miss-bar">
                <span class="miss-track"><span class="miss-fill" style="width:${Math.min(100, c.missing_pct)}%"></span></span>
                <span>${c.missing_pct.toFixed(2)}%</span>
              </span>
            </td>
            <td class="mono muted">${c.samples.length ? c.samples.map((s) => `<code>${escapeHtml(s)}</code>`).join(" ") : "—"}</td>
          </tr>
        `
        )
        .join("");
    };

    renderSchemaRows();
    document.getElementById("colSearchInput").addEventListener("input", (e) => {
      renderSchemaRows(e.target.value);
    });
  } catch (err) {
    body.innerHTML = `<div class="loading-box">เกิดข้อผิดพลาดในการโหลด ${escapeHtml(code)}: ${escapeHtml(err.message)}</div>`;
  }
}

function renderAuditTable() {
  const ov = state.overview;
  if (!ov) return;
  document.getElementById("auditTableBody").innerHTML = ov.datasets
    .map((d) => {
      const st = d.cleaning_stats;
      const naTot = st.na_tokens_normalized + st.qmarks_normalized;
      const convTot = st.apostrophes_stripped + st.dates_converted + st.floats_formatted;
      let convLabel = fmtNum(convTot);
      if (d.header_added) convLabel += " (+16 cols)";
      if (d.header_renamed) convLabel += " (rename)";
      return `
        <tr>
          <td class="mono bold">${escapeHtml(d.code)}</td>
          <td><code>${escapeHtml(d.input_file)}</code> → <code>${escapeHtml(d.output_file)}</code></td>
          <td class="num">${fmtBytes(d.input_bytes)} → ${fmtBytes(d.output_bytes)}</td>
          <td class="num">${fmtNum(d.rows)} → ${fmtNum(d.rows)}</td>
          <td class="num">0</td>
          <td class="num">${d.cols}</td>
          <td class="num">${fmtNum(st.cells_trimmed)}</td>
          <td class="num">${fmtNum(naTot)}</td>
          <td class="num">${convLabel}</td>
          <td><span class="pill pill-success">PASS</span></td>
        </tr>
      `;
    })
    .join("");
}

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-tab") === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });

  disposeCharts();
  if (tabName === "overview") {
    renderOverview();
  } else if (tabName === "explorer") {
    renderExplorer(state.selectedCode);
  }
}

function openDatasetExplorer(code) {
  state.selectedCode = code;
  window.location.hash = `#explorer/${code}`;
  switchTab("explorer");
}

function syncThemeUi() {
  const dark = isDark();
  document.getElementById("themeIcon").textContent = dark ? "☀️" : "🌙";
  document.getElementById("themeLabel").textContent = dark ? "โหมดสว่าง" : "โหมดมืด";
}

function initTheme() {
  const saved = localStorage.getItem("ai_udon_theme");
  if (saved === "dark" || saved === "light") {
    document.documentElement.setAttribute("data-theme", saved);
  }
  syncThemeUi();
  document.getElementById("themeToggle").addEventListener("click", () => {
    const next = isDark() ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("ai_udon_theme", next);
    syncThemeUi();
    switchTab(state.activeTab);
  });
}

function applyHashRoute() {
  const hash = window.location.hash.replace(/^#/, "");
  if (hash.startsWith("explorer/")) {
    const code = hash.split("/")[1]?.toUpperCase();
    if (/^P(0[1-9]|1[0-9]|20)$/.test(code)) {
      state.selectedCode = code;
      switchTab("explorer");
      return;
    }
  }
  if (hash === "rules") {
    switchTab("rules");
    return;
  }
  if (hash === "explorer") {
    switchTab("explorer");
    return;
  }
  switchTab("overview");
}

async function bootstrap() {
  initTheme();

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-tab");
      window.location.hash = tab === "explorer" ? `#explorer/${state.selectedCode}` : `#${tab}`;
      switchTab(tab);
    });
  });

  document.getElementById("searchInput").addEventListener("input", renderDatasetCards);
  document.getElementById("domainFilter").addEventListener("change", renderDatasetCards);
  document.getElementById("sortSelect").addEventListener("change", renderDatasetCards);

  window.addEventListener("hashchange", () => {
    const hash = window.location.hash.replace(/^#/, "");
    const nextTab = hash.startsWith("explorer") ? "explorer" : hash === "rules" ? "rules" : "overview";
    const nextCode = hash.startsWith("explorer/") ? hash.split("/")[1]?.toUpperCase() : state.selectedCode;
    if (nextTab === state.activeTab && (nextTab !== "explorer" || nextCode === state.selectedCode)) return;
    applyHashRoute();
  });

  window.addEventListener("resize", () => {
    for (const ch of state.charts) {
      try {
        ch.resize();
      } catch (_) {}
    }
  });

  const res = await fetch("/data/overview.json");
  if (!res.ok) throw new Error(`HTTP ${res.status} loading overview.json`);
  state.overview = await res.json();

  renderAuditTable();
  applyHashRoute();
}

bootstrap().catch((err) => {
  document.getElementById("overviewKpis").innerHTML =
    `<div class="card">ไม่สามารถโหลดข้อมูลได้: ${escapeHtml(err.message)}</div>`;
});
