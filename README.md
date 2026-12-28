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

每个 metric / panel 拥有各自独立的 GitHub Actions 工作流，仅在对应目录的代码变更合并到 `main` 时（忽略纯 `*.md` 文档改动）触发单节点测试、打包与部署，也可以在 Actions 页面按组件单独手动触发：

| 组件 | 工作流 | 部署说明与配置 |
|---|---|---|
| 家庭电量采集 | [.github/workflows/deploy-home-power.yml](.github/workflows/deploy-home-power.yml) | [metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md#9-本地测试和部署) |
| 联通话费与流量采集 | [.github/workflows/deploy-unicom-bill.yml](.github/workflows/deploy-unicom-bill.yml) | [metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md#部署到阿里云) |
| 网页聚合看板 | [.github/workflows/deploy-web-panel.yml](.github/workflows/deploy-web-panel.yml) | [panels/web/AGENTS.md](panels/web/AGENTS.md#部署到阿里云) |

所有组件共用仓库 `Settings → Secrets and variables → Actions` 中的 `ALIBABA_CLOUD_ACCESS_KEY_ID` 和 `ALIBABA_CLOUD_ACCESS_KEY_SECRET`，其余组件级变量与部署细节见各自的 `AGENTS.md`。
