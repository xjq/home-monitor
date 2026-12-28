# 联通话费和流量监控

本目录是联通话费和流量监控的采集说明、采集代码和部署脚本。共用云资源、SLS 公共规范、打包与自动部署规则见仓库根目录 [AGENTS.md](../../AGENTS.md)，方案细节见 [unicom-bill-monitor-plan.md](unicom-bill-monitor-plan.md)，聚合展示面板见 [panels/web](../../panels/web/AGENTS.md)。

用联通 App 登录接口读取话费余额和套餐余量，由函数计算每天取数一次，写入阿里云 SLS（`metric: unicom-bill`）。

## 登录态

登录需要先完成官方安全验证，再收取短信验证码。登录态保存在共用 OSS Bucket（`home-monitor-secret`）下，对象前缀为 `unicom-state`，不写入 SLS。

令牌过期时，在本目录执行：

```bash
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py
```

## 本地测试

```bash
cd metrics/unicom-bill
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
```

## 部署到阿里云

### 当前部署信息

| 项目 | 值 |
|---|---|
| FC 函数名 | `unicom-bill-collector` |
| 触发节奏 | 每天 08:00（北京时间） |
| OSS 登录态前缀 | `unicom-state` |
| SLS 过滤值 | `metric: unicom-bill`（共用 `home-monitor-metrics`） |

### 自动部署（GitHub Actions）

- 独立工作流位于 [.github/workflows/deploy-unicom-bill.yml](../../.github/workflows/deploy-unicom-bill.yml)：仅在 `metrics/unicom-bill/**`（忽略 `*.md`）发生代码变更并合并到 `main` 时触发，不影响其他组件。
- 也可以在 GitHub Actions 页面选择 `Deploy unicom-bill Collector` 手动触发 `workflow_dispatch`（可选勾选 `invoke_collector` 部署后立即取数）。
- 构建依赖：Python 3.12。
- 专属可选 Variables（共用配置见根目录 [AGENTS.md](../../AGENTS.md#4-共用打包与自动部署)）：
  - `FC_UNICOM_COLLECTOR`（默认 `unicom-bill-collector`）
  - `UNICOM_SLS_LOGSTORE`（默认回退到 `SLS_LOGSTORE` / `home-monitor-metrics`）

### 手动部署

需要已开通 SLS、OSS、FC，并准备 RAM 用户 AccessKey（`scripts/deploy.py` 会将打包产物分片上传至 `oss://<OSS_BUCKET>/fc-packages/<FC_COLLECTOR>.zip`）：

```bash
cd metrics/unicom-bill
export ALIBABA_CLOUD_ACCESS_KEY_ID=...
export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export ALIYUN_REGION=cn-hangzhou

python3 -m pip install -r requirements-dev.txt
python3 scripts/package.py
python3 scripts/deploy.py
```

部署完成后：

1. 如果提示登录过期，在本地使用 `scripts/login.py` 完成安全验证与短信登录并同步登录态到 OSS。
2. 函数计算会在每天 08:00（北京时间）自动取数。
3. 展示面板由独立的 [panels/web](../../panels/web) 聚合呈现。
