# 项目目标

做一个家庭监控项目：从不同数据源接入数据，用阿里云 SLS 存储数据，通过不同终端展示数据。

## 约定

- 每个 metric 对应一个 FC 函数。
- 每种面板聚合多个 metric，也对应一个 FC 函数或一个 App。
- 所有 metric 共用同一个 SLS Project（`home-monitor-xjq`）、同一个 Logstore（`home-monitor-metrics`，1 个 Shard，避免多个 Logstore 产生额外的活跃 Shard 租用费）和同一个 OSS Bucket（`home-monitor-secret`）。写入 SLS 时必须带 `metric` 字段（与 `metrics/` 下目录名一致，如 `home-power`、`unicom-bill`），查询时按 `metric` 过滤；部署脚本更新索引时按字段增量合并，不覆盖其他 metric 的索引。
- 对文档的修改可以直接推送到主分支；对代码的修改需要走 PR。

## 电量监控

电量监控的说明、方案、采集代码、面板和部署脚本都在 [metrics/home-power](metrics/home-power)。具体见 [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md)。

## 联通话费和流量监控

联通话费和流量监控的说明、方案、采集代码、面板和部署脚本都在 [metrics/unicom-bill](metrics/unicom-bill)。具体见 [metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md)。
