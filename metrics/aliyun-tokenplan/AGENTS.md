# 阿里云百炼 Token Plan 监控

本目录是阿里云百炼 Token Plan（个人版）额度消耗监控的说明、采集代码和部署脚本。共用云资源、SLS 公共规范、打包与自动部署规则见仓库根目录 [AGENTS.md](../../AGENTS.md)，聚合展示看板见 [panels/web](../../panels/web/AGENTS.md)。

## 1. 数据来源与接口

通过目标阿里云账号（如 `quanxi`）下已授权百炼控制台访问权限的只读 RAM 子账号 AK/SK，经由官方 `bailian-cli` 同款链路采集个人版实时额度：

1. **换取控制台短期令牌**：`POST https://modelstudio.cn-beijing.aliyuncs.com/modelstudio/cli/generateAccessToken`（`GenerateCLIAccessToken`，`2026-02-10`，ACS3-HMAC-SHA256 签名）
2. **百炼控制台 CLI 网关**（`POST https://bailian-cs.console.aliyun.com/cli/api.json?action=BroadScopeAspnGateway&product=sfm_bailian`）：
   - `zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/subscription`：套餐档位（如 `pro`）、状态、到期重置时间
   - `zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/usage`：本周期主套餐总 Credits、已用 Credits、比例与重置时间
   - `zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/addon/summary` 与 `addon/list`：额外用量包剩余 Credits、有效期与逐包状态
3. **月度 Token Plan 支出**：`GET https://modelstudio.cn-beijing.aliyuncs.com/modelstudio/billing/overview`（`GetBillingOverview`，`2026-02-10`），取 `subscription` 分组金额（含主套餐与额外用量包）

> 说明：RAM 子账号除在 RAM 侧授予只读权限外，还需由主账号在百炼控制台“权限管理/成员管理”中加入主账号空间，否则控制台网关会返回 `BailianGateway.Team.NotAuthorised`。

## 2. 凭据管理

目标账号的只读 RAM 凭据以 `tokenplan-state/state.tar.gz` 形式保存在共用 OSS Bucket（`home-monitor-secret`），不写入代码仓库，也不写入 SLS。

首次配置或轮换 AK 时，在本目录执行：

```bash
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py --csv /path/to/ram-user.csv --account-label quanxi
```

也可交互式输入 `--access-key-id` 与 `--access-key-secret`。脚本会先实时调用接口校验凭据有效性，再上传到 OSS。

## 3. SLS 数据结构

固定 `metric: aliyun-tokenplan`、`source: aliyun-modelstudio`，写入共用 Logstore `home-monitor-metrics`。

### 公共扩展字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `account_label` | text | 脱敏账号标签（如 `quanxi`） |
| `plan_tier` | text | 套餐档位（如 `pro`） |
| `instance_tail` | text | 主订阅实例尾号 |

### 配额快照 `usage_snapshot`

每次采集写入 1 条：

| 字段 | 类型 | 说明 |
|---|---|---|
| `sub_status` | text | 订阅状态（如 `VALID`） |
| `auto_renew` | long | `1` 自动续费，`0` 手动 |
| `cycle_start` / `cycle_end` | long | 当前订阅月起止 Unix 秒 |
| `plan_total_credits` | double | 主套餐周期总额度（Credits） |
| `plan_used_credits` | double | 主套餐已消耗（Credits） |
| `plan_remain_credits` | double | 主套餐剩余（Credits） |
| `plan_used_percent` | double | 主套餐已用百分比 |
| `promo_total_credits` / `promo_used_credits` | double | 赠送额度及已用 |
| `addon_active_count` | long | 生效中的额外用量包总数 |
| `addon_nonempty_count` | long | 仍有余量的额外用量包数量 |
| `addon_total_credits` | double | 生效额外用量包总额度 |
| `addon_remain_credits` | double | 额外用量包当前剩余总额度 |
| `addon_cycle_credits` | double | 计入本周期有效总池的额外包额度（剔除上周期已归零空包） |
| `addon_nearest_expire` | long | 最近一个额外包到期时间戳 |
| `bill_month` | text | 账单自然月（`YYYY-MM`） |
| `month_spend_yuan` | double | 当月 Token Plan 总支出（元） |

### 额外用量包明细 `addon_pack`

每个生效中的额外用量包写 1 条，记录 `addon_id_tail`、`addon_tier`、`total_credits`、`remain_credits`、`start_at`、`end_at`、`remaining_days`、`pack_status`。

### 取数日志 `fetch_log`

遵循根目录公共 `fetch_log` 字段，补充 `usage_written`、`addon_written`。

## 4. 本地测试与部署

### 当前部署信息

| 项目 | 值 |
|---|---|
| FC 函数名 | `aliyun-tokenplan-collector`（`0.25 vCPU / 256 MB`） |
| 触发节奏 | 每小时整点（`CRON_TZ=Asia/Shanghai 0 0 * * * *`） |
| OSS 凭据前缀 | `tokenplan-state` |
| SLS 过滤值 | `metric: aliyun-tokenplan`（共用 `home-monitor-metrics`） |

### 自动部署（GitHub Actions）

- 独立工作流位于 [.github/workflows/deploy-aliyun-tokenplan.yml](../../.github/workflows/deploy-aliyun-tokenplan.yml)：仅在 `metrics/aliyun-tokenplan/**`（忽略 `*.md`）发生代码变更并合并到 `main` 时触发。
- 支持在 GitHub Actions 页面选择 `Deploy aliyun-tokenplan Collector` 手动触发 `workflow_dispatch`（可选勾选 `invoke_collector` 部署后立即取数）。
- 专属可选 Variables：
  - `FC_TOKENPLAN_COLLECTOR`（默认 `aliyun-tokenplan-collector`）
  - `TOKENPLAN_SLS_LOGSTORE`（默认回退到 `SLS_LOGSTORE` / `home-monitor-metrics`）
  - `TOKENPLAN_CRON`（默认 `CRON_TZ=Asia/Shanghai 0 0 * * * *`）

### 本地测试

```bash
cd metrics/aliyun-tokenplan
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
```

### 手动部署

```bash
cd metrics/aliyun-tokenplan
export ALIBABA_CLOUD_ACCESS_KEY_ID=...
export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export ALIYUN_REGION=cn-hangzhou

python3 -m pip install -r requirements-dev.txt
python3 scripts/package.py
python3 scripts/deploy.py
```
