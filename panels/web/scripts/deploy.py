#!/usr/bin/env python3
"""Deploy the unified read-only web panel to Aliyun Function Compute."""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def require_ak() -> tuple[str, str]:
    ak = env("ALIBABA_CLOUD_ACCESS_KEY_ID") or env("ACCESS_KEY_ID")
    sk = env("ALIBABA_CLOUD_ACCESS_KEY_SECRET") or env("ACCESS_KEY_SECRET")
    if not ak or not sk:
        raise SystemExit(
            "缺少阿里云 AccessKey。请设置 ALIBABA_CLOUD_ACCESS_KEY_ID 和 ALIBABA_CLOUD_ACCESS_KEY_SECRET。"
        )
    return ak, sk


def tea_config(ak: str, sk: str, endpoint: str):
    from alibabacloud_tea_openapi import models as open_api_models

    return open_api_models.Config(access_key_id=ak, access_key_secret=sk, endpoint=endpoint)


def get_account_id(ak: str, sk: str) -> str:
    from alibabacloud_sts20150401.client import Client as StsClient
    from alibabacloud_tea_util import models as util_models

    client = StsClient(tea_config(ak, sk, "sts.aliyuncs.com"))
    resp = client.get_caller_identity_with_options(util_models.RuntimeOptions())
    return str(resp.body.account_id)


def ensure_role(
    ak: str,
    sk: str,
    role_name: str,
    project: str,
    logstores: list[str],
    region: str,
    account_id: str,
) -> str:
    from alibabacloud_ram20150501 import models as ram_models
    from alibabacloud_ram20150501.client import Client as RamClient
    from alibabacloud_tea_util import models as util_models

    client = RamClient(tea_config(ak, sk, "ram.aliyuncs.com"))
    runtime = util_models.RuntimeOptions()
    assume = {
        "Statement": [
            {
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {"Service": ["fc.aliyuncs.com"]},
            }
        ],
        "Version": "1",
    }
    try:
        client.get_role_with_options(ram_models.GetRoleRequest(role_name=role_name), runtime)
        print(f"RAM role exists: {role_name}")
    except Exception:
        client.create_role_with_options(
            ram_models.CreateRoleRequest(
                role_name=role_name,
                assume_role_policy_document=json.dumps(assume),
                description="home monitor function compute role",
            ),
            runtime,
        )
        print(f"created RAM role {role_name}")
        time.sleep(5)

    policy_name = f"{role_name}-web-panel-policy"
    resources = []
    for logstore in logstores:
        resources.append(f"acs:log:{region}:{account_id}:project/{project}/logstore/{logstore}")
        resources.append(f"acs:log:{region}:{account_id}:project/{project}/logstore/{logstore}/*")
    document = {
        "Version": "1",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["log:GetLogStoreLogs", "log:GetLogStore", "log:GetIndex"],
                "Resource": resources,
            }
        ],
    }
    try:
        client.get_policy_with_options(
            ram_models.GetPolicyRequest(policy_type="Custom", policy_name=policy_name),
            runtime,
        )
    except Exception:
        client.create_policy_with_options(
            ram_models.CreatePolicyRequest(
                policy_name=policy_name,
                policy_document=json.dumps(document),
                description="home monitor web panel read-only SLS access",
            ),
            runtime,
        )
    try:
        client.attach_policy_to_role_with_options(
            ram_models.AttachPolicyToRoleRequest(
                policy_type="Custom",
                policy_name=policy_name,
                role_name=role_name,
            ),
            runtime,
        )
    except Exception as exc:
        if "EntityAlreadyExists" not in str(exc) and "already" not in str(exc).lower():
            print(f"attach policy note: {exc}")
    return f"acs:ram::{account_id}:role/{role_name}"


def fc_client(ak: str, sk: str, region: str):
    from alibabacloud_fc20230330.client import Client as FcClient

    return FcClient(tea_config(ak, sk, f"fcv3.{region}.aliyuncs.com"))


def upload_code(ak: str, sk: str, region: str, bucket: str, zip_path: Path) -> str:
    import oss2

    key = f"fc-code/web-panel-{zip_path.name}"
    auth = oss2.Auth(ak, sk)
    oss_bucket = oss2.Bucket(auth, f"https://oss-{region}.aliyuncs.com", bucket)
    oss_bucket.put_object_from_file(key, str(zip_path))
    print(f"uploaded {zip_path.name} to oss://{bucket}/{key}")
    return key


def upsert_function(
    client,
    name: str,
    handler: str,
    role: str,
    env_vars: dict,
    timeout: int,
    memory: int,
    bucket: str,
    object_key: str,
) -> None:
    from alibabacloud_fc20230330 import models as fc_models
    from alibabacloud_tea_util import models as util_models

    runtime = util_models.RuntimeOptions()
    code = fc_models.InputCodeLocation(oss_bucket_name=bucket, oss_object_name=object_key)
    body_kwargs = dict(
        function_name=name,
        runtime="python3.12",
        handler=handler,
        timeout=timeout,
        memory_size=memory,
        cpu=0.5,
        disk_size=512,
        role=role,
        internet_access=True,
        environment_variables=env_vars,
        code=code,
        description="home monitor unified read-only web dashboard",
    )
    try:
        client.get_function_with_options(name, fc_models.GetFunctionRequest(), {}, runtime)
        update = fc_models.UpdateFunctionInput(
            runtime="python3.12",
            handler=handler,
            timeout=timeout,
            memory_size=memory,
            cpu=0.5,
            disk_size=512,
            role=role,
            internet_access=True,
            environment_variables=env_vars,
            code=code,
        )
        client.update_function_with_options(name, fc_models.UpdateFunctionRequest(body=update), {}, runtime)
        print(f"updated function {name}")
    except Exception:
        client.create_function_with_options(
            fc_models.CreateFunctionRequest(body=fc_models.CreateFunctionInput(**body_kwargs)),
            {},
            runtime,
        )
        print(f"created function {name}")


def ensure_http(client, function_name: str) -> str:
    from alibabacloud_fc20230330 import models as fc_models
    from alibabacloud_tea_util import models as util_models

    runtime = util_models.RuntimeOptions()
    trigger_name = "http"
    try:
        resp = client.get_trigger_with_options(function_name, trigger_name, {}, runtime)
        url = ""
        http = getattr(resp.body, "http_trigger", None)
        if http:
            url = getattr(http, "url_internet", "") or ""
        print(f"http trigger exists {url}")
        return url
    except Exception:
        pass
    config = json.dumps({"authType": "anonymous", "methods": ["GET"]})
    resp = client.create_trigger_with_options(
        function_name,
        fc_models.CreateTriggerRequest(
            body=fc_models.CreateTriggerInput(
                trigger_name=trigger_name,
                trigger_type="http",
                trigger_config=config,
            )
        ),
        {},
        runtime,
    )
    url = ""
    http = getattr(resp.body, "http_trigger", None)
    if http:
        url = getattr(http, "url_internet", "") or ""
    print(f"created http trigger {url}")
    return url


def existing_dashboard_token(client, function_name: str) -> str:
    from alibabacloud_fc20230330 import models as fc_models
    from alibabacloud_tea_util import models as util_models

    try:
        resp = client.get_function_with_options(
            function_name,
            fc_models.GetFunctionRequest(),
            {},
            util_models.RuntimeOptions(),
        )
        env_vars = getattr(resp.body, "environment_variables", None) or {}
        return str(env_vars.get("DASHBOARD_TOKEN") or "").strip()
    except Exception:
        return ""


def main() -> None:
    ak, sk = require_ak()
    region = env("ALIYUN_REGION", "cn-hangzhou")
    account_id = get_account_id(ak, sk)
    project = env("SLS_PROJECT", "home-monitor-xjq")
    power_logstore = env("POWER_SLS_LOGSTORE", "home-monitor-electric")
    unicom_logstore = env("UNICOM_SLS_LOGSTORE", "home-monitor-unicom")
    bucket = env("OSS_BUCKET", "home-monitor-secret")
    role_name = env("FC_ROLE_NAME", "home-monitor-fc")
    dashboard_name = env("FC_DASHBOARD", "home-monitor-web-panel")

    print(f"account={account_id} region={region}")
    role_arn = ensure_role(ak, sk, role_name, project, [power_logstore, unicom_logstore], region, account_id)

    dashboard_zip = ROOT / "dist" / "dashboard.zip"
    if not dashboard_zip.exists():
        raise SystemExit("请先运行 python3 scripts/package.py")

    client = fc_client(ak, sk, region)
    token = env("DASHBOARD_TOKEN") or existing_dashboard_token(client, dashboard_name) or uuid.uuid4().hex

    env_vars = {
        "ALIYUN_REGION": region,
        "SLS_PROJECT": project,
        "POWER_SLS_LOGSTORE": power_logstore,
        "UNICOM_SLS_LOGSTORE": unicom_logstore,
        "TZ": "Asia/Shanghai",
        "DASHBOARD_TOKEN": token,
    }
    dashboard_key = upload_code(ak, sk, region, bucket, dashboard_zip)
    upsert_function(
        client,
        dashboard_name,
        "dashboard_handler.handler",
        role_arn,
        env_vars,
        60,
        256,
        bucket,
        dashboard_key,
    )
    time.sleep(2)
    url = ensure_http(client, dashboard_name)

    out = {
        "region": region,
        "account_id": account_id,
        "sls_project": project,
        "power_sls_logstore": power_logstore,
        "unicom_sls_logstore": unicom_logstore,
        "dashboard": dashboard_name,
        "dashboard_endpoint": url,
        "dashboard_url": f"{url}?token={token}" if url else "",
        "dashboard_token": token,
    }
    Path("/tmp/home-monitor-web-panel-deploy.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    safe_out = {k: v for k, v in out.items() if k not in ("dashboard_token", "dashboard_url")}
    print(json.dumps(safe_out, ensure_ascii=False, indent=2))
    print("dashboard token saved in /tmp/home-monitor-web-panel-deploy.json")


if __name__ == "__main__":
    main()
