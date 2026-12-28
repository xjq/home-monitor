# 家庭监控

从不同数据源接入家庭数据，写入阿里云 SLS，再通过网页面板查看。

各监控采集项按目录分开放在 `metrics/` 下，聚合看板按终端类型放在 `panels/` 下：

| 目录 | 内容 |
|---|---|
| [metrics/home-power](metrics/home-power) | 电量监控：说明、方案、采集、部署脚本 |
| [metrics/unicom-bill](metrics/unicom-bill) | 联通话费和流量监控：说明、方案、采集、部署脚本 |
| [panels/web](panels/web) | 网页只读聚合看板：聚合电量与联通话费流量 |

## 电量监控

说明见 [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md)。

## 联通话费和流量监控

说明见 [metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md)。

## 网页聚合看板

说明见 [panels/web/AGENTS.md](panels/web/AGENTS.md)。

## 自动部署到阿里云 FC

工作流位于 [.github/workflows/deploy-fc.yml](.github/workflows/deploy-fc.yml)：每次 PR 合并到 `main` 且包含代码变更（忽略纯 `*.md` 文档改动）时，会自动运行单元测试、按目录增量打包并部署对应组件到阿里云函数计算 FC；也支持在 GitHub Actions 页面通过 `workflow_dispatch` 手动触发。

在仓库 `Settings → Secrets and variables → Actions` 配置：

- **Secrets（必填）**：
  - `ALIBABA_CLOUD_ACCESS_KEY_ID`
  - `ALIBABA_CLOUD_ACCESS_KEY_SECRET`
- **Secrets（可选）**：
  - `DASHBOARD_TOKEN`：网页看板访问口令（未设置时会自动保留已有 FC 函数中的口令，不会在更新时重置）
- **Variables（可选，均有默认值）**：
  - `ALIYUN_REGION`（默认 `cn-hangzhou`）
  - `SLS_PROJECT`（默认 `home-monitor-xjq`）
  - `POWER_SLS_LOGSTORE`（默认 `home-monitor-electric`）
  - `UNICOM_SLS_LOGSTORE`（默认 `home-monitor-unicom`）
  - `OSS_BUCKET`（默认 `home-monitor-secret`）
  - `FC_ROLE_NAME`（默认 `home-monitor-fc`）
  - `FC_POWER_COLLECTOR`（默认 `home-power-collector`）
  - `FC_UNICOM_COLLECTOR`（默认 `unicom-bill-collector`）
  - `FC_WEB_PANEL`（默认 `home-monitor-web-panel`）
