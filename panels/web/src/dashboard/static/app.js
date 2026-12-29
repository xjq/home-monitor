const REFRESH_MS = 60 * 60 * 1000;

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

function formatWan(credits) {
  const num = Number(credits || 0);
  if (num <= 0) return "0";
  const wan = num / 10000;
  if (wan >= 100) return `${Math.round(wan)}万`;
  const fixed = Number(wan.toFixed(1));
  return `${fixed}万`;
}

function renderSync(powerFetch, unicomFetch, tokenplanFetch) {
  const specs = [
    { key: "power", label: "电量", okTone: "ok", info: powerFetch },
    { key: "unicom", label: "联通", okTone: "cyan", info: unicomFetch },
    { key: "tokenplan", label: "TokenPlan", okTone: "violet", info: tokenplanFetch },
  ];
  const errors = [];

  const itemsHtml = specs
    .map(({ key, label, okTone, info }) => {
      let tone = okTone;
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
        <span class="sync-item ${tone}">
          <span class="sync-dot" aria-hidden="true">●</span>
          <span>${esc(key)}</span>
          ${timeText ? `<span class="sync-val">${esc(timeText)}</span>` : ""}
        </span>
      `;
    })
    .join("");

  document.getElementById("sync-strip").innerHTML = `${itemsHtml}<span class="sync-item"><span>refresh</span><span class="sync-val">60m</span></span>`;

  const errBox = document.getElementById("error-strip");
  if (!errors.length) {
    errBox.hidden = true;
    errBox.innerHTML = "";
  } else {
    errBox.hidden = false;
    errBox.innerHTML = errors
      .map((e) => `<span class="error-pill ${e.tone}">[!] ${esc(e.text)}</span>`)
      .join("");
  }
}

function buildSegMeter(pct, colorCls, markerPct = null) {
  const total = 20;
  const clamped = pct == null ? 0 : Math.max(0, Math.min(100, Number(pct)));
  const filled = Math.round((clamped / 100) * total);
  let segs = "";
  for (let i = 0; i < total; i += 1) {
    segs += `<span class="seg${i < filled ? ` ${colorCls}` : ""}"></span>`;
  }
  let marker = "";
  if (markerPct != null) {
    const ideal = Math.max(0, Math.min(100, Number(markerPct)));
    marker = `<span class="seg-marker" style="left:${ideal.toFixed(1)}%" title="理想余量 ${ideal.toFixed(1)}%"></span>`;
  }
  return `<div class="seg-meter" aria-hidden="true">${segs}${marker}</div>`;
}

/**
 * Daily usage bar chart (defaults to 30 days) in btop thermal-gradient TUI style,
 * with dashed average line, peak value label, sparse date ticks, and hover readout.
 */
function buildUsageBars({ days, avgKwh, windowDays = 30, gradId = "p0" }) {
  const width = 460;
  const height = 148;
  const padTop = 20;
  const padBottom = 24;
  const padLeft = 4;
  const padRight = 4;
  const plotH = height - padTop - padBottom;
  const plotW = width - padLeft - padRight;
  const baseY = padTop + plotH;
  const midY = padTop + plotH / 2;
  const avg = Number(avgKwh || 0);
  const spanDays = (days && days.length) || windowDays;
  const defaultReadout = avg > 0 ? `AVG ${avg.toFixed(1)} kWh` : "";

  if (!days || !days.length) {
    return `
      <div class="tui-plot">
        <div class="plot-head tabular">
          <span class="plot-title">${spanDays}d usage · kWh</span>
          <span class="plot-readout" data-default="">--</span>
        </div>
        <svg class="timeline-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="近 ${spanDays} 日用电">
          <line class="t-axis" x1="${padLeft}" y1="${baseY}" x2="${width - padRight}" y2="${baseY}" />
          <text class="t-tick" x="${width / 2}" y="${baseY - plotH / 2}" text-anchor="middle">暂无用电数据</text>
        </svg>
      </div>
    `;
  }

  const values = days.map((d) => Number(d.kwh || 0));
  const peakVal = Math.max(...values);
  const peakIdx = peakVal > 0 ? values.lastIndexOf(peakVal) : -1;
  const maxVal = Math.max(peakVal, avg, 1) * 1.18;
  const slotW = plotW / days.length;
  const dense = days.length > 10;
  const barW = dense ? Math.max(4, Math.min(12, slotW * 0.65)) : Math.min(28, slotW * 0.52);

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
        tickSvg = `<text class="t-tick tabular" x="${tx.toFixed(1)}" y="${height - 5}" text-anchor="${anchor}">${esc(label)}</text>`;
      }

      let valSvg = "";
      if (!dense) {
        valSvg = `<text class="t-bar-val${isPeak ? " is-peak" : ""} tabular" x="${cx.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle">${isZero ? "0" : val.toFixed(1)}</text>`;
      } else if (isPeak) {
        const anchor = idx <= 1 ? "start" : idx >= days.length - 2 ? "end" : "middle";
        const vx = idx <= 1 ? padLeft : idx >= days.length - 2 ? width - padRight : cx;
        valSvg = `<text class="t-bar-val is-peak tabular" x="${vx.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="${anchor}">${val.toFixed(1)}</text>`;
      }

      const barAttr = isZero ? `class="t-bar-zero"` : `class="t-bar" fill="url(#therm-${esc(gradId)})"`;
      return `
        <g class="bar-group" data-date="${esc(fmtTick(day.date))}" data-kwh="${val.toFixed(1)}">
          <title>${esc(day.date)}：${val.toFixed(2)} kWh</title>
          <rect x="${slotX.toFixed(1)}" y="${padTop - 8}" width="${slotW.toFixed(1)}" height="${plotH + 8}" fill="transparent" />
          <rect ${barAttr} x="${(cx - barW / 2).toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="1" />
          ${valSvg}
          ${tickSvg}
        </g>
      `;
    })
    .join("");

  const avgLine =
    avg > 0
      ? `<line class="t-avg" x1="${padLeft}" y1="${(baseY - (avg / maxVal) * plotH).toFixed(1)}" x2="${width - padRight}" y2="${(baseY - (avg / maxVal) * plotH).toFixed(1)}" />`
      : "";

  return `
    <div class="tui-plot">
      <div class="plot-head tabular">
        <span class="plot-title">${spanDays}d usage · kWh</span>
        <span class="plot-readout" data-default="${esc(defaultReadout)}">${esc(defaultReadout)}</span>
      </div>
      <svg class="timeline-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="近 ${spanDays} 日用电">
        <defs>
          <linearGradient id="therm-${esc(gradId)}" x1="0" y1="${baseY}" x2="0" y2="${padTop}" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stop-color="#22c55e" stop-opacity="0.72" />
            <stop offset="55%" stop-color="#2dd4bf" stop-opacity="0.9" />
            <stop offset="100%" stop-color="#facc15" />
          </linearGradient>
        </defs>
        <line class="t-grid" x1="${padLeft}" y1="${padTop}" x2="${width - padRight}" y2="${padTop}" />
        <line class="t-grid" x1="${padLeft}" y1="${midY}" x2="${width - padRight}" y2="${midY}" />
        <line class="t-axis" x1="${padLeft}" y1="${baseY}" x2="${width - padRight}" y2="${baseY}" />
        ${avgLine}
        ${bars}
      </svg>
    </div>
  `;
}

function bindChartHover(container) {
  container.querySelectorAll(".tui-plot").forEach((plot) => {
    const readout = plot.querySelector(".plot-readout");
    const svg = plot.querySelector(".timeline-chart");
    if (!readout || !svg) return;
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
    grid.innerHTML = `<div class="tui-box empty-card">暂无电费数据</div>`;
    return 0;
  }

  grid.innerHTML = households
    .map((h, i) => {
      const forecast = h.forecast || {};
      const balance = Number(h.balance_yuan || 0);
      const remain = forecast.remain_days;
      const exhausted = balance <= 0;
      const tone = exhausted ? "danger" : powerTone(remain);
      const tail = h.cons_no_tail || h.household_name || "meter";
      const avgKwh = Number(forecast.avg_kwh || 0);
      const dailyCost = Number(forecast.daily_cost || 0);
      const meterCls = tone === "danger" ? "on-danger" : tone === "warn" ? "on-warn" : tone === "ok" ? "on-ok" : "on-neutral";
      const runwayPct = exhausted ? 0 : remain != null ? Math.min(100, (remain / 30) * 100) : 0;

      let daysHtml;
      if (exhausted) {
        daysHtml = `<span class="kpi-big accent">已用尽</span>`;
      } else if (remain != null) {
        daysHtml = `<span class="kpi-big accent tabular">${esc(formatDays(remain).replace(" 天", ""))}</span><span class="kpi-unit">天</span>`;
      } else {
        daysHtml = `<span class="kpi-big muted">--</span>`;
      }

      return `
        <article class="tui-box ${tone}">
          <span class="tui-title-left"><span class="tui-bracket">[</span><span class="tui-idx">${i + 1}</span>power · ${esc(tail)}<span class="tui-bracket">]</span></span>
          ${dailyCost > 0 ? `<span class="tui-title-right tabular"><span class="tui-bracket">[</span>约 ${esc(money(dailyCost))}/d<span class="tui-bracket">]</span></span>` : ""}

          <div class="kpi-row">
            <div class="kpi-block">
              <span class="kpi-label">还可用</span>
              <div class="kpi-num-row">${daysHtml}</div>
              <div class="meter-row">${buildSegMeter(runwayPct, meterCls)}</div>
            </div>
            <div class="kpi-block right">
              <span class="kpi-label">余额</span>
              <div class="kpi-num-row"><span class="kpi-big tabular">${esc(money(balance))}</span></div>
            </div>
          </div>

          ${buildUsageBars({
            days: forecast.days || [],
            avgKwh,
            windowDays: forecast.window_days || 30,
            gradId: `p${i}`,
          })}
        </article>
      `;
    })
    .join("");
  bindChartHover(grid);
  return households.length;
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

/**
 * Monthly ideal-vs-actual consumption curve in btop terminal style:
 * - Dashed diagonal: ideal linear pace from 100% at month start to 0% at reset.
 * - Solid cyan curve: actual remaining % snapshots through the month.
 * - Shaded deviation bands: amber when faster than ideal, cyan when slower.
 */
function buildMonthlyPaceChart(cycle) {
  const width = 760;
  const height = 112;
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
  const fmtGb = (v) => `${Number(v.toFixed(1))}G`;
  const topLabel = totalGb != null ? fmtGb(totalGb) : "100%";
  const midLabel = totalGb != null ? fmtGb(totalGb / 2) : "50%";
  const zeroLabel = totalGb != null ? "0G" : "0";

  return `
    <div class="tui-plot">
      <div class="pace-grid-wrap">
        <div class="pace-yaxis tabular" aria-hidden="true">
          <span>${esc(topLabel)}</span>
          <span>${esc(midLabel)}</span>
          <span>${esc(zeroLabel)}</span>
        </div>
        <div class="pace-main">
          <svg class="pace-chart" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="每月理想消耗曲线与实际消耗曲线，总流量 ${esc(topLabel)}">
            <line class="t-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(100).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(100).toFixed(1)}" />
            <line class="t-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(50).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(50).toFixed(1)}" />
            <line class="t-axis" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(0).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
            ${areaSvg}
            <line class="pace-ideal" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(100).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
            ${lineSvg}
          </svg>
          <div class="pace-axis-row tabular">
            <span>${esc(startLabel)}</span>
            <span class="pace-legend">
              <span><span class="leg-actual" aria-hidden="true">━━</span>实际</span>
              <span><span class="leg-ideal" aria-hidden="true">╌╌</span>理想</span>
            </span>
            <span>${esc(resetLabel)}</span>
          </div>
        </div>
      </div>
    </div>
  `;
}

function renderUnicom(unicom, boxIndex) {
  const board = document.getElementById("unicom-board");

  if (!unicom || !unicom.has_data) {
    board.innerHTML = `<div class="tui-box blue empty-card">暂无联通数据</div>`;
    return;
  }

  const cycle = unicom.cycle || {};
  const balance = Number(unicom.balance_yuan || 0);
  const resetText = cnMonthDay(cycle.reset_at || "", true);
  const remainPct = cycle.remain_pct;
  const idealPct = cycle.ideal_remain_pct;
  const phoneLabel = unicom.phone_mask ? `unicom ${unicom.phone_mask}` : "unicom";

  const pctHtml =
    remainPct == null
      ? `<span class="kpi-big muted">--</span>`
      : `<span class="kpi-big accent tabular">${Math.round(Number(remainPct))}</span><span class="kpi-unit">%</span>`;

  let paceText = "";
  if (remainPct != null && remainPct <= 0) {
    paceText = "本月已用完";
  } else if (cycle.will_exhaust_early && cycle.exhaust_at) {
    paceText = `按此速度，预计 ${cnMonthDay(cycle.exhaust_at)} 用完`;
  } else if (cycle.projected_end_remain_pct != null && remainPct != null) {
    paceText = "按此速度，本月够用";
  } else {
    paceText = "暂无消耗速率";
  }

  const toneClass = remainPct != null && remainPct <= 0 ? "danger" : cycle.will_exhaust_early ? "warn" : "blue";
  const segCls = toneClass === "danger" ? "on-danger" : toneClass === "warn" ? "on-warn" : "on-blue";

  board.innerHTML = `
    <article class="tui-box ${toneClass}">
      <span class="tui-title-left"><span class="tui-bracket">[</span><span class="tui-idx">${boxIndex}</span>net · ${esc(phoneLabel)}<span class="tui-bracket">]</span></span>
      ${resetText ? `<span class="tui-title-right tabular"><span class="tui-bracket">[</span>reset ${esc(resetText)}<span class="tui-bracket">]</span></span>` : ""}

      <div class="kpi-row">
        <div class="kpi-block">
          <span class="kpi-label">
            <span class="kpi-label-accent">本月流量剩余</span>
            ${paceText ? `<span>· ${esc(paceText)}</span>` : ""}
          </span>
          <div class="kpi-num-row">${pctHtml}</div>
          <div class="meter-row">
            ${buildSegMeter(remainPct, segCls, idealPct)}
            ${idealPct != null ? `<span class="meter-note tabular">│ 理想 ${Number(idealPct).toFixed(1)}%</span>` : ""}
          </div>
        </div>
        <div class="kpi-block right">
          <span class="kpi-label">余额</span>
          <div class="kpi-num-row"><span class="kpi-big tabular">${esc(money(balance))}</span></div>
        </div>
      </div>

      ${buildMonthlyPaceChart(cycle)}
    </article>
  `;
}

function buildTokenPlanPaceChart(cycle, toneClass) {
  const width = 440;
  const height = 112;
  const padX = 2;
  const padY = 6;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const xOf = (p) => padX + Math.max(0, Math.min(1, p)) * plotW;
  const yOf = (pct) => padY + (1 - Math.max(0, Math.min(100, pct)) / 100) * plotH;
  const idealAt = (p) => 100 * (1 - p);

  const rawPoints = Array.isArray(cycle?.points) ? cycle.points : [];
  const startLabel = cnMonthDay(cycle?.cycle_start || "");
  const resetLabel = cnMonthDay(cycle?.reset_at || "");
  const lineTone = toneClass === "danger" ? "danger" : toneClass === "warn" ? "warn" : "violet";

  let areaSvg = "";
  let lineSvg = "";
  let projSvg = "";
  let hitSvg = "";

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
        const cls = isFast ? "pace-area-fast" : "pace-area-slow-violet";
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
        emitQuad(p0, r0, i0, p1, r1, i1, d0 + d1 < 0);
      }
    }
    areaSvg = areas.join("");

    const polyPts = rawPoints
      .map((pt) => `${xOf(Number(pt.progress || 0)).toFixed(1)},${yOf(Number(pt.remain_pct ?? 100)).toFixed(1)}`)
      .join(" ");
    lineSvg = `<polyline class="pace-actual ${lineTone}" vector-effect="non-scaling-stroke" points="${polyPts}" />`;

    const lastPt = rawPoints[rawPoints.length - 1];
    const lastX = xOf(Number(lastPt.progress || 0));
    const lastY = yOf(Number(lastPt.remain_pct ?? 100));
    if (cycle?.will_exhaust_early && Number(lastPt.remain_pct || 0) > 0 && cycle?.exhaust_progress != null) {
      const exX = xOf(Number(cycle.exhaust_progress));
      projSvg = `
        <line class="pace-proj" vector-effect="non-scaling-stroke" x1="${lastX.toFixed(1)}" y1="${lastY.toFixed(1)}" x2="${exX.toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
        <circle cx="${exX.toFixed(1)}" cy="${yOf(0).toFixed(1)}" r="2.5" fill="#facc15" opacity="0.7" />
      `;
    }
    const dotColor = lineTone === "danger" ? "#f87171" : lineTone === "warn" ? "#facc15" : "#c084fc";
    lineSvg += `<circle cx="${lastX.toFixed(1)}" cy="${lastY.toFixed(1)}" r="2.8" fill="${dotColor}" />`;

    hitSvg = rawPoints
      .map((pt) => {
        const px = xOf(Number(pt.progress || 0));
        const tLabel = shortTime(Number(pt.time || 0));
        const totalStr = formatWan(pt.remain_credits);
        const planStr = formatWan(pt.plan_remain_credits);
        const addonStr = formatWan(pt.addon_remain_credits);
        const detail = Number(pt.addon_remain_credits || 0) > 0
          ? `${tLabel} · 余${totalStr}（主${planStr}+包${addonStr}）`
          : `${tLabel} · 余${totalStr}`;
        return `<rect class="tp-hit" data-detail="${esc(detail)}" x="${(px - 10).toFixed(1)}" y="${padY}" width="20" height="${plotH}" fill="transparent" />`;
      })
      .join("");
  }

  const poolCredits = Number(cycle?.pool_credits || 0);
  const addonCredits = Number(cycle?.addon_zone_credits || 0);
  const addonPct = Number(cycle?.addon_zone_pct || 0);
  const hasAddonZone = addonCredits > 0 && addonPct > 0 && addonPct < 100;
  const addonY = yOf(addonPct);
  const addonZoneSvg = hasAddonZone
    ? `
      <rect class="pace-addon-zone" x="${xOf(0).toFixed(1)}" y="${addonY.toFixed(1)}" width="${plotW.toFixed(1)}" height="${(yOf(0) - addonY).toFixed(1)}" />
      <line class="pace-addon-line" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${addonY.toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${addonY.toFixed(1)}" />
    `
    : "";

  const topLabel = poolCredits > 0 ? formatWan(poolCredits) : "100%";
  const addonLabel = hasAddonZone ? formatWan(addonCredits) : "";
  const showAddonTick = hasAddonZone && addonPct >= 10 && addonPct <= 86;
  const addonTopPct = Math.max(12, Math.min(88, 100 - addonPct));

  return `
    <div class="tui-plot">
      <div class="pace-grid-wrap">
        <div class="pace-yaxis rel tabular" aria-hidden="true">
          <span class="y-top">${esc(topLabel)}</span>
          ${showAddonTick ? `<span class="y-addon" style="top:${addonTopPct.toFixed(1)}%">${esc(addonLabel)}</span>` : ""}
          <span class="y-zero">0</span>
        </div>
        <div class="pace-main">
          <svg class="pace-chart tp-pace-chart" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="Token Plan 订阅周期消耗曲线，总额度 ${esc(topLabel)}">
            <line class="t-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(100).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(100).toFixed(1)}" />
            <line class="t-grid" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(50).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(50).toFixed(1)}" />
            ${addonZoneSvg}
            <line class="t-axis" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(0).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
            ${areaSvg}
            <line class="pace-ideal" vector-effect="non-scaling-stroke" x1="${xOf(0).toFixed(1)}" y1="${yOf(100).toFixed(1)}" x2="${xOf(1).toFixed(1)}" y2="${yOf(0).toFixed(1)}" />
            ${projSvg}
            ${lineSvg}
            ${hitSvg}
          </svg>
          <div class="pace-axis-row tabular">
            <span>${esc(startLabel)}</span>
            <span class="pace-legend tp-pace-legend">
              <span><span class="leg-actual ${lineTone}" aria-hidden="true">━━</span>实际</span>
              <span><span class="leg-ideal" aria-hidden="true">╌╌</span>理想</span>
              ${hasAddonZone ? `<span><span class="leg-addon" aria-hidden="true">┄┄</span>包${esc(addonLabel)}</span>` : ""}
            </span>
            <span>${esc(resetLabel)}</span>
          </div>
        </div>
      </div>
    </div>
  `;
}

function bindTokenPlanHover(container) {
  const svg = container.querySelector(".tp-pace-chart");
  const legend = container.querySelector(".tp-pace-legend");
  if (!svg || !legend) return;
  const defaultHtml = legend.innerHTML;
  svg.addEventListener("pointerover", (ev) => {
    const hit = ev.target.closest(".tp-hit");
    if (!hit) return;
    legend.innerHTML = `<span class="pace-hover-readout">${esc(hit.dataset.detail || "")}</span>`;
  });
  svg.addEventListener("pointerleave", () => {
    legend.innerHTML = defaultHtml;
  });
}

function renderTokenPlan(tp, boxIndex) {
  const board = document.getElementById("tokenplan-board");
  if (!board) return;

  if (!tp || !tp.has_data) {
    board.innerHTML = `<div class="tui-box violet empty-card">暂无 Token Plan 数据</div>`;
    return;
  }

  const cycle = tp.cycle || {};
  const resetText = cnMonthDay(cycle.reset_at || "", true);
  const remainPct = cycle.remain_pct;
  const idealPct = cycle.ideal_remain_pct;
  const remainCredits = Number(cycle.remain_credits || 0);
  const addonCredits = Number(cycle.addon_zone_credits || 0);
  const spendYuan = Number(tp.month_spend_yuan || 0);
  const monthNum = tp.bill_month && tp.bill_month.length >= 7 ? Number(tp.bill_month.slice(5, 7)) : null;
  const spendLabel = monthNum ? `${monthNum}月支出` : "本月支出";
  const acctLabel = tp.account_label ? `tokenplan ${tp.account_label}` : "tokenplan";

  const pctHtml =
    remainPct == null
      ? `<span class="kpi-big muted">--</span>`
      : `<span class="kpi-big accent tabular">${Math.round(Number(remainPct))}</span><span class="kpi-unit">%</span>`;

  const inAddon = addonCredits > 0 && remainCredits > 0 && remainCredits <= addonCredits;
  let paceText = "";
  if (remainPct != null && remainPct <= 0) {
    paceText = "本周期已用完";
  } else if (cycle.will_exhaust_early && cycle.exhaust_at) {
    paceText = inAddon
      ? `已入额外包 · 预计 ${cnMonthDay(cycle.exhaust_at)} 用完`
      : `预计 ${cnMonthDay(cycle.exhaust_at)} 用完`;
  } else if (cycle.projected_end_remain_pct != null && remainPct != null) {
    paceText = "按此速度，本周期够用";
  } else {
    paceText = "暂无消耗速率";
  }

  const toneClass = remainPct != null && remainPct <= 0 ? "danger" : inAddon ? "danger" : cycle.will_exhaust_early ? "warn" : "violet";
  const segCls = toneClass === "danger" ? "on-danger" : toneClass === "warn" ? "on-warn" : "on-violet";
  const remainNote = remainCredits > 0 ? ` · 余${formatWan(remainCredits)}` : "";

  board.innerHTML = `
    <article class="tui-box ${toneClass}">
      <span class="tui-title-left"><span class="tui-bracket">[</span><span class="tui-idx">${boxIndex}</span>ai · ${esc(acctLabel)}<span class="tui-bracket">]</span></span>
      ${resetText ? `<span class="tui-title-right tabular"><span class="tui-bracket">[</span>reset ${esc(resetText)}<span class="tui-bracket">]</span></span>` : ""}

      <div class="kpi-row">
        <div class="kpi-block">
          <span class="kpi-label">
            <span class="kpi-label-accent">本周期额度剩余</span>
            ${paceText ? `<span>· ${esc(paceText)}</span>` : ""}
          </span>
          <div class="kpi-num-row">${pctHtml}</div>
          <div class="meter-row">
            ${buildSegMeter(remainPct, segCls, idealPct)}
            ${idealPct != null ? `<span class="meter-note tabular">│ 理想 ${Number(idealPct).toFixed(1)}%${esc(remainNote)}</span>` : ""}
          </div>
        </div>
        <div class="kpi-block right">
          <span class="kpi-label">${esc(spendLabel)}</span>
          <div class="kpi-num-row"><span class="kpi-big tabular">${esc(money(spendYuan))}</span></div>
        </div>
      </div>

      ${buildTokenPlanPaceChart(cycle, toneClass)}
    </article>
  `;
  bindTokenPlanHover(board);
}

function renderPanel(panel) {
  renderSync(panel.power?.fetch, panel.unicom?.fetch, panel.tokenplan?.fetch);
  const count = renderPower(panel.power);
  renderUnicom(panel.unicom, count + 1);
  renderTokenPlan(panel.tokenplan, count + 2);
}

async function loadPanel() {
  try {
    const resp = await fetch(`/api/panel${tokenQuery()}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    renderPanel(await resp.json());
  } catch (err) {
    const errBox = document.getElementById("error-strip");
    errBox.hidden = false;
    errBox.innerHTML = `<span class="error-pill">[!] 加载失败（${esc(err.message)}）</span>`;
  }
}

loadPanel();
setInterval(loadPanel, REFRESH_MS);
