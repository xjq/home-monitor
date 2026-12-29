import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tokenplan_monitor.collector import collect_once  # noqa: E402


def handler(event, context):
    result = collect_once(context)
    print(json.dumps(result, ensure_ascii=False))
    if result.get("status") == "failed" and os.environ.get("FAIL_ON_FETCH_ERROR") == "1":
        raise RuntimeError(result.get("error_message") or "fetch failed")
    return result
