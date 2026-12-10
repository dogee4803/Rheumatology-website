from hashlib import sha256
from io import BytesIO

import pytest

from app.ml.deepspa.weights import EXPECTED_SHA256, verify_weights


def test_manifest_contains_distinct_sha256():
    assert set(EXPECTED_SHA256) == {"bme", "pdfs", "vibe"}
    assert len(set(EXPECTED_SHA256.values())) == 3
    for digest in EXPECTED_SHA256.values():
        assert len(digest) == 64
        assert bytes.fromhex(digest).hex() == digest


def test_valid_checkpoint_rewinds_stream(monkeypatch, tmp_path):
    content = b"synthetic checkpoint bytes"
    digest = sha256(content).hexdigest()
    monkeypatch.setitem(EXPECTED_SHA256, "bme", digest)
    path = tmp_path / "test.pt"
    path.write_bytes(content)

    with path.open("rb") as file:
        file.seek(2)
        assert verify_weights(file, "bme") == digest
        assert file.tell() == 0
        assert file.read() == content


def test_wrong_checkpoint_rejected(monkeypatch, tmp_path):
    content = b"synthetic BME checkpoint"
    monkeypatch.setitem(EXPECTED_SHA256, "bme", sha256(content).hexdigest())
    monkeypatch.setitem(EXPECTED_SHA256, "pdfs", sha256(b"PDFS").hexdigest())
    path = tmp_path / "bone_pdfs_f1.pt"
    path.write_bytes(content)

    with path.open("rb") as file, pytest.raises(ValueError, match="SHA256 mismatch"):
        verify_weights(file, "pdfs")


def test_modified_checkpoint_rejected(monkeypatch, tmp_path):
    monkeypatch.setitem(EXPECTED_SHA256, "bme", sha256(b"original").hexdigest())
    path = tmp_path / "bme_f1.pt"
    path.write_bytes(b"modified")

    with path.open("rb") as file, pytest.raises(ValueError, match="SHA256 mismatch"):
        verify_weights(file, "bme")


def test_unknown_model_key_rejected():
    with pytest.raises(ValueError, match="Unknown DeepSpA model key"):
        verify_weights(BytesIO(b"test"), "unknown")
