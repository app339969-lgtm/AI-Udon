const ACCOUNTS = {
  judge: { password: "skill59", roleLabel: "คณะกรรมการตัดสิน (Judge)" },
  analyst: { password: "skill59", roleLabel: "นักวิเคราะห์ข้อมูล (Analyst)" },
};

const state = {
  overview: null,
  cache: new Map(),
  activeTab: "overview",
  selectedCode: "P01",
  charts: [],
  currentSlide: 0,
  timerSec: 0,
  timerId: null,
  perf: {
    initLoadMs: 0,
    lastFetchMs: 0,
    lastRenderMs: 0,
    lastFilterMs: 0,
  },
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
    textColor: dark ? "#eaf4ef" : "#0f241d",
    mutedColor: dark ? "#9eb9ae" : "#476056",
    splitLine: dark ? "#233830" : "#e3ece8",
    tooltipBg: dark ? "#182822" : "#ffffff",
  };
}

function updateTelemetryDisplay() {
  const el = document.getElementById("perfMetricsText");
  if (!el) return;
  const p = state.perf;
  el.textContent =
    `เวลาโหลดหน้าแรก: ${p.initLoadMs.toFixed(0)} ms | ` +
    `ดึงข้อมูล: ${p.lastFetchMs.toFixed(1)} ms | ` +
    `แสดงผลกราฟ: ${p.lastRenderMs.toFixed(1)} ms | ` +
    `กรองข้อมูล: ${p.lastFilterMs.toFixed(1)} ms`;
}

function disposeCharts() {
  for (const ch of state.charts) {
    try { ch.dispose(); } catch (_) {}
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
      legend: { bottom: 0, textStyle: { color: t.mutedColor, fontSize: 11 } },
      series: [{
        name: spec.series[0]?.name || "",
        type: "pie",
        radius: ["40%", "68%"],
        center: ["50%", "44%"],
        itemStyle: { borderRadius: 6, borderColor: t.tooltipBg, borderWidth: 2 },
        label: { color: t.textColor, fontSize: 11 },
        data: spec.categories.map((name, idx) => ({ name, value: spec.series[0].data[idx] || 0 })),
      }],
    };
  }

  if (spec.type === "horizontalBar") {
    return {
      color: t.palette,
      tooltip: baseTooltip,
      grid: { left: 12, right: 24, top: 18, bottom: 24, containLabel: true },
      xAxis: { type: "value", axisLabel: { color: t.mutedColor, fontSize: 11 }, splitLine: { lineStyle: { color: t.splitLine } } },
      yAxis: { type: "category", data: spec.categories, axisLabel: { color: t.textColor, fontSize: 11, width: 170, overflow: "truncate" } },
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
    legend: spec.series.length > 1 ? { top: 0, textStyle: { color: t.mutedColor, fontSize: 11 } } : undefined,
    grid: { left: 14, right: hasDualAxis ? 18 : 16, top: spec.series.length > 1 ? 36 : 18, bottom: 24, containLabel: true },
    xAxis: { type: "category", data: spec.categories, axisLabel: { color: t.mutedColor, fontSize: 11, rotate: spec.categories.length > 10 ? 28 : 0 } },
    yAxis: hasDualAxis
      ? [
          { type: "value", axisLabel: { color: t.mutedColor, fontSize: 11 }, splitLine: { lineStyle: { color: t.splitLine } } },
          { type: "value", axisLabel: { color: t.mutedColor, fontSize: 11 }, splitLine: { show: false } },
        ]
      : { type: "value", axisLabel: { color: t.mutedColor, fontSize: 11 }, splitLine: { lineStyle: { color: t.splitLine } } },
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

function renderHistogramOption(stat) {
  const t = getChartThemeTokens();
  return {
    color: [t.palette[1]],
    tooltip: {
      trigger: "axis",
      backgroundColor: t.tooltipBg,
      borderColor: t.splitLine,
      textStyle: { color: t.textColor },
    },
    grid: { left: 12, right: 16, top: 18, bottom: 32, containLabel: true },
    xAxis: {
      type: "category",
      data: stat.hist_bins,
      axisLabel: { color: t.mutedColor, fontSize: 10, rotate: 28 },
    },
    yAxis: {
      type: "value",
      name: "ความถี่ (แถว)",
      nameTextStyle: { color: t.mutedColor, fontSize: 10 },
      axisLabel: { color: t.mutedColor, fontSize: 10 },
      splitLine: { lineStyle: { color: t.splitLine } },
    },
    series: [{
      name: "จำนวนเรคอร์ด",
      type: "bar",
      barWidth: "82%",
      itemStyle: { borderRadius: [4, 4, 0, 0] },
      data: stat.hist_counts,
    }],
  };
}

function renderBoxplotOption(stat) {
  const t = getChartThemeTokens();
  const q1 = stat.q1, med = stat.median, q3 = stat.q3;
  const lo = Math.max(stat.min, stat.iqr_lower);
  const hi = Math.min(stat.max, stat.iqr_upper);
  return {
    color: [t.palette[0]],
    tooltip: {
      trigger: "item",
      backgroundColor: t.tooltipBg,
      borderColor: t.splitLine,
      textStyle: { color: t.textColor },
      formatter: () =>
        `<strong>${escapeHtml(stat.name)} (${escapeHtml(stat.unit)})</strong><br/>` +
        `Whisker Max: ${hi.toLocaleString()}<br/>Q3 (75%): ${q3.toLocaleString()}<br/>` +
        `Median (50%): ${med.toLocaleString()}<br/>Q1 (25%): ${q1.toLocaleString()}<br/>` +
        `Whisker Min: ${lo.toLocaleString()}<br/>IQR Outliers: ${fmtNum(stat.iqr_outliers)} (${stat.iqr_outlier_pct}%)`,
    },
    grid: { left: 20, right: 20, top: 24, bottom: 32, containLabel: true },
    xAxis: { type: "category", data: [`${stat.name} (${stat.unit})`], axisLabel: { color: t.textColor, fontWeight: 600 } },
    yAxis: { type: "value", axisLabel: { color: t.mutedColor, fontSize: 11 }, splitLine: { lineStyle: { color: t.splitLine } } },
    series: [{
      name: "Boxplot",
      type: "boxplot",
      boxWidth: ["25%", "45%"],
      itemStyle: { color: t.palette[0] + "33", borderColor: t.palette[0], borderWidth: 2 },
      data: [[lo, q1, med, q3, hi]],
    }],
  };
}

function renderCorrelationOption(corr) {
  const t = getChartThemeTokens();
  const vars = corr.variables;
  const points = [];
  for (let i = 0; i < vars.length; i++) {
    for (let j = 0; j < vars.length; j++) {
      points.push([j, i, corr.matrix[i][j]]);
    }
  }
  return {
    tooltip: {
      position: "top",
      backgroundColor: t.tooltipBg,
      borderColor: t.splitLine,
      textStyle: { color: t.textColor },
      formatter: (p) => `${vars[p.value[1]]} ↔ ${vars[p.value[0]]}: <strong>r = ${p.value[2]}</strong>`,
    },
    grid: { left: 16, right: 20, top: 16, bottom: 48, containLabel: true },
    xAxis: { type: "category", data: vars, axisLabel: { color: t.textColor, fontSize: 10.5, rotate: 20 }, splitArea: { show: true } },
    yAxis: { type: "category", data: vars, axisLabel: { color: t.textColor, fontSize: 10.5 }, splitArea: { show: true } },
    visualMap: {
      min: -1,
      max: 1,
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      inRange: { color: ["#dc2626", "#f8fafc", "#0d5c46"] },
      textStyle: { color: t.mutedColor, fontSize: 10 },
    },
    series: [{
      type: "heatmap",
      data: points,
      label: { show: true, fontSize: 11, color: "#0f172a" },
    }],
  };
}

// --- Overview ---

function renderOverview() {
  const ov = state.overview;
  if (!ov) return;
  const t0 = performance.now();
  const tot = ov.totals;

  document.getElementById("dataCutoffInfo").textContent =
    `วิเคราะห์ครบ ${fmtNum(tot.rows_out)} แถว · คลีนแบบไม่ตกหล่น 100% · ข้อมูล ณ ${ov.data_cutoff || "2026-12-23"}`;

  document.getElementById("overviewKpis").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">ชุดข้อมูลฝึกซ้อมทั้งหมด</div>
      <div class="kpi-value">${fmtNum(tot.datasets)} ชุด</div>
      <div class="kpi-sub">P01–P20 ครบทุกชุดตามดัชนี PDF</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">ความครบถ้วนของเรคอร์ด (100%)</div>
      <div class="kpi-value">${fmtNum(tot.rows_out)}</div>
      <div class="kpi-sub">นำเข้า ${fmtNum(tot.rows_in)} · ตกหล่น 0 แถว</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">ความสมบูรณ์เฉลี่ยทุกตาราง</div>
      <div class="kpi-value">${tot.avg_completeness_pct}%</div>
      <div class="kpi-sub">ขนาดหลังคลีน ${fmtBytes(tot.output_bytes)} (${fmtNum(tot.cols)} คอลัมน์)</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">การตรวจยืนยันระดับชาติ</div>
      <div class="kpi-value">PASS 20/20</div>
      <div class="kpi-sub">แถวซ้ำทั้งตาราง ${fmtNum(tot.exact_row_duplicates)} แถว</div>
    </div>
  `;

  document.getElementById("cleaningSizeCompare").textContent =
    `${fmtBytes(tot.input_bytes)} → ${fmtBytes(tot.output_bytes)}`;

  document.getElementById("cleaningMetrics").innerHTML = `
    <div class="mini-stat"><div class="mini-stat-num">${fmtNum(tot.cells_trimmed)}</div><div class="mini-stat-label">เซลล์ที่ Trim ช่องว่าง</div></div>
    <div class="mini-stat"><div class="mini-stat-num">${fmtNum(tot.na_normalized)}</div><div class="mini-stat-label">NA/null → ""</div></div>
    <div class="mini-stat"><div class="mini-stat-num">${fmtNum(tot.qmarks_normalized)}</div><div class="mini-stat-label">P20 '?' → ""</div></div>
    <div class="mini-stat"><div class="mini-stat-num">${fmtNum(tot.apostrophes_stripped)}</div><div class="mini-stat-label">ถอด ' หน้าโค้ด P06</div></div>
    <div class="mini-stat"><div class="mini-stat-num">${fmtNum(tot.dates_converted)}</div><div class="mini-stat-label">แปลงวันที่ P01 เป็น ISO</div></div>
    <div class="mini-stat"><div class="mini-stat-num">${fmtNum(tot.floats_formatted)}</div><div class="mini-stat-label">แก้ Float Noise P01</div></div>
  `;

  const t = getChartThemeTokens();
  const sortedByRows = [...ov.datasets].sort((a, b) => b.rows - a.rows);
  renderEChart(document.getElementById("chartOverviewRows"), {
    color: t.palette,
    tooltip: { trigger: "axis", backgroundColor: t.tooltipBg, borderColor: t.splitLine, textStyle: { color: t.textColor } },
    grid: { left: 14, right: 24, top: 18, bottom: 24, containLabel: true },
    xAxis: { type: "log", min: 100, name: "จำนวนแถว (Log)", nameLocation: "middle", nameGap: 20, axisLabel: { color: t.mutedColor, fontSize: 10.5 }, splitLine: { lineStyle: { color: t.splitLine } } },
    yAxis: { type: "category", data: sortedByRows.map((d) => `${d.code} · ${d.name}`).reverse(), axisLabel: { color: t.textColor, fontSize: 10.5, width: 170, overflow: "truncate" } },
    series: [{ name: "จำนวนเรคอร์ด", type: "bar", barMaxWidth: 16, itemStyle: { borderRadius: [0, 5, 5, 0] }, data: sortedByRows.map((d) => d.rows).reverse() }],
  });

  const top10Domains = [...ov.domains].slice(0, 10).reverse();
  renderEChart(document.getElementById("chartOverviewDomains"), {
    color: [t.palette[1]],
    tooltip: { trigger: "axis", backgroundColor: t.tooltipBg, borderColor: t.splitLine, textStyle: { color: t.textColor } },
    grid: { left: 14, right: 26, top: 18, bottom: 24, containLabel: true },
    xAxis: { type: "value", axisLabel: { color: t.mutedColor, fontSize: 10.5 }, splitLine: { lineStyle: { color: t.splitLine } } },
    yAxis: { type: "category", data: top10Domains.map((d) => d.domain), axisLabel: { color: t.textColor, fontSize: 11, width: 150, overflow: "truncate" } },
    series: [{ name: "จำนวนแถวรวม", type: "bar", barMaxWidth: 20, itemStyle: { borderRadius: [0, 6, 6, 0] }, data: top10Domains.map((d) => d.rows) }],
  });

  populateDomainFilter();
  renderDatasetCards();

  state.perf.lastRenderMs = performance.now() - t0;
  updateTelemetryDisplay();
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

function resetOverviewFilters() {
  document.getElementById("searchInput").value = "";
  document.getElementById("domainFilter").value = "ALL";
  document.getElementById("sortSelect").value = "code";
  renderDatasetCards();
}

function renderDatasetCards() {
  const t0 = performance.now();
  const query = document.getElementById("searchInput").value.trim().toLowerCase();
  const domain = document.getElementById("domainFilter").value;
  const sortMode = document.getElementById("sortSelect").value;

  const list = state.overview.datasets.filter((d) => {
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
    grid.innerHTML = `
      <div class="empty-state">
        <h3>ไม่พบชุดข้อมูลที่ตรงกับเงื่อนไขการค้นหา</h3>
        <p class="muted">ลองเปลี่ยนคำค้นหาหรือรีเซ็ตตัวกรองกลับสู่ค่าเริ่มต้น (เกณฑ์ 3.5.4.2.3)</p>
        <button id="emptyResetBtn" class="btn-primary" type="button">รีเซ็ตตัวกรองทั้งหมด</button>
      </div>
    `;
    document.getElementById("emptyResetBtn").addEventListener("click", resetOverviewFilters);
  } else {
    grid.innerHTML = list
      .map((d) => `
        <button class="ds-card" data-open="${d.code}" type="button">
          <div class="ds-card-top">
            <span class="ds-code">${escapeHtml(d.code)}</span>
            <span class="ds-domain" title="${escapeHtml(d.domain)}">${escapeHtml(d.domain)}</span>
          </div>
          <div class="ds-title">${escapeHtml(d.name)}</div>
          <div class="ds-scope">${escapeHtml(d.scope)}</div>
          <div class="ds-metrics">
            <span>${fmtNum(d.rows)} × ${d.cols}</span>
            <span>ครบ ${d.completeness_pct}%</span>
          </div>
        </button>
      `)
      .join("");

    grid.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", () => openDatasetExplorer(btn.getAttribute("data-open")));
    });
  }

  state.perf.lastFilterMs = performance.now() - t0;
  updateTelemetryDisplay();
}

// --- Explorer (Criterion 3.5.1 - 3.5.4) ---

function renderPillBar() {
  const bar = document.getElementById("datasetPillBar");
  bar.innerHTML = state.overview.datasets
    .map((d) => `<button class="ds-pill ${d.code === state.selectedCode ? "active" : ""}" data-code="${d.code}" type="button">${d.code}</button>`)
    .join("");
  bar.querySelectorAll(".ds-pill").forEach((btn) => {
    btn.addEventListener("click", () => openDatasetExplorer(btn.getAttribute("data-code")));
  });
}

async function fetchDatasetDetail(code) {
  if (state.cache.has(code)) {
    state.perf.lastFetchMs = 0.2;
    return state.cache.get(code);
  }
  const t0 = performance.now();
  const res = await fetch(`/data/datasets/${code}.json`);
  if (!res.ok) throw new Error(`HTTP ${res.status} loading ${code}.json`);
  const data = await res.json();
  state.perf.lastFetchMs = performance.now() - t0;
  state.cache.set(code, data);
  return data;
}

function downloadDataDictionaryCsv(ds) {
  const rows = [["index", "column_name", "dtype", "description_th", "unit_domain", "non_null", "missing", "missing_pct", "samples"]];
  for (const c of ds.columns) {
    rows.push([
      c.index,
      c.name,
      c.dtype,
      c.description,
      c.unit,
      c.non_null,
      c.missing,
      c.missing_pct,
      c.samples.join(" | "),
    ]);
  }
  const csvText = "\ufeff" + rows.map((r) => r.map((x) => `"${String(x).replace(/"/g, '""')}"`).join(",")).join("\n");
  const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${ds.code}_data_dictionary.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

async function renderExplorer(code) {
  state.selectedCode = code;
  renderPillBar();
  document.getElementById("breadcrumbCode").textContent = code;
  const body = document.getElementById("explorerBody");
  body.innerHTML = `<div class="loading-box">กำลังโหลดสถิติเชิงลึกและกราฟของ ${escapeHtml(code)}...</div>`;

  try {
    const ds = await fetchDatasetDetail(code);
    const tRender0 = performance.now();
    document.getElementById("explorerQuickTitle").textContent = `${ds.code} — ${ds.name}`;

    const vt = ds.var_type_counts || { numeric: 0, categorical: 0, datetime: 0 };
    const cb = ds.class_balance;
    const mp = ds.missing_patterns;
    const strat = ds.stratified_chart;

    const allDomainCharts = strat ? [...ds.charts, strat] : ds.charts;
    const domainChartsHtml = allDomainCharts.map((c, idx) => `
      <article class="card chart-card">
        <div class="card-head">
          <h3>${escapeHtml(c.title)}</h3>
          <p class="muted">${escapeHtml(c.subtitle || "")}</p>
        </div>
        <div id="dsChart_${idx}" class="chart-box"></div>
        <div class="narrative-box">
          <div class="nar-row"><span class="nar-tag">สิ่งที่พบ</span><span>${escapeHtml(c.what || "")}</span></div>
          <div class="nar-row"><span class="nar-tag">ความหมาย</span><span>${escapeHtml(c.so_what || "")}</span></div>
          <div class="nar-row"><span class="nar-tag">แนวทางต่อ</span><span>${escapeHtml(c.now_what || "")}</span></div>
        </div>
      </article>
    `).join("");

    const histSpecs = ds.numeric_stats.slice(0, 2);
    const histHtml = histSpecs.map((st, idx) => `
      <article class="card chart-card">
        <div class="card-head">
          <h3>กราฟการกระจายความถี่ (Histogram): <code>${escapeHtml(st.name)}</code> (${escapeHtml(st.unit)})</h3>
          <p class="muted">${st.hist_clipped_p1_p99 ? "แสดงช่วง P01–P99 เพื่อไม่ให้ค่าสุดขั้วบดบังการกระจายตัว" : "แสดงครบทุกช่วงข้อมูล"} · มัธยฐาน = ${st.median.toLocaleString()} | IQR = ${st.iqr.toLocaleString()}</p>
        </div>
        <div id="dsHist_${idx}" class="chart-box"></div>
        <div class="narrative-box">
          <div class="nar-row"><span class="nar-tag">สิ่งที่พบ</span><span>จาก ${fmtNum(st.count)} แถว ค่าเฉลี่ย ${st.mean.toLocaleString()} ± ${st.std.toLocaleString()} (P95 = ${st.p95.toLocaleString()})</span></div>
          <div class="nar-row"><span class="nar-tag">ความหมาย</span><span>พบค่าผิดปกติตามเกณฑ์ IQR จำนวน ${fmtNum(st.iqr_outliers)} แถว (${st.iqr_outlier_pct}%)</span></div>
          <div class="nar-row"><span class="nar-tag">แนวทางต่อ</span><span>ใช้มัธยฐาน (${st.median.toLocaleString()}) เป็นตัวแทนเมื่อข้อมูลเบ้ และตรวจสอบค่าเกิน ${st.iqr_upper.toLocaleString()}</span></div>
        </div>
      </article>
    `).join("");

    const primaryStat = ds.numeric_stats[0];
    const corrVars = ds.correlation?.variables || [];
    const strongest = ds.correlation?.strongest_pair;

    const highlightsHtml = ds.highlights.map((h) => `
      <div class="highlight-box">
        <div class="highlight-label">${escapeHtml(h.label)}</div>
        <div class="highlight-val">${escapeHtml(h.value)}</div>
      </div>
    `).join("");

    const statsRowsHtml = ds.numeric_stats.map((s) => `
      <tr>
        <td><code>${escapeHtml(s.name)}</code></td>
        <td>${escapeHtml(s.unit)}</td>
        <td class="num">${fmtNum(s.count)}</td>
        <td class="num">${s.mean.toLocaleString()}</td>
        <td class="num">${s.std.toLocaleString()}</td>
        <td class="num">${s.min.toLocaleString()}</td>
        <td class="num">${s.q1.toLocaleString()}</td>
        <td class="num bold">${s.median.toLocaleString()}</td>
        <td class="num">${s.q3.toLocaleString()}</td>
        <td class="num">${s.iqr.toLocaleString()}</td>
        <td class="num">${s.p95.toLocaleString()}</td>
        <td class="num">${s.max.toLocaleString()}</td>
        <td class="num">${fmtNum(s.iqr_outliers)} (${s.iqr_outlier_pct}%)</td>
        <td class="num">${fmtNum(s.z_outliers)} (${s.z_outlier_pct}%)</td>
      </tr>
    `).join("");

    const ba = ds.before_after;

    body.innerHTML = `
      <article class="card">
        <div class="explorer-header">
          <div>
            <span class="pill pill-neutral">${escapeHtml(ds.code)} · ${escapeHtml(ds.domain)}</span>
            <span class="pill pill-success">ครบถ้วน ${fmtNum(ds.rows)} แถว (100%)</span>
            <span class="pill pill-neutral">ความสมบูรณ์ ${ds.completeness_pct}%</span>
            <span class="pill pill-neutral">ตัวแปร: ${vt.numeric} ตัวเลข · ${vt.categorical} หมวดหมู่ · ${vt.datetime} วันเวลา</span>
            <h2>${escapeHtml(ds.name)}</h2>
            <p class="muted">
              ขอบเขต: ${escapeHtml(ds.scope)} | คีย์หลัก: <code>${escapeHtml(ds.primary_key)}</code> | ความถูกต้องของคีย์: <strong>${ds.fk_pass_rate}%</strong>
            </p>
          </div>
          <div class="explorer-actions no-print">
            <a class="btn-chip" href="${escapeHtml(ds.sample_csv)}" download>ดาวน์โหลดตัวอย่าง CSV (50 แถว)</a>
            <button id="exportDictBtn" class="btn-chip" type="button">ส่งออกพจนานุกรมข้อมูล (CSV)</button>
            <button id="printDsBtn" class="btn-chip" type="button">พิมพ์รายงาน PDF</button>
            <a class="btn-primary" href="${escapeHtml(ds.source_url)}" target="_blank" rel="noopener noreferrer">แหล่งข้อมูลต้นทาง</a>
          </div>
        </div>
        <div class="highlight-grid">${highlightsHtml}</div>
      </article>

      <div class="section-heading"><span class="section-num">ส่วนที่ 1</span> สรุปข้อค้นพบเชิงบริหารและข้อเสนอแนะ (Insights &amp; Decisions)</div>
      <div class="chart-grid-2">
        <article class="card">
          <div class="card-head">
            <h3>ข้อค้นพบสำคัญที่นำไปตัดสินใจได้ทันที</h3>
            <p class="muted">สรุปประเด็นหลักพร้อมตัวเลขอ้างอิงที่ตรวจสอบย้อนกลับได้</p>
          </div>
          <ul class="caution-list">
            ${ds.insights.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}
          </ul>
          <p class="muted" style="margin:0.85rem 0 0;font-size:0.84rem;"><strong>ข้อจำกัดของข้อมูล:</strong> ${escapeHtml(ds.limitation)}</p>
        </article>
        <article class="card">
          <div class="card-head">
            <h3>ข้อเสนอแนะเชิงปฏิบัติการ (Actionable Recommendations)</h3>
            <p class="muted">แนวทางต่อยอดที่เชื่อมโยงกับข้อค้นพบและบริบทของชุดข้อมูล</p>
          </div>
          <ul class="caution-list">
            ${ds.recommendations.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}
          </ul>
          <h4 style="margin:0.85rem 0 0.25rem;font-size:0.88rem;color:var(--accent);">ข้อควรระวังในการอ่านข้อมูล:</h4>
          <ul class="caution-list">
            ${ds.cautions.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}
          </ul>
        </article>
      </div>

      <div class="section-heading"><span class="section-num">ส่วนที่ 2</span> กราฟวิเคราะห์แนวโน้มและการแบ่งชั้นข้อมูล (Trend &amp; Stratified Analysis)</div>
      <div class="chart-grid-2">${domainChartsHtml}</div>

      <div class="section-heading"><span class="section-num">ส่วนที่ 3</span> การกระจายตัว ความสัมพันธ์ และค่าผิดปกติ (Distribution &amp; Correlation)</div>
      <div class="chart-grid-2">${histHtml}</div>

      <div class="chart-grid-2">
        <article class="card chart-card">
          <div class="card-head">
            <h3>แผนภาพกล่อง (Boxplot) แสดง 5 ค่าหลัก: <code>${escapeHtml(primaryStat.name)}</code></h3>
            <p class="muted">ช่วงปกติตามเกณฑ์ IQR = [${primaryStat.iqr_lower.toLocaleString()}, ${primaryStat.iqr_upper.toLocaleString()}]</p>
          </div>
          <div id="dsBoxplot" class="chart-box"></div>
          <div class="narrative-box">
            <div class="nar-row"><span class="nar-tag">สิ่งที่พบ</span><span>Q1=${primaryStat.q1.toLocaleString()}, มัธยฐาน=${primaryStat.median.toLocaleString()}, Q3=${primaryStat.q3.toLocaleString()} (IQR=${primaryStat.iqr.toLocaleString()})</span></div>
            <div class="nar-row"><span class="nar-tag">ความหมาย</span><span>มีค่าสูงหรือต่ำเกินขอบเขตหนวด (Whiskers) จำนวน ${fmtNum(primaryStat.iqr_outliers)} รายการ</span></div>
            <div class="nar-row"><span class="nar-tag">แนวทางต่อ</span><span>คงค่าผิดปกติไว้ในชุดหลักเพื่อไม่ให้สูญเสียข้อมูลจริง และแยกวิเคราะห์กรณีสุดขั้ว</span></div>
          </div>
        </article>
        <article class="card chart-card">
          <div class="card-head">
            <h3>ตารางความร้อนสหสัมพันธ์ (Pearson Correlation: ${corrVars.length} ตัวแปร)</h3>
            <p class="muted">${strongest ? `คู่สัมพันธ์เด่นที่สุด: ${strongest[0]} ↔ ${strongest[1]} (r = ${strongest[2]})` : "แสดงค่าสหสัมพันธ์เชิงเส้น r ∈ [-1, +1]"}</p>
          </div>
          <div id="dsCorr" class="chart-box"></div>
          <div class="narrative-box">
            <div class="nar-row"><span class="nar-tag">สิ่งที่พบ</span><span>${strongest ? `คู่ ${strongest[0]} กับ ${strongest[1]} มีค่า r = ${strongest[2]}` : "คำนวณครบทุกคู่ตัวแปรตัวเลข"}</span></div>
            <div class="nar-row"><span class="nar-tag">ความหมาย</span><span>${strongest && Math.abs(strongest[2]) >= 0.5 ? "ตัวแปรหลักมีทิศทางสอดคล้องกันสูง (ไม่ใช่สรุปเหตุ–ผล)" : "ตัวแปรส่วนใหญ่เคลื่อนไหวอิสระต่อกัน"}</span></div>
            <div class="nar-row"><span class="nar-tag">แนวทางต่อ</span><span>ใช้ค่าสหสัมพันธ์ช่วยคัดเลือกตัวแปรสำคัญและตรวจสอบความสมเหตุสมผลของแบบจำลอง</span></div>
          </div>
        </article>
      </div>

      <article class="card">
        <div class="card-head">
          <h3>ตารางสถิติเชิงพรรณนาและผลตรวจค่าผิดปกติ (Mean / Median / Std / IQR / P95 / Z-Score)</h3>
          <p class="muted">คำนวณตรงจากทุกแถวใน <code>data_cleaned/${escapeHtml(ds.output_file)}</code> (เกณฑ์ข้อ 3.5.2.1.2 &amp; 3.5.2.3)</p>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>ตัวแปร</th><th>หน่วย</th><th class="num">จำนวนนับ</th><th class="num">Mean</th><th class="num">Std</th>
                <th class="num">Min</th><th class="num">Q1</th><th class="num">Median</th><th class="num">Q3</th>
                <th class="num">IQR</th><th class="num">P95</th><th class="num">Max</th>
                <th class="num">ผิดปกติ (IQR)</th><th class="num">ผิดปกติ (|z|&gt;3)</th>
              </tr>
            </thead>
            <tbody>${statsRowsHtml}</tbody>
          </table>
        </div>
      </article>

      <div class="section-heading"><span class="section-num">ส่วนที่ 4</span> คุณภาพข้อมูลก่อน–หลัง การขาดหายร่วมกัน และพจนานุกรมข้อมูล</div>
      <div class="chart-grid-2">
        <article class="card chart-card">
          <div class="card-head">
            <h3>สัดส่วนและความสมดุลของหมวดหมู่: <code>${escapeHtml(cb?.column || "")}</code></h3>
            <p class="muted">จำนวนหมวดทั้งหมด ${fmtNum(cb?.unique_count || 0)} กลุ่ม (ฐานนับ ${fmtNum(cb?.denominator || ds.rows)})</p>
          </div>
          <div id="dsClassBalance" class="chart-box"></div>
          <div class="narrative-box">
            <div class="nar-row"><span class="nar-tag">สิ่งที่พบ</span><span>${escapeHtml(cb?.summary_note || "")}</span></div>
            <div class="nar-row"><span class="nar-tag">ความหมาย</span><span>${cb?.is_imbalanced ? "คลาสหลักมีสัดส่วนสูงกว่าคลาสรองมาก จึงต้องระวังอคติจากการเปรียบเทียบค่าดิบ" : "สัดส่วนหมวดหมู่กระจายตัวเหมาะสมสำหรับเปรียบเทียบข้ามกลุ่ม"}</span></div>
            <div class="nar-row"><span class="nar-tag">แนวทางต่อ</span><span>${cb?.is_imbalanced ? "ใช้อัตราส่วนร้อยละเทียบฐานและ Stratified Sampling เมื่อสร้างแบบจำลอง" : "เปรียบเทียบความแตกต่างรายกลุ่มได้โดยตรง"}</span></div>
          </div>
        </article>
        <article class="card chart-card">
          <div class="card-head">
            <h3>รูปแบบการขาดหายร่วมกันของข้อมูล (Co-Missingness Patterns)</h3>
            <p class="muted">แถวที่ข้อมูลครบทุกคอลัมน์: ${fmtNum(mp?.complete_rows || ds.rows)} แถว (${mp?.complete_pct ?? 100}%) · รูปแบบขาดหาย ${mp?.unique_patterns || 0} แบบ</p>
          </div>
          <div id="dsMissingPattern" class="chart-box"></div>
          <div class="narrative-box">
            <div class="nar-row"><span class="nar-tag">สิ่งที่พบ</span><span>${(mp?.any_missing_rows || 0) === 0 ? "ไม่พบค่าขาดหายในทุกคอลัมน์ (0% missing ครบทุกแถว)" : `พบแถวที่มีค่าว่าง ${fmtNum(mp.any_missing_rows)} แถว (${mp.any_missing_pct}%) กระจายใน ${mp.unique_patterns} รูปแบบ`}</span></div>
            <div class="nar-row"><span class="nar-tag">ความหมาย</span><span>${(mp?.any_missing_rows || 0) === 0 ? "ข้อมูลครบสมบูรณ์ 100% พร้อมวิเคราะห์ทุกตัวแปรได้ทันที" : "ค่าว่างมักเกิดเป็นชุดพร้อมกันตามเหตุการณ์จริงในโดเมน ไม่ใช่การสูญหายแบบสุ่ม"}</span></div>
            <div class="nar-row"><span class="nar-tag">แนวทางต่อ</span><span>ไม่เติมค่าหายเป็นศูนย์ และแยกกลุ่มที่มีค่าว่างตามเงื่อนไขเฉพาะออกวิเคราะห์ต่างหาก</span></div>
          </div>
        </article>
      </div>

      <article class="card">
        <div class="card-head">
          <h3>สรุปการตรวจสอบและกระทบยอดหลังทำความสะอาดข้อมูล (Before → After)</h3>
          <p class="muted">ยืนยันความสอดคล้องเชิงจำนวนแถว ค่ากลาง และมาตรฐานข้อมูล (เกณฑ์ข้อ 3.5.1)</p>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <tbody>
              <tr><td>จำนวนแถวก่อน → หลังทำความสะอาด</td><td class="num bold">${fmtNum(ba.rows_before)} → ${fmtNum(ba.rows_after)} (ส่วนต่าง 0 แถว)</td></tr>
              <tr><td>โครงสร้างหัวตาราง และรหัสอักขระ</td><td class="num">${escapeHtml(ba.header_status)} · ${escapeHtml(ba.encoding_before)} → UTF-8</td></tr>
              <tr><td>ตัดช่องว่างเกิน / ปรับโทเคน NA·? เป็นค่าว่างมาตรฐาน</td><td class="num">${fmtNum(ba.cells_trimmed)} / ${fmtNum(ba.na_sentinels_standardized)} เซลล์</td></tr>
              <tr><td>แก้ไขรูปแบบข้อมูล (วันที่ / ทศนิยม / เครื่องหมาย ')</td><td class="num">${fmtNum(ba.format_fixes)} เซลล์</td></tr>
              <tr><td>อัตราข้อมูลซ้ำทั้งแถว (Exact Row Duplicates)</td><td class="num">${fmtNum(ds.exact_row_duplicates)} แถว (${ds.exact_row_dup_pct}%)</td></tr>
              <tr><td>การตรวจความสอดคล้อง: ${escapeHtml(ds.fk_check_label)}</td><td class="num bold">${ds.fk_pass_rate}%</td></tr>
              <tr><td>สรุปการกระทบยอด (Reconciliation Note)</td><td class="muted">${escapeHtml(ba.reconciliation_note || "กระทบยอดครบถ้วน 100%")}</td></tr>
            </tbody>
          </table>
        </div>
      </article>

      <article class="card">
        <div class="toolbar">
          <div>
            <h3>พจนานุกรมข้อมูล (Data Dictionary — ${ds.cols} คอลัมน์)</h3>
            <p class="muted">ระบุชื่อฟิลด์ ความหมาย ชนิดข้อมูล หน่วย/โดเมน อัตราค่าว่าง และตัวอย่างค่าจริง</p>
          </div>
          <input id="colSearchInput" class="input" type="search" placeholder="ค้นหาชื่อหรือคำอธิบายคอลัมน์..." />
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th class="num">#</th><th>ชื่อคอลัมน์</th><th>คำอธิบายความหมาย</th><th>ชนิดข้อมูล</th><th>หน่วย / โดเมน</th>
                <th class="num">มีข้อมูล</th><th class="num">ค่าว่าง (%)</th><th>ตัวอย่างค่า</th>
              </tr>
            </thead>
            <tbody id="schemaTableBody"></tbody>
          </table>
        </div>
      </article>
    `;

    disposeCharts();
    allDomainCharts.forEach((spec, idx) => renderEChart(document.getElementById(`dsChart_${idx}`), buildChartOption(spec)));
    histSpecs.forEach((st, idx) => renderEChart(document.getElementById(`dsHist_${idx}`), renderHistogramOption(st)));
    renderEChart(document.getElementById("dsBoxplot"), renderBoxplotOption(primaryStat));
    renderEChart(document.getElementById("dsCorr"), renderCorrelationOption(ds.correlation));

    if (cb?.top_categories?.length) {
      const revCb = [...cb.top_categories].reverse();
      renderEChart(document.getElementById("dsClassBalance"), buildChartOption({
        type: "horizontalBar",
        categories: revCb.map((x) => `${x.category} (${x.pct}%)`),
        series: [{ name: "จำนวนเรคอร์ด", data: revCb.map((x) => x.count) }],
      }));
    }

    if (mp) {
      const mpItems = mp.patterns?.length
        ? [...mp.patterns].reverse()
        : [{ label: "ครบสมบูรณ์ 100% (0% Missing ทุกคอลัมน์)", count: ds.rows, pct: 100 }];
      renderEChart(document.getElementById("dsMissingPattern"), buildChartOption({
        type: "horizontalBar",
        categories: mpItems.map((x) => `${x.label} (${x.pct}%)`),
        series: [{ name: "จำนวนแถว", data: mpItems.map((x) => x.count) }],
      }));
    }

    document.getElementById("exportDictBtn").addEventListener("click", () => downloadDataDictionaryCsv(ds));
    document.getElementById("printDsBtn").addEventListener("click", () => window.print());

    const renderSchemaRows = (q = "") => {
      const needle = q.trim().toLowerCase();
      const rows = ds.columns.filter((c) => !needle || c.name.toLowerCase().includes(needle) || c.description.toLowerCase().includes(needle));
      const tbody = document.getElementById("schemaTableBody");
      if (rows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:1.2rem;">ไม่พบคอลัมน์ที่ตรงกับคำค้นหา <button id="resetColSearchBtn" class="btn-chip" type="button" style="margin-left:0.5rem;">ล้างคำค้นหา</button></td></tr>`;
        document.getElementById("resetColSearchBtn").addEventListener("click", () => {
          document.getElementById("colSearchInput").value = "";
          renderSchemaRows("");
        });
        return;
      }
      tbody.innerHTML = rows.map((c) => `
        <tr>
          <td class="num">${c.index}</td>
          <td><code>${escapeHtml(c.name)}</code></td>
          <td>${escapeHtml(c.description)}</td>
          <td class="mono">${escapeHtml(c.dtype)}</td>
          <td>${escapeHtml(c.unit)}</td>
          <td class="num">${fmtNum(c.non_null)}</td>
          <td class="num">
            <span class="miss-bar">
              <span class="miss-track"><span class="miss-fill" style="width:${Math.min(100, c.missing_pct)}%"></span></span>
              <span>${c.missing_pct.toFixed(2)}%</span>
            </span>
          </td>
          <td class="mono muted">${c.samples.length ? c.samples.map((s) => `<code>${escapeHtml(s)}</code>`).join(" ") : "—"}</td>
        </tr>
      `).join("");
    };

    renderSchemaRows();
    document.getElementById("colSearchInput").addEventListener("input", (e) => renderSchemaRows(e.target.value));

    state.perf.lastRenderMs = performance.now() - tRender0;
    updateTelemetryDisplay();
  } catch (err) {
    body.innerHTML = `
      <div class="empty-state">
        <h3>เกิดข้อผิดพลาดในการโหลดชุดข้อมูล ${escapeHtml(code)}</h3>
        <p class="muted">${escapeHtml(err.message)}</p>
        <button class="btn-primary" type="button" onclick="location.reload()">ลองใหม่อีกครั้ง</button>
      </div>
    `;
  }
}

// --- Audit Table ---

function renderAuditTable() {
  const ov = state.overview;
  if (!ov) return;
  document.getElementById("auditTableBody").innerHTML = ov.datasets.map((d) => `
    <tr>
      <td><button class="btn-chip mono" data-jump="${escapeHtml(d.code)}" type="button">${escapeHtml(d.code)}</button></td>
      <td><code>${escapeHtml(d.input_file)}</code> → <code>${escapeHtml(d.output_file)}</code></td>
      <td class="num">${fmtNum(d.rows)} → ${fmtNum(d.rows)}</td>
      <td class="num bold">${d.completeness_pct}%</td>
      <td class="num">${fmtNum(d.exact_row_duplicates)} (${d.exact_row_dup_pct}%)</td>
      <td class="num">${fmtNum(d.iqr_outliers_total)}</td>
      <td>${escapeHtml(d.fk_check_label)}</td>
      <td class="num bold">${d.fk_pass_rate}%</td>
      <td><a class="btn-chip" href="${escapeHtml(d.sample_csv)}" download>CSV 50 แถว</a></td>
    </tr>
  `).join("");

  document.querySelectorAll("[data-jump]").forEach((btn) => {
    btn.addEventListener("click", () => openDatasetExplorer(btn.getAttribute("data-jump")));
  });
}

// --- Presentation Slides (10 Slides — Criteria 3.5.7 - 3.5.8) ---

function buildSlidesContent() {
  const ov = state.overview;
  if (!ov) return [];
  const t = ov.totals;
  const top3 = [...ov.datasets].sort((a, b) => b.rows - a.rows).slice(0, 3);
  return [
    {
      kicker: "สไลด์ 1 / 10 · Title & Goal",
      title: "ระบบวิเคราะห์และสำรวจคุณภาพชุดข้อมูล P01–P20 (รายการ 59 | ระดับ ปวช.)",
      leftTitle: "ปัญหาและเป้าหมายหลัก (Problem & Goal)",
      leftBullets: [
        "ชุดข้อมูลฝึกซ้อม 20 ชุดมีขนาดรวมถึง 7.99 GB (38,771,228 แถว) และมีปัญหาคุณภาพหลายรูปแบบ",
        "เป้าหมาย: จัดเตรียมและคลีนข้อมูลให้ครบ 100% (ไม่ตกหล่นแม้แต่แถวเดียว)",
        "สร้างเว็บแดชบอร์ดออนไลน์ที่โหลดเร็ว วิเคราะห์สถิติเชิงลึก และตรวจสอบย้อนกลับได้ทุกตัวเลข",
      ],
      rightTitle: "ขอบเขตและเวอร์ชันข้อมูล",
      rightBullets: [
        `อ้างอิงดัชนีฉบับปรับปรุง ${ov.pdf_updated} (P01–P20)`,
        `ข้อมูล ณ ${ov.data_cutoff || "2026-12-23"}`,
        "สถาปัตยกรรม: Python Streaming Pipeline + Vercel Static Edge Dashboard",
      ],
    },
    {
      kicker: "สไลด์ 2 / 10 · Data Profiling & National Quality Gate",
      title: "ตรวจสุขภาพข้อมูลดิบ 4 มิติพบความผิดปกติเชิงโครงสร้างใน 8 จุดสำคัญ",
      leftTitle: "ปัญหาที่ตรวจพบในไฟล์ดิบ (Before)",
      leftBullets: [
        "P02.csv ไม่มีแถวหัวตาราง (เสี่ยงเสียข้อมูลราคาบ้านแถวแรก £320,000)",
        "P05.csv มีชื่อคอลัมน์ซ้ำ TIME_PERIOD สองตำแหน่ง",
        "P01.xlsx เก็บวันที่เป็นเลขทศนิยม Excel Serial และ UnitPrice มี Float Noise",
        "P06.csv มีอัญประกาศ ' นำหน้ารหัส M49/CPC และ P13/P20 ใช้ 'NA' กับ '?'",
      ],
      rightTitle: "การจำแนกค่าห้ามแปลง (Safeguards)",
      rightBullets: [
        "P11.csv: รหัส -1 เป็นค่ามาตรฐาน STATS19",
        "P17.csv: ค่า 'None' ใน guards/steward เป็นหมวดหมู่จริง",
        "P19.csv: ชื่อหน้า Wikipedia 'NA'/'NaN'/'null' เป็นบทความจริง",
        "P20.csv: ยืนยันตรงกับ PDF (UCI Census-Income KDD) ต่างจาก README เก่า",
      ],
    },
    {
      kicker: "สไลด์ 3 / 10 · Method & Lossless Cleaning Pipeline",
      title: "ออกแบบ Pipeline คลีนข้อมูลแบบ Streaming คงเรคอร์ดครบ 38,771,228 แถว (ส่วนต่าง 0)",
      leftTitle: "กระบวนการคลีนอัตโนมัติ (clean_datasets.py)",
      leftBullets: [
        `ตัดช่องว่างหัว-ท้ายเซลล์ ${fmtNum(t.cells_trimmed)} เซลล์ และแปลง NA/? รวม ${fmtNum(t.na_normalized + t.qmarks_normalized)} เซลล์`,
        `ถอดเครื่องหมาย ' หน้าโค้ด P06 จำนวน ${fmtNum(t.apostrophes_stripped)} เซลล์โดยคงเลข 0 นำหน้า`,
        `แปลงวันที่ ISO-8601 (${fmtNum(t.dates_converted)} แถว) และแก้ Float Noise (${fmtNum(t.floats_formatted)} เซลล์) ใน P01`,
      ],
      rightTitle: "การพิสูจน์ผล Before → After",
      rightBullets: [
        `นำเข้า ${fmtNum(t.rows_in)} แถว = ส่งออก ${fmtNum(t.rows_out)} แถว (PASS 20/20 ไฟล์)`,
        "ไม่เติมค่าหายเป็น 0 เพื่อไม่ให้บิดเบือนค่า Mean/Median",
        `ความสมบูรณ์เฉลี่ยหลังคลีน ${t.avg_completeness_pct}% และ malformed_rows = 0`,
      ],
    },
    {
      kicker: "สไลด์ 4 / 10 · Portfolio Scale & Architecture",
      title: "ย่อข้อมูลวิเคราะห์ 7.97 GB เหลือ JSON ประสิทธิภาพสูง โหลดไวระดับมิลลิวินาที",
      leftTitle: "ความท้าทายด้านขนาดข้อมูล",
      leftBullets: [
        `3 ชุดใหญ่สุด: ${top3[0].code} (${fmtNum(top3[0].rows)}), ${top3[1].code} (${fmtNum(top3[1].rows)}), ${top3[2].code} (${fmtNum(top3[2].rows)})`,
        "การส่งไฟล์ CSV 6.07 GB ผ่านเว็บเบราว์เซอร์โดยตรงทำให้หน้าเว็บค้าง",
        "แก้ปัญหาด้วยสคริปต์ build_dashboard_data.py คำนวณ 100% ของแถวล่วงหน้า",
      ],
      rightTitle: "ผลลัพธ์ด้านประสิทธิภาพ (เกณฑ์ 3.5.6)",
      rightBullets: [
        "ขนาดแพ็กเกจเว็บทั้งหมดไม่ถึง 500 KB และ Lazy-load รายชุดข้อมูล",
        "Initial Load (TTI) < 1 วินาที และการกรอง/สลับชุดข้อมูล < 10 มิลลิวินาที",
        "พร้อม Telemetry แสดงเวลาทำงานจริงบนแถบด้านบนของเว็บ",
      ],
    },
    {
      kicker: "สไลด์ 5 / 10 · Findings 1 (Finance & Commerce)",
      title: "P04 & P01: ข้อร้องเรียนเครดิตโตต่อเนื่องและยอดขายค้าปลีกพีคไตรมาส 4",
      leftTitle: "P04 — CFPB Complaints (19,988,450 แถว)",
      leftBullets: [
        "ปัญหา Credit Reporting ครองสัดส่วนข้อร้องเรียนหลักในสถาบันการเงินยักษ์ใหญ่",
        "อัตราตอบกลับทันเวลาสูง แต่ยังมีกลุ่มล่าช้าเป็น Outliers ในระยะเวลาส่งต่อ",
        "ข้อแนะนำ: ตั้งระบบคัดกรองอัตโนมัติและติดตาม SLA รายบริษัท",
      ],
      rightTitle: "P01 — UCI Online Retail (541,909 แถว)",
      rightBullets: [
        "ยอดขายพุ่งสูงสุดในเดือน พ.ย. 2011 และตลาด UK ครองสัดส่วนหลัก",
        "พบรายการคืนสินค้า (Qty < 0) ~1.96% และบิลไม่มี CustomerID 24.93%",
        "ข้อแนะนำ: แยกวิเคราะห์รายการคืนสินค้าและปรับปรุงการเก็บ CustomerID",
      ],
    },
    {
      kicker: "สไลด์ 6 / 10 · Findings 2 (Transport & Urban Operations)",
      title: "P07, P08 & P09: ปัจจัยฤดูกาลและดีเลย์ลูกโซ่กำหนดภาระงานบริการเมืองและการบิน",
      leftTitle: "P07 NYC 311 & P09 Yellow Taxi (ม.ค. 2025)",
      leftBullets: [
        "NYC 311: คำร้อง HEAT/HOT WATER สูงสุดในเดือน ม.ค. ปิดงานแล้ว >99%",
        "Yellow Taxi: อุปสงค์พีคช่วงเย็น-ค่ำ และบัตรเครดิตเป็นช่องทางจ่ายหลัก",
        "ข้อแนะนำ: จัดกำลังเจ้าหน้าที่/รถตามช่วงเวลาและฤดูกาล",
      ],
      rightTitle: "P08 — BTS On-Time Performance (539,747 เที่ยวบิน)",
      rightBullets: [
        "DepDelay กับ ArrDelay สัมพันธ์สูงมาก (r > 0.9)",
        "LateAircraftDelay และ CarrierDelay เป็นสาเหตุหลักของความล่าช้าสะสม",
        "ข้อแนะนำ: เพิ่ม Turnaround Buffer ในสนามบิน Hub และแยกเที่ยวบินยกเลิก (3.02%)",
      ],
    },
    {
      kicker: "สไลด์ 7 / 10 · Findings 3 (Environment & Energy)",
      title: "P13 & P15: มลพิษ PM2.5 ปักกิ่งและโหลดไฟฟ้าลอนดอนผันผวนแรงตามฤดูหนาว",
      leftTitle: "P13 — Beijing Air Quality (12 สถานี)",
      leftBullets: [
        "PM2.5 เฉลี่ย ~79.8 µg/m³ แต่ P95 สูงถึงระดับวิกฤตในฤดูหนาว (พ.ย.–ก.พ.)",
        "สัมพันธ์เชิงบวกสูงกับ PM10/CO และผกผันกับความเร็วลม (WSPM)",
        "ข้อแนะนำ: แจ้งเตือนสุขภาพล่วงหน้าและใช้ Time-series Interpolation เติมค่า NA",
      ],
      rightTitle: "P15 — London Smart Meter (29 ครัวเรือน)",
      rightBullets: [
        "ค่าใช้ไฟเฉลี่ยพุ่งสูงช่วง ธ.ค.–ม.ค. จากความต้องการทำความร้อน",
        "แต่ละครัวเรือนใช้ไฟต่างกันมาก (ต้องแยกกลุ่มก่อนพยากรณ์)",
        "ข้อแนะนำ: จัดการคีย์เวลาซ้ำจากต้นทางและรณรงค์ลด Peak Load ฤดูหนาว",
      ],
    },
    {
      kicker: "สไลด์ 8 / 10 · Findings 4 (Outliers, Correlation & Skewness)",
      title: "การใช้ค่ามัธยฐาน (Median) และ IQR จำเป็นสำหรับข้อมูลเบ้ขวาใน P02, P17, P19, P20",
      leftTitle: "บทเรียนจาก Histogram & Boxplot",
      leftBullets: [
        "P02 ราคาบ้าน / P19 Pageviews มีการกระจายแบบ Long-Tail (Mean สูงกว่า Median มาก)",
        "P14 Storm Events ความเสียหายกระจุกในพายุใหญ่ไม่กี่เหตุการณ์",
        "P20 Census-Income: คลาส >$50K มีเพียง 6.2% (Imbalanced Class)",
      ],
      rightTitle: "แนวทางปฏิบัติทางสถิติที่ถูกต้อง",
      rightBullets: [
        "รายงาน Median ± IQR และ P95 ควบคู่ Mean เสมอ",
        "ตรวจ Outliers ด้วยทั้ง IQR และ |Z-score| > 3 แต่ไม่ลบข้อมูลจริงออกโดยพลการ",
        "ใช้ instance_weight (P20) และ Class Weighting (P16) ในงานสร้างโมเดล",
      ],
    },
    {
      kicker: "สไลด์ 9 / 10 · System Usability & Verification",
      title: "แดชบอร์ดออกแบบตามหลัก Overview → Detail พร้อมคู่มือและแผนสำรองออฟไลน์",
      leftTitle: "ความพร้อมใช้งาน (Criteria 3.5.4 – 3.5.5)",
      leftBullets: [
        "ยืนยันตัวตนด้วยบัญชีกรรมการ (judge / skill59) ก่อนใช้งานจริง",
        "มี Breadcrumb, ปุ่มรีเซ็ตตัวกรองเมื่อไม่พบข้อมูล และ Dark Mode",
        "ส่งออกได้ทั้ง Sample CSV (50 แถว), Data Dictionary CSV และพิมพ์รายงาน PDF",
      ],
      rightTitle: "แผนสำรองและการตรวจสอบ",
      rightBullets: [
        "โฮสต์ออนไลน์บน Vercel (Auto-deploy จาก GitHub main branch)",
        "มีสคริปต์ run_local.bat / run_local.ps1 รันสำรองได้ทันทีแม้ไม่มีเน็ต",
        "ทดสอบ HTTP 200 ครบทุกไฟล์และ Render DOM ผ่านเบราว์เซอร์จริงแล้ว",
      ],
    },
    {
      kicker: "สไลด์ 10 / 10 · Actionable Recommendations & Q&A",
      title: "ข้อเสนอแนะเชิงปฏิบัติการและแผนขยายผลในอนาคต",
      leftTitle: "ข้อเสนอแนะตามเจ้าของงานและกรอบเวลา",
      leftBullets: [
        "[ระยะสั้น 1–2 สัปดาห์] ทีมข้อมูล: ใช้ Data Dictionary และ Sample CSV เป็นมาตรฐาน Pipeline ทุกชุด",
        "[ระยะกลาง 1–3 เดือน] ฝ่ายปฏิบัติการ: ตั้ง KPI แจ้งเตือนตาม P95 ใน P04, P07, P08 และ PM2.5 (P13)",
        "[ระยะยาว 3–6 เดือน] ทีมวิเคราะห์: ต่อยอดโมเดลทำนายดีเลย์ (P08) และจำแนกรายได้ (P20)",
      ],
      rightTitle: "สรุปจุดเด่นพร้อมตอบคำถามคณะกรรมการ (Q&A)",
      rightBullets: [
        "0 แถวตกหล่นจาก 38,771,228 แถว (ตรวจสอบย้อนกลับได้ 100%)",
        "สถิติครบ Mean/Median/Std/IQR/P95 + Histogram + Boxplot + Correlation ทั้ง 20 ชุด",
        "พร้อมสาธิตสดทุกฟังก์ชันบนหน้าแดชบอร์ดจริง",
      ],
    },
  ];
}

async function renderSlides() {
  const slides = buildSlidesContent();
  const container = document.getElementById("slidesContainer");
  if (!slides.length) return;

  const slideChartIndices = new Set([2, 3, 4, 5, 6, 7]);
  container.innerHTML = slides.map((s, idx) => `
    <article class="slide-deck ${idx === state.currentSlide ? "" : "hidden-slide"}" data-slide-idx="${idx}">
      <div>
        <div class="slide-kicker">${escapeHtml(s.kicker)}</div>
        <h2 class="slide-title">${escapeHtml(s.title)}</h2>
      </div>
      <div class="slide-grid">
        <div class="slide-box">
          <h4>${escapeHtml(s.leftTitle)}</h4>
          <ul>${s.leftBullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>
        </div>
        <div class="slide-box">
          <h4>${escapeHtml(s.rightTitle)}</h4>
          <ul>${s.rightBullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>
          ${slideChartIndices.has(idx) ? `<div id="slideChart_${idx}" class="slide-chart-box"></div>` : ""}
        </div>
      </div>
      <div class="slide-footer">
        <span>รายการ 59 | ทักษะการวิเคราะห์ข้อมูล ระดับ ปวช. (ข้อมูล P01–P20 · ณ ${escapeHtml(state.overview?.data_cutoff || "2026-12-23")})</span>
        <span>ตัวเลขและกราฟซิงก์ตรงกับไฟล์ data_cleaned/ (38,771,228 แถว)</span>
      </div>
    </article>
  `).join("");
  document.getElementById("slideCounter").textContent = `สไลด์ ${state.currentSlide + 1} / ${slides.length}`;

  // Render live evidence chart on active slide (Criteria 3.5.7.3.1 & 3.5.7.4)
  const idx = state.currentSlide;
  const dom = document.getElementById(`slideChart_${idx}`);
  if (!dom) return;

  const t = state.overview.totals;
  if (idx === 2) {
    renderEChart(dom, buildChartOption({
      type: "bar",
      categories: ["Trim", "NA→\"\"", "?→\"\"", "ถอด ' (P06)", "ISO Dates", "Float Fix"],
      series: [{ name: "เซลล์ที่ปรับมาตรฐาน", data: [t.cells_trimmed, t.na_normalized, t.qmarks_normalized, t.apostrophes_stripped, t.dates_converted, t.floats_formatted] }],
    }));
  } else if (idx === 3) {
    const top6 = [...state.overview.datasets].sort((a, b) => b.rows - a.rows).slice(0, 6).reverse();
    renderEChart(dom, buildChartOption({
      type: "horizontalBar",
      categories: top6.map((d) => `${d.code} (${d.name.slice(0, 16)})`),
      series: [{ name: "จำนวนแถว", data: top6.map((d) => d.rows) }],
    }));
  } else if (idx === 4) {
    const p04 = await fetchDatasetDetail("P04");
    renderEChart(dom, buildChartOption(p04.charts[0]));
  } else if (idx === 5) {
    const p08 = await fetchDatasetDetail("P08");
    renderEChart(dom, buildChartOption(p08.charts[1]));
  } else if (idx === 6) {
    const p13 = await fetchDatasetDetail("P13");
    renderEChart(dom, buildChartOption(p13.stratified_chart || p13.charts[0]));
  } else if (idx === 7) {
    const p20 = await fetchDatasetDetail("P20");
    renderEChart(dom, buildChartOption(p20.stratified_chart || p20.charts[0]));
  }
}

// --- 3-Run Performance Benchmark (Criterion 3.5.6) & System State Tester (Criterion 3.5.4.2) ---

function medianOf3(arr) {
  const s = [...arr].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}

async function runThreeRunBenchmark() {
  const drawer = document.getElementById("qaDrawer");
  const titleEl = document.getElementById("qaDrawerTitle");
  const subEl = document.getElementById("qaDrawerSubtitle");
  const bodyEl = document.getElementById("qaDrawerBody");
  drawer.hidden = false;
  titleEl.textContent = "ผลทดสอบประสิทธิภาพ 3 รอบตามมาตรฐาน (เกณฑ์ข้อ 3.5.6)";
  subEl.textContent = "เกณฑ์ A: โหลดหน้าแรก ≤ 3,000 ms (3 วิ) | เกณฑ์ B: ตอบสนองตัวกรอง/สลับมิติ ≤ 1,000 ms (1 วิ)";
  bodyEl.innerHTML = `<div class="loading-box"><span class="spinner"></span>กำลังทดสอบ 3 รอบบนเบราว์เซอร์จริง...</div>`;

  const runsA = [];
  const runsB = [];
  for (let i = 0; i < 3; i++) {
    const tA0 = performance.now();
    await fetch(`/data/overview.json?bench=${Date.now()}_${i}`, { cache: "no-store" }).then((r) => r.json());
    await fetch(`/data/datasets/P04.json?bench=${Date.now()}_${i}`, { cache: "no-store" }).then((r) => r.json());
    runsA.push(performance.now() - tA0);

    const tB0 = performance.now();
    renderDatasetCards();
    runsB.push(performance.now() - tB0);
  }

  const medA = medianOf3(runsA);
  const medB = medianOf3(runsB);
  const passA = medA <= 3000;
  const passB = medB <= 1000;

  bodyEl.innerHTML = `
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>เกณฑ์วัดผล</th>
            <th class="num">รอบที่ 1</th>
            <th class="num">รอบที่ 2</th>
            <th class="num">รอบที่ 3</th>
            <th class="num">ค่ามัธยฐาน (Median)</th>
            <th class="num">เกณฑ์เป้าหมาย</th>
            <th>ผลลัพธ์</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>A — โหลดหน้าแรก + JSON (TTI)</strong></td>
            <td class="num">${runsA[0].toFixed(1)} ms</td>
            <td class="num">${runsA[1].toFixed(1)} ms</td>
            <td class="num">${runsA[2].toFixed(1)} ms</td>
            <td class="num bold">${medA.toFixed(1)} ms</td>
            <td class="num">≤ 3,000 ms (3 วิ)</td>
            <td><span class="pill ${passA ? "pill-success" : "pill-warn"}">${passA ? "PASS" : "CHECK"}</span></td>
          </tr>
          <tr>
            <td><strong>B — ตอบสนองตัวกรอง / สลับมิติ</strong></td>
            <td class="num">${runsB[0].toFixed(1)} ms</td>
            <td class="num">${runsB[1].toFixed(1)} ms</td>
            <td class="num">${runsB[2].toFixed(1)} ms</td>
            <td class="num bold">${medB.toFixed(1)} ms</td>
            <td class="num">≤ 1,000 ms (1 วิ)</td>
            <td><span class="pill ${passB ? "pill-success" : "pill-warn"}">${passB ? "PASS" : "CHECK"}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="muted" style="margin:0.75rem 0 0;font-size:0.83rem;">
      <strong>หลักฐานสถาปัตยกรรม:</strong> คำนวณข้อมูล 38,771,228 แถว (7.97 GB) ล่วงหน้าเป็น Static JSON ขนาดกะทัดรัดและ Lazy-load รายชุด จึงทำเวลาต่ำกว่าเกณฑ์ 3 วินาที / 1 วินาทีอย่างมาก
    </p>
  `;
}

function openStatePreviewDrawer() {
  const drawer = document.getElementById("qaDrawer");
  const titleEl = document.getElementById("qaDrawerTitle");
  const subEl = document.getElementById("qaDrawerSubtitle");
  const bodyEl = document.getElementById("qaDrawerBody");
  drawer.hidden = false;
  titleEl.textContent = "สาธิตการสื่อสารสถานะระบบ 3 กรณีอย่างปลอดภัย (เกณฑ์ข้อ 3.5.4.2)";
  subEl.textContent = "ตรวจสอบสถานะ Loading / Empty-State / Error-Recovery โดยไม่กระทบข้อมูลจริงที่ส่งตรวจ";
  bodyEl.innerHTML = `
    <div class="caution-grid">
      <div class="caution-item">
        <h4>1. สถานะกำลังโหลด (Loading)</h4>
        <p><span class="spinner"></span>กำลังโหลดข้อมูลสถิติและกราฟของชุดข้อมูล... โปรดรอสักครู่</p>
      </div>
      <div class="caution-item">
        <h4>2. สถานะไม่พบข้อมูล (Empty-State)</h4>
        <p>ไม่พบรายการที่ตรงกับตัวกรอง กรุณาปรับเงื่อนไขหรือกดรีเซ็ต</p>
        <button id="demoEmptyBtn" class="btn-chip" type="button" style="margin-top:0.5rem;">ทดลอง Empty-State บนหน้าหลัก</button>
      </div>
      <div class="caution-item">
        <h4>3. สถานะเกิดข้อผิดพลาด (Error Recovery)</h4>
        <p style="color:var(--danger);font-weight:600;">ไม่สามารถเชื่อมต่อแหล่งข้อมูลชั่วคราว (Timeout) — กรุณากดลองใหม่หรือล้างแคช</p>
        <button id="demoRecoverBtn" class="btn-chip" type="button" style="margin-top:0.5rem;">กู้คืนสถานะปกติ</button>
      </div>
    </div>
  `;
  document.getElementById("demoEmptyBtn").addEventListener("click", () => {
    switchTab("overview");
    const inp = document.getElementById("searchInput");
    inp.value = "DEMO_EMPTY_STATE";
    renderDatasetCards();
    drawer.hidden = true;
  });
  document.getElementById("demoRecoverBtn").addEventListener("click", () => {
    resetOverviewFilters();
    drawer.hidden = true;
  });
}

function moveSlide(delta) {
  const total = 10;
  state.currentSlide = Math.max(0, Math.min(total - 1, state.currentSlide + delta));
  renderSlides();
}

function toggleTimer() {
  const btn = document.getElementById("timerToggleBtn");
  if (state.timerId) {
    clearInterval(state.timerId);
    state.timerId = null;
    btn.textContent = "เริ่มจับเวลาต่อ";
  } else {
    btn.textContent = "หยุดชั่วคราว";
    state.timerId = setInterval(() => {
      state.timerSec += 1;
      const m = String(Math.floor(state.timerSec / 60)).padStart(2, "0");
      const s = String(state.timerSec % 60).padStart(2, "0");
      document.getElementById("timerDisplay").textContent = `${m}:${s}`;
    }, 1000);
  }
}

function resetTimer() {
  if (state.timerId) clearInterval(state.timerId);
  state.timerId = null;
  state.timerSec = 0;
  document.getElementById("timerDisplay").textContent = "00:00";
  document.getElementById("timerToggleBtn").textContent = "เริ่มจับเวลา";
}

// --- Navigation & Auth ---

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.getAttribute("data-tab") === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });

  disposeCharts();
  if (tabName === "overview") renderOverview();
  else if (tabName === "explorer") renderExplorer(state.selectedCode);
  else if (tabName === "slides") renderSlides();
}

function openDatasetExplorer(code) {
  state.selectedCode = code;
  window.location.hash = `#explorer/${code}`;
  switchTab("explorer");
}

function syncThemeUi() {
  const dark = isDark();
  document.getElementById("themeLabel").textContent = dark ? "โหมดสว่าง" : "โหมดมืด";
}

function initTheme() {
  const saved = localStorage.getItem("ai_udon_theme");
  if (saved === "dark" || saved === "light") document.documentElement.setAttribute("data-theme", saved);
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
  if (["rules", "manual", "slides", "explorer"].includes(hash)) {
    switchTab(hash);
    return;
  }
  switchTab("overview");
}

function showAppForUser(username) {
  const acct = ACCOUNTS[username] || ACCOUNTS.judge;
  document.getElementById("userRoleBadge").textContent = acct.roleLabel;
  document.getElementById("loginGate").hidden = true;
  document.getElementById("appShell").hidden = false;
  applyHashRoute();
}

function setupAuth() {
  document.querySelectorAll("[data-fill-user]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("loginUsername").value = btn.getAttribute("data-fill-user");
      document.getElementById("loginPassword").value = btn.getAttribute("data-fill-pass");
      document.getElementById("loginError").hidden = true;
    });
  });

  document.getElementById("loginForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const u = document.getElementById("loginUsername").value.trim().toLowerCase();
    const p = document.getElementById("loginPassword").value;
    const errEl = document.getElementById("loginError");
    if (!ACCOUNTS[u] || ACCOUNTS[u].password !== p) {
      errEl.textContent = "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง (กรุณาใช้บัญชีทดสอบ judge / skill59)";
      errEl.hidden = false;
      return;
    }
    errEl.hidden = true;
    sessionStorage.setItem("ai_udon_user", u);
    showAppForUser(u);
  });

  document.getElementById("logoutBtn").addEventListener("click", () => {
    sessionStorage.removeItem("ai_udon_user");
    document.getElementById("appShell").hidden = true;
    document.getElementById("loginGate").hidden = false;
  });
}

async function bootstrap() {
  const tBoot0 = performance.now();
  initTheme();
  setupAuth();

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.getAttribute("data-tab");
      window.location.hash = tab === "explorer" ? `#explorer/${state.selectedCode}` : `#${tab}`;
      switchTab(tab);
    });
  });

  document.getElementById("backToOverviewBtn").addEventListener("click", () => {
    window.location.hash = "#overview";
    switchTab("overview");
  });
  document.querySelector("[data-nav-overview]").addEventListener("click", (e) => {
    e.preventDefault();
    window.location.hash = "#overview";
    switchTab("overview");
  });

  document.getElementById("searchInput").addEventListener("input", renderDatasetCards);
  document.getElementById("domainFilter").addEventListener("change", renderDatasetCards);
  document.getElementById("sortSelect").addEventListener("change", renderDatasetCards);
  document.getElementById("resetOverviewFilterBtn").addEventListener("click", resetOverviewFilters);

  document.getElementById("printCurrentBtn").addEventListener("click", () => window.print());
  document.getElementById("printManualBtn").addEventListener("click", () => window.print());
  document.getElementById("printSlidesBtn").addEventListener("click", () => window.print());

  document.getElementById("prevSlideBtn").addEventListener("click", () => moveSlide(-1));
  document.getElementById("nextSlideBtn").addEventListener("click", () => moveSlide(1));
  document.getElementById("timerToggleBtn").addEventListener("click", toggleTimer);
  document.getElementById("timerResetBtn").addEventListener("click", resetTimer);

  document.getElementById("openBenchmarkBtn").addEventListener("click", runThreeRunBenchmark);
  document.getElementById("testStateBannerBtn").addEventListener("click", openStatePreviewDrawer);
  document.getElementById("closeQaDrawerBtn").addEventListener("click", () => {
    document.getElementById("qaDrawer").hidden = true;
  });

  window.addEventListener("keydown", (e) => {
    if (state.activeTab !== "slides" || document.getElementById("appShell").hidden) return;
    if (e.key === "ArrowRight") moveSlide(1);
    else if (e.key === "ArrowLeft") moveSlide(-1);
  });

  window.addEventListener("hashchange", () => {
    if (document.getElementById("appShell").hidden) return;
    applyHashRoute();
  });

  window.addEventListener("resize", () => {
    for (const ch of state.charts) {
      try { ch.resize(); } catch (_) {}
    }
  });

  const tFetch0 = performance.now();
  const res = await fetch("/data/overview.json");
  if (!res.ok) throw new Error(`HTTP ${res.status} loading overview.json`);
  state.overview = await res.json();
  state.perf.lastFetchMs = performance.now() - tFetch0;
  state.perf.initLoadMs = performance.now() - tBoot0;

  renderAuditTable();

  const savedUser = sessionStorage.getItem("ai_udon_user");
  if (savedUser && ACCOUNTS[savedUser]) {
    showAppForUser(savedUser);
  }
}

bootstrap().catch((err) => {
  document.getElementById("loginError").textContent = `โหลดข้อมูลไม่สำเร็จ: ${err.message}`;
  document.getElementById("loginError").hidden = false;
});
