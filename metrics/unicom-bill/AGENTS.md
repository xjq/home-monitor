# 联通话费和流量监控

本目录是联通话费和流量监控的采集说明、采集代码和部署脚本。项目总览见仓库根目录 [AGENTS.md](../../AGENTS.md)，方案细节见 [unicom-bill-monitor-plan.md](unicom-bill-monitor-plan.md)，聚合展示面板见 [panels/web](../../panels/web/AGENTS.md)。

用联通 App 登录接口读取话费余额和套餐余量，由函数计算每天取数一次，写入阿里云 SLS。

与电量监控共用 SLS Project `home-monitor-xjq`、共用 Logstore `home-monitor-metrics`（1 个 Shard，通过 `metric: unicom-bill` 区分）和 OSS Bucket `home-monitor-secret`，登录态对象前缀 `unicom-state`。

## 本地测试

```bash
cd metrics/unicom-bill
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
```

## 部署到阿里云

需要已开通日志服务、对象存储和函数计算，并准备 RAM 用户 AccessKey。

```bash
cd metrics/unicom-bill
export ALIBABA_CLOUD_ACCESS_KEY_ID=...
export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...
export ALIYUN_REGION=cn-hangzhou

python3 -m pip install -r requirements-dev.txt
python3 scripts/package.py
python3 scripts/deploy.py
```

部署完成后：

1. 如果提示登录过期，在本地使用 `scripts/login.py` 完成短信登录并同步登录态到 OSS
2. 函数计算会在每天 08:00（北京时间）自动取数
3. 展示面板由独立的 [panels/web](../../panels/web) 聚合呈现

登录令牌保存在 OSS，不写入 SLS。
