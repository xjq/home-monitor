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

const WEEKDAYS = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];

function parseIsoUtc(iso) {
  if (!iso || iso.length < 10) return null;
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  if (!y || !m || !d) return null;
  return new Date(Date.UTC(y, m - 1, d));
}

function cnDate(iso) {
  const dt = parseIsoUtc(iso);
  if (!dt) return null;
  return {
    md: `${dt.getUTCMonth() + 1}月${dt.getUTCDate()}日`,
    week: WEEKDAYS[dt.getUTCDay()],
    year: dt.getUTCFullYear(),
  };
}

/**
 * Combined power timeline: past 7 days usage bars on the left, then the
 * projected balance burndown from the latest data date to the run-out date.
 * The two halves use independent vertical scales; only the time axis is shared.
 */
function buildPowerTimeline({ chartId, days, avgKwh, balance, remainDays, latestIso, exhaustIso, tone }) {
  const width = 460;
  const height = 196;
  const padTop = 40;
  const padBottom = 28;
  const padLeft = 4;
  const padRight = 18;
  const plotH = height - padTop - padBottom;
  const baseY = padTop + plotH;
  const plotW = width - padLeft - padRight;
  const pastW = plotW * 0.47;
  const dividerX = padLeft + pastW;
  const fx0 = dividerX + 10;
  const fxEnd = width - padRight;
  const palette = TONE_PALETTE[tone] || TONE_PALETTE.ok;

  // ---- Past 7 days ----
  let pastSvg = "";
  if (days && days.length) {
    const values = days.map((d) => Number(d.kwh || 0));
    const maxVal = Math.max(...values, Number(avgKwh || 0), 1) * 1.22;
    const slotW = pastW / days.length;
    const barW = Math.min(18, slotW * 0.58);
    let prevMonth = "";
    pastSvg = days
      .map((day, idx) => {
        const val = Number(day.kwh || 0);
        const isZero = val <= 0;
        const barH = isZero ? 2 : Math.max(3, (val / maxVal) * plotH);
        const cx = padLeft + slotW * idx + slotW / 2;
        const y = baseY - barH;
        const month = (day.date || "").slice(5, 7);
        const dayNum = String(Number((day.date || "").slice(8, 10)) || "");
        const label = month && month !== prevMonth ? `${Number(month)}/${dayNum}` : dayNum;
        prevMonth = month;
        return `
          <g class="bar-group">
            <title>${esc(day.date)}：${val.toFixed(2)} kWh</title>
            <rect class="tl-bar${isZero ? " is-zero" : ""}" x="${(cx - barW / 2).toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="${isZero ? 1 : 4}" />
            <text class="tl-bar-val tabular" x="${cx.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle">${isZero ? "0" : val.toFixed(1)}</text>
            <text class="axis-tick tabular" x="${cx.toFixed(1)}" y="${height - 9}" text-anchor="middle">${esc(label)}</text>
          </g>
        `;
      })
      .join("");
    if (avgKwh > 0) {
      const avgY = baseY - (avgKwh / maxVal) * plotH;
      pastSvg = `<line class="avg-line" x1="${padLeft}" y1="${avgY.toFixed(1)}" x2="${dividerX - 4}" y2="${avgY.toFixed(1)}" />${pastSvg}`;
    }
  } else {
    pastSvg = `<text class="axis-tick" x="${(padLeft + dividerX) / 2}" y="${baseY - plotH / 2}" text-anchor="middle">暂无 7 日数据</text>`;
  }

  // ---- Future burndown ----
  let futureSvg = "";
  const bal = Number(balance || 0);
  if (remainDays == null || remainDays <= 0 || bal <= 0) {
    const msg = bal <= 0 ? "余额已用尽" : "暂无消耗速率";
    futureSvg = `<text class="tl-future-empty" x="${(fx0 + fxEnd) / 2}" y="${baseY - plotH / 2}" text-anchor="middle" fill="${palette.text}">${msg}</text>`;
  } else {
    const yTop = padTop + 6;
    const spanW = fxEnd - fx0;
    const startDt = parseIsoUtc(latestIso);
    // Month ticks between data date and run-out date.
    let ticks = "";
    if (startDt) {
      const months = [];
      let cursor = new Date(Date.UTC(startDt.getUTCFullYear(), startDt.getUTCMonth() + 1, 1));
      while (true) {
        const offset = (cursor - startDt) / 86400000;
        if (offset >= remainDays) break;
        months.push({ offset, dt: cursor });
        cursor = new Date(Date.UTC(cursor.getUTCFullYear(), cursor.getUTCMonth() + 1, 1));
      }
      const stride = Math.max(1, Math.ceil(months.length / 5));
      ticks = months
        .filter((_, i) => i % stride === 0)
        .map(({ offset, dt }) => {
          const x = fx0 + (offset / remainDays) * spanW;
          if (x - fx0 < 18 || fxEnd - x < 40) return "";
          const m = dt.getUTCMonth() + 1;
          const label = m === 1 ? `${dt.getUTCFullYear()}/1` : `${m}月`;
          return `
            <line class="tl-month-tick" x1="${x.toFixed(1)}" y1="${yTop}" x2="${x.toFixed(1)}" y2="${baseY}" />
            <text class="axis-tick tabular" x="${x.toFixed(1)}" y="${height - 9}" text-anchor="middle">${esc(label)}</text>
          `;
        })
        .join("");
    }
    const endLabel = exhaustIso ? shortDate(exhaustIso).replace("-", "/") : `+${Math.round(remainDays)}天`;
    futureSvg = `
      ${ticks}
      <polygon points="${fx0},${yTop} ${fxEnd},${baseY} ${fx0},${baseY}" fill="url(#burn-${chartId})" />
      <line class="burndown-line" x1="${fx0}" y1="${yTop}" x2="${fxEnd}" y2="${baseY}" stroke="${palette.stroke}" />
      <circle cx="${fx0}" cy="${yTop}" r="3.6" fill="#ffffff" stroke="${palette.stroke}" stroke-width="2.2" />
      <text class="tl-start-val tabular" x="${fx0 + 8}" y="${yTop - 4}">${esc(money(bal))}</text>
      <circle cx="${fxEnd}" cy="${baseY}" r="8" fill="${palette.stroke}" opacity="0.16" />
      <circle cx="${fxEnd}" cy="${baseY}" r="4.2" fill="${palette.stroke}" />
      <text class="tl-end-label tabular" x="${fxEnd + 4}" y="${baseY - 14}" text-anchor="end" fill="${palette.text}">用尽</text>
      <text class="tl-end-date tabular" x="${fxEnd + 6}" y="${height - 9}" text-anchor="end" fill="${palette.text}">${esc(endLabel)}</text>
    `;
  }

  return `
    <svg class="timeline-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="近 7 日用电与余额耗尽预测">
      <defs>
        <linearGradient id="burn-${chartId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${palette.fillTop}" stop-opacity="0.26" />
          <stop offset="100%" stop-color="${palette.fillTop}" stop-opacity="0.03" />
        </linearGradient>
      </defs>
      <text class="tl-region" x="${padLeft}" y="14">近 7 日用电 · kWh</text>
      <text class="tl-region" x="${dividerX + 8}" y="14">余额预计消耗</text>
      <rect class="tl-future-bg" x="${dividerX}" y="${padTop - 14}" width="${fxEnd - dividerX + padRight - 4}" height="${plotH + 14}" rx="8" />
      <line class="axis-line" x1="${padLeft}" y1="${baseY}" x2="${fxEnd}" y2="${baseY}" />
      <line class="tl-divider" x1="${dividerX}" y1="${padTop - 14}" x2="${dividerX}" y2="${baseY + 4}" />
      ${pastSvg}
      ${futureSvg}
    </svg>
  `;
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
    .map((h, idx) => {
      const forecast = h.forecast || {};
      const balance = Number(h.balance_yuan || 0);
      const remain = forecast.remain_days;
      const exhausted = balance <= 0;
      const tone = exhausted ? "danger" : powerTone(remain);
      const title = h.cons_no_tail ? `户号 ${h.cons_no_tail}` : h.household_name || "电表";
      const avgKwh = Number(forecast.avg_kwh || 0);
      const dailyCost = Number(forecast.daily_cost || 0);
      const exhaust = cnDate(forecast.exhaust_date || "");

      let heroDate;
      let heroSub;
      if (exhausted) {
        heroDate = `<span class="runout-date">已用尽</span>`;
        heroSub = "请尽快充值";
      } else if (exhaust && remain != null) {
        const yearPrefix = remain > 300 ? `${exhaust.year}年` : "";
        heroDate = `<span class="runout-date tabular">${esc(yearPrefix + exhaust.md)}</span><span class="runout-week">${esc(exhaust.week)}</span>`;
        heroSub = `还剩 <b class="tabular">${esc(formatDays(remain).replace(" 天", ""))}</b> 天`;
      } else {
        heroDate = `<span class="runout-date muted">暂无法预测</span>`;
        heroSub = "缺少近期用电数据";
      }

      const meta = [
        `余额 ${money(balance)}`,
        avgKwh > 0 ? `日均 ${avgKwh.toFixed(1)} kWh` : "",
        dailyCost > 0 ? `约 ${money(dailyCost)}/天` : "",
      ]
        .filter(Boolean)
        .map((t) => `<span>${esc(t)}</span>`)
        .join("");

      return `
        <article class="household-card power-card ${tone}">
          <div class="power-card-top">
            <span class="meter-tag tabular">${ICONS.home}<span>${esc(title)}</span></span>
            <span class="power-meta tabular">${meta}</span>
          </div>

          <div class="runout">
            <div class="runout-main">
              <span class="runout-label">预计余额用尽</span>
              <span class="runout-line">${heroDate}</span>
            </div>
            <div class="runout-days">${heroSub}</div>
          </div>

          ${buildPowerTimeline({
            chartId: `p-${idx}`,
            days: forecast.days || [],
            avgKwh,
            balance,
            remainDays: remain,
            latestIso: forecast.latest_date || "",
            exhaustIso: forecast.exhaust_date || "",
            tone,
          })}
        </article>
      `;
    })
    .join("");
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
