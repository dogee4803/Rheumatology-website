"""Integrity manifest for the experimental DeepSpA f1 checkpoints."""

from hashlib import file_digest
from typing import BinaryIO


EXPECTED_SHA256 = {
    "bme": "c75ea89fda6211ffcbf2d8a93abd618456a03a2936b64bd48fec3e907747df5c",
    "pdfs": "f50f4d34ede845457c894a6922979d2047c4343c805ecad91e5848d4f392fa5e",
    "vibe": "cba96f411342a2139073fd9746701b63f80cfedea2a47e994949199c4b056916",
}


def verify_weights(file: BinaryIO, model_key: str) -> str:
    """Check a checkpoint against its model-specific digest before loading."""
    if model_key not in EXPECTED_SHA256:
        raise ValueError("Unknown DeepSpA model key")

    file.seek(0)
    actual = file_digest(file, "sha256").hexdigest()
    if actual != EXPECTED_SHA256[model_key]:
        raise ValueError("DeepSpA checkpoint SHA256 mismatch")

    file.seek(0)
    return actual
