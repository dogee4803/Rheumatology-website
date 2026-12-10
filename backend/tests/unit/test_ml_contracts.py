
import pytest
from pydantic import TypeAdapter, ValidationError

from app.ml.contracts import MLResult


adapter = TypeAdapter(MLResult)


def example_result():
    return {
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
                    "series_uid": "1.2.3",
                    "sop_instance_uid": "1.2.3.4",
                    "rows": 4,
                    "columns": 4,
                    "runs": [(5, 2), (9, 2)],
                },
            },
        ],
    }


def test_positive_result():
    result = adapter.validate_python(example_result())

    assert result.status == "completed"


def test_negative_result():
    data = example_result()

    data.update(
        classification="no_findings",
        findings=[],
    )

    result = adapter.validate_python(data)

    assert not result.findings


def test_positive_without_mask_rejected():
    data = example_result()
    data["findings"] = []

    with pytest.raises(ValidationError):
        adapter.validate_python(data)


def test_mask_outside_image_rejected():
    data = example_result()
    data["findings"][0]["mask"]["runs"] = [(15, 2)]

    with pytest.raises(ValidationError):
        adapter.validate_python(data)


def test_score_outside_scale_rejected():
    data = example_result()
    data["confidence"]["value"] = 1.5

    with pytest.raises(ValidationError):
        adapter.validate_python(data)


def test_unavailable():
    result = adapter.validate_python({
        "status": "unavailable",
        "error_code": "model_not_configured",
    })

    assert result.status == "unavailable"

def test_assessed_features():
    result = adapter.validate_python(
        example_result()
    )

    assert result.assessed_features == ["bme"]
    assert result.schema_version == "0.2"


def test_unassessed_finding_rejected():
    data = example_result()
    data["findings"][0]["feature"] = "erosion"

    with pytest.raises(ValidationError):
        adapter.validate_python(data)


def test_empty_assessed_features_rejected():
    data = example_result()
    data["assessed_features"] = []

    with pytest.raises(ValidationError):
        adapter.validate_python(data)


def test_duplicate_assessed_features_rejected():
    data = example_result()
    data["assessed_features"] = ["bme", "bme"]

    with pytest.raises(ValidationError):
        adapter.validate_python(data)


