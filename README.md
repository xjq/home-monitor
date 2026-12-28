# 家庭监控

从不同数据源接入家庭数据，写入阿里云 SLS，再通过网页面板查看。

各监控采集项按目录分开放在 `metrics/` 下，聚合看板按终端类型放在 `panels/` 下：

| 目录 | 内容 |
|---|---|
| [metrics/home-power](metrics/home-power) | 电量监控：说明、方案、采集、部署脚本 |
| [metrics/unicom-bill](metrics/unicom-bill) | 联通话费和流量监控：说明、方案、采集、部署脚本 |
| [panels/web](panels/web) | 网页只读聚合看板：聚合电量与联通话费流量 |

## 文档索引

- **共用规范与自动部署公共配置**：[AGENTS.md](AGENTS.md)
- **电量监控**：[metrics/home-power/AGENTS.md](metrics/home-power/AGENTS.md)
- **联通话费和流量监控**：[metrics/unicom-bill/AGENTS.md](metrics/unicom-bill/AGENTS.md)
- **网页聚合看板**：[panels/web/AGENTS.md](panels/web/AGENTS.md)

## 自动部署到阿里云 FC

工作流位于 [.github/workflows/deploy-fc.yml](.github/workflows/deploy-fc.yml)：每次 PR 合并到 `main` 且包含代码变更（忽略纯 `*.md` 文档改动）时，会自动运行单元测试、按目录增量打包并部署对应组件到阿里云函数计算 FC；也支持在 GitHub Actions 页面通过 `workflow_dispatch` 手动触发。

共用云资源与 GitHub Actions 公共配置见 [AGENTS.md](AGENTS.md#4-共用打包与自动部署)，各组件的专属部署参数与手动部署步骤见各自目录下的 `AGENTS.md`。
