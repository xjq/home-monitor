# 项目目标

做一个家庭监控项目：从不同数据源接入数据，用阿里云 SLS 存储数据，通过不同终端展示数据。

## 架构与协作约定

- 每个 metric 对应一个 FC 函数。
- 每种面板聚合多个 metric，也对应一个 FC 函数或一个 App。
- metric 所需的登录状态通过 agent 管理，不要通过代码管理。
- 对文档的修改可以直接推送到主分支；对代码的修改需要走 PR。

## 所有 Metric 共用规范

### 1. 共用云资源

| 资源 | 默认值 | 说明 |
|---|---|---|
| 地域（`ALIYUN_REGION`） | `cn-hangzhou` | 所有组件同地域部署 |
| SLS Project（`SLS_PROJECT`） | `home-monitor-xjq` | 所有 metric 共用 |
| SLS Logstore（`SLS_LOGSTORE`） | `home-monitor-metrics` | 1 个 Shard，避免多 Logstore 产生额外活跃 Shard 租用费 |
| OSS Bucket（`OSS_BUCKET`） | `home-monitor-secret` | 保存各 metric 登录态及部署代码包，按前缀隔离 |
| FC RAM 角色（`FC_ROLE_NAME`） | `home-monitor-fc` | 共用执行角色 |

### 2. 共用 SLS 存储规范

- 写入 SLS 时必须携带 `metric` 字段，取值与 `metrics/` 下目录名一致（如 `home-power`、`unicom-bill`）；查询时按 `metric` 过滤。
- SLS 只能追加写入；数据修正时再写入一条新记录，查询时按时间取最新一条。
- 部署脚本更新 SLS 索引时按字段增量合并，不覆盖其他 metric 的索引。
- 敏感信息脱敏：不写入完整手机号、完整户号/账号、验证码、登录令牌。
- 预测/推导类结果不入库，由展示层读取最新原始数据现算。
- 公共字段：`metric`、`event_type`、`source`、`ingested_at`（Unix 秒）。
- 每次采集运行必须写入 `event_type: fetch_log` 日志（成功和失败都写），至少包含 `run_id`、`status`（`success` / `partial` / `failed`）、`stage`（`start` / `login` / `fetch` / `write` / `done`）、`duration_ms`、`error_code`、`error_message`、`login_expired`。超过 26 小时没有新的 `fetch_log` 时，面板提示取数未执行。
- 通用 `error_code`：`login_expired`、`upstream_timeout`、`upstream_error`、`parse_error`、`sls_write_error`、`unknown`。

### 3. 共用登录态与采集节奏

- FC 最小实例数设为 0，默认每天 08:00（北京时间）执行一次采集；面板按小时刷新。
- 登录态持久化在 OSS `home-monitor-secret`，各 metric 使用独立对象前缀隔离，不写入 SLS。
- 令牌过期时，通过各 metric 自己的 `scripts/login.py` 完成验证并回写 OSS。

### 4. 共用打包与自动部署

- 打包时固定 `cryptography==42.0.8` 的 `manylinux2014` wheel，避免 FC 因 glibc 版本导致 `oss2` 导入失败；部署时通过 OSS（`fc-packages/<函数名>.zip`）上传代码包再更新 FC。
- 每个 metric / panel 维护各自独立的部署脚本（`scripts/deploy.py`）和独立的 GitHub Actions 工作流（`.github/workflows/deploy-<组件>.yml`），仅在对应目录的代码变更合并到 `main` 时（忽略纯 `*.md` 改动）触发单节点自动测试、打包与部署，不触发全量部署；也支持在 Actions 页面按组件单独 `workflow_dispatch` 手动触发。
- GitHub Actions 共用配置（`Settings → Secrets and variables → Actions`）：
  - **Secrets（必填）**：`ALIBABA_CLOUD_ACCESS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_SECRET`
  - **Variables（可选，均有默认值）**：`ALIYUN_REGION`、`SLS_PROJECT`、`SLS_LOGSTORE`、`OSS_BUCKET`、`FC_ROLE_NAME`、`SKIP_ENSURE_ROLE`
- 各组件专属的独立工作流、FC 函数名、构建步骤、环境变量与手动部署命令见各自目录下的 `AGENTS.md`。

## 模块索引

- **电量监控**：[metrics/home-power](metrics/home-power) — 见 [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md)
- **联通话费和流量监控**：[metrics/unicom-bill](metrics/unicom-bill) — 见 [metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md)
- **阿里云百炼 Token Plan 监控**：[metrics/aliyun-tokenplan](metrics/aliyun-tokenplan) — 见 [metrics/aliyun-tokenplan/AGENTS.md](metrics/aliyun-tokenplan/AGENTS.md)
- **网页聚合看板**：[panels/web](panels/web) — 见 [panels/web/AGENTS.md](panels/web/AGENTS.md)
