# 联通话费和流量监控

本目录是联通话费和流量监控的全部说明、采集代码、面板和部署脚本。项目总览见仓库根目录 [AGENTS.md](../../AGENTS.md)。方案细节见 [unicom-bill-monitor-plan.md](unicom-bill-monitor-plan.md)。

用联通 App 登录接口读取话费余额和套餐余量，由函数计算每天取数一次，面板按小时刷新。登录需要先完成官方安全验证，再收取短信验证码。

与电量监控共用 SLS Project `home-monitor-xjq`、共用 Logstore `home-monitor-metrics`（1 个 Shard，通过 `metric: unicom-bill` 区分）和 OSS Bucket `home-monitor-secret`，登录态对象前缀 `unicom-state`。

函数计算默认域名 `*.fcapp.run` 在浏览器里会强制下载，面板走已备案自定义域名。当前电量面板域名是 HTTP，不要用 `https://`。`/app.js` 和 `/style.css` 可以不带口令加载，否则 HTTP 页面会因为脚本请求失败而显示空白。

## 本地测试

```bash
cd metrics/unicom-bill
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
python3 scripts/local_dashboard.py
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

1. 用自定义域名打开面板，不要用函数计算默认域名
2. 如果提示登录过期，在面板输入手机号，完成滑块或点选验证，再填写短信验证码
3. 函数计算会在每天 08:00（北京时间）自动取数

登录令牌保存在 OSS，不写入 SLS。面板默认带访问口令，不要把完整地址发到公开场合。
