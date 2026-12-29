# 家庭监控网页看板

本目录是独立的只读网页聚合看板，聚合多个 metric 的 SLS 数据并在同一页面直观展示，对应一个独立的 FC 函数。共用云资源与自动部署规则见仓库根目录 [AGENTS.md](../../AGENTS.md)。

## 聚合数据源

| Metric | SLS Logstore（默认） | `metric` 过滤 | 展示内容 |
|---|---|---|---|
| 家庭电量 | `home-monitor-metrics` | `home-power` | 全屋户号同屏平铺；左侧大字显示剩余可用天数、右侧大字显示余额（不展示具体用尽日期）；近 30 日用电柱状图（含日均参考线，缺失日期按 0 计入） |
| 联通话费和流量 | `home-monitor-metrics` | `unicom-bill` | 与 Token Plan 并列展示；本月通用流量理想消耗曲线（虚线）与实际消耗曲线（实线及差值着色）、重置时间与速度预测、左侧剩余百分比（配分段进度条与理想刻度）、右侧大字显示话费余额 |
| 阿里云 Token Plan | `home-monitor-metrics` | `aliyun-tokenplan` | 与联通并列展示；将主套餐与生效额外用量包合并至同一张订阅周期理想/实际消耗曲线（Credits 均以“万”为单位，底部虚线标出额外包缓冲区分界）、重置时间与预计用完时间、左侧剩余百分比与分段进度条、右侧大字显示当月 Token Plan 支出 |

所有数据源共用 SLS Project `home-monitor-xjq` 和共用 Logstore `home-monitor-metrics`，查询时按 `metric` 字段过滤。单个指标查询异常时仅在对应板块提示，不影响其他指标展示。

## 设计原则

- 纯只读看板：不包含分页、户号切换按钮或登录表单，所有户号与指标同屏一目了然。
- 登录态过期时仅在顶部状态条和提醒区提示，登录操作由各 metric 各自的命令行脚本完成（例如 `metrics/home-power/scripts/login.py`、`metrics/unicom-bill/scripts/login.py`、`metrics/aliyun-tokenplan/scripts/login.py`）。
- 静态资源 `/app.js`、`/style.css` 不需要携带访问口令，避免 HTTP 自定义域名下脚本加载失败。
- 页面每小时自动拉取 `/api/panel` 刷新一次。

## 本地预览和测试

```bash
cd panels/web
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
python3 scripts/local_dashboard.py
```

本地预览服务默认监听 `http://127.0.0.1:8080`（可通过 `PORT` 环境变量修改），内置模拟的电量和联通数据。

## 部署到阿里云

### 当前部署信息

| 项目 | 值 |
|---|---|
| FC 函数名 | `home-monitor-web-panel`（手动部署可用 `FC_DASHBOARD` 覆盖，配置 `0.25 vCPU / 256 MB`） |
| 权限范围 | 运行时仅申请共用 SLS Logstore `home-monitor-metrics` 只读权限，不读写 OSS；部署期通过 OSS 上传代码包 |
| 访问方式 | 已备案自定义域名（避免 FC 默认 `*.fcapp.run` 域名在浏览器里触发下载）；带访问口令 |

### 自动部署（GitHub Actions）

- 独立工作流位于 [.github/workflows/deploy-web-panel.yml](../../.github/workflows/deploy-web-panel.yml)：仅在 `panels/web/**`（忽略 `*.md`）发生代码变更并合并到 `main` 时触发，不影响其他组件。
- 也可以在 GitHub Actions 页面选择 `Deploy Unified Web Panel` 手动触发 `workflow_dispatch`。
- 构建依赖：Python 3.12。
- 专属配置（共用配置见根目录 [AGENTS.md](../../AGENTS.md#4-共用打包与自动部署)）：
  - **Secret（可选）**：`DASHBOARD_TOKEN`（网页看板访问口令；未设置时会保留已有 FC 函数中的口令，不在更新时重置）
  - **Variables（可选）**：
    - `FC_WEB_PANEL`（默认 `home-monitor-web-panel`，传给 `deploy.py` 的 `FC_DASHBOARD`）
    - `POWER_SLS_LOGSTORE`（默认回退到 `SLS_LOGSTORE` / `home-monitor-metrics`）
    - `UNICOM_SLS_LOGSTORE`（默认回退到 `SLS_LOGSTORE` / `home-monitor-metrics`）
    - `TOKENPLAN_SLS_LOGSTORE`（默认回退到 `SLS_LOGSTORE` / `home-monitor-metrics`）

### 手动部署

```bash
cd panels/web
export ALIBABA_CLOUD_ACCESS_KEY_ID=...
export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export ALIYUN_REGION=cn-hangzhou

python3 -m pip install -r requirements-dev.txt
python3 scripts/package.py
python3 scripts/deploy.py
```

面板默认带访问口令，不要把含 `?token=` 的完整地址发到公开场合。
