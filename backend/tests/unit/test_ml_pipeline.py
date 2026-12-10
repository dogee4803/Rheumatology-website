
import numpy as np
import pytest

from app.ml.adapter import ModelAdapter, UnconfiguredAdapter
from app.ml.errors import (
    IndeterminateResultError,
    UnsupportedInputError,
)
from app.ml.inputs import FrameInput, StudyInput
from app.ml.pipeline import MLPipeline


class StubAdapter(ModelAdapter):
    """Test adapter returning a predefined response."""

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def analyze(self, study):
        if self.error is not None:
            raise self.error

        return self.result


def make_study():
    frame = FrameInput(
        study_uid="1.2.3",
        series_uid="1.2.3.1",
        sop_instance_uid="1.2.3.1.1",
        pixels=np.zeros((4, 4), dtype=np.uint16),
        position=(0.0, 0.0, 0.0),
        orientation=(
            1.0, 0.0, 0.0,
            0.0, 1.0, 0.0,
        ),
        pixel_spacing=(1.0, 1.0),
    )

    return StudyInput(frames=(frame,))


def make_result():
    return {
        "schema_version": "0.2",
        "status": "completed",
        "model": {
            "name": "test-model",
            "version": "test",
            "sha256": "0" * 64,
            "adapter_version": "0.1",
        },
        "assessed_features": ["bme"],
        "classification": "findings_present",
        "confidence": {
            "value": 0.8,
            "scale_min": 0.0,
            "scale_max": 1.0,
            "meaning": "Synthetic test score",
        },
        "findings": [
            {
                "feature": "bme",
                "mask": {
                    "series_uid": "1.2.3.1",
                    "sop_instance_uid": "1.2.3.1.1",
                    "rows": 4,
                    "columns": 4,
                    "runs": [(5, 2), (9, 2)],
                },
            },
        ],
    }


def test_unconfigured_pipeline():
    pipeline = MLPipeline(UnconfiguredAdapter())

    result = pipeline.analyze(make_study())

    assert result.status == "unavailable"
    assert result.error_code == "model_not_configured"


def test_valid_result():
    pipeline = MLPipeline(
        StubAdapter(result=make_result())
    )

    result = pipeline.analyze(make_study())

    assert result.status == "completed"
    assert len(result.findings) == 1


def test_invalid_result_schema():
    pipeline = MLPipeline(
        StubAdapter(result={"status": "unknown"})
    )

    result = pipeline.analyze(make_study())

    assert result.status == "unavailable"
    assert result.error_code == "invalid_output"


@pytest.mark.parametrize(
    "field,value",
    [
        ("series_uid", "9.9.9"),
        ("sop_instance_uid", "9.9.9"),
        ("rows", 8),
        ("columns", 8),
    ],
)
def test_invalid_geometry(field, value):
    data = make_result()
    data["findings"][0]["mask"][field] = value

    pipeline = MLPipeline(
        StubAdapter(result=data)
    )

    result = pipeline.analyze(make_study())

    assert result.status == "unavailable"
    assert result.error_code == "invalid_output"


@pytest.mark.parametrize(
    "error,expected_code",
    [
        (
            UnsupportedInputError(),
            "unsupported_input",
        ),
        (
            IndeterminateResultError(),
            "indeterminate_result",
        ),
        (
            RuntimeError("Model execution failed"),
            "inference_failed",
        ),
    ],
)
def test_model_errors(error, expected_code):
    pipeline = MLPipeline(
        StubAdapter(error=error)
    )

    result = pipeline.analyze(make_study())

    assert result.status == "unavailable"
    assert result.error_code == expected_code

def test_failure_logging_does_not_expose_exception_text(caplog):
    pipeline = MLPipeline(StubAdapter(error=RuntimeError("synthetic-secret-identifier")))
    result = pipeline.analyze(make_study())
    assert result.error_code == "inference_failed"
    assert "ML analysis unavailable: inference_failed" in caplog.text
    assert "synthetic-secret-identifier" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)
