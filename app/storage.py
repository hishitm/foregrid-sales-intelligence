"""Private object storage for source files and trained model artifacts."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.config import get_settings

settings = get_settings()
REMOTE_PREFIX = "supabase://"


class StorageError(RuntimeError):
    pass


def _object_url(bucket: str, key: str) -> str:
    base = (settings.supabase_url or "").rstrip("/")
    return f"{base}/storage/v1/object/{quote(bucket, safe='')}/{quote(key, safe='/')}"


def _request(method: str, bucket: str, key: str, data: bytes | None = None, content_type: str | None = None):
    token = settings.supabase_service_role_key
    if not settings.supabase_url or not token:
        raise StorageError("Supabase private storage is not configured")
    headers = {"apikey": token, "Authorization": f"Bearer {token}"}
    if content_type:
        headers["Content-Type"] = content_type
    if method == "PUT":
        headers["x-upsert"] = "false"
    req = Request(_object_url(bucket, key), data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=120) as response:
            return response.read()
    except HTTPError as exc:
        # Avoid including provider response bodies or credentials in server logs.
        raise StorageError(f"Private object storage returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise StorageError("Private object storage request failed") from exc


def put_file(path: Path, key: str, content_type: str) -> str:
    if settings.storage_backend.casefold() == "local":
        return str(path)
    _request("PUT", settings.supabase_storage_bucket, key, path.read_bytes(), content_type)
    return f"{REMOTE_PREFIX}{settings.supabase_storage_bucket}/{key}"


def is_remote(reference: str) -> bool:
    return reference.startswith(REMOTE_PREFIX)


def _split_reference(reference: str) -> tuple[str, str]:
    bucket_and_key = reference[len(REMOTE_PREFIX):]
    bucket, separator, key = bucket_and_key.partition("/")
    if not separator or not bucket or not key or bucket != settings.supabase_storage_bucket:
        raise StorageError("Invalid private object reference")
    return bucket, key


@contextmanager
def local_copy(reference: str):
    if not is_remote(reference):
        yield Path(reference)
        return
    bucket, key = _split_reference(reference)
    content = _request("GET", bucket, key)
    suffix = Path(key).suffix
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="foregrid-object-", suffix=suffix, delete=False) as temp:
            temp.write(content)
            temp_path = Path(temp.name)
        yield temp_path
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


def exists(reference: str) -> bool:
    if not is_remote(reference):
        return Path(reference).is_file()
    bucket, key = _split_reference(reference)
    try:
        _request("HEAD", bucket, key)
        return True
    except StorageError as exc:
        if "HTTP 404" in str(exc):
            return False
        raise


def delete_references(references: list[str]) -> None:
    for reference in references:
        if not is_remote(reference):
            continue
        bucket, key = _split_reference(reference)
        _request("DELETE", bucket, key)
