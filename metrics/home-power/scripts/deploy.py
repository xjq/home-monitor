#!/usr/bin/env python3
"""Create SLS / OSS / FC resources and deploy the home-power collector and dashboard."""
from __future__ import annotations

import base64
import json
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from home_monitor.sls import INDEX_KEYS, build_index_config, merge_index_json, sls_endpoint  # noqa: E402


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
    from alibabacloud_sts20150401 import models as sts_models
    from alibabacloud_tea_util import models as util_models

    client = StsClient(tea_config(ak, sk, "sts.aliyuncs.com"))
    resp = client.get_caller_identity_with_options(util_models.RuntimeOptions())
    return str(resp.body.account_id)


def ensure_sls(ak: str, sk: str, region: str, project: str, logstore: str) -> None:
    from aliyun.log import IndexConfig, LogClient, LogException

    client = LogClient(sls_endpoint(region), ak, sk)
    try:
        client.get_project(project)
        print(f"SLS project exists: {project}")
    except LogException as exc:
        if exc.get_error_code() not in ("ProjectNotExist", "ProjectNotExists"):
            # Some accounts return unauthorized vs not exist; try create.
            if "not exist" not in str(exc).lower() and exc.get_error_code() != "ProjectNotExist":
                try:
                    client.create_project(project, "home monitor")
                    print(f"created SLS project {project}")
                except LogException as create_exc:
                    if create_exc.get_error_code() not in ("ProjectAlreadyExist",):
                        raise
            else:
                client.create_project(project, "home monitor")
                print(f"created SLS project {project}")
        else:
            client.create_project(project, "home monitor")
            print(f"created SLS project {project}")
    try:
        client.get_logstore(project, logstore)
        print(f"SLS logstore exists: {logstore}")
    except LogException:
        client.create_logstore(project, logstore, ttl=365, shard_count=1, auto_split=False)
        print(f"created SLS logstore {logstore}")
        time.sleep(3)
    try:
        resp = client.get_index_config(project, logstore)
    except LogException:
        client.create_index(project, logstore, build_index_config())
        print("created SLS index")
        time.sleep(3)
    else:
        existing = resp.get_index_config().to_json()
        desired = build_index_config().to_json()
        merged, changed = merge_index_json(existing, desired)
        if changed:
            updated = IndexConfig()
            updated.from_json(merged)
            client.update_index(project, logstore, updated)
            print("updated SLS index")
            time.sleep(3)
        else:
            print("SLS index exists")


def ensure_oss(ak: str, sk: str, region: str, bucket: str) -> None:
    import oss2

    auth = oss2.Auth(ak, sk)
    service = oss2.Service(auth, f"https://oss-{region}.aliyuncs.com")
    exists = False
    for item in oss2.BucketIterator(service):
        if item.name == bucket:
            exists = True
            break
    b = oss2.Bucket(auth, f"https://oss-{region}.aliyuncs.com", bucket)
    if not exists:
        b.create_bucket(oss2.BUCKET_ACL_PRIVATE)
        print(f"created OSS bucket {bucket}")
    else:
        print(f"OSS bucket exists: {bucket}")
    b.put_bucket_encryption(oss2.models.ServerSideEncryptionRule("AES256"))


def _is_not_found(exc: Exception) -> bool:
    code = str(getattr(exc, "code", "") or "")
    text = str(exc)
    return "EntityNotExist" in code or "EntityNotExist" in text or "code: 404" in text


def _is_no_permission(exc: Exception) -> bool:
    code = str(getattr(exc, "code", "") or "")
    text = str(exc)
    return "NoPermission" in code or "NoPermission" in text or "Forbidden" in code


def ensure_role(ak: str, sk: str, role_name: str, project: str, logstore: str, bucket: str, region: str, account_id: str) -> str:
    role_arn = f"acs:ram::{account_id}:role/{role_name}"
    if env("SKIP_ENSURE_ROLE") == "1":
        print(f"skipping RAM role management, using {role_arn}")
        return role_arn

    from alibabacloud_ram20150501.client import Client as RamClient
    from alibabacloud_ram20150501 import models as ram_models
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
    except Exception as exc:
        if _is_no_permission(exc):
            print(f"no RAM permission for ram:GetRole, assuming existing role {role_arn}")
            return role_arn
        if not _is_not_found(exc):
            raise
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

    policy_name = f"{role_name}-shared-policy"
    document = {
        "Version": "1",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["log:PostLogStoreLogs", "log:GetLogStoreLogs", "log:GetLogStore", "log:GetIndex"],
                "Resource": [
                    f"acs:log:{region}:{account_id}:project/{project}/logstore/{logstore}",
                    f"acs:log:{region}:{account_id}:project/{project}/logstore/{logstore}/*",
                ],
            },
            {
                "Effect": "Allow",
                "Action": ["oss:GetObject", "oss:PutObject", "oss:GetObjectMeta", "oss:ListObjects"],
                "Resource": [f"acs:oss:*:*:{bucket}", f"acs:oss:*:*:{bucket}/*"],
            },
        ],
    }
    try:
        client.get_policy_with_options(
            ram_models.GetPolicyRequest(policy_type="Custom", policy_name=policy_name),
            runtime,
        )
    except Exception as exc:
        if _is_no_permission(exc):
            print(f"no RAM permission for ram:GetPolicy, skipping policy check for {policy_name}")
            return role_arn
        if not _is_not_found(exc):
            raise
        client.create_policy_with_options(
            ram_models.CreatePolicyRequest(
                policy_name=policy_name,
                policy_document=json.dumps(document),
                description="home monitor least privilege",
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
    return role_arn


def fc_client(ak: str, sk: str, region: str):
    from alibabacloud_fc20230330.client import Client as FcClient

    return FcClient(tea_config(ak, sk, f"fcv3.{region}.aliyuncs.com"))


def upload_code_to_oss(ak: str, sk: str, region: str, bucket: str, zip_path: Path, function_name: str) -> str:
    import oss2

    auth = oss2.Auth(ak, sk)
    b = oss2.Bucket(auth, f"https://oss-{region}.aliyuncs.com", bucket, connect_timeout=60)
    object_name = f"fc-packages/{function_name}.zip"
    size = zip_path.stat().st_size
    print(f"uploading {zip_path.name} ({size} bytes) to oss://{bucket}/{object_name}")
    oss2.resumable_upload(
        b,
        object_name,
        str(zip_path),
        multipart_threshold=5 * 1024 * 1024,
        part_size=2 * 1024 * 1024,
        num_threads=2,
    )
    print(f"uploaded oss://{bucket}/{object_name}")
    return object_name


def upsert_function(
    client,
    name: str,
    oss_bucket: str,
    oss_key: str,
    handler: str,
    role: str,
    env_vars: dict,
    timeout: int,
    memory: int,
) -> None:
    from alibabacloud_fc20230330 import models as fc_models
    from alibabacloud_tea_util import models as util_models

    runtime = util_models.RuntimeOptions(connect_timeout=30000, read_timeout=180000)
    code = fc_models.InputCodeLocation(oss_bucket_name=oss_bucket, oss_object_name=oss_key)
    print(f"deploying FC {name} from oss://{oss_bucket}/{oss_key}")

    exists = False
    try:
        client.get_function_with_options(name, fc_models.GetFunctionRequest(), {}, runtime)
        exists = True
    except Exception:
        exists = False

    if exists:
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
    else:
        create = fc_models.CreateFunctionInput(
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
            description="home power monitor",
        )
        client.create_function_with_options(fc_models.CreateFunctionRequest(body=create), {}, runtime)
        print(f"created function {name}")


def ensure_timer(client, function_name: str) -> None:
    from alibabacloud_fc20230330 import models as fc_models
    from alibabacloud_tea_util import models as util_models

    runtime = util_models.RuntimeOptions()
    trigger_name = "daily-fetch"
    config = json.dumps(
        {
            "payload": "daily",
            "cronExpression": "CRON_TZ=Asia/Shanghai 0 0 8 * * *",
            "enable": True,
        }
    )
    try:
        client.get_trigger_with_options(function_name, trigger_name, {}, runtime)
        print("timer trigger exists")
        return
    except Exception:
        pass
    client.create_trigger_with_options(
        function_name,
        fc_models.CreateTriggerRequest(
            body=fc_models.CreateTriggerInput(
                trigger_name=trigger_name,
                trigger_type="timer",
                trigger_config=config,
            )
        ),
        {},
        runtime,
    )
    print("created timer trigger 08:00 Asia/Shanghai")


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
    config = json.dumps({"authType": "anonymous", "methods": ["GET", "POST"]})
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


def invoke_collector(client, function_name: str) -> None:
    import io

    from alibabacloud_fc20230330 import models as fc_models
    from alibabacloud_tea_util import models as util_models

    runtime = util_models.RuntimeOptions()
    runtime.read_timeout = 180000
    payload = io.BytesIO(json.dumps({"payload": "manual"}).encode("utf-8"))
    resp = client.invoke_function_with_options(
        function_name,
        fc_models.InvokeFunctionRequest(body=payload),
        fc_models.InvokeFunctionHeaders(),
        runtime,
    )
    print("collector invoke:", getattr(resp, "body", resp))


def main() -> None:
    ak, sk = require_ak()
    region = env("ALIYUN_REGION", "cn-hangzhou")
    account_id = get_account_id(ak, sk)
    project = env("SLS_PROJECT", "home-monitor-xjq")
    logstore = env("SLS_LOGSTORE", "home-monitor-metrics")
    bucket = env("OSS_BUCKET", "home-monitor-secret")
    role_name = env("FC_ROLE_NAME", "home-monitor-fc")
    collector_name = env("FC_COLLECTOR", "home-power-collector")

    print(f"account={account_id} region={region}")
    ensure_sls(ak, sk, region, project, logstore)
    ensure_oss(ak, sk, region, bucket)
    role_arn = ensure_role(ak, sk, role_name, project, logstore, bucket, region, account_id)

    collector_zip = ROOT / "dist" / "collector.zip"
    if not collector_zip.exists():
        raise SystemExit("请先运行 python scripts/package.py")

    env_vars = {
        "ALIYUN_REGION": region,
        "SLS_PROJECT": project,
        "SLS_LOGSTORE": logstore,
        "OSS_BUCKET": bucket,
        "OSS_PREFIX": "sgcc-state",
        "SGCC_POWER_BIN": "/code/bin/sgcc-power",
        "TZ": "Asia/Shanghai",
    }
    oss_key = upload_code_to_oss(ak, sk, region, bucket, collector_zip, collector_name)
    client = fc_client(ak, sk, region)
    upsert_function(
        client, collector_name, bucket, oss_key, "collector_handler.handler", role_arn, env_vars, 180, 512
    )
    time.sleep(3)
    ensure_timer(client, collector_name)
    if env("SKIP_INVOKE") != "1":
        invoke_collector(client, collector_name)

    out = {
        "region": region,
        "account_id": account_id,
        "sls_project": project,
        "sls_logstore": logstore,
        "oss_bucket": bucket,
        "collector": collector_name,
    }
    Path("/tmp/home-monitor-deploy.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
