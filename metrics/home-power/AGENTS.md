# 家庭电量监控

本目录是电量监控的说明、采集代码和部署脚本。共用云资源、SLS 公共规范、打包与自动部署规则见仓库根目录 [AGENTS.md](../../AGENTS.md)，聚合展示看板见 [panels/web](../../panels/web/AGENTS.md)。

整理日期：2026-12-28（北京时间）

目标：监控家里电费余额和每天用电量，并估算余额大约哪天会用完，方便及时充值。

## 1. 结论

国家电网没有给个人开放的电量接口。可行做法是用社区项目 `sgcc-power` 读取网上国网里已经能看到的数据，再写入阿里云 SLS。前端展示由独立聚合看板 [panels/web](../../panels/web) 读取 SLS 后呈现余额、近 7 日用电与预估剩余天数。

已验证：用网上国网账号短信登录后，`sgcc-power` 能拉到 2 个户号的余额、日用电和月账单。

## 2. 数据从哪来

| 项目 | 说明 |
|---|---|
| 官方入口 | 网上国网 App、95598 网站。个人用户没有公开 API |
| 采用项目 | [XuXuebin/sgcc-power](https://github.com/XuXuebin/sgcc-power)，可单独运行，不依赖 Home Assistant |
| 登录方式 | 手机号 + 短信验证码，不保存密码 |
| 数据粒度 | 日用电、月账单、余额。不是实时功率 |
| 发布延迟 | 日电量通常晚 1 到 2 天 |
| 适用范围 | 国家电网覆盖地区。广东、广西、云南、贵州、海南走南方电网，不适用 |

先前评估过、但这次没有采用的方案：

- `tiejiang29/state_grid`：Home Assistant 集成，不能单独跑
- `Poiig/sgcc_electricity`：可单独跑，但走 95598 网页和验证码，维护成本更高
- `Become-ILLUSORY/sgcc-go`：可单独跑，但作者说明日用电主要靠累计值差分

## 3. 已取到的实测数据

同步时间：2026-12-28 01:46（北京时间）。账号下有 2 个预付费户号。

| 户号尾号 | 余额 | 最近有效日 | 上月电量 / 电费 | 预估剩余 |
|---|---|---|---|---|
| 292065 | ¥90.78 | 2026-12-25，46.21 kWh | 2026-11：226 kWh / ¥106.97 | 约 5.4 天 |
| 181065 | ¥337.41 | 2026-12-26，14.24 kWh | 2026-11：318 kWh / ¥171.18 | 约 52 天 |

尾号 `292065` 近一段时间有多天无用电记录，这些缺失日期按 `0 kWh` 计入近 7 日均值（未出数的 `pending` 日期不计入）。尾号 `181065` 的日数据更连续。

预估公式：

```text
近 7 日日均用电 = 以最近已发布日为终点的连续 7 天用电量平均值（无数据日期按 0 计入）
日电费 = 日均用电 × 电价
剩余天数 = 余额 ÷ 日电费
```

电价优先用上月账单均价，没有再用接口返回的 `avg_price`。

## 4. 登录态

`sgcc-power` 把登录会话写到数据目录：

- `config.enc`：登录令牌和手机号（未设置 `SGCC_PASSPHRASE` 时实际为明文）
- `latest.json`：最近一次快照
- `history.db`：历史用电、账单、余额

线上将该目录打包为 `sgcc-state/state.tar.gz`，存放在共用 OSS Bucket（见根目录 [AGENTS.md](../../AGENTS.md#1-共用云资源)）。采集函数运行时会先下载、再回写这份登录态。

令牌过期时，在本目录执行：

```bash
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py --phone <手机号>
```

## 5. SLS 专属字段与查询

公共字段、脱敏原则、`fetch_log` 规范与索引合并策略见根目录 [AGENTS.md](../../AGENTS.md#2-共用-sls-存储规范)。本 metric 固定 `metric: home-power`、`source: sgcc-power`。

### 公共扩展字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `event_type` | text | `balance` / `daily_usage` / `monthly_bill` / `fetch_log` |
| `household_id` | text | 户号摘要 |
| `cons_no_tail` | text | 户号尾号 |
| `household_name` | text | 脱敏展示名 |
| `account_mask` | text | 脱敏手机号 |

`__time__`：余额和取数日志用采集时刻；日用电用当天 00:00（北京时间）；月账单用该月 1 日 00:00。

### 余额 `balance`

| 字段 | 类型 | 说明 |
|---|---|---|
| `balance_yuan` | double | 可用余额 |
| `payable_yuan` | double | 应交金额 |
| `is_prepay` | long | 1 预付费，0 后付费 |
| `balance_mode` | text | `balance` |
| `amt_time` | text | 国网余额时间 |
| `avg_price` | double | 当前均价，元/kWh |
| `year_avg_price` | double | 年均价 |

### 日用电 `daily_usage`

| 字段 | 类型 | 说明 |
|---|---|---|
| `usage_date` | text | `YYYY-MM-DD` |
| `usage_kwh` | double | 当天总用电 |
| `valley_kwh` | double | 谷 |
| `flat_kwh` | double | 平 |
| `peak_kwh` | double | 峰 |
| `tip_kwh` | double | 尖 |
| `data_status` | text | `ready` / `pending` / `missing` |
| `source_updated_at` | text | 本次拉取时间 |

`data_status` 规则：已发布且电量大于 0 为 `ready`；仍在延迟窗口内（例如最近 2 天）为 `pending`；过了延迟窗口仍是 0 为 `missing`。统计和预估只使用 `ready`。

### 月账单 `monthly_bill`

| 字段 | 类型 | 说明 |
|---|---|---|
| `bill_month` | text | `YYYY-MM` |
| `usage_kwh` | double | 月电量 |
| `fee_yuan` | double | 月电费 |
| `avg_price` | double | 月电费 ÷ 月电量 |

### `fetch_log` 补充字段

在根目录公共 `fetch_log` 字段外，补充：

- `household_id` / `cons_no_tail`：户号级失败时填写，总日志可空
- `household_count`：本次识别到的户号数
- `balance_written` / `daily_written` / `bill_written`：成功写入条数

查询最近一次取数：

```sql
metric: home-power and event_type: fetch_log and stage: done |
SELECT status, household_count, balance_written, daily_written, error_code, error_message, duration_ms
FROM log
ORDER BY __time__ DESC
LIMIT 1
```

## 6. 费用估算

前提：2 个户号，FC 每天运行约 1 分钟、内存 512 MB，共用 Logstore 只开 1 个 Shard。

| 项目 | 月费 |
|---|---|
| FC 每天写一次 | 约 0.30 元。单小时有调用时最低按 0.01 元计 |
| SLS 存储和查询 | 约 0 到 0.10 元。数据量远低于免费额度 |
| 公网流量 | 通常可忽略 |
| 合计 | 大约 0.3 到 1 元 |

会把费用抬上去的情况：账号里 SLS 免费额度已被其他日志用完、Logstore 开了 2 个以上 Shard、为常驻运行 `sgcc-power` 另买常开 ECS。价格依据阿里云 2026 年 12 月公开计费说明，实际以账单为准。

## 7. 本地测试与部署

### 当前部署信息

| 项目 | 值 |
|---|---|
| FC 函数名 | `home-power-collector` |
| 触发节奏 | 每天 08:00（北京时间） |
| OSS 登录态对象 | `sgcc-state/state.tar.gz` |
| SLS 过滤值 | `metric: home-power`（共用 `home-monitor-metrics`） |

### 自动部署（GitHub Actions）

- 独立工作流位于 [.github/workflows/deploy-home-power.yml](../../.github/workflows/deploy-home-power.yml)：仅在 `metrics/home-power/**`（忽略 `*.md`）发生代码变更并合并到 `main` 时触发，不影响其他组件。
- 也可以在 GitHub Actions 页面选择 `Deploy home-power Collector` 手动触发 `workflow_dispatch`（可选勾选 `invoke_collector` 部署后立即取数）。
- 构建依赖：Python 3.12 + Go（用于编译 `sgcc-power`）。
- 专属可选 Variables（共用配置见根目录 [AGENTS.md](../../AGENTS.md#4-共用打包与自动部署)）：
  - `FC_POWER_COLLECTOR`（默认 `home-power-collector`）
  - `POWER_SLS_LOGSTORE`（默认回退到 `SLS_LOGSTORE` / `home-monitor-metrics`）

### 本地测试

```bash
cd metrics/home-power
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
```

### 手动部署

需要已开通 SLS、OSS、FC，并准备拥有相应权限的 RAM 用户 AccessKey（`scripts/deploy.py` 会将打包产物分片上传至 `oss://<OSS_BUCKET>/fc-packages/<FC_COLLECTOR>.zip`，打包依赖说明见根目录 [AGENTS.md](../../AGENTS.md#4-共用打包与自动部署)）：

```bash
cd metrics/home-power
export ALIBABA_CLOUD_ACCESS_KEY_ID=...
export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export ALIYUN_REGION=cn-hangzhou

python3 -m pip install -r requirements-dev.txt
bash scripts/build_sgcc_power.sh
python3 scripts/package.py
python3 scripts/deploy.py
```

部署完成后，若提示登录过期，用 `scripts/login.py --phone <手机号>` 完成短信登录并回写 OSS；展示面板由 [panels/web](../../panels/web) 单独部署。

## 8. 目录

| 路径 | 内容 |
|---|---|
| `AGENTS.md` | 本说明 |
| `src/` | 采集与 SLS 写入 |
| `scripts/` | 构建、打包、部署、登录 |
| `tests/` | 映射和预估测试 |
