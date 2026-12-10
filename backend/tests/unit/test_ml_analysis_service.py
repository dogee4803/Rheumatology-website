
from io import BytesIO

import pydicom
import pytest

from app.ml.adapter import (
    ModelAdapter,
    UnconfiguredAdapter,
)
from app.ml.contracts import (
    CompletedResult,
    Confidence,
    ModelIdentity,
    UnavailableResult,
)
from app.ml.pipeline import MLPipeline
from app.services.analysis import AnalysisService
from app.services.dicom import DicomValidationError

from scripts import generate_test_dicom


@pytest.fixture
def dicom_files(tmp_path, monkeypatch):

    monkeypatch.setattr(
        generate_test_dicom,
        "OUTPUT_DIR",
        tmp_path,
    )

    generate_test_dicom.generate_study()

    return [
        path.read_bytes()
        for path in sorted(tmp_path.glob("*.dcm"))
    ]


class FailedAdapter(ModelAdapter):

    def analyze(self, study):

        return UnavailableResult(
            error_code="inference_failed"
        )


class ExperimentalTestAdapter(ModelAdapter):

    def analyze(self, study):

        return CompletedResult(
            model=ModelIdentity(
                name="synthetic-test-model",
                version="test",
                sha256="0" * 64,
                adapter_version="test",
            ),
            assessed_features=["bme"],
            classification="no_findings",
            confidence=Confidence(
                value=0.8,
                scale_min=0.0,
                scale_max=1.0,
                meaning="Synthetic test score",
            ),
            findings=[],
        )


def test_default_service(dicom_files):

    service = AnalysisService()

    result = service.analyze(dicom_files)

    assert result.study.image_count == 10
    assert result.study.series_count == 1

    assert result.analysis.status == "unavailable"
    assert result.analysis.classification is None
    assert result.analysis.confidence is None

    assert result.analysis.reason == (
        "ML model is not connected"
    )


def test_service_with_ml_pipeline(dicom_files):

    pipeline = MLPipeline(
        UnconfiguredAdapter()
    )

    service = AnalysisService(
        ml_pipeline=pipeline
    )

    result = service.analyze(dicom_files)

    assert result.analysis.status == "unavailable"

    assert result.analysis.reason == (
        "ML model is not connected"
    )


def test_model_failure(dicom_files):

    service = AnalysisService(
        ml_pipeline=MLPipeline(
            FailedAdapter()
        )
    )

    result = service.analyze(dicom_files)

    assert result.analysis.status == "unavailable"
    assert result.analysis.confidence is None

    assert result.analysis.reason == (
        "ML analysis failed"
    )


def test_experimental_result_is_not_exposed(
    dicom_files,
):

    service = AnalysisService(
        ml_pipeline=MLPipeline(
            ExperimentalTestAdapter()
        )
    )

    result = service.analyze(dicom_files)

    assert result.analysis.status == "unavailable"
    assert result.analysis.classification is None
    assert result.analysis.confidence is None

    assert result.analysis.reason == (
        "ML result is not approved for patient-facing use"
    )


def test_missing_geometry(dicom_files):

    dataset = pydicom.dcmread(
        BytesIO(dicom_files[0])
    )

    del dataset.ImagePositionPatient

    buffer = BytesIO()

    dataset.save_as(
        buffer,
        enforce_file_format=True,
    )

    service = AnalysisService(
        ml_pipeline=MLPipeline(
            UnconfiguredAdapter()
        )
    )

    result = service.analyze([
        buffer.getvalue()
    ])

    assert result.analysis.status == "unavailable"

    assert result.analysis.reason == (
        "Study is incompatible with the model"
    )


def test_invalid_dicom_rejected():

    service = AnalysisService()

    with pytest.raises(DicomValidationError):
        service.analyze([
            b"invalid dicom"
        ])
