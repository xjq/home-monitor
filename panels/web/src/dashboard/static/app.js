const REFRESH_MS = 60 * 60 * 1000;

const ICONS = {
  check: `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9.5" stroke="currentColor" stroke-width="1.9"/><path d="M8.5 12.3l2.3 2.3 4.8-5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  warn: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 3.5L2.8 19.5h18.4L12 3.5Z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/><path d="M12 9.5v4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16.8" r="1" fill="currentColor"/></svg>`,
  danger: `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9.5" stroke="currentColor" stroke-width="1.9"/><path d="M12 7.5v5.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><circle cx="12" cy="16.2" r="1.1" fill="currentColor"/></svg>`,
  home: `<svg viewBox="0 0 24 24" fill="none"><path d="M3.5 10.8L12 4l8.5 6.8" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 9.5v9a1.5 1.5 0 0 0 1.5 1.5h9A1.5 1.5 0 0 0 18 18.5v-9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  wallet: `<svg viewBox="0 0 24 24" fill="none"><rect x="3" y="6" width="18" height="13" rx="2.5" stroke="currentColor" stroke-width="1.9"/><path d="M3 10h18" stroke="currentColor" stroke-width="1.7"/><circle cx="16.5" cy="14.5" r="1.2" fill="currentColor"/></svg>`,
  bolt: `<svg viewBox="0 0 24 24" fill="none"><path d="M13 2L4.5 13.5H12L11 22L19.5 10.5H12L13 2Z" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  chart: `<svg viewBox="0 0 24 24" fill="none"><path d="M4 20h16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/><rect x="6" y="12" width="3" height="8" rx="1" stroke="currentColor" stroke-width="1.8"/><rect x="10.5" y="7" width="3" height="13" rx="1" stroke="currentColor" stroke-width="1.8"/><rect x="15" y="10" width="3" height="10" rx="1" stroke="currentColor" stroke-width="1.8"/></svg>`,
  price: `<svg viewBox="0 0 24 24" fill="none"><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5h6.2a2.5 2.5 0 0 1 1.8.75l5.25 5.25a2 2 0 0 1 0 2.83l-5.92 5.92a2 2 0 0 1-2.83 0L5.75 14.5A2.5 2.5 0 0 1 5 12.7V6.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="9" cy="9" r="1.2" fill="currentColor"/></svg>`,
  calendar: `<svg viewBox="0 0 24 24" fill="none"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5" stroke="currentColor" stroke-width="1.8"/><path d="M3.5 10h17M8 3.2v3.3M16 3.2v3.3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`,
  receipt: `<svg viewBox="0 0 24 24" fill="none"><path d="M6 3.5h12v17l-2.5-1.5L13 20.5 10.5 19 8 20.5 6 19.3V3.5Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M9 8.5h6M9 12.5h4.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>`,
  signal: `<svg viewBox="0 0 24 24" fill="none"><path d="M5 19v-3M9.5 19v-6.5M14 19V9.5M18.5 19V6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`,
  globe: `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M3.5 12h17M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18" stroke="currentColor" stroke-width="1.6"/></svg>`,
  compass: `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M15.6 8.4l-2.2 5.4-5.4 2.2 2.2-5.4 5.4-2.2Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>`,
  sparkle: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 3l2.2 6.3L20.5 12l-6.3 2.2L12 20.5l-2.2-6.3L3.5 12l6.3-2.7L12 3Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>`,
  phone: `<svg viewBox="0 0 24 24" fill="none"><path d="M6.5 4.5h3l1.4 4-1.8 1.5a12.5 12.5 0 0 0 4.9 4.9l1.5-1.8 4 1.4v3a1.8 1.8 0 0 1-2 1.8A14.5 14.5 0 0 1 4.7 6.5a1.8 1.8 0 0 1 1.8-2Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>`,
  message: `<svg viewBox="0 0 24 24" fill="none"><path d="M5 6.5A2.5 2.5 0 0 1 7.5 4h9A2.5 2.5 0 0 1 19 6.5v7A2.5 2.5 0 0 1 16.5 16H10l-4 3.5V16H7.5A2.5 2.5 0 0 1 5 13.5v-7Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>`,
  sim: `<svg viewBox="0 0 24 24" fill="none"><path d="M7 3.5h6.8L18 7.7V19a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 6 19V5A1.5 1.5 0 0 1 7.5 3.5Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><rect x="9" y="11" width="6" height="5.5" rx="1" stroke="currentColor" stroke-width="1.6"/></svg>`,
  layers: `<svg viewBox="0 0 24 24" fill="none"><path d="M12 4L3.5 8.5 12 13l8.5-4.5L12 4Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M3.5 12.5L12 17l8.5-4.5M3.5 16.5L12 21l8.5-4.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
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

function gbFromMb(mb) {
  return `${(Number(mb || 0) / 1024).toFixed(2)} GB`;
}

function formatBeijingTime(unixSec, short = false) {
  if (!unixSec) return "";
  const d = new Date(unixSec * 1000);
  if (short) {
    return d.toLocaleString("zh-CN", {
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
      timeZone: "Asia/Shanghai",
    });
  }
  return d.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Asia/Shanghai",
  });
}

function shortDate(iso) {
  if (!iso || iso.length < 10) return iso || "--";
  return iso.slice(5);
}

function fetchStateInfo(label, fetchInfo) {
  if (!fetchInfo) {
    return { tone: "warn", icon: ICONS.warn, title: `${label}待初始化`, time: "", detail: `${label}尚未写入取数日志` };
  }
  if (fetchInfo.status === "error") {
    return {
      tone: "danger",
      icon: ICONS.danger,
      title: `${label}读取异常`,
      time: "",
      detail: `${label}日志读取失败：${fetchInfo.error_message || "请检查 SLS 配置"}`,
    };
  }
  if (fetchInfo.stale) {
    return {
      tone: "warn",
      icon: ICONS.warn,
      title: `${label}超 26 小时未更新`,
      time: formatBeijingTime(fetchInfo.time, true),
      detail: `${label}今日取数未执行，请检查函数计算定时触发器。`,
    };
  }
  if (fetchInfo.status === "success") {
    return {
      tone: "ok",
      icon: ICONS.check,
      title: `${label}正常`,
      time: formatBeijingTime(fetchInfo.time, true),
      detail: "",
    };
  }
  const isPartial = fetchInfo.status === "partial";
  return {
    tone: isPartial ? "warn" : "danger",
    icon: isPartial ? ICONS.warn : ICONS.danger,
    title: `${label}${isPartial ? "部分成功" : "失败"}`,
    time: formatBeijingTime(fetchInfo.time, true),
    detail: `${label}采集${isPartial ? "部分成功" : "失败"}：${fetchInfo.error_message || fetchInfo.error_code || "未知原因"}${fetchInfo.login_expired ? "（登录态已过期，请用脚本重新登录）" : ""}`,
  };
}

function renderSyncStrip(powerFetch, unicomFetch) {
  const items = [fetchStateInfo("电量", powerFetch), fetchStateInfo("联通", unicomFetch)];
  document.getElementById("sync-strip").innerHTML = items
    .map(
      (item) => `
      <div class="sync-chip ${item.tone}">
        ${item.icon}
        <span>${esc(item.title)}</span>
        ${item.time ? `<span class="sync-chip-time tabular">${esc(item.time)}</span>` : ""}
      </div>
    `,
    )
    .join("");
  return items;
}

function renderAlerts(panel, syncItems) {
  const alerts = [];
  syncItems.forEach((item) => {
    if (item.detail) {
      alerts.push({ tone: item.tone, text: item.detail });
    }
  });

  const households = panel.power?.households || [];
  households.forEach((h) => {
    const remain = h.forecast?.remain_days;
    const exhaust = h.forecast?.exhaust_date;
    if (remain != null && remain <= 3) {
      alerts.push({
        tone: "danger",
        text: `${h.household_name} 预估仅剩 ${remain.toFixed(1)} 天（余额 ${money(h.balance_yuan)}），需要尽快充值。`,
      });
    } else if (remain != null && remain <= 7) {
      alerts.push({
        tone: "warn",
        text: `${h.household_name} 预估剩余 ${remain.toFixed(1)} 天${exhaust ? `（预计 ${exhaust} 用完）` : ""}，建议提前安排电费充值。`,
      });
    }
  });

  const unicom = panel.unicom || {};
  if (unicom.has_data) {
    const uRemain = unicom.forecast?.remain_days;
    if (uRemain != null && uRemain <= 3) {
      alerts.push({
        tone: "danger",
        text: `联通通用流量剩余 ${Number(unicom.general_remain_gb || 0).toFixed(2)} GB，按本月速度仅够约 ${uRemain.toFixed(1)} 天，建议关注加餐包。`,
      });
    } else if (Number(unicom.general_remain_gb || 0) < 10) {
      alerts.push({
        tone: "warn",
        text: `联通剩余通用流量 ${Number(unicom.general_remain_gb || 0).toFixed(2)} GB，请留意本月用量。`,
      });
    }
    if (Number(unicom.balance_yuan || 0) < 30) {
      alerts.push({
        tone: "warn",
        text: `联通剩余话费 ${money(unicom.balance_yuan)}，建议及时充值。`,
      });
    }
  }

  const stack = document.getElementById("alerts-stack");
  if (!alerts.length) {
    stack.hidden = true;
    stack.innerHTML = "";
    return;
  }
  stack.hidden = false;
  stack.innerHTML = alerts
    .map(
      (a) => `
      <div class="alert-row ${a.tone}">
        ${a.tone === "danger" ? ICONS.danger : ICONS.warn}
        <span>${esc(a.text)}</span>
      </div>
    `,
    )
    .join("");
}

function buildRunwayGauge({ days, maxScale = 30, tone = "ok", caption = "" }) {
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const ratio = days == null ? 0 : Math.max(0.05, Math.min(1, days / maxScale));
  const dashOffset = circumference * (1 - ratio);
  const displayNum = days == null ? "--" : days >= 20 ? `${Math.round(days)}` : days.toFixed(1);

  return `
    <div class="gauge-box">
      <svg class="gauge-svg" viewBox="0 0 112 112" role="img" aria-label="预估剩余 ${esc(displayNum)} 天">
        <circle class="gauge-track" cx="56" cy="56" r="${radius}" />
        <circle
          class="gauge-arc ${tone}"
          cx="56"
          cy="56"
          r="${radius}"
          stroke-dasharray="${circumference.toFixed(2)}"
          stroke-dashoffset="${dashOffset.toFixed(2)}"
          transform="rotate(-90 56 56)"
        />
        <text class="gauge-num tabular" x="56" y="48" text-anchor="middle" dominant-baseline="central">${esc(displayNum)}</text>
        <text class="gauge-unit" x="56" y="72" text-anchor="middle">预估天数</text>
      </svg>
      <div class="gauge-caption tabular">${esc(caption)}</div>
    </div>
  `;
}

function buildPowerBarChart(days, avgKwh, chartId) {
  if (!days || !days.length) {
    return `<div class="empty-card">暂无最近 7 个有效用电日数据</div>`;
  }
  const width = 480;
  const height = 176;
  const padTop = 26;
  const padBottom = 26;
  const padLeft = 8;
  const padRight = 8;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const values = days.map((d) => Number(d.kwh || 0));
  const maxVal = Math.max(...values, Number(avgKwh || 0), 1) * 1.14;
  const peakVal = Math.max(...values);
  const slotW = plotW / days.length;
  const barW = Math.min(38, slotW * 0.56);

  const avgY = avgKwh > 0 ? padTop + plotH - (avgKwh / maxVal) * plotH : null;

  const avgLineSvg =
    avgY != null
      ? `<line class="chart-avg-line" x1="${padLeft}" y1="${avgY.toFixed(1)}" x2="${width - padRight}" y2="${avgY.toFixed(1)}" />`
      : "";

  const barsSvg = days
    .map((day, idx) => {
      const val = Number(day.kwh || 0);
      const isPeak = val === peakVal && peakVal > 0 && days.length > 1;
      const barH = Math.max(5, (val / maxVal) * plotH);
      const cx = padLeft + slotW * idx + slotW / 2;
      const x = cx - barW / 2;
      const y = padTop + plotH - barH;
      const grad = isPeak ? `url(#peakGrad-${chartId})` : `url(#barGrad-${chartId})`;

      return `
        <g class="chart-bar-group">
          <title>${esc(day.date)}：${val.toFixed(2)} kWh</title>
          <rect
            class="chart-bar-rect"
            x="${x.toFixed(1)}"
            y="${y.toFixed(1)}"
            width="${barW.toFixed(1)}"
            height="${barH.toFixed(1)}"
            rx="6"
            fill="${grad}"
          />
          <text class="chart-bar-val tabular ${isPeak ? "is-peak" : ""}" x="${cx.toFixed(1)}" y="${(y - 7).toFixed(1)}" text-anchor="middle">
            ${val.toFixed(1)}
          </text>
          <text class="chart-bar-date tabular" x="${cx.toFixed(1)}" y="${(height - 7).toFixed(1)}" text-anchor="middle">
            ${esc(shortDate(day.date))}
          </text>
        </g>
      `;
    })
    .join("");

  return `
    <svg class="bar-chart-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="最近 7 个有效日用电量柱状图">
      <defs>
        <linearGradient id="barGrad-${chartId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#14b8a6" />
          <stop offset="100%" stop-color="#0f766e" stop-opacity="0.82" />
        </linearGradient>
        <linearGradient id="peakGrad-${chartId}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#f59e0b" />
          <stop offset="100%" stop-color="#d97706" stop-opacity="0.88" />
        </linearGradient>
      </defs>
      ${avgLineSvg}
      <line class="chart-axis" x1="${padLeft}" y1="${padTop + plotH}" x2="${width - padRight}" y2="${padTop + plotH}" />
      ${barsSvg}
    </svg>
  `;
}

function powerStatus(remain) {
  if (remain == null) return { tone: "neutral", label: "等待有效日", icon: ICONS.calendar };
  if (remain <= 3) return { tone: "danger", label: "急需充值", icon: ICONS.danger };
  if (remain <= 7) return { tone: "warn", label: "建议充值", icon: ICONS.warn };
  return { tone: "ok", label: "余额充足", icon: ICONS.check };
}

function renderPowerSection(power) {
  const households = power?.households || [];
  const grid = document.getElementById("households-grid");
  const summary = document.getElementById("power-summary");

  if (!households.length) {
    summary.innerHTML = "";
    grid.innerHTML = `<div class="empty-card">暂无电量户号数据，等待每日采集任务写入 SLS。</div>`;
    return;
  }

  const totalBalance = households.reduce((acc, h) => acc + Number(h.balance_yuan || 0), 0);
  const totalDailyCost = households.reduce((acc, h) => acc + Number(h.forecast?.daily_cost || 0), 0);

  summary.innerHTML = `
    <span class="summary-pill tabular">${ICONS.home}<span>共 <strong>${households.length}</strong> 个户号</span></span>
    <span class="summary-pill tabular">${ICONS.wallet}<span>合计余额 <strong>${money(totalBalance)}</strong></span></span>
    <span class="summary-pill tabular">${ICONS.bolt}<span>合计日电费 <strong>${money(totalDailyCost)}</strong></span></span>
  `;

  grid.innerHTML = households
    .map((h, index) => {
      const forecast = h.forecast || {};
      const remain = forecast.remain_days;
      const status = powerStatus(remain);
      const caption = forecast.exhaust_date ? `预计 ${shortDate(forecast.exhaust_date)} 用完` : "等待有效日数据";
      const lastMonthText = h.last_month
        ? `${h.last_month.bill_month} · ${Number(h.last_month.usage_kwh || 0).toFixed(0)} kWh / ${money(h.last_month.fee_yuan)}`
        : h.amt_time
          ? `国网更新 ${h.amt_time.slice(5, 16)}`
          : "预付费电表";

      return `
        <article class="household-card">
          <div class="card-top">
            <div class="card-identity">
              <span class="meter-badge" aria-hidden="true">${ICONS.home}</span>
              <div>
                <h3 class="card-title">${esc(h.household_name || `户号尾号 ${h.cons_no_tail}`)}</h3>
                <p class="card-sub tabular">${esc(lastMonthText)}</p>
              </div>
            </div>
            <span class="status-tag ${status.tone}">${status.icon}<span>${esc(status.label)}</span></span>
          </div>

          <div class="household-hero">
            <div class="kpi-stack">
              <div class="kpi-item">
                <span class="kpi-icon teal" aria-hidden="true">${ICONS.wallet}</span>
                <div>
                  <div class="kpi-label">可用余额</div>
                  <div class="kpi-value tabular">${money(h.balance_yuan)}</div>
                  <div class="kpi-note tabular">估算日电费 ${money(forecast.daily_cost)}</div>
                </div>
              </div>

              <div class="kpi-item">
                <span class="kpi-icon amber" aria-hidden="true">${ICONS.bolt}</span>
                <div>
                  <div class="kpi-label">近 7 有效日合计</div>
                  <div class="kpi-value medium tabular">${Number(forecast.week_total || 0).toFixed(2)} kWh</div>
                  <div class="kpi-note tabular">日均 ${Number(forecast.avg_kwh || 0).toFixed(2)} kWh</div>
                </div>
              </div>
            </div>

            ${buildRunwayGauge({ days: remain, maxScale: 30, tone: status.tone, caption })}
          </div>

          <div class="chart-block">
            <div class="chart-head">
              <span class="chart-title">${ICONS.chart}<span>近 7 个有效日用电量（kWh）</span></span>
              <span class="chart-legend tabular">
                <span class="legend-item"><span class="legend-dash" aria-hidden="true"></span><span>日均 ${Number(forecast.avg_kwh || 0).toFixed(1)}</span></span>
                <span class="legend-item"><span class="legend-dot" aria-hidden="true"></span><span>峰值日</span></span>
              </span>
            </div>
            ${buildPowerBarChart(forecast.days || [], forecast.avg_kwh || 0, `hh-${index}`)}
          </div>

          <div class="meta-strip">
            <div class="meta-cell">
              <span class="meta-cell-label">${ICONS.price}<span>估算电价</span></span>
              <span class="meta-cell-value tabular">${Number(forecast.price || 0).toFixed(4)} 元/度</span>
            </div>
            <div class="meta-cell">
              <span class="meta-cell-label">${ICONS.receipt}<span>估算日电费</span></span>
              <span class="meta-cell-value tabular">${money(forecast.daily_cost)} / 天</span>
            </div>
            <div class="meta-cell">
              <span class="meta-cell-label">${ICONS.calendar}<span>最近有效日</span></span>
              <span class="meta-cell-value tabular">${esc(forecast.latest_date || "--")}</span>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

function unicomFlowStatus(remainDays, remainGb) {
  if (remainDays == null) return { tone: "neutral", label: "等待流量数据", icon: ICONS.signal };
  if (remainDays <= 3) return { tone: "danger", label: "流量告急", icon: ICONS.danger };
  if (remainGb < 10 || remainDays <= 7) return { tone: "warn", label: "注意余量", icon: ICONS.warn };
  return { tone: "ok", label: "流量充裕", icon: ICONS.check };
}

function renderUnicomSection(unicom) {
  const board = document.getElementById("unicom-board");
  const summary = document.getElementById("unicom-summary");
  const meta = document.getElementById("unicom-meta");

  if (!unicom || !unicom.has_data) {
    summary.innerHTML = "";
    meta.textContent = "话费余额、通用流量续航与套餐余量";
    board.innerHTML = `<div class="empty-card">暂无联通采集数据，等待每日采集任务写入 SLS。</div>`;
    return;
  }

  const forecast = unicom.forecast || {};
  const remainDays = forecast.remain_days;
  const remainGb = Number(unicom.general_remain_gb || 0);
  const usedGb = Number(forecast.used_gb || Number(unicom.general_used_mb || 0) / 1024);
  const flowStatus = unicomFlowStatus(remainDays, remainGb);
  const roleLabel = unicom.card_role === "vice" ? "副卡共享套餐" : "主卡套餐";

  meta.textContent = `${unicom.package_name || roleLabel}`;
  summary.innerHTML = `
    <span class="summary-pill tabular">${ICONS.sim}<span><strong>${esc(unicom.phone_mask || "未记录号码")}</strong> · ${esc(roleLabel)}</span></span>
    ${unicom.source_updated_at ? `<span class="summary-pill tabular">${ICONS.calendar}<span>源数据 ${esc(unicom.source_updated_at.slice(5, 16))}</span></span>` : ""}
  `;

  // Balance vs current month real fee bar
  const balanceVal = Number(unicom.balance_yuan || 0);
  const realFeeVal = Number(unicom.real_fee_yuan || 0);
  const totalFunds = Math.max(balanceVal + realFeeVal, 1);
  const remainFundPct = balanceVal > 0 ? Math.max(4, Math.min(100, (balanceVal / totalFunds) * 100)) : 0;
  const balanceBarTone = balanceVal < 30 ? "danger" : balanceVal < 80 ? "amber" : "blue";

  // Voice bar
  const voiceRemain = Number(unicom.voice_remain_min || 0);
  const voiceUsed = Number(unicom.voice_used_min || 0);
  const voiceTotal = Math.max(voiceRemain + voiceUsed, 1);
  const voiceRemainPct = Math.max(0, Math.min(100, (voiceRemain / voiceTotal) * 100));

  const smsExceed = Number(unicom.sms_exceed || 0);
  const smsText = smsExceed > 0 ? `超出 ${smsExceed.toFixed(0)} 条` : `剩余 ${Number(unicom.sms_remain || 0).toFixed(0)} 条`;

  const packs = unicom.packs || [];
  const packsHtml = packs.length
    ? `
      <div class="packs-block">
        <div class="packs-title-row">
          <span class="chart-title">${ICONS.layers}<span>流量包明细（共 ${packs.length} 项）</span></span>
          <span class="chart-legend">仅通用流量计入续航估算</span>
        </div>
        <div class="packs-grid">
          ${packs
            .map((pack) => {
              const kind = pack.flow_type === "exclusive" ? "exclusive" : pack.flow_type === "other" ? "other" : "general";
              const typeText = kind === "exclusive" ? "定向" : kind === "other" ? "其他" : "通用";
              const icon = kind === "exclusive" ? ICONS.compass : kind === "other" ? ICONS.sparkle : ICONS.globe;
              const isUnlimited = Boolean(pack.unlimited);
              const usedPct = isUnlimited
                ? 0
                : pack.used_percent > 0
                  ? Math.min(100, pack.used_percent)
                  : pack.total_mb > 0
                    ? Math.min(100, (pack.used_mb / pack.total_mb) * 100)
                    : 0;
              const fillWidth = isUnlimited ? 100 : usedPct > 0 ? Math.max(3, usedPct) : 0;
              const barColor = isUnlimited ? "teal" : usedPct >= 85 ? "danger" : usedPct >= 65 ? "amber" : kind === "exclusive" ? "cyan" : "blue";
              const remainLabel = isUnlimited ? "免流" : gbFromMb(pack.remain_mb);
              const subLeft = isUnlimited
                ? `已用 ${gbFromMb(pack.used_mb)}`
                : `已用 ${gbFromMb(pack.used_mb)} / 共 ${gbFromMb(pack.total_mb)}`;
              const subRight = isUnlimited ? "不限量" : `已用 ${Math.round(usedPct)}%`;

              return `
                <div class="pack-item">
                  <div class="pack-top">
                    <div class="pack-name-group">
                      <span class="pack-icon ${kind}" aria-hidden="true">${icon}</span>
                      <span class="pack-name" title="${esc(pack.pack_item || pack.pack_name)}">${esc(pack.pack_item || pack.pack_name)}</span>
                      <span class="pack-type-tag">${typeText}</span>
                    </div>
                    <span class="pack-remain tabular">${esc(remainLabel)}</span>
                  </div>
                  <div class="progress-track">
                    <div class="progress-fill ${barColor}" style="width: ${fillWidth.toFixed(1)}%"></div>
                  </div>
                  <div class="pack-bottom tabular">
                    <span>${esc(subLeft)}</span>
                    <span>${esc(subRight)}${pack.end_date ? ` · ${esc(pack.end_date)}` : ""}</span>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>
      </div>
    `
    : "";

  board.innerHTML = `
    <article class="unicom-card">
      <div class="card-top">
        <div class="card-identity">
          <span class="meter-badge" aria-hidden="true">${ICONS.sim}</span>
          <div>
            <h3 class="card-title">${esc(unicom.package_name || "中国联通套餐")}</h3>
            <p class="card-sub tabular">${esc(unicom.phone_mask || "未记录号码")} · ${esc(roleLabel)} · 本月第 ${esc(forecast.day_of_month || "--")} 天</p>
          </div>
        </div>
        <span class="status-tag ${flowStatus.tone}">${flowStatus.icon}<span>${esc(flowStatus.label)}</span></span>
      </div>

      <div class="unicom-top-grid">
        <div class="unicom-pillar">
          <div class="kpi-item">
            <span class="kpi-icon blue" aria-hidden="true">${ICONS.wallet}</span>
            <div>
              <div class="kpi-label">剩余可用话费</div>
              <div class="kpi-value tabular">${money(balanceVal)}</div>
              <div class="kpi-note tabular">本月已消费 ${money(realFeeVal)}${unicom.owed_yuan > 0 ? ` · 欠费 ${money(unicom.owed_yuan)}` : ""}</div>
            </div>
          </div>

          <div class="mini-progress-wrap">
            <div class="mini-progress-head tabular">
              <span>余额占比</span>
              <strong>${Math.round(remainFundPct)}% 可用${unicom.carry_yuan > 0 ? ` · 上月结转 ${money(unicom.carry_yuan)}` : ""}</strong>
            </div>
            <div class="progress-track">
              <div class="progress-fill ${balanceBarTone}" style="width: ${remainFundPct.toFixed(1)}%"></div>
            </div>
          </div>
        </div>

        <div class="unicom-pillar unicom-pillar-flow">
          <div class="kpi-stack">
            <div class="kpi-item">
              <span class="kpi-icon cyan" aria-hidden="true">${ICONS.globe}</span>
              <div>
                <div class="kpi-label">剩余通用流量</div>
                <div class="kpi-value tabular">${remainGb.toFixed(2)} GB</div>
                <div class="kpi-note tabular">本月已用 ${usedGb.toFixed(2)} GB</div>
              </div>
            </div>
            <div class="kpi-note tabular">
              日均 ${Number(forecast.avg_gb || 0).toFixed(2)} GB · 定向 ${Number(unicom.exclusive_remain_gb || 0).toFixed(0)} GB
            </div>
          </div>

          ${buildRunwayGauge({
            days: remainDays,
            maxScale: 15,
            tone: flowStatus.tone,
            caption: forecast.exhaust_date ? `预计 ${shortDate(forecast.exhaust_date)} 用完` : "等待流量数据",
          })}
        </div>

        <div class="unicom-pillar voice-sms-split">
          <div class="kpi-item">
            <span class="kpi-icon teal" aria-hidden="true">${ICONS.phone}</span>
            <div>
              <div class="kpi-label">剩余语音通话</div>
              <div class="kpi-value tabular">${voiceRemain.toFixed(0)} 分钟</div>
              <div class="kpi-note tabular">本月已用 ${voiceUsed.toFixed(0)} 分钟</div>
            </div>
          </div>

          <div class="mini-progress-wrap">
            <div class="mini-progress-head tabular">
              <span>语音余量</span>
              <strong>${Math.round(voiceRemainPct)}% 剩余</strong>
            </div>
            <div class="progress-track">
              <div class="progress-fill teal" style="width: ${voiceRemainPct.toFixed(1)}%"></div>
            </div>
          </div>

          <div class="inline-kv">
            <span class="inline-kv-label">${ICONS.message}<span>短信状态</span></span>
            <span class="inline-kv-val tabular" style="color: ${smsExceed > 0 ? "var(--warn)" : "var(--text)"}">${esc(smsText)}</span>
          </div>
        </div>
      </div>

      ${packsHtml}
    </article>
  `;
}

function renderPanel(panel) {
  const syncItems = renderSyncStrip(panel.power?.fetch, panel.unicom?.fetch);
  renderAlerts(panel, syncItems);
  renderPowerSection(panel.power);
  renderUnicomSection(panel.unicom);

  const generated = formatBeijingTime(panel.generated_at);
  document.getElementById("footer-updated").textContent = generated ? `看板更新于 ${generated}（北京时间）` : "已更新";
}

async function loadPanel() {
  try {
    const resp = await fetch(`/api/panel${tokenQuery()}`);
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
    }
    const panel = await resp.json();
    renderPanel(panel);
  } catch (err) {
    document.getElementById("subtitle").textContent = "读取面板数据失败，请检查访问口令或函数日志。";
    const stack = document.getElementById("alerts-stack");
    stack.hidden = false;
    stack.innerHTML = `<div class="alert-row danger">${ICONS.danger}<span>无法加载看板数据（${esc(err.message)}），1 小时后将自动重试。</span></div>`;
  }
}

loadPanel();
setInterval(loadPanel, REFRESH_MS);
