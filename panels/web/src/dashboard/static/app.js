const REFRESH_MS = 60 * 60 * 1000;

const ICONS = {
  warn: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 3.5L2.8 19.5h18.4L12 3.5Z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/><path d="M12 9.5v4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16.8" r="1" fill="currentColor"/></svg>`,
  home: `<svg viewBox="0 0 24 24" fill="none"><path d="M3.5 10.8L12 4l8.5 6.8" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 9.5v9a1.5 1.5 0 0 0 1.5 1.5h9A1.5 1.5 0 0 0 18 18.5v-9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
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

function cnMonthDay(isoDateTime, withTime = false) {
  if (!isoDateTime || isoDateTime.length < 10) return "";
  const m = Number(isoDateTime.slice(5, 7));
  const d = Number(isoDateTime.slice(8, 10));
  if (!m || !d) return isoDateTime;
  if (withTime && isoDateTime.length >= 16) {
    return `${m}月${d}日 ${isoDateTime.slice(11, 16)}`;
  }
  return `${m}月${d}日`;
}

function buildPaceGauge(remainPct, idealRemainPct) {
  const size = 46;
  const cx = size / 2;
  const cy = size / 2;
  const r = 18;
  const circ = 2 * Math.PI * r;
  const pct = remainPct == null ? 0 : Math.max(0, Math.min(100, Number(remainPct)));
  const dash = circ * (pct / 100);
  const strokeColor = pct <= 0 ? "var(--danger)" : "var(--unicom)";

  // Radial tick marking where remaining % would sit on the ideal diagonal right now.
  let tickSvg = "";
  if (idealRemainPct != null) {
    const ideal = Math.max(0, Math.min(100, Number(idealRemainPct)));
    const rad = ((ideal / 100) * 360 - 90) * (Math.PI / 180);
    const x1 = cx + (r - 4.2) * Math.cos(rad);
    const y1 = cy + (r - 4.2) * Math.sin(rad);
    const x2 = cx + (r + 4.2) * Math.cos(rad);
    const y2 = cy + (r + 4.2) * Math.sin(rad);
    tickSvg = `<line class="pace-ring-tick" x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" />`;
  }

  return `
    <svg class="pace-gauge" viewBox="0 0 ${size} ${size}" aria-hidden="true">
      <circle class="pace-ring-track" cx="${cx}" cy="${cy}" r="${r}" />
      ${
        pct > 0
          ? `<circle
              class="pace-ring-arc"
              cx="${cx}"
              cy="${cy}"
              r="${r}"
              stroke="${strokeColor}"
              stroke-dasharray="${dash.toFixed(1)} ${circ.toFixed(1)}"
              transform="rotate(-90 ${cx} ${cy})"
            />`
          : ""
      }
      ${tickSvg}
    </svg>
  `;
}

/**
 * Monthly ideal-vs-actual consumption curve:
 * - Dashed diagonal: ideal linear pace from 100% at month start to 0% at reset.
 * - Solid blue curve: actual remaining % snapshots through the month.
 * - Shaded band between them: warm sand when burning faster than ideal, cool blue when slower.
 */
function buildMonthlyPaceChart(cycle) {
  const width = 760;
  const height = 100;
  const padX = 2;
  const padY = 6;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const xOf = (p) => padX + Math.max(0, Math.min(1, p)) * plotW;
  const yOf = (pct) => padY + (1 - Math.max(0, Math.min(100, pct)) / 100) * plotH;
  const idealAt = (p) => 100 * (1 - p);

  const rawPoints = Array.isArray(cycle?.points) ? cycle.points : [];
  const startLabel = cnMonthDay(cycle?.month_start || "");
  const resetLabel = cnMonthDay(cycle?.reset_at || "");

  let areaSvg = "";
  let lineSvg = "";

  if (rawPoints.length >= 2) {
    const areas = [];
    for (let i = 0; i < rawPoints.length - 1; i += 1) {
      const a = rawPoints[i];
      const b = rawPoints[i + 1];
      const p0 = Number(a.progress || 0);
      const r0 = Number(a.remain_pct ?? 100);
      const p1 = Number(b.progress || 0);
      const r1 = Number(b.remain_pct ?? 100);
      const i0 = idealAt(p0);
      const i1 = idealAt(p1);
      const d0 = r0 - i0;
      const d1 = r1 - i1;

      const emitQuad = (pa, ra, ia, pb, rb, ib, isFast) => {
        const cls = isFast ? "pace-area-fast" : "pace-area-slow";
        const pts = [
          `${xOf(pa).toFixed(1)},${yOf(ra).toFixed(1)}`,
          `${xOf(pb).toFixed(1)},${yOf(rb).toFixed(1)}`,
          `${xOf(pb).toFixed(1)},${yOf(ib).toFixed(1)}`,
          `${xOf(pa).toFixed(1)},${yOf(ia).toFixed(1)}`,
        ].join(" ");
        areas.push(`<polygon class="${cls}" points="${pts}" />`);
      };

      if (d0 * d1 < 0) {
        const t = d0 / (d0 - d1);
        const pm = p0 + t * (p1 - p0);
        const im = idealAt(pm);
        emitQuad(p0, r0, i0, pm, im, im, d0 < 0);
        emitQuad(pm, im, im, p1, r1, i1, d1 < 0);
      } else {
        const isFast = d0 + d1 < 0;
        emitQuad(p0, r0, i0, p1, r1, i1, isFast);
      }
    }
    areaSvg = areas.join("");

    const polyPts = rawPoints
      .map((pt) => `${xOf(Number(pt.progress || 0)).toFixed(1)},${yOf(Number(pt.remain_pct ?? 100)).toFixed(1)}`)
      .join(" ");
    lineSvg = `<polyline class="pace-actual" vector-effect="non-scaling-stroke" points="${polyPts}" />`;
  }

  const totalGb = cycle?.total_gb != null && Number(cycle.total_gb) > 0 ? Number(cycle.total_gb) : null;
  const fmtGb = (v) => `${Number(v.toFixed(1))} GB`;
  const topLabel = totalGb != null ? fmtGb(totalGb) : "100%";
  const midLabel = totalGb != null ? fmtGb(totalGb / 2) : "50%";

  return `
    <div class="pace-chart-grid">
      <div class="pace-yaxis tabular" aria-hidden="true">
        <span>${esc(topLabel)}</span>
        <span>${esc(midLabel)}</span>
        <span>0</span>
      </div>
      <div class="pace-chart-main">
        <svg class="pace-chart" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="每月理想消耗曲线与实际消耗曲线，总流量 ${esc(topLabel)}">
          <line class="pace-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(100).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(100).toFixed(1)}" />
          <line class="pace-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(50).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(50).toFixed(1)}" />
          <line class="pace-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(0).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
          ${areaSvg}
          <line class="pace-ideal" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(100).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
          ${lineSvg}
        </svg>
        <div class="pace-axis-row tabular">
          <span>${esc(startLabel)}</span>
          <span class="pace-legend">
            <span class="pace-legend-item"><span class="pace-line-sample actual" aria-hidden="true"></span>实际</span>
            <span class="pace-legend-item"><span class="pace-line-sample ideal" aria-hidden="true"></span>理想</span>
          </span>
          <span>${esc(resetLabel)}</span>
        </div>
      </div>
    </div>
  `;
}

function renderUnicom(unicom) {
  const board = document.getElementById("unicom-board");
  const phoneEl = document.getElementById("unicom-phone");

  if (!unicom || !unicom.has_data) {
    phoneEl.textContent = "";
    board.innerHTML = `<div class="empty-card">暂无联通数据</div>`;
    return;
  }

  phoneEl.textContent = unicom.phone_mask || "";
  const cycle = unicom.cycle || {};
  const title = unicom.package_name || "通用流量";
  const balance = Number(unicom.balance_yuan || 0);
  const resetText = cnMonthDay(cycle.reset_at || "", true);
  const remainPct = cycle.remain_pct;
  const pctHtml =
    remainPct == null
      ? `<span class="stat-big muted">--</span>`
      : `<span class="stat-big tabular">${Math.round(Number(remainPct))}</span><span class="stat-unit">%</span>`;

  let paceText = "";
  if (remainPct != null && remainPct <= 0) {
    paceText = "本月已用完";
  } else if (cycle.will_exhaust_early && cycle.exhaust_at) {
    paceText = `按此速度，预计 ${cnMonthDay(cycle.exhaust_at)} 用完`;
  } else if (cycle.projected_end_remain_pct != null && remainPct != null) {
    paceText = `按此速度，本月够用`;
  } else {
    paceText = "暂无消耗速率";
  }

  const subtitle = [resetText ? `重置于 ${resetText}` : "", paceText].filter(Boolean).join(" · ");
  const toneClass = remainPct != null && remainPct <= 0 ? "danger" : cycle.will_exhaust_early ? "warn" : "blue";

  board.innerHTML = `
    <article class="unicom-card pace-card ${toneClass}">
      <div class="pace-top">
        <span class="pace-plan">${esc(title)}</span>
        <span class="pace-sub tabular">${esc(subtitle)}</span>
      </div>

      <div class="power-stats pace-stats">
        <div class="pace-remain-group">
          ${buildPaceGauge(remainPct, cycle.ideal_remain_pct)}
          <div class="stat stat-pace">
            <span class="stat-label">本月流量剩余</span>
            <span class="stat-value">${pctHtml}</span>
          </div>
        </div>
        <div class="stat stat-balance">
          <span class="stat-label">余额</span>
          <span class="stat-value"><span class="stat-big tabular">${esc(money(balance))}</span></span>
        </div>
      </div>

      ${buildMonthlyPaceChart(cycle)}
    </article>
  `;
}

function renderPanel(panel) {
  renderSync(panel.power?.fetch, panel.unicom?.fetch);
  renderPower(panel.power);
  renderUnicom(panel.unicom);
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
