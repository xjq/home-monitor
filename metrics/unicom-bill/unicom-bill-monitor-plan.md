# 联通话费和流量监控方案

整理日期：2026-12-28（北京时间）

目标：监控联通手机的话费余额和剩余流量，并估算通用流量大约哪天会用完，方便及时充值或加餐包。

## 1. 结论

中国联通没有给个人开放的话费、流量接口。可行做法是用联通 App 已有的登录和查询接口，读取 App 里已经能看到的余额和套餐余量，再写入阿里云 SLS。前端面板展示剩余话费、剩余通用流量，并自己估算通用流量还能用几天。

已验证：用号码 `186****8046` 完成官方安全验证和短信登录后，能拉到话费余额、本月实时话费、通用流量、定向流量、语音和短信余量。`token_online` 可通过 `onLine.htm` 续期；本次试用里连续续期后再次查询成功。

这个号是副卡。面板上的剩余通用流量是家庭共享池的剩余量，不是这张副卡单独的额度。

## 2. 数据从哪来

| 项目 | 说明 |
|---|---|
| 官方入口 | 中国联通 App、网上营业厅、微信小程序。个人用户没有公开 API |
| 采用方式 | 联通 App 登录链路：官方安全验证 + 短信验证码，再用会话 Cookie 查询余量 |
| 登录方式 | 手机号 + 官方滑块或点选验证 + 短信验证码，不保存服务密码 |
| 数据粒度 | 当前余额、本月实时话费、套餐余量。不是逐条通话或上网详单 |
| 更新延迟 | 接近实时。本次两次查询间隔约 3 分钟，已用流量从 101740.95 MB 变为 101740.97 MB |
| 适用范围 | 中国联通个人手机号。本次实测号码归属北京，且为融合套餐副卡 |

查询接口：

| 用途 | 接口 |
|---|---|
| 发送验证码前的安全验证 | `https://m.client.10010.com/mobileService/sendRadomNum.htm`，必要时打开 `https://img.client.10010.com/loginRisk/index.html` |
| 短信登录 | `https://m.client.10010.com/mobileService/radomLogin.htm` |
| 登录续期 | `https://m.client.10010.com/mobileService/onLine.htm` |
| 话费余额 | `https://m.client.10010.com/servicequerybusiness/balancenew/accountBalancenew.htm` |
| 套餐余量 | `https://m.client.10010.com/servicequerybusiness/operationservice/queryOcsPackageFlowLeftContentRevisedInJune` |
| 套餐档案 | `https://m.client.10010.com/servicequerybusiness/queryPackage/myPackage` |
| 首页总览 | `https://m.client.10010.com/mobileserviceimportant/home/queryUserInfoSeven` |

先前评估过、但这次没有作为长期采集主路径的方案：

- 短信发送 `CXYE` / `CXLL` 到 10010：能查到余额和流量，但不适合自动入库
- 微信小程序 `openid`：要先抓包，且 2026 年后请求里的 `openid` 已改为 RSA 密文
- Home Assistant 集成：能查数，但家庭监控项目不依赖 HA 常驻
- [yatotm/unicomvue](https://github.com/yatotm/unicomvue)：可单独跑查询面板，作者说明短信发送和短信登录尚未端到端验证。本次空探测时，其登录域名出现过 HTTP 522

本次实际跑通的是短信登录后的 App 查询接口。登录参考了社区对联通官方验证页的用法，查询字段以这次实测返回为准。

## 3. 已取到的实测数据

同步时间：2026-12-28 03:31（北京时间）。号码尾号 `8046`。

| 项目 | 实测值 |
|---|---|
| 套餐 | 冰激凌5G-A套餐149元光速版（北京） |
| 号码类型 | 副卡 `ViceCard` |
| 剩余话费 | ¥284.80 |
| 本月实时话费 | ¥159.10 |
| 上月结转 | ¥443.90 |
| 欠费 | ¥0.00 |
| 剩余通用流量 | 7.66 GB |
| 已用流量 | 101740.97 MB，约 99.36 GB |
| 剩余语音 | 945 分钟 |
| 短信 | 剩余 0 条，超出 1 条 |

流量包明细：

| 流量包 | 类型 | 总量 | 已用 | 剩余 |
|---|---|---|---|---|
| 套内国内流量 50 GB，冰激凌套餐 | 通用 | 58380.22 MB | 50540.96 MB | 7839.26 MB |
| 融合套餐翻倍流量包 50 GB | 通用 | 51200.00 MB | 51200.00 MB | 0 |
| 联通云盘专属定向流量 100 GB | 定向 | 102400.00 MB | 0 | 102400.00 MB |
| 腾讯游戏、手机电视免流 | 其他 | 不限量口径 | 0.03 MB | 不计入通用剩余 |

首页总览和余额、余量接口一致：剩余话费 ¥284.80，剩余通用流量 7.66 GB，剩余语音 945 分钟。首页流量项当时带了告警标记。

通用流量预估：

```text
本月已过天数 = 采集日的日期，例如 12 月 28 日就是 28
日均通用流量 = 本月已用通用流量 ÷ 本月已过天数
剩余天数 = 剩余通用流量 ÷ 日均通用流量
```

按 03:31 的实测值估算：

```text
日均通用流量 ≈ 99.36 GB ÷ 28 ≈ 3.55 GB
剩余天数 ≈ 7.66 ÷ 3.55 ≈ 2.2 天
```

这只是按本月至今的平均速度估算。月底前如果继续按这个速度用，通用流量会先于话费见底。定向流量 100 GB 不能算进通用剩余。

话费侧这次不估算“还能用几天”。套餐月费和实时话费已经发生，余额 ¥284.80 是否够用，要结合下月出账看，不能直接套用电量那套“余额 ÷ 日电费”。

## 4. 登录态

登录成功后需要保存这些会话材料，缺一项都可能查不到数：

- `token_online`：续期用
- `ecs_token` 和完整查询 Cookie：余量、余额接口实际靠会话 Cookie
- `desmobile`：续期参数
- `device_id`：登录设备标识

已实测：

- 短信登录成功后能查到余额和余量
- `onLine.htm` 续期成功
- 续期后再次查询，余额仍为 ¥284.80，通用流量仍为 7.66 GB

注意：

- `token_online` 大约 3 到 4 分钟就会过期。每天取数时先调用 `onLine.htm` 续期，再查询
- 本次只验证了短时间内连续续期，没有验证隔夜后是否还能直接查询。如果第二天续期失败，要重新做官方安全验证和短信登录
- 登录前通常要过联通官方验证页，可能是滑块，也可能是按顺序点选图标
- 社区示例里如果只根据“验证页已通过”就判定短信已发送，会出现页面显示成功、手机却收不到验证码的情况。只有联通明确返回成功，或用户确实收到验证码，才能进入登录
- 每月 1 日 0 点到 8 点是出账期，余额字段可能返回 `--`，这时应记为暂无数据，不要写成 0
- 会话文件只放在采集端本地或加密配置里，目录权限保持仅本机可读
- 登录令牌、Cookie、验证码、完整手机号都不要写入 SLS
- 查询页和采集服务不要直接暴露到公网

## 5. SLS 数据结构

用 1 个标准型共用 Logstore（`home-monitor-metrics`），1 个 Shard。用 `metric` 区分不同监控项，用 `event_type` 区分记录。SLS 只能追加，同一时刻的余量可以再写一条，查询时取最新一条。

电量监控和联通监控共用 SLS Project `home-monitor-xjq`、共用 Logstore `home-monitor-metrics` 和 OSS Bucket `home-monitor-secret`，避免多个 Logstore 产生额外的活跃 Shard 租用费。写入时必须带 `metric` 字段（电量监控为 `home-power`，联通监控为 `unicom-bill`），查询时按 `metric` 过滤；部署脚本更新索引时按字段增量合并。

不存完整手机号、副卡成员号码、机主姓名、登录令牌。

### 公共字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `metric` | text | 固定 `unicom-bill` |
| `event_type` | text | `balance` / `usage_snapshot` / `resource_pack` / `fetch_log` |
| `phone_id` | text | 手机号摘要 |
| `phone_tail` | text | 手机号尾号 |
| `phone_mask` | text | 脱敏手机号 |
| `card_role` | text | `primary` / `vice` |
| `package_name` | text | 套餐名 |
| `source` | text | 固定 `unicom-app` |
| `ingested_at` | long | 写入时间，Unix 秒 |

`__time__`：余额、余量快照、流量包和取数日志都用采集时刻。

### 余额 `balance`

| 字段 | 类型 | 说明 |
|---|---|---|
| `balance_yuan` | double | 当前可用余额，对应 `curntbalancecust` |
| `real_fee_yuan` | double | 本月实时话费，对应 `realfeecustnew` |
| `carry_yuan` | double | 上月结转 |
| `owed_yuan` | double | 欠费 |
| `billing_hold` | long | 1 表示出账期暂无余额 |

### 余量快照 `usage_snapshot`

一次取数写 1 条，给面板直接展示。

| 字段 | 类型 | 说明 |
|---|---|---|
| `general_remain_gb` | double | 剩余通用流量 |
| `general_used_mb` | double | 本月已用通用流量 |
| `exclusive_remain_gb` | double | 剩余定向流量 |
| `other_used_mb` | double | 免流等其他流量已用量 |
| `voice_remain_min` | double | 剩余语音，分钟 |
| `voice_used_min` | double | 已用语音，分钟 |
| `sms_remain` | double | 剩余短信 |
| `sms_exceed` | double | 超出短信 |
| `flow_warn` | long | 1 表示首页流量告警 |
| `source_updated_at` | text | 联通返回的查询时间 |

统计通用流量时只用通用包，不含定向包和免流。

### 流量包 `resource_pack`

每个资源包写 1 条，方便看是哪个包先用完。

| 字段 | 类型 | 说明 |
|---|---|---|
| `pack_name` | text | 资源包名称 |
| `pack_item` | text | 展示名，例如 `套内国内流量(50.00G)` |
| `flow_type` | text | `general` / `exclusive` / `other` |
| `total_mb` | double | 总量 |
| `used_mb` | double | 已用 |
| `remain_mb` | double | 剩余 |
| `used_percent` | double | 已用比例 |
| `end_date` | text | 到期说明，可能是 `长期有效` 或空 |
| `unlimited` | long | 1 表示不限量或免流 |

### 取数日志 `fetch_log`

每次 FC 取数都写一条日志，成功和失败都写。这样即使这次没有新的余额变化，也能知道任务有没有跑、失败原因是什么。

| 字段 | 类型 | 说明 |
|---|---|---|
| `run_id` | text | 本次取数编号 |
| `status` | text | `success` / `failed` |
| `stage` | text | `start` / `login` / `keepalive` / `fetch` / `write` / `done` |
| `balance_written` | long | 成功写入的余额条数 |
| `usage_written` | long | 成功写入的余量快照条数 |
| `pack_written` | long | 成功写入的流量包条数 |
| `duration_ms` | long | 本次耗时 |
| `error_code` | text | 失败分类，成功时为空 |
| `error_message` | text | 脱敏后的失败原因 |
| `login_expired` | long | 1 表示需要重新短信登录 |
| `billing_hold` | long | 1 表示处于出账期 |

`error_code` 建议固定这几类：

| 代码 | 含义 |
|---|---|
| `login_expired` | 登录态过期，需要重新安全验证和短信登录 |
| `captcha_required` | 需要重新完成官方安全验证 |
| `sms_unconfirmed` | 验证已通过，但联通没有确认短信下发 |
| `billing_hold` | 出账期暂不提供余额 |
| `upstream_timeout` | 联通接口超时 |
| `upstream_error` | 联通返回错误 |
| `parse_error` | 返回数据无法解析 |
| `sls_write_error` | 写入 SLS 失败 |
| `unknown` | 其他错误 |

日志里不写完整手机号、验证码、登录令牌、Cookie。`error_message` 只保留可排查的短句，例如 `登录已过期，请重新登录`。

查询最近一次取数：

```sql
metric: unicom-bill and event_type: fetch_log and stage: done |
SELECT status, balance_written, usage_written, pack_written, error_code, error_message, duration_ms
FROM log
ORDER BY __time__ DESC
LIMIT 1
```

面板顶部显示这条结果。如果最近一次是 `failed`，直接展示失败原因。如果超过 26 小时没有新的 `fetch_log`，提示“今日取数未执行”。

### 预测不入库

`forecast` 是算出来的当前结果，不是联通原始数据。SLS 不能按号码覆盖更新，所以不单独存预测表。前端打开页面时，用最新通用流量余量和本月已用流量现算。

如果以后要在没人打开页面时主动提醒，再加一个定时任务计算并发送通知。取数失败也可以用同一条通知通道发出去。

## 6. 写入和展示节奏

| 环节 | 节奏 | 原因 |
|---|---|---|
| 函数计算 FC | 每天写入 1 次 | 话费和剩余流量按天看就够，不必每小时采集 |
| 会话续期 | 每天取数前续期 1 次 | 取数本身一天一次；续期失败就记登录过期 |
| 监控面板 | 每小时刷新 1 次 | 方便查看，但不会比当天已写入的数据更新 |
| 预测 | 前端现算 | 不依赖 SLS 覆盖写 |

FC 最小实例数设为 0。每次启动后先 `onLine` 续期，再查余额和余量，最后把新的 `token_online` 和 Cookie 写回加密配置。登录令牌放在 FC 环境变量或加密配置里。

不要为了续期单独再买一台常开 ECS。每天取数已经够用。

每次取数结束时必须写 `fetch_log`。即使前面步骤失败，也要尽量把失败日志写进 SLS；如果连 SLS 都写不进去，至少把失败原因留在 FC 运行日志里。

## 7. 前端面板

页面只保留三件核心事：剩余话费、剩余通用流量、预估通用流量还能用几天。

布局：

1. 最近一次取数状态：成功或失败，以及失败原因
2. 号码和套餐名。副卡要标明共享套餐
3. 提醒条：通用流量剩余不超过 3 天，或剩余通用流量低于 10 GB，提示关注；话费低于 30 元提示充值
4. 三个主数字：当前余额、剩余通用流量、预估剩余天数
5. 流量包列表：通用包、定向包分开，标出已用完的包
6. 计算明细：本月已用通用流量、日均流量、剩余天数
7. 辅助信息：本月实时话费、剩余语音、短信超出

定向流量和免流不进入“还能用几天”的计算。副卡和主卡如果以后都接入，共享流量只展示一份，不把同一剩余量加两次。

## 8. 费用估算

前提：1 个手机号，FC 每天运行约 1 分钟、内存 512 MB，SLS 仪表盘每小时刷新，Logstore 只开 1 个 Shard。

| 项目 | 月费 |
|---|---|
| FC 每天写一次 | 约 0.30 元。单小时有调用时最低按 0.01 元计 |
| SLS 存储和查询 | 约 0 到 0.10 元。每天 1 条余额、1 条余量快照、几条流量包和取数日志，数据量仍远低于免费额度 |
| 公网流量 | 通常可忽略 |
| 合计 | 大约 0.3 到 1 元 |

会把费用抬上去的情况：

- 账号里 SLS 免费额度已被其他日志用完
- Logstore 开了 2 个以上 Shard
- 为了更勤续期或取数另买一台常开 ECS
- 把查询间隔缩到每小时或几分钟一次

价格依据阿里云 2026 年 12 月公开计费说明，实际以账单为准。

## 9. 后续落地顺序

1. 在阿里云创建联通专用 Logstore，按上面的字段建索引并打开统计
2. 编写采集程序：保存登录态，先续期，再拉取余额、余量和流量包，写入 SLS；每次取数都写 `fetch_log`
3. 做监控面板：每小时查询 SLS，前端计算通用流量剩余天数，并显示最近一次取数是否成功。面板刷新不会比当天已写入的数据更新
4. 登录过期时，在面板完成官方安全验证和短信登录。面板会嵌入联通官方验证页，也可能弹出腾讯验证窗口；通过后再填写短信验证码
5. 如需主动提醒，再加流量不足、话费不足和取数失败通知

采集代码、面板和部署脚本在本目录。登录令牌保存在 OSS `unicom-state` 前缀下，不写入 SLS。
