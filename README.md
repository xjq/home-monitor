# 家庭监控

从不同数据源接入家庭数据，写入阿里云 SLS，再通过网页面板查看。

各监控项按目录分开，都放在 `metrics/` 下：

| 目录 | 内容 |
|---|---|
| [metrics/home-power](metrics/home-power) | 电量监控：方案、采集、面板、部署脚本 |
| [metrics/unicom-bill](metrics/unicom-bill) | 联通话费和流量监控：方案、采集、面板、部署脚本 |

## 电量监控

用 [sgcc-power](https://github.com/XuXuebin/sgcc-power) 读取网上国网的余额、日用电和月账单，由函数计算每天取数一次，面板按小时刷新。

详细字段、取数日志和费用估算见 [metrics/home-power/home-power-monitor-plan.md](metrics/home-power/home-power-monitor-plan.md)。

### 本地测试

```bash
cd metrics/home-power
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
```

### 部署到阿里云

需要已开通日志服务、对象存储和函数计算，并准备 RAM 用户 AccessKey（需能创建 SLS、OSS、FC、RAM 角色）。

默认资源名给各个 metric 复用：SLS Project `home-monitor-xjq`，OSS Bucket `home-monitor-secret`。电量监控使用 Logstore `home-monitor-electric`。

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

部署完成后：

1. 打开输出里的面板地址
2. 如果提示登录过期，在面板里用网上国网手机号收取验证码并登录
3. 函数计算会在每天 08:00（北京时间）自动取数

登录令牌保存在 OSS，不写入 SLS。面板默认带访问口令，不要把完整地址发到公开场合。

## 联通话费和流量监控

用联通 App 登录接口读取话费余额和套餐余量，由函数计算每天取数一次，面板按小时刷新。登录需要先完成官方安全验证，再收取短信验证码。

详细字段、取数日志和费用估算见 [metrics/unicom-bill/unicom-bill-monitor-plan.md](metrics/unicom-bill/unicom-bill-monitor-plan.md)。

### 本地测试

```bash
cd metrics/unicom-bill
python3 -m pip install -r requirements-dev.txt
PYTHONPATH=src pytest
python3 scripts/local_dashboard.py
```

### 部署到阿里云

与电量监控共用 SLS Project `home-monitor-xjq` 和 OSS Bucket `home-monitor-secret`。联通监控使用 Logstore `home-monitor-unicom`。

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

1. 打开输出里的面板地址
2. 如果提示登录过期，在面板输入手机号，完成滑块或点选验证，再填写短信验证码
3. 函数计算会在每天 08:00（北京时间）自动取数

登录令牌保存在 OSS，不写入 SLS。面板默认带访问口令，不要把完整地址发到公开场合。
