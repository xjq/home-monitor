const state = { panel: null, selected: null, codeKey: "" };

function tokenQuery() {
  const token = new URLSearchParams(location.search).get("token");
  return token ? `?token=${encodeURIComponent(token)}` : "";
}

function money(n) {
  return `¥${Number(n || 0).toFixed(2)}`;
}

function showBanner(el, text, tone) {
  el.hidden = !text;
  el.className = `banner ${tone || ""}`;
  el.textContent = text || "";
}

function renderFetch(fetchInfo) {
  const banner = document.getElementById("fetch-banner");
  const loginBox = document.getElementById("login-box");
  if (!fetchInfo) {
    showBanner(banner, "还没有取数记录。完成登录后会写入第一条数据。", "warn");
    loginBox.hidden = false;
    return;
  }
  if (fetchInfo.stale) {
    showBanner(banner, "今日取数未执行。如果超过 26 小时没有新日志，请检查函数计算定时任务。", "warn");
  } else if (fetchInfo.status === "success") {
    const when = fetchInfo.time
      ? new Date(fetchInfo.time * 1000).toLocaleString("zh-CN", { hour12: false, timeZone: "Asia/Shanghai" })
      : "";
    showBanner(banner, `最近一次取数成功${when ? " · " + when : ""}`, "ok");
  } else {
    showBanner(
      banner,
      `最近一次取数${fetchInfo.status === "partial" ? "部分成功" : "失败"}：${fetchInfo.error_message || fetchInfo.error_code || "未知原因"}`,
      fetchInfo.status === "partial" ? "warn" : "danger",
    );
  }
  loginBox.hidden = !(fetchInfo.login_expired || fetchInfo.status === "failed" || fetchInfo.status === "missing");
}

function renderHouseholds(households) {
  const nav = document.getElementById("households");
  nav.innerHTML = "";
  households.forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = item.household_name || `户号尾号 ${item.cons_no_tail}`;
    btn.className = item.household_id === state.selected ? "active" : "";
    btn.onclick = () => {
      state.selected = item.household_id;
      render();
    };
    nav.appendChild(btn);
  });
}

function renderChart(days) {
  const chart = document.getElementById("chart");
  chart.innerHTML = "";
  const max = Math.max(...days.map((d) => d.kwh), 1);
  days.forEach((day) => {
    const wrap = document.createElement("div");
    wrap.className = "bar-wrap";
    const value = document.createElement("div");
    value.className = "bar-value";
    value.textContent = day.kwh.toFixed(2);
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.style.height = `${Math.max(8, (day.kwh / max) * 160)}px`;
    bar.title = `${day.date}: ${day.kwh} kWh`;
    const label = document.createElement("div");
    label.className = "bar-label";
    label.textContent = day.date.slice(5);
    wrap.append(value, bar, label);
    chart.appendChild(wrap);
  });
}

function render() {
  const panel = state.panel;
  if (!panel) return;
  renderFetch(panel.fetch);
  const households = panel.households || [];
  if (!state.selected && households[0]) state.selected = households[0].household_id;
  renderHouseholds(households);
  const current = households.find((h) => h.household_id === state.selected) || households[0];
  const alert = document.getElementById("alert");
  if (!current) {
    showBanner(alert, "还没有户号数据。", "warn");
    return;
  }
  const forecast = current.forecast || {};
  const remain = forecast.remain_days;
  document.getElementById("balance").textContent = money(current.balance_yuan);
  document.getElementById("remain").textContent = remain == null ? "--" : `${remain.toFixed(1)} 天`;
  document.getElementById("exhaust").textContent = forecast.exhaust_date ? `预计 ${forecast.exhaust_date} 用完` : "等待有效日数据";
  document.getElementById("week-total").textContent = `${Number(forecast.week_total || 0).toFixed(2)} kWh`;
  document.getElementById("avg-kwh").textContent = `日均 ${Number(forecast.avg_kwh || 0).toFixed(2)} kWh`;
  document.getElementById("subtitle").textContent =
    `${current.household_name} · 数据来自网上国网，页面每小时可刷新一次。`;

  if (remain != null && remain <= 3) {
    showBanner(alert, `${current.household_name} 按近 7 个有效日估算，大约还能用 ${remain.toFixed(1)} 天，需要尽快充值。`, "danger");
  } else if (remain != null && remain <= 7) {
    showBanner(alert, `${current.household_name} 按近 7 个有效日估算，大约还能用 ${remain.toFixed(1)} 天，预计 ${forecast.exhaust_date} 前后需要充值。`, "warn");
  } else if (remain != null) {
    showBanner(alert, `${current.household_name} 按近 7 个有效日估算，大约还能用 ${remain.toFixed(0)} 天。`, "ok");
  } else {
    showBanner(alert, "", "");
  }

  renderChart(forecast.days || []);
  const rows = [
    ["近 7 个有效日均用电", `${Number(forecast.avg_kwh || 0).toFixed(2)} kWh`],
    ["估算电价", `${Number(forecast.price || 0).toFixed(4)} 元/kWh`],
    ["估算日电费", money(forecast.daily_cost)],
    ["当前余额", money(current.balance_yuan)],
    ["预估剩余天数", remain == null ? "--" : `${remain.toFixed(1)} 天`],
    ["最近有效数据日", forecast.latest_date || "--"],
  ];
  document.getElementById("detail").innerHTML = rows
    .map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`)
    .join("");
}

async function loadPanel() {
  const resp = await fetch(`/api/panel${tokenQuery()}`);
  if (!resp.ok) {
    document.getElementById("subtitle").textContent = "读取面板失败，请检查访问口令或函数日志。";
    return;
  }
  state.panel = await resp.json();
  render();
}

async function postJSON(path, body) {
  const resp = await fetch(`${path}${tokenQuery()}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.error || "请求失败");
  return data;
}

document.getElementById("send-sms").onclick = async () => {
  const phone = document.getElementById("phone").value.trim();
  const msg = document.getElementById("login-msg");
  try {
    const data = await postJSON("/api/login/sms", { phone });
    state.codeKey = data.code_key || "";
    msg.textContent = "验证码已发送，请查看手机短信。";
  } catch (err) {
    msg.textContent = err.message;
  }
};

document.getElementById("verify-sms").onclick = async () => {
  const phone = document.getElementById("phone").value.trim();
  const code = document.getElementById("sms-code").value.trim();
  const msg = document.getElementById("login-msg");
  try {
    await postJSON("/api/login/verify", { phone, code, code_key: state.codeKey });
    msg.textContent = "登录成功，正在刷新数据。";
    await loadPanel();
  } catch (err) {
    msg.textContent = err.message;
  }
};

loadPanel();
setInterval(loadPanel, 60 * 60 * 1000);
