const REFRESH_MS = 60 * 60 * 1000;

const ICONS = {
  warn: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 3.5L2.8 19.5h18.4L12 3.5Z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/><path d="M12 9.5v4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16.8" r="1" fill="currentColor"/></svg>`,
  home: `<svg viewBox="0 0 24 24" fill="none"><path d="M3.5 10.8L12 4l8.5 6.8" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 9.5v9a1.5 1.5 0 0 0 1.5 1.5h9A1.5 1.5 0 0 0 18 18.5v-9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  trendDown: `<svg viewBox="0 0 24 24" fill="none"><path d="M3.5 7.5l6 6 4-4 7 7" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><path d="M15.5 16.5h5v-5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  chart: `<svg viewBox="0 0 24 24" fill="none"><path d="M4 20h16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><rect x="6" y="12" width="3" height="8" rx="1" stroke="currentColor" stroke-width="1.8"/><rect x="10.5" y="7" width="3" height="13" rx="1" stroke="currentColor" stroke-width="1.8"/><rect x="15" y="10" width="3" height="10" rx="1" stroke="currentColor" stroke-width="1.8"/></svg>`,
  wallet: `<svg viewBox="0 0 24 24" fill="none"><rect x="3" y="6" width="18" height="13" rx="2.5" stroke="currentColor" stroke-width="1.9"/><path d="M3 10h18" stroke="currentColor" stroke-width="1.7"/><circle cx="16.5" cy="14.5" r="1.2" fill="currentColor"/></svg>`,
  globe: `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M3.5 12h17M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18" stroke="currentColor" stroke-width="1.6"/></svg>`,
  compass: `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M15.6 8.4l-2.2 5.4-5.4 2.2 2.2-5.4 5.4-2.2Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>`,
  sparkle: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 3l2.2 6.3L20.5 12l-6.3 2.2L12 20.5l-2.2-6.3L3.5 12l6.3-2.7L12 3Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>`,
  phone: `<svg viewBox="0 0 24 24" fill="none"><path d="M6.5 4.5h3l1.4 4-1.8 1.5a12.5 12.5 0 0 0 4.9 4.9l1.5-1.8 4 1.4v3a1.8 1.8 0 0 1-2 1.8A14.5 14.5 0 0 1 4.7 6.5a1.8 1.8 0 0 1 1.8-2Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>`,
  layers: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 4L3.5 8.5 12 13l8.5-4.5L12 4Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M3.5 12.5L12 17l8.5-4.5M3.5 16.5L12 21l8.5-4.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
};

const TONE_PALETTE = {
  ok: { stroke: "#0f766e", fillTop: "#14b8a6", text: "#0f766e" },
  warn: { stroke: "#d97706", fillTop: "#f59e0b", text: "#b45309" },
  danger: { stroke: "#dc2626", fillTop: "#ef4444", text: "#b91c1c" },
  neutral: { stroke: "#78716c", fillTop: "#a8a29e", text: "#57534e" },
};

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function tokenQuery() {
  const token = new URLSearchParams(location.search).get("token");
  return token ? `?token=${encodeURIComponent(token)}` : "";
}

function money(n) {
  return `¥${Number(n || 0).toFixed(2)}`;
}

function shortDate(iso) {
  if (!iso || iso.length < 10) return iso || "--";
  return iso.slice(5);
}

function addDaysIso(baseIso, offsetDays) {
  if (!baseIso || baseIso.length < 10) return "";
  const [y, m, d] = baseIso.slice(0, 10).split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + offsetDays));
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${mm}-${dd}`;
}

function beijingDateIso(unixSec) {
  if (!unixSec) return "";
  const parts = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone: "Asia/Shanghai",
  }).format(new Date(unixSec * 1000));
  return parts;
}

function shortTime(unixSec) {
  if (!unixSec) return "";
  return new Date(unixSec * 1000).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Asia/Shanghai",
  });
}

function toneForDays(remainDays) {
  if (remainDays == null) return "neutral";
  if (remainDays <= 3) return "danger";
  if (remainDays <= 7) return "warn";
  return "ok";
}

function formatDays(remainDays) {
  if (remainDays == null) return "--";
  return remainDays >= 20 ? `${Math.round(remainDays)} 天` : `${remainDays.toFixed(1)} 天`;
}

function renderSync(powerFetch, unicomFetch) {
  const specs = [
    { label: "电量", info: powerFetch },
    { label: "联通", info: unicomFetch },
  ];
  const errors = [];

  document.getElementById("sync-strip").innerHTML = specs
    .map(({ label, info }) => {
      let tone = "ok";
      let timeText = "";
      if (!info) {
        tone = "warn";
        errors.push({ tone: "warn", text: `${label}待采集` });
      } else if (info.status === "error") {
        tone = "danger";
        errors.push({ tone: "danger", text: `${label}：${info.error_message || "读取异常"}` });
      } else if (info.stale) {
        tone = "warn";
        timeText = shortTime(info.time);
        errors.push({ tone: "warn", text: `${label}超 26 小时未更新` });
      } else if (info.status !== "success") {
        tone = info.status === "partial" ? "warn" : "danger";
        timeText = shortTime(info.time);
        errors.push({ tone, text: `${label}：${info.error_message || info.error_code || "采集异常"}` });
      } else {
        timeText = shortTime(info.time);
      }
      return `
        <span class="sync-chip ${tone}">
          <span class="sync-dot" aria-hidden="true"></span>
          <span>${esc(label)}</span>
          ${timeText ? `<span class="sync-time tabular">${esc(timeText)}</span>` : ""}
        </span>
      `;
    })
    .join("");

  const errBox = document.getElementById("error-strip");
  if (!errors.length) {
    errBox.hidden = true;
    errBox.innerHTML = "";
  } else {
    errBox.hidden = false;
    errBox.innerHTML = errors
      .map((e) => `<span class="error-pill ${e.tone}">${ICONS.warn}<span>${esc(e.text)}</span></span>`)
      .join("");
  }
}

/**
 * SVG Burndown chart: projects current value down to 0 until exhaustion date.
 */
function buildBurndownChart({
  chartId,
  startValue,
  remainDays,
  startIso,
  exhaustIso,
  unitPrefix = "",
  unitSuffix = "",
  tone = "ok",
  compact = false,
}) {
  const width = compact ? 340 : 460;
  const height = 156;
  const padTop = 26;
  const padBottom = 26;
  const padLeft = 48;
  const padRight = 32;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const y0 = padTop;
  const yMid = padTop + plotH / 2;
  const yEnd = padTop + plotH;
  const x0 = padLeft;
  const xEnd = padLeft + plotW;
  const palette = TONE_PALETTE[tone] || TONE_PALETTE.ok;

  const val = Math.max(0, Number(startValue || 0));
  const fmtVal = (v) => {
    const num = v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v.toFixed(2);
    return `${unitPrefix}${num}${unitSuffix}`;
  };

  if (remainDays == null || remainDays <= 0 || val <= 0) {
    return `
      <svg class="svg-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="耗尽预测图">
        <line class="axis-line" x1="${x0}" y1="${yEnd}" x2="${xEnd}" y2="${yEnd}" />
        <line class="burndown-line" x1="${x0}" y1="${yMid}" x2="${xEnd}" y2="${yMid}" stroke="${palette.stroke}" stroke-dasharray="6 5" />
        <text class="axis-tick tabular" x="${x0 - 8}" y="${yMid + 4}" text-anchor="end">${esc(fmtVal(val))}</text>
        <text class="axis-tick tabular" x="${x0 - 8}" y="${yEnd + 3}" text-anchor="end">${esc(unitPrefix)}0</text>
        <text class="axis-tick" x="${(x0 + xEnd) / 2}" y="${yMid - 10}" text-anchor="middle">暂无消耗速率</text>
      </svg>
    `;
  }

  const startLabel = startIso ? shortDate(startIso) : "今";
  const endLabel = exhaustIso ? shortDate(exhaustIso) : `+${Math.round(remainDays)}d`;
  const midDays = Math.max(1, Math.round(remainDays / 2));
  const midLabel = startIso ? addDaysIso(startIso, midDays) : "";
  const xMid = (x0 + xEnd) / 2;

  // Step dots along the burndown line (max 6 intermediate markers)
  const stepCount = Math.min(6, Math.max(2, Math.floor(remainDays)));
  let markers = "";
  for (let i = 1; i < stepCount; i += 1) {
    const ratio = i / stepCount;
    const mx = x0 + plotW * ratio;
    const my = y0 + plotH * ratio;
    markers += `<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="2.3" fill="${palette.stroke}" opacity="0.45" />`;
  }

  return `
    <svg class="svg-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="预估消耗至耗尽图">
      <defs>
        <linearGradient id="burnGrad-${chartId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${palette.fillTop}" stop-opacity="0.28" />
          <stop offset="100%" stop-color="${palette.fillTop}" stop-opacity="0.02" />
        </linearGradient>
      </defs>

      <line class="grid-line" x1="${x0}" y1="${y0}" x2="${xEnd}" y2="${y0}" />
      <line class="grid-line" x1="${x0}" y1="${yMid}" x2="${xEnd}" y2="${yMid}" stroke-dasharray="3 3" />
      <line class="axis-line" x1="${x0}" y1="${yEnd}" x2="${xEnd}" y2="${yEnd}" />

      <text class="axis-tick tabular" x="${x0 - 8}" y="${y0 + 4}" text-anchor="end">${esc(fmtVal(val))}</text>
      <text class="axis-tick tabular" x="${x0 - 8}" y="${yMid + 4}" text-anchor="end">${esc(fmtVal(val / 2))}</text>
      <text class="axis-tick tabular" x="${x0 - 8}" y="${yEnd + 3}" text-anchor="end">${esc(unitPrefix)}0</text>

      <polygon points="${x0},${y0} ${xEnd},${yEnd} ${x0},${yEnd}" fill="url(#burnGrad-${chartId})" />
      <line class="burndown-line" x1="${x0}" y1="${y0}" x2="${xEnd}" y2="${yEnd}" stroke="${palette.stroke}" />
      ${markers}

      <circle cx="${x0}" cy="${y0}" r="4.5" fill="#ffffff" stroke="${palette.stroke}" stroke-width="2.5" />
      <circle cx="${xEnd}" cy="${yEnd}" r="7" fill="${palette.stroke}" opacity="0.16" />
      <circle cx="${xEnd}" cy="${yEnd}" r="3.8" fill="${palette.stroke}" />

      <line x1="${xEnd}" y1="${yEnd - 20}" x2="${xEnd}" y2="${yEnd - 7}" stroke="${palette.stroke}" stroke-width="1.2" stroke-dasharray="2 2" opacity="0.55" />
      <text class="burndown-val tabular" x="${xEnd}" y="${yEnd - 25}" text-anchor="end" fill="${palette.text}">
        耗尽 ${esc(endLabel)}
      </text>

      <text class="axis-tick tabular" x="${x0}" y="${height - 7}" text-anchor="start">${esc(startLabel)}</text>
      ${midLabel && remainDays >= 3 ? `<text class="axis-tick tabular" x="${xMid.toFixed(1)}" y="${height - 7}" text-anchor="middle">${esc(midLabel)}</text>` : ""}
      <text class="axis-tick-end tabular" x="${xEnd}" y="${height - 7}" text-anchor="end" fill="${palette.text}">${esc(endLabel)}</text>
    </svg>
  `;
}

/**
 * Daily usage bar chart (defaults to 30 days) with dashed average line,
 * peak value label, sparse date ticks, and per-day hover readout.
 */
function buildUsageBars({ days, avgKwh, windowDays = 30 }) {
  const width = 460;
  const height = 168;
  const padTop = 34;
  const padBottom = 26;
  const padLeft = 4;
  const padRight = 4;
  const plotH = height - padTop - padBottom;
  const plotW = width - padLeft - padRight;
  const baseY = padTop + plotH;
  const avg = Number(avgKwh || 0);
  const spanDays = (days && days.length) || windowDays;
  const defaultReadout = avg > 0 ? `日均 ${avg.toFixed(1)}` : "";

  const header = `
    <text class="tl-region" x="${padLeft}" y="14">近 ${spanDays} 日用电 · kWh</text>
    <text class="tl-avg-label tabular" x="${width - padRight}" y="14" text-anchor="end" data-default="${esc(defaultReadout)}">${esc(defaultReadout)}</text>
  `;

  if (!days || !days.length) {
    return `
      <svg class="timeline-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="近 ${spanDays} 日用电">
        ${header}
        <line class="axis-line" x1="${padLeft}" y1="${baseY}" x2="${width - padRight}" y2="${baseY}" />
        <text class="axis-tick" x="${width / 2}" y="${baseY - plotH / 2}" text-anchor="middle">暂无用电数据</text>
      </svg>
    `;
  }

  const values = days.map((d) => Number(d.kwh || 0));
  const peakVal = Math.max(...values);
  const peakIdx = peakVal > 0 ? values.lastIndexOf(peakVal) : -1;
  const maxVal = Math.max(peakVal, avg, 1) * 1.18;
  const slotW = plotW / days.length;
  const dense = days.length > 10;
  const barW = dense ? Math.max(4, Math.min(14, slotW * 0.64)) : Math.min(30, slotW * 0.5);
  const barRx = dense ? 2.5 : 5;

  const tickSet = new Set();
  if (dense) {
    const last = days.length - 1;
    for (const frac of [0, 0.25, 0.5, 0.75, 1]) {
      tickSet.add(Math.round(last * frac));
    }
  } else {
    for (let i = 0; i < days.length; i += 1) tickSet.add(i);
  }

  const fmtTick = (iso) => {
    const m = Number((iso || "").slice(5, 7));
    const d = Number((iso || "").slice(8, 10));
    return m && d ? `${m}/${d}` : shortDate(iso);
  };

  let prevMonth = "";
  const bars = days
    .map((day, idx) => {
      const val = values[idx];
      const isZero = val <= 0;
      const isPeak = idx === peakIdx;
      const barH = isZero ? 2 : Math.max(3, (val / maxVal) * plotH);
      const slotX = padLeft + slotW * idx;
      const cx = slotX + slotW / 2;
      const y = baseY - barH;

      let tickSvg = "";
      if (tickSet.has(idx)) {
        let label;
        if (dense) {
          label = fmtTick(day.date);
        } else {
          const month = (day.date || "").slice(5, 7);
          const dayNum = String(Number((day.date || "").slice(8, 10)) || "");
          label = month && month !== prevMonth ? `${Number(month)}/${dayNum}` : dayNum;
          prevMonth = month;
        }
        const anchor = dense && idx === 0 ? "start" : dense && idx === days.length - 1 ? "end" : "middle";
        const tx = dense && idx === 0 ? padLeft : dense && idx === days.length - 1 ? width - padRight : cx;
        tickSvg = `<text class="axis-tick tabular" x="${tx.toFixed(1)}" y="${height - 8}" text-anchor="${anchor}">${esc(label)}</text>`;
      }

      let valSvg = "";
      if (!dense) {
        valSvg = `<text class="tl-bar-val tabular" x="${cx.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle">${isZero ? "0" : val.toFixed(1)}</text>`;
      } else if (isPeak) {
        const anchor = idx <= 1 ? "start" : idx >= days.length - 2 ? "end" : "middle";
        const vx = idx <= 1 ? padLeft : idx >= days.length - 2 ? width - padRight : cx;
        valSvg = `<text class="tl-bar-val is-peak tabular" x="${vx.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="${anchor}">${val.toFixed(1)}</text>`;
      }

      const barClass = isZero ? "tl-bar is-zero" : isPeak && dense ? "tl-bar is-peak" : "tl-bar";
      return `
        <g class="bar-group" data-date="${esc(fmtTick(day.date))}" data-kwh="${val.toFixed(1)}">
          <title>${esc(day.date)}：${val.toFixed(2)} kWh</title>
          <rect class="tl-hit" x="${slotX.toFixed(1)}" y="${padTop - 8}" width="${slotW.toFixed(1)}" height="${plotH + 8}" fill="transparent" />
          <rect class="${barClass}" x="${(cx - barW / 2).toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="${isZero ? 1 : barRx}" />
          ${valSvg}
          ${tickSvg}
        </g>
      `;
    })
    .join("");

  const avgLine =
    avg > 0
      ? `<line class="avg-line" x1="${padLeft}" y1="${(baseY - (avg / maxVal) * plotH).toFixed(1)}" x2="${width - padRight}" y2="${(baseY - (avg / maxVal) * plotH).toFixed(1)}" />`
      : "";

  return `
    <svg class="timeline-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="近 ${spanDays} 日用电">
      ${header}
      <line class="axis-line" x1="${padLeft}" y1="${baseY}" x2="${width - padRight}" y2="${baseY}" />
      ${avgLine}
      ${bars}
    </svg>
  `;
}

function bindChartHover(container) {
  container.querySelectorAll(".timeline-chart").forEach((svg) => {
    const readout = svg.querySelector(".tl-avg-label");
    if (!readout) return;
    const def = readout.dataset.default || "";
    svg.addEventListener("pointerover", (ev) => {
      const g = ev.target.closest(".bar-group");
      if (!g) return;
      readout.textContent = `${g.dataset.date} · ${g.dataset.kwh} kWh`;
      readout.classList.add("is-active");
    });
    svg.addEventListener("pointerleave", () => {
      readout.textContent = def;
      readout.classList.remove("is-active");
    });
  });
}

function powerTone(remainDays) {
  if (remainDays == null) return "neutral";
  if (remainDays <= 5) return "danger";
  if (remainDays <= 14) return "warn";
  return "ok";
}

function renderPower(power) {
  const households = power?.households || [];
  const grid = document.getElementById("households-grid");

  if (!households.length) {
    grid.innerHTML = `<div class="empty-card">暂无电费数据</div>`;
    return;
  }

  grid.innerHTML = households
    .map((h) => {
      const forecast = h.forecast || {};
      const balance = Number(h.balance_yuan || 0);
      const remain = forecast.remain_days;
      const exhausted = balance <= 0;
      const tone = exhausted ? "danger" : powerTone(remain);
      const title = h.cons_no_tail ? `户号 ${h.cons_no_tail}` : h.household_name || "电表";
      const avgKwh = Number(forecast.avg_kwh || 0);
      const dailyCost = Number(forecast.daily_cost || 0);
      let daysHtml;
      if (exhausted) {
        daysHtml = `<span class="stat-big">已用尽</span>`;
      } else if (remain != null) {
        daysHtml = `<span class="stat-big tabular">${esc(formatDays(remain).replace(" 天", ""))}</span><span class="stat-unit">天</span>`;
      } else {
        daysHtml = `<span class="stat-big muted">--</span>`;
      }

      return `
        <article class="household-card power-card ${tone}">
          <div class="power-card-top">
            <span class="meter-tag tabular">${ICONS.home}<span>${esc(title)}</span></span>
            ${dailyCost > 0 ? `<span class="power-meta tabular">约 ${esc(money(dailyCost))}/天</span>` : ""}
          </div>

          <div class="power-stats">
            <div class="stat stat-days">
              <span class="stat-label">还可用</span>
              <span class="stat-value">${daysHtml}</span>
            </div>
            <div class="stat stat-balance">
              <span class="stat-label">余额</span>
              <span class="stat-value"><span class="stat-big tabular">${esc(money(balance))}</span></span>
            </div>
          </div>

          ${buildUsageBars({
            days: forecast.days || [],
            avgKwh,
            windowDays: forecast.window_days || 30,
          })}
        </article>
      `;
    })
    .join("");
  bindChartHover(grid);
}

function buildBalanceDonut(balanceVal, realFeeVal) {
  const radius = 50;
  const circ = 2 * Math.PI * radius;
  const total = Math.max(balanceVal + realFeeVal, 1);
  const ratio = balanceVal > 0 ? Math.max(0.03, Math.min(1, balanceVal / total)) : 0;
  const dash = circ * ratio;
  const color = balanceVal < 30 ? "#dc2626" : balanceVal < 80 ? "#d97706" : "#2563eb";

  return `
    <div class="donut-wrap">
      <svg class="donut-svg" viewBox="0 0 132 132" role="img" aria-label="话费余额 ${money(balanceVal)}">
        <circle class="donut-track" cx="66" cy="66" r="${radius}" />
        <circle
          class="donut-arc"
          cx="66"
          cy="66"
          r="${radius}"
          stroke="${color}"
          stroke-dasharray="${dash.toFixed(1)} ${circ.toFixed(1)}"
          transform="rotate(-90 66 66)"
        />
        <text class="donut-center-val tabular" x="66" y="61" text-anchor="middle" dominant-baseline="central">${money(balanceVal)}</text>
        <text class="donut-center-lbl" x="66" y="83" text-anchor="middle">可用余额</text>
      </svg>
      <div class="donut-legend tabular">
        <span><span class="swatch" style="background:${color}"></span>余 ${money(balanceVal)}</span>
        <span><span class="swatch" style="background:#d6d3cd"></span>用 ${money(realFeeVal)}</span>
      </div>
    </div>
  `;
}

function renderUnicom(unicom, generatedAt) {
  const board = document.getElementById("unicom-board");
  const phoneEl = document.getElementById("unicom-phone");

  if (!unicom || !unicom.has_data) {
    phoneEl.textContent = "";
    board.innerHTML = `<div class="empty-card">暂无联通数据</div>`;
    return;
  }

  phoneEl.textContent = unicom.phone_mask || "";
  const forecast = unicom.forecast || {};
  const remainDays = forecast.remain_days;
  const remainGb = Number(unicom.general_remain_gb || 0);
  const flowTone = remainDays != null && remainDays <= 3 ? "danger" : remainGb < 10 || (remainDays != null && remainDays <= 7) ? "warn" : toneForDays(remainDays);
  const startIso = beijingDateIso(generatedAt);

  const packs = unicom.packs || [];
  const barItems = packs.map((pack) => {
    const kind = pack.flow_type === "exclusive" ? "exclusive" : pack.flow_type === "other" ? "other" : "general";
    const icon = kind === "exclusive" ? ICONS.compass : kind === "other" ? ICONS.sparkle : ICONS.globe;
    const iconColor = kind === "exclusive" ? "var(--unicom-cyan)" : kind === "other" ? "var(--ok)" : "var(--unicom)";
    const isUnlimited = Boolean(pack.unlimited);
    const usedPct = isUnlimited
      ? 0
      : pack.used_percent > 0
        ? Math.min(100, pack.used_percent)
        : pack.total_mb > 0
          ? Math.min(100, (pack.used_mb / pack.total_mb) * 100)
          : 0;
    const remainPct = isUnlimited ? 100 : Math.max(0, 100 - usedPct);
    const widthPct = isUnlimited ? 100 : remainPct > 0 ? Math.max(4, remainPct) : 0;
    const barColor = isUnlimited
      ? "teal"
      : remainPct <= 15
        ? "danger"
        : remainPct <= 35
          ? "amber"
          : kind === "exclusive"
            ? "cyan"
            : "blue";
    const label = kind === "exclusive" ? "定向流量" : kind === "other" ? (pack.pack_item || "免流") : "通用流量";
    const valText = isUnlimited ? "免流" : `${(Number(pack.remain_mb || 0) / 1024).toFixed(2)} GB`;
    const pctText = isUnlimited ? "" : `余 ${Math.round(remainPct)}%`;

    return { label, icon, iconColor, valText, pctText, widthPct, barColor };
  });

  const voiceRemain = Number(unicom.voice_remain_min || 0);
  const voiceUsed = Number(unicom.voice_used_min || 0);
  const voiceTotal = Math.max(voiceRemain + voiceUsed, 1);
  const voiceRemainPct = Math.max(0, Math.min(100, (voiceRemain / voiceTotal) * 100));
  barItems.push({
    label: "语音",
    icon: ICONS.phone,
    iconColor: "var(--ok)",
    valText: `${voiceRemain.toFixed(0)} 分`,
    pctText: `余 ${Math.round(voiceRemainPct)}%`,
    widthPct: voiceRemainPct,
    barColor: "teal",
  });

  const barsHtml = barItems
    .map(
      (item) => `
      <div class="hbar-item">
        <div class="hbar-top">
          <span class="hbar-name" style="color:${item.iconColor}">${item.icon}<span style="color:var(--text)">${esc(item.label)}</span></span>
          <span class="hbar-val tabular">${esc(item.valText)}${item.pctText ? `<span class="hbar-pct">${esc(item.pctText)}</span>` : ""}</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill ${item.barColor}" style="width:${item.widthPct.toFixed(1)}%"></div>
        </div>
      </div>
    `,
    )
    .join("");

  board.innerHTML = `
    <article class="unicom-card">
      <div class="unicom-grid">
        <div class="chart-panel">
          <div class="chart-head">
            <span class="chart-label blue">${ICONS.wallet}<span>话费</span></span>
          </div>
          ${buildBalanceDonut(Number(unicom.balance_yuan || 0), Number(unicom.real_fee_yuan || 0))}
        </div>

        <div class="chart-panel">
          <div class="chart-head">
            <span class="chart-label blue">${ICONS.trendDown}<span>通用流量耗尽预测</span></span>
            <span class="chart-pill tabular ${flowTone}">${remainGb.toFixed(2)} GB · ${esc(formatDays(remainDays))}</span>
          </div>
          ${buildBurndownChart({
            chartId: "unicom-flow",
            startValue: remainGb,
            remainDays,
            startIso,
            exhaustIso: forecast.exhaust_date || "",
            unitSuffix: "G",
            tone: flowTone,
            compact: true,
          })}
        </div>

        <div class="chart-panel">
          <div class="chart-head">
            <span class="chart-label blue">${ICONS.layers}<span>余量</span></span>
          </div>
          <div class="bars-list">${barsHtml}</div>
        </div>
      </div>
    </article>
  `;
}

function renderPanel(panel) {
  renderSync(panel.power?.fetch, panel.unicom?.fetch);
  renderPower(panel.power);
  renderUnicom(panel.unicom, panel.generated_at);
}

async function loadPanel() {
  try {
    const resp = await fetch(`/api/panel${tokenQuery()}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    renderPanel(await resp.json());
  } catch (err) {
    const errBox = document.getElementById("error-strip");
    errBox.hidden = false;
    errBox.innerHTML = `<span class="error-pill">${ICONS.warn}<span>加载失败（${esc(err.message)}）</span></span>`;
  }
}

loadPanel();
setInterval(loadPanel, REFRESH_MS);
