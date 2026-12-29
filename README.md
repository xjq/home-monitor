# 家庭监控

从不同数据源接入家庭数据（目前包括家庭电量、联通话费和流量、阿里云百炼 Token Plan），写入阿里云 SLS，再通过网页看板集中查看。

本 README 只写**需要你本人做的操作**；面向 Agent 的架构规范、数据结构和代码约定见 [AGENTS.md](AGENTS.md)。

## 一、首次初始化（一次性）

### 1. 准备阿里云资源

1. 开通 **日志服务 SLS**、**对象存储 OSS**、**函数计算 FC**。
2. 创建一个 **RAM 用户** 并生成 AccessKey（需能创建/更新 SLS、OSS、FC 和 RAM 角色）。
3. 为网页看板准备一个**已备案的自定义域名**并绑定到看板 FC 函数（FC 默认域名 `*.fcapp.run` 在浏览器里会强制下载）。

### 2. 配置 GitHub Actions

在仓库 `Settings → Secrets and variables → Actions` 中添加：

- **Secrets**
  - `ALIBABA_CLOUD_ACCESS_KEY_ID`（必填）
  - `ALIBABA_CLOUD_ACCESS_KEY_SECRET`（必填）
  - `DASHBOARD_TOKEN`（可选，网页看板访问口令；不填时会保留 FC 上已有口令）
- **Variables（可选，均有默认值）**
  - 共用：`ALIYUN_REGION`（`cn-hangzhou`）、`SLS_PROJECT`（`home-monitor-xjq`）、`SLS_LOGSTORE`（`home-monitor-metrics`）、`OSS_BUCKET`（`home-monitor-secret`）、`FC_ROLE_NAME`（`home-monitor-fc`）、`SKIP_ENSURE_ROLE`（`0`）
  - 组件覆盖：`FC_POWER_COLLECTOR`（`home-power-collector`）、`FC_UNICOM_COLLECTOR`（`unicom-bill-collector`）、`FC_TOKENPLAN_COLLECTOR`（`aliyun-tokenplan-collector`）、`FC_WEB_PANEL`（`home-monitor-web-panel`）、`POWER_SLS_LOGSTORE`、`UNICOM_SLS_LOGSTORE`、`TOKENPLAN_SLS_LOGSTORE`、`TOKENPLAN_CRON`

## 二、登录与令牌过期处理

各数据源的登录态保存在 OSS，过期后需要你本人完成验证码/安全验证并同步回 OSS。

### 家庭电量（网上国网）

需要用网上国网绑定的手机号收取短信验证码：

```bash
cd metrics/home-power
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py --phone <手机号>
```

### 联通话费和流量

需要先完成官方滑块/点选安全验证，再填写短信验证码：

```bash
cd metrics/unicom-bill
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py
```

### 阿里云百炼 Token Plan

配置或轮换目标账号（如 `quanxi`）下具备百炼控制台成员权限的只读 RAM AccessKey：

```bash
cd metrics/aliyun-tokenplan
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py --csv /path/to/ram-user.csv --account-label quanxi
```

## 三、查看看板

- 使用绑定的**自定义域名**打开网页看板（不要用 `*.fcapp.run` 默认域名），并携带访问口令 `?token=<口令>`。
- **不要把带 `?token=` 的完整地址发到公开场合**。
- 看板每小时自动刷新；采集任务默认每天 08:00（北京时间）运行一次。
- 当看板顶部提示：
  - **登录已过期**：按上面的步骤重新运行对应 metric 的 `scripts/login.py`。
  - **取数失败 / 部分成功**：查看提示中的原因，或检查 GitHub Actions / 阿里云 FC 日志。
  - **超过 26 小时未执行**：确认 FC 定时触发器是否正常。

## 四、代码变更与部署

- **修改代码**：提交 PR，合并到 `main` 后，仅触发发生代码变更的组件对应的独立工作流（不触发全量部署）：
  - 家庭电量采集：[.github/workflows/deploy-home-power.yml](.github/workflows/deploy-home-power.yml)
  - 联通话费和流量采集：[.github/workflows/deploy-unicom-bill.yml](.github/workflows/deploy-unicom-bill.yml)
  - 阿里云 Token Plan 采集：[.github/workflows/deploy-aliyun-tokenplan.yml](.github/workflows/deploy-aliyun-tokenplan.yml)
  - 网页聚合看板：[.github/workflows/deploy-web-panel.yml](.github/workflows/deploy-web-panel.yml)
- **修改文档**（`*.md`）：可直接推送到 `main`，不会触发 FC 部署。
- **手动触发部署**：打开 GitHub → `Actions`，选择对应组件的工作流 → `Run workflow`；采集组件如需部署后立刻采一次数据，勾选“部署后立即触发一次取数”。

## 五、目录与详细说明

| 目录 | 说明 | 详细文档 |
|---|---|---|
| [metrics/home-power](metrics/home-power) | 家庭电量采集 | [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md) |
| [metrics/unicom-bill](metrics/unicom-bill) | 联通话费和流量采集 | [metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md) |
| [metrics/aliyun-tokenplan](metrics/aliyun-tokenplan) | 阿里云百炼 Token Plan 采集 | [metrics/aliyun-tokenplan/AGENTS.md](metrics/aliyun-tokenplan/AGENTS.md) |
| [panels/web](panels/web) | 网页只读聚合看板 | [panels/web/AGENTS.md](panels/web/AGENTS.md) |
| 根目录 | 共用规范与约定 | [AGENTS.md](AGENTS.md) |
