# 家庭监控网页看板

本目录是独立的只读网页聚合看板，聚合多个 metric 的 SLS 数据并在同一页面直观展示，对应一个独立的 FC 函数。项目总览见仓库根目录 [AGENTS.md](../../AGENTS.md)。

## 聚合数据源

| Metric | SLS Logstore（默认） | `metric` 过滤 | 展示内容 |
|---|---|---|---|
| 家庭电量 | `home-monitor-metrics` | `home-power` | 全屋户号同屏平铺、余额、预估剩余天数折线图、近 7 日柱状图与日均参考线（缺失日期按 0 计入） |
| 联通话费和流量 | `home-monitor-metrics` | `unicom-bill` | 话费余额与本月消费占比、通用流量续航环形图、语音/短信余量、各流量包进度条 |

所有数据源共用 SLS Project `home-monitor-xjq` 和共用 Logstore `home-monitor-metrics`，查询时按 `metric` 字段过滤。单个指标查询异常时仅在对应板块提示，不影响其他指标展示。

## 设计原则

- 纯只读看板：不包含分页、户号切换按钮或登录表单，所有户号与指标同屏一目了然。
- 登录态过期时仅在顶部状态条和提醒区提示，登录操作由各 metric 各自的命令行脚本完成（例如 `metrics/home-power/scripts/login.py`、`metrics/unicom-bill/scripts/login.py`）。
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

```bash
cd panels/web
export ALIBABA_CLOUD_ACCESS_KEY_ID=...
export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export ALIYUN_REGION=cn-hangzhou

python3 -m pip install -r requirements-dev.txt
python3 scripts/package.py
python3 scripts/deploy.py
```

默认部署为 FC 函数 `home-monitor-web-panel`（可通过 `FC_DASHBOARD` 覆盖），仅申请对两个 SLS Logstore 的只读权限，不读写 OSS。面板默认带访问口令，不要把含 `?token=` 的完整地址发到公开场合。
