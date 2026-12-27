from __future__ import annotations

import os
import tarfile
import tempfile
from pathlib import Path


STATE_FILES = ("config.enc", "latest.json", "history.db", "history.db-wal", "history.db-shm")


def oss_bucket() -> str:
    return os.environ.get("OSS_BUCKET", "")


def oss_prefix() -> str:
    return os.environ.get("OSS_PREFIX", "sgcc-state").strip("/")


def oss_endpoint(region: str, intranet: bool = False) -> str:
    host = f"oss-{region}-internal.aliyuncs.com" if intranet else f"oss-{region}.aliyuncs.com"
    return f"https://{host}"


class LocalStateStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def download(self, data_dir: str | Path) -> bool:
        target = Path(data_dir)
        target.mkdir(parents=True, exist_ok=True)
        archive = self.root / "state.tar.gz"
        if not archive.exists():
            return False
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(target)
        return True

    def upload(self, data_dir: str | Path) -> None:
        archive = self.root / "state.tar.gz"
        _pack_state(Path(data_dir), archive)


class OssStateStore:
    def __init__(
        self,
        endpoint: str,
        access_key_id: str,
        access_key_secret: str,
        security_token: str = "",
        bucket: str | None = None,
        prefix: str | None = None,
    ) -> None:
        import oss2

        auth = (
            oss2.StsAuth(access_key_id, access_key_secret, security_token)
            if security_token
            else oss2.Auth(access_key_id, access_key_secret)
        )
        self.bucket_name = bucket or oss_bucket()
        if not self.bucket_name:
            raise RuntimeError("缺少 OSS_BUCKET")
        self.prefix = (prefix or oss_prefix()).strip("/")
        self.bucket = oss2.Bucket(auth, endpoint, self.bucket_name)
        self.key = f"{self.prefix}/state.tar.gz"

    def download(self, data_dir: str | Path) -> bool:
        target = Path(data_dir)
        target.mkdir(parents=True, exist_ok=True)
        try:
            self.bucket.get_object_meta(self.key)
        except Exception as exc:
            status = getattr(exc, "status", None)
            if status == 404 or "NoSuchKey" in str(exc) or "404" in str(exc):
                return False
            raise
        with tempfile.NamedTemporaryFile(suffix=".tar.gz") as tmp:
            self.bucket.get_object_to_file(self.key, tmp.name)
            with tarfile.open(tmp.name, "r:gz") as tar:
                tar.extractall(target)
        return True

    def upload(self, data_dir: str | Path) -> None:
        with tempfile.NamedTemporaryFile(suffix=".tar.gz") as tmp:
            _pack_state(Path(data_dir), Path(tmp.name))
            self.bucket.put_object_from_file(self.key, tmp.name)


def _pack_state(data_dir: Path, archive: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for name in STATE_FILES:
            path = data_dir / name
            if path.exists():
                tar.add(path, arcname=name)
