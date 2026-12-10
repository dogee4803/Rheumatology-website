import uuid
from pathlib import Path

from app.services.storage import DicomStorageService


def main():
    source = Path(
        "storage/test_dicom/slice_005.dcm"
    )

    content = source.read_bytes()

    service = DicomStorageService()

    stored = service.save(
        user_id=uuid.uuid4(),
        study_id=uuid.uuid4(),
        series_id=uuid.uuid4(),
        instance_id=uuid.uuid4(),
        content=content,
    )

    try:
        print("File saved successfully")
        print(f"Storage key: {stored.storage_key}")
        print(f"File size: {stored.file_size}")
        print(f"SHA-256: {stored.checksum_sha256}")

        restored = service.read(
            stored.storage_key,
            expected_checksum=stored.checksum_sha256,
        )

        assert restored == content

        print("File read successfully")
        print("Checksum verified")

    finally:
        service.delete(stored.storage_key)

    assert not service.resolve_path(
        stored.storage_key
    ).exists()

    print("File deleted successfully")


if __name__ == "__main__":
    main()
