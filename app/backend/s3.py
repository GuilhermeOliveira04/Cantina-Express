import os
import re
import uuid
from pathlib import Path

import boto3

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "").strip()
LOCAL_STORAGE = Path(__file__).resolve().parent / "local_storage"
PRESIGN_EXPIRES_SECONDS = 3600

_client = None


def bucket_configured() -> bool:
    return bool(S3_BUCKET_NAME)


def _s3_client():
    global _client
    if _client is None:
        _client = boto3.client("s3", region_name=AWS_REGION)
    return _client


def _safe_filename(filename: str) -> str:
    base = Path(filename or "image").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return (cleaned or "image")[:80]


def _rewind(file_obj) -> None:
    seek = getattr(file_obj, "seek", None)
    if callable(seek):
        seek(0)


def store_image(file_obj, filename: str, content_type: str | None) -> str:
    _rewind(file_obj)
    object_name = f"{uuid.uuid4().hex}-{_safe_filename(filename)}"
    if bucket_configured():
        key = f"products/{object_name}"
        extra_args = {"ContentType": content_type} if content_type else None
        upload_kwargs = {"ExtraArgs": extra_args} if extra_args else {}
        _s3_client().upload_fileobj(file_obj, S3_BUCKET_NAME, key, **upload_kwargs)
        return key

    LOCAL_STORAGE.mkdir(parents=True, exist_ok=True)
    destination = LOCAL_STORAGE / object_name
    with destination.open("wb") as output:
        while True:
            chunk = file_obj.read(1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
    return f"local/{object_name}"


def presigned_url(image_key: str) -> str:
    return _s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": S3_BUCKET_NAME, "Key": image_key},
        ExpiresIn=PRESIGN_EXPIRES_SECONDS,
    )


def local_file_path(image_key: str) -> Path | None:
    prefix = "local/"
    if not image_key.startswith(prefix):
        return None
    name = image_key[len(prefix) :]
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    root = LOCAL_STORAGE.resolve()
    path = (LOCAL_STORAGE / name).resolve()
    if path.parent != root or not path.is_file():
        return None
    return path
