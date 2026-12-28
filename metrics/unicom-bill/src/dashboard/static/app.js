const state = { panel: null, challengeMobile: "", captchaAppId: "195809716" };

function tokenQuery() {
  const token = new URLSearchParams(location.search).get("token");
  return token ? `?token=${encodeURIComponent(token)}` : "";
}

function money(n) {
  return `¥${Number(n || 0).toFixed(2)}`;
}

function gbFromMb(n) {
  return `${(Number(n || 0) / 1024).toFixed(2)} GB`;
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
    showBanner(banner, `最近一次取数失败：${fetchInfo.error_message || fetchInfo.error_code || "未知原因"}`, "danger");
  }
  loginBox.hidden = !(fetchInfo.login_expired || fetchInfo.status === "failed" || fetchInfo.status === "missing");
}

function render() {
  const panel = state.panel;
  if (!panel) return;
  renderFetch(panel.fetch);
  const forecast = panel.forecast || {};
  const remain = forecast.remain_days;
  document.getElementById("balance").textContent = money(panel.balance_yuan);
  document.getElementById("real-fee").textContent = `本月话费 ${money(panel.real_fee_yuan)}`;
  document.getElementById("flow").textContent = `${Number(panel.general_remain_gb || 0).toFixed(2)} GB`;
  document.getElementById("flow-used").textContent = `本月已用 ${gbFromMb(panel.general_used_mb)}`;
  document.getElementById("remain").textContent = remain == null ? "--" : `${remain.toFixed(1)} 天`;
  document.getElementById("exhaust").textContent = forecast.exhaust_date ? `预计 ${forecast.exhaust_date} 用完` : "等待数据";
  const role = panel.card_role === "vice" ? "副卡共享套餐" : "套餐";
  document.getElementById("subtitle").textContent =
    `${panel.phone_mask || "未登录"} · ${panel.package_name || role} · 数据每天取一次`;

  const alert = document.getElementById("alert");
  if (remain != null && remain <= 3) {
    showBanner(alert, `通用流量按本月速度估算大约还能用 ${remain.toFixed(1)} 天，建议尽快加餐包。`, "danger");
  } else if (Number(panel.general_remain_gb || 0) < 10) {
    showBanner(alert, `剩余通用流量 ${Number(panel.general_remain_gb || 0).toFixed(2)} GB，请留意用量。`, "warn");
  } else if (Number(panel.balance_yuan || 0) < 30) {
    showBanner(alert, `剩余话费 ${money(panel.balance_yuan)}，建议充值。`, "warn");
  } else {
    showBanner(alert, "", "");
  }

  document.getElementById("packs").innerHTML = (panel.packs || [])
    .map((pack) => {
      const type = pack.flow_type === "exclusive" ? "定向" : pack.flow_type === "other" ? "其他" : "通用";
      const remainText = pack.unlimited ? "免流" : gbFromMb(pack.remain_mb);
      return `<tr><td>${pack.pack_item || pack.pack_name}</td><td>${type}</td><td>${remainText}</td></tr>`;
    })
    .join("");

  const rows = [
    ["本月已用通用流量", gbFromMb(forecast.used_gb * 1024)],
    ["本月已过天数", String(forecast.day_of_month || "--")],
    ["日均通用流量", `${Number(forecast.avg_gb || 0).toFixed(2)} GB`],
    ["剩余通用流量", `${Number(forecast.remain_gb || 0).toFixed(2)} GB`],
    ["预估剩余天数", remain == null ? "--" : `${remain.toFixed(1)} 天`],
    ["剩余语音", `${Number(panel.voice_remain_min || 0).toFixed(0)} 分钟`],
    ["短信超出", `${Number(panel.sms_exceed || 0).toFixed(0)} 条`],
  ];
  document.getElementById("detail").innerHTML = rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("");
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
  if (!resp.ok) throw new Error(data.error || data.message || "请求失败");
  return data;
}

function showCaptcha(challengeMobile) {
  state.challengeMobile = challengeMobile;
  const box = document.getElementById("captcha-box");
  box.hidden = false;
  const frame = document.getElementById("risk-frame");
  frame.src = "https://img.client.10010.com/loginRisk/index.html";
}

function openTencentCaptcha() {
  if (typeof window.TencentCaptcha !== "function" || !state.challengeMobile) return false;
  const captcha = new window.TencentCaptcha(state.captchaAppId, async (result) => {
    const msg = document.getElementById("login-msg");
    if (!result || result.ret !== 0) {
      msg.textContent = "安全验证已取消，可改用下方官方验证页。";
      return;
    }
    try {
      const data = await postJSON("/api/login/captcha", { ticket: result.ticket, rand_str: result.randstr });
      msg.textContent = data.message || "验证码已发送，请查看手机短信。";
      document.getElementById("captcha-box").hidden = true;
    } catch (err) {
      msg.textContent = err.message;
    }
  });
  captcha.show();
  return true;
}

window.addEventListener("message", async (event) => {
  const data = event.data || {};
  const frame = document.getElementById("risk-frame");
  if (data.code === "myLoad" && frame && frame.contentWindow && state.challengeMobile) {
    frame.contentWindow.postMessage(
      { mobile: state.challengeMobile, type: "10", mainDesc: "请完成安全验证" },
      "*",
    );
  }
  if (data.code === "0000" && data.resultToken) {
    const msg = document.getElementById("login-msg");
    try {
      const result = await postJSON("/api/login/captcha", { result_token: data.resultToken });
      msg.textContent = result.message || "验证码已发送，请查看手机短信。";
      document.getElementById("captcha-box").hidden = true;
    } catch (err) {
      msg.textContent = err.message;
    }
  }
});

document.getElementById("start-login").onclick = async () => {
  const phone = document.getElementById("phone").value.trim();
  const msg = document.getElementById("login-msg");
  try {
    const data = await postJSON("/api/login/start", { phone });
    if (data.status === "captcha_required") {
      state.captchaAppId = data.captcha_app_id || state.captchaAppId;
      showCaptcha(data.challenge_mobile || "");
      msg.textContent = "请完成安全验证。如果弹出验证窗口，按提示操作即可。";
      openTencentCaptcha();
      return;
    }
    msg.textContent = data.message || "验证码已发送，请查看手机短信。";
  } catch (err) {
    msg.textContent = err.message;
  }
};

document.getElementById("verify-sms").onclick = async () => {
  const phone = document.getElementById("phone").value.trim();
  const code = document.getElementById("sms-code").value.trim();
  const msg = document.getElementById("login-msg");
  try {
    await postJSON("/api/login/verify", { phone, code });
    msg.textContent = "登录成功，正在刷新数据。";
    await loadPanel();
  } catch (err) {
    msg.textContent = err.message;
  }
};

loadPanel();
setInterval(loadPanel, 60 * 60 * 1000);
