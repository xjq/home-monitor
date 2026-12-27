# 家庭监控

从不同数据源接入家庭数据，写入阿里云 SLS，再通过网页面板查看。

各监控项按目录分开，都放在 `metrics/` 下：

| 目录 | 内容 |
|---|---|
| [metrics/home-power](metrics/home-power) | 电量监控：说明、方案、采集、面板、部署脚本 |
| [metrics/unicom-bill](metrics/unicom-bill) | 联通话费和流量监控：方案 |

## 电量监控

说明见 [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md)。

## 联通话费和流量监控

方案见 [metrics/unicom-bill/unicom-bill-monitor-plan.md](metrics/unicom-bill/unicom-bill-monitor-plan.md)。采集代码尚未落地。
