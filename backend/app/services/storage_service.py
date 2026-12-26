"""MinIO S3-compatible object storage service for profile photos and private knowledge documents."""

from datetime import timedelta
import io
from pathlib import Path
import tempfile
import uuid

from minio import Minio

from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.logging import get_logger

logger = get_logger(__name__)

MAX_PROFILE_PHOTO_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_IMAGE_SIGNATURES: dict[str, tuple[str, str]] = {
    "jpeg": ("image/jpeg", "jpg"),
    "png": ("image/png", "png"),
    "webp": ("image/webp", "webp"),
}

LOCAL_FALLBACK_DIR = Path(tempfile.gettempdir()) / "tnpsc_storage_fallback"


def detect_image_type(data: bytes) -> tuple[str, str] | None:
    """Validate image magic bytes (never trust client filename or Content-Type alone)."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return ALLOWED_IMAGE_SIGNATURES["jpeg"]
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ALLOWED_IMAGE_SIGNATURES["png"]
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ALLOWED_IMAGE_SIGNATURES["webp"]
    return None


class StorageService:
    """Encapsulates private MinIO bucket management, signed retrieval, and safe uploads."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Minio | None = None

    def _get_client(self) -> Minio:
        if self._client is None:
            self._client = Minio(
                self.settings.MINIO_ENDPOINT,
                access_key=self.settings.MINIO_ROOT_USER or None,
                secret_key=self.settings.MINIO_ROOT_PASSWORD or None,
                secure=self.settings.MINIO_USE_SSL,
            )
        return self._client

    def _put_bytes(self, object_key: str, content: bytes, mime_type: str) -> None:
        """Persist bytes into private MinIO bucket (with local temp fallback in isolated tests)."""
        if self.settings.MINIO_ROOT_USER and self.settings.MINIO_ROOT_PASSWORD:
            try:
                client = self._get_client()
                if not client.bucket_exists(self.settings.MINIO_BUCKET_NAME):
                    client.make_bucket(self.settings.MINIO_BUCKET_NAME)
                client.put_object(
                    self.settings.MINIO_BUCKET_NAME,
                    object_key,
                    io.BytesIO(content),
                    length=len(content),
                    content_type=mime_type,
                )
                return
            except Exception as exc:
                logger.warning(
                    "MinIO upload failed; writing to local fallback",
                    extra={"extra_fields": {"error": str(exc), "key": object_key}},
                )

        target = LOCAL_FALLBACK_DIR / object_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def _read_bytes(self, object_key: str) -> tuple[bytes, str] | None:
        if ".." in object_key or object_key.startswith("/"):
            return None
        if self.settings.MINIO_ROOT_USER and self.settings.MINIO_ROOT_PASSWORD:
            try:
                client = self._get_client()
                resp = client.get_object(self.settings.MINIO_BUCKET_NAME, object_key)
                try:
                    data = resp.read()
                    ctype = resp.headers.get("Content-Type", "application/octet-stream")
                    return data, ctype
                finally:
                    resp.close()
                    resp.release_conn()
            except Exception:
                pass

        local_file = LOCAL_FALLBACK_DIR / object_key
        if local_file.is_file():
            return local_file.read_bytes(), "application/octet-stream"
        return None

    def check_health(self) -> tuple[bool, str]:
        """Verify MinIO endpoint reachability and default private bucket presence."""
        if not self.settings.MINIO_ROOT_USER or not self.settings.MINIO_ROOT_PASSWORD:
            return False, "MinIO credentials not configured"
        try:
            client = self._get_client()
            exists = client.bucket_exists(self.settings.MINIO_BUCKET_NAME)
            if not exists:
                client.make_bucket(self.settings.MINIO_BUCKET_NAME)
                logger.info(
                    "Created default private MinIO bucket",
                    extra={"extra_fields": {"bucket": self.settings.MINIO_BUCKET_NAME}},
                )
            return True, f"ok (bucket={self.settings.MINIO_BUCKET_NAME})"
        except Exception as exc:
            return False, str(exc)

    def upload_profile_photo(self, user_id: uuid.UUID, content: bytes) -> str:
        """Validate magic bytes/size and store a randomized profile photo object."""
        if not content:
            raise AppException("Uploaded file is empty.", status_code=422, error_code="EMPTY_FILE")
        if len(content) > MAX_PROFILE_PHOTO_BYTES:
            raise AppException(
                "Profile photo exceeds the 2 MB maximum limit.",
                status_code=422,
                error_code="FILE_TOO_LARGE",
            )
        detected = detect_image_type(content)
        if detected is None:
            raise AppException(
                "Only valid JPEG, PNG, or WEBP images are permitted.",
                status_code=422,
                error_code="INVALID_FILE_TYPE",
            )
        mime_type, ext = detected
        object_key = f"profile-photos/{user_id}/{uuid.uuid4()}.{ext}"
        self._put_bytes(object_key, content, mime_type)
        return f"/api/v1/users/me/profile-photo/{object_key}"

    def read_profile_photo(self, object_key: str) -> tuple[bytes, str] | None:
        if not object_key.startswith("profile-photos/"):
            return None
        return self._read_bytes(object_key)

    def upload_knowledge_document(
        self,
        *,
        document_id: uuid.UUID,
        version_number: int,
        ext: str,
        mime_type: str,
        content: bytes,
    ) -> str:
        """Persist validated knowledge document privately under knowledge-documents/."""
        object_key = f"knowledge-documents/{document_id}/v{version_number}_{uuid.uuid4().hex}.{ext}"
        self._put_bytes(object_key, content, mime_type)
        return object_key

    def read_knowledge_document(self, storage_path: str) -> tuple[bytes, str] | None:
        if not storage_path.startswith("knowledge-documents/"):
            return None
        return self._read_bytes(storage_path)

    def get_presigned_download_url(self, storage_path: str, expires_minutes: int = 15) -> str | None:
        """Generate an expiring signed MinIO URL for authorized document retrieval."""
        if not self.settings.MINIO_ROOT_USER or not self.settings.MINIO_ROOT_PASSWORD:
            return None
        try:
            client = self._get_client()
            return client.presigned_get_object(
                self.settings.MINIO_BUCKET_NAME,
                storage_path,
                expires=timedelta(minutes=expires_minutes),
            )
        except Exception:
            return None
