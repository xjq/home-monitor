# 家庭电量监控

本目录是电量监控的说明、采集代码和部署脚本。项目总览见仓库根目录 [AGENTS.md](../../AGENTS.md)，聚合展示看板见 [panels/web](../../panels/web/AGENTS.md)。

整理日期：2026-12-28（北京时间）

目标：监控家里电费余额和每天用电量，并估算余额大约哪天会用完，方便及时充值。

## 1. 结论

国家电网没有给个人开放的电量接口。可行做法是用社区项目 `sgcc-power` 读取网上国网里已经能看到的数据，再写入阿里云 SLS。前端展示由独立聚合看板 [panels/web](../../panels/web) 读取 SLS 后呈现余额、近 7 日用电与预估剩余天数。

已验证：用网上国网账号短信登录后，`sgcc-power` 能拉到 2 个户号的余额、日用电和月账单。登录态保存在 OSS，函数计算重启后不必立刻再收验证码。

当前已部署：

| 项目 | 值 |
|---|---|
| 地域 | `cn-hangzhou` |
| SLS Project | `home-monitor-xjq` |
| 共用 Logstore | `home-monitor-metrics`（`metric: home-power`） |
| OSS Bucket | `home-monitor-secret` |
| 登录态对象 | `sgcc-state/state.tar.gz` |
| 采集函数 | `home-power-collector`，每天 08:00（北京时间） |

SLS Project、共用 Logstore（`home-monitor-metrics`，1 个 Shard，避免多 Logstore 产生额外的活跃 Shard 租用费）和 OSS Bucket 都给其他 metric 复用，各 metric 用 `metric` 字段区分数据。聚合看板单独部署为独立 FC 函数，详见 [panels/web/AGENTS.md](../../panels/web/AGENTS.md)。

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

尾号 `292065` 近一段时间有多天显示 0。这些 0 更像是国网未出数，不能直接当成当天没用电。尾号 `181065` 的日数据更连续。

预估公式：

```text
近 7 个有效日均用电 = 最近 7 个已发布且大于 0 的日子的平均值
日电费 = 日均用电 × 电价
剩余天数 = 余额 ÷ 日电费
```

电价优先用上月账单均价，没有再用接口返回的 `avg_price`。

## 4. 登录态

`sgcc-power` 把登录会话写到数据目录：

- `config.enc`：登录令牌和手机号
- `latest.json`：最近一次快照
- `history.db`：历史用电、账单、余额

线上把这个目录打包成 `sgcc-state/state.tar.gz`，放到 OSS Bucket `home-monitor-secret`。采集函数和面板登录都会先下载、再回写这份登录态。

注意：

- 这个项目用短信登录，不保存密码。令牌过期后需要再收一次验证码
- 未设置 `SGCC_PASSPHRASE` 时，`config.enc` 实际是明文
- 登录令牌不要写入 SLS
- 面板带访问口令，不要把完整地址发到公开场合

令牌过期时，打开面板，用网上国网手机号收取验证码并登录。也可以在本目录执行：

```bash
export OSS_BUCKET=home-monitor-secret
export ALIYUN_REGION=cn-hangzhou
python3 scripts/login.py --phone <手机号>
```

## 5. SLS 数据结构

所有 metric 共用 1 个标准型 Logstore（`home-monitor-metrics`），1 个 Shard。用 `metric` 区分不同监控项，用 `event_type` 区分记录。SLS 只能追加，同一天数据被国网修正后可以再写一条，查询时取最新一条。部署脚本更新索引时按字段增量合并。

不存完整手机号、完整户号、登录令牌。

### 公共字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `metric` | text | 固定 `home-power` |
| `event_type` | text | `balance` / `daily_usage` / `monthly_bill` / `fetch_log` |
| `household_id` | text | 户号摘要 |
| `cons_no_tail` | text | 户号尾号 |
| `household_name` | text | 脱敏展示名 |
| `account_mask` | text | 脱敏手机号 |
| `source` | text | 固定 `sgcc-power` |
| `ingested_at` | long | 写入时间，Unix 秒 |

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

`data_status` 规则：

- 已发布且电量大于 0：`ready`
- 仍在延迟窗口内，例如最近 2 天：`pending`
- 过了延迟窗口仍是 0：`missing`

统计和预估只使用 `ready`。

### 月账单 `monthly_bill`

| 字段 | 类型 | 说明 |
|---|---|---|
| `bill_month` | text | `YYYY-MM` |
| `usage_kwh` | double | 月电量 |
| `fee_yuan` | double | 月电费 |
| `avg_price` | double | 月电费 ÷ 月电量 |

### 取数日志 `fetch_log`

每次 FC 取数都写一条日志，成功和失败都写。这样即使当天没有新余额、新电量，也能知道任务有没有跑、失败原因是什么。

一次取数写 1 条总日志。如果某个户号单独失败，再补 1 条户号级日志。

| 字段 | 类型 | 说明 |
|---|---|---|
| `run_id` | text | 本次取数编号，同一次运行的日志共用 |
| `status` | text | `success` / `partial` / `failed` |
| `stage` | text | `start` / `login` / `fetch` / `write` / `done` |
| `household_id` | text | 户号级失败时填写，总日志可空 |
| `cons_no_tail` | text | 户号尾号，总日志可空 |
| `household_count` | long | 本次识别到的户号数 |
| `balance_written` | long | 成功写入的余额条数 |
| `daily_written` | long | 成功写入的日用电条数 |
| `bill_written` | long | 成功写入的月账单条数 |
| `duration_ms` | long | 本次耗时 |
| `error_code` | text | 失败分类，成功时为空 |
| `error_message` | text | 脱敏后的失败原因 |
| `login_expired` | long | 1 表示需要重新短信登录 |

`status` 含义：

- `success`：两个户号都取到并写入
- `partial`：至少一个户号成功，另一个失败
- `failed`：整次取数失败，例如登录过期、国网超时、SLS 写入失败

`error_code` 建议固定这几类：

| 代码 | 含义 |
|---|---|
| `login_expired` | 登录态过期，需要重新短信验证 |
| `upstream_timeout` | 国网接口超时 |
| `upstream_error` | 国网返回错误 |
| `parse_error` | 返回数据无法解析 |
| `sls_write_error` | 写入 SLS 失败 |
| `unknown` | 其他错误 |

日志里不写完整手机号、完整户号、验证码、登录令牌。`error_message` 只保留可排查的短句，例如 `登录已过期，请重新登录`。

查询最近一次取数：

```sql
metric: home-power and event_type: fetch_log and stage: done |
SELECT status, household_count, balance_written, daily_written, error_code, error_message, duration_ms
FROM log
ORDER BY __time__ DESC
LIMIT 1
```

面板顶部显示这条结果。如果最近一次是 `failed` 或 `partial`，直接展示失败原因。如果超过 26 小时没有新的 `fetch_log`，也提示“今日取数未执行”。

### 预测不入库

`forecast` 是算出来的当前结果，不是国网原始数据。SLS 不能按户号覆盖更新，所以不单独存预测表。前端打开页面时，用最新余额和最近 7 个 `ready` 日现算。

如果以后要在没人打开页面时主动提醒，再加一个定时任务计算并发送通知。取数失败也可以用同一条通知通道发出去。

## 6. 写入和展示节奏

| 环节 | 节奏 | 原因 |
|---|---|---|
| 函数计算 FC | 每天写入 1 次 | 国网日电量一天最多新出一天 |
| 监控面板 | 每小时刷新 1 次 | 方便查看，但不会比当天已写入的数据更新 |
| 预测 | 前端现算 | 不依赖 SLS 覆盖写 |

FC 最小实例数设为 0。登录态放在 OSS，不放进 SLS。

每次取数结束时必须写 `fetch_log`。即使前面步骤失败，也要尽量把失败日志写进 SLS；如果连 SLS 都写不进去，至少把失败原因留在 FC 运行日志里。

## 7. 前端面板

电量数据已与其他监控项一起由独立看板 [panels/web](../../panels/web/AGENTS.md) 聚合展示。所有户号同屏平铺展示，不再由 metric 单独维护面板函数。

## 8. 费用估算

前提：2 个户号，FC 每天运行约 1 分钟、内存 512 MB，SLS 仪表盘每小时刷新，Logstore 只开 1 个 Shard。

| 项目 | 月费 |
|---|---|
| FC 每天写一次 | 约 0.30 元。单小时有调用时最低按 0.01 元计 |
| SLS 存储和查询 | 约 0 到 0.10 元。每天多几条取数日志，数据量仍远低于免费额度 |
| 公网流量 | 通常可忽略 |
| 合计 | 大约 0.3 到 1 元 |

会把费用抬上去的情况：

- 账号里 SLS 免费额度已被其他日志用完
- Logstore 开了 2 个以上 Shard
- 为了常驻运行 `sgcc-power` 另买一台常开 ECS

价格依据阿里云 2026 年 12 月公开计费说明，实际以账单为准。

## 9. 本地测试和部署

### 本地测试

```bash
cd metrics/home-power
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
```

### GitHub Actions 自动部署

独立工作流位于 [.github/workflows/deploy-home-power.yml](../../.github/workflows/deploy-home-power.yml)：仅在 `metrics/home-power/**`（忽略 `*.md`）或该工作流自身变更合并到 `main` 时触发，不会影响其他 metric 或 panel；也支持在 Actions 页面手动 `workflow_dispatch` 单独触发（可选 `invoke_collector` 部署后立即取数一次）。

在仓库 `Settings → Secrets and variables → Actions` 配置：

- **Secrets（必填）**：`ALIBABA_CLOUD_ACCESS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_SECRET`
- **Variables（可选，均有默认值）**：
  - `ALIYUN_REGION`（默认 `cn-hangzhou`）
  - `SLS_PROJECT`（默认 `home-monitor-xjq`）
  - `POWER_SLS_LOGSTORE` / `SLS_LOGSTORE`（默认 `home-monitor-metrics`）
  - `OSS_BUCKET`（默认 `home-monitor-secret`）
  - `FC_ROLE_NAME`（默认 `home-monitor-fc`）
  - `FC_POWER_COLLECTOR`（默认 `home-power-collector`）
  - `SKIP_ENSURE_ROLE`（默认 `0`；CI 子账号无 RAM 权限时自动跳过或可显式设为 `1`）

### 手动部署到阿里云

部署前需要已开通日志服务、对象存储和函数计算，并准备 RAM 用户 AccessKey。`scripts/deploy.py` 会将打包产物分片上传至 `oss://<OSS_BUCKET>/fc-packages/<FC_COLLECTOR>.zip`，再通过 OSS 位置创建或更新 FC 函数。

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

打包时固定 `cryptography==42.0.8` 的 manylinux2014 wheel，避免函数计算因 glibc 版本导入 `oss2` 失败。

部署完成后：

1. 如果提示登录过期，在本地使用 `scripts/login.py --phone <手机号>` 完成短信登录并回写 OSS
2. 函数计算会在每天 08:00（北京时间）自动取数
3. 展示面板由 [panels/web](../../panels/web) 单独部署

## 10. 目录

| 路径 | 内容 |
|---|---|
| `AGENTS.md` | 本说明 |
| `src/` | 采集与 SLS 写入 |
| `scripts/` | 构建、打包、部署、登录 |
| `tests/` | 映射和预估测试 |
