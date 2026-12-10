import hashlib
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings


class StorageError(Exception):
    pass


class StorageFileNotFoundError(StorageError):
    pass


class StorageIntegrityError(StorageError):
    pass


@dataclass(frozen=True, slots=True)
class StoredFile:
    storage_key: str
    file_size: int
    checksum_sha256: str


class DicomStorageService:
    def __init__(self, root: Path | None = None):
        self.root = Path(
            root if root is not None
            else settings.STORAGE_ROOT
        ).resolve()

    def build_storage_key(
        self,
        user_id: uuid.UUID,
        study_id: uuid.UUID,
        series_id: uuid.UUID,
        instance_id: uuid.UUID,
    ) -> str:
        return (
            f"{user_id}/"
            f"{study_id}/"
            f"{series_id}/"
            f"{instance_id}.dcm"
        )

    def resolve_path(self, storage_key: str) -> Path:
        path = (self.root / storage_key).resolve()

        if (
            path == self.root
            or not path.is_relative_to(self.root)
        ):
            raise StorageError("Invalid storage key")

        return path

    def save(
        self,
        *,
        user_id: uuid.UUID,
        study_id: uuid.UUID,
        series_id: uuid.UUID,
        instance_id: uuid.UUID,
        content: bytes,
    ) -> StoredFile:
        if not content:
            raise StorageError("Cannot store empty file")

        storage_key = self.build_storage_key(
            user_id=user_id,
            study_id=study_id,
            series_id=series_id,
            instance_id=instance_id,
        )

        path = self.resolve_path(storage_key)

        temporary_path = path.with_name(
            f".{path.name}.{uuid.uuid4().hex}.tmp"
        )

        checksum = hashlib.sha256(
            content
        ).hexdigest()

        try:
            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with temporary_path.open("xb") as file:
                file.write(content)
                file.flush()
                os.fsync(file.fileno())

            os.link(temporary_path, path)

        except FileExistsError:
            raise StorageError(
                "Storage file already exists"
            ) from None

        except OSError:
            raise StorageError(
                "Unable to save storage file"
            ) from None

        finally:
            temporary_path.unlink(missing_ok=True)

        return StoredFile(
            storage_key=storage_key,
            file_size=len(content),
            checksum_sha256=checksum,
        )

    def read(
        self,
        storage_key: str,
        expected_checksum: str | None = None,
    ) -> bytes:
        path = self.resolve_path(storage_key)

        try:
            content = path.read_bytes()

        except FileNotFoundError:
            raise StorageFileNotFoundError(
                "Storage file not found"
            ) from None

        except OSError:
            raise StorageError(
                "Unable to read storage file"
            ) from None

        if expected_checksum is not None:
            actual_checksum = hashlib.sha256(
                content
            ).hexdigest()

            if actual_checksum != expected_checksum:
                raise StorageIntegrityError(
                    "Storage file checksum mismatch"
                )

        return content

    def delete(self, storage_key: str) -> None:
        path = self.resolve_path(storage_key)

        try:
            path.unlink(missing_ok=True)

        except OSError:
            raise StorageError(
                "Unable to delete storage file"
            ) from None

    def remove_empty_directories(
        self,
        storage_key: str,
    ) -> None:
        path = self.resolve_path(storage_key)
        directory = path.parent

        while directory != self.root:
            try:
                directory.rmdir()

            except FileNotFoundError:
                pass

            except OSError:
                break

            directory = directory.parent
