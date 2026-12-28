# 项目目标

做一个家庭监控项目：从不同数据源接入数据，用阿里云 SLS 存储数据，通过不同终端展示数据。

## 约定

- 每个 metric 对应一个 FC 函数。
- 每种面板聚合多个 metric，也对应一个 FC 函数或一个 App。
- 所有 metric 共用同一个 SLS Project（`home-monitor-xjq`）、同一个 Logstore（`home-monitor-metrics`，1 个 Shard，避免多个 Logstore 产生额外的活跃 Shard 租用费）和同一个 OSS Bucket（`home-monitor-secret`）。写入 SLS 时必须带 `metric` 字段（与 `metrics/` 下目录名一致，如 `home-power`、`unicom-bill`），查询时按 `metric` 过滤；部署脚本更新索引时按字段增量合并，不覆盖其他 metric 的索引。
- metric 所需的登录状态通过 agent 管理，不要通过代码管理。
- 对文档的修改可以直接推送到主分支；对代码的修改需要走 PR。
- 每个 metric 和 panel 维护各自独立的部署脚本（`scripts/deploy.py`）和独立的 GitHub Actions 工作流（`.github/workflows/deploy-<组件>.yml`），仅在对应目录代码变更合并到 `main` 时触发单节点自动测试和部署，不触发全量部署；具体部署说明和配置项见各目录的 `AGENTS.md`。

## 电量监控

电量监控的说明、方案、采集代码和部署脚本都在 [metrics/home-power](metrics/home-power)。具体见 [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md)。

## 联通话费和流量监控

联通话费和流量监控的说明、方案、采集代码和部署脚本都在 [metrics/unicom-bill](metrics/unicom-bill)。具体见 [metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md)。

## 网页聚合看板

网页只读看板聚合电量和联通两个数据源，位于 [panels/web](panels/web)。具体见 [panels/web/AGENTS.md](panels/web/AGENTS.md)。
