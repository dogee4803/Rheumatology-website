
from io import BytesIO

import pydicom
import pytest
from pydicom.uid import generate_uid

from app.ml.adapter import UnconfiguredAdapter
from app.ml.dicom_loader import DicomLoader
from app.ml.errors import UnsupportedInputError
from app.ml.pipeline import MLPipeline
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


def serialize(dataset):
    buffer = BytesIO()

    dataset.save_as(
        buffer,
        enforce_file_format=True,
    )

    return buffer.getvalue()


def test_load_valid_study(dicom_files):
    loader = DicomLoader()
    study = loader.load(dicom_files)

    assert study.frame_count == 10
    assert study.series_count == 1

    frame = study.frames[0]

    assert frame.pixels.shape == (256, 256)
    assert frame.pixels.dtype.name == "uint16"
    assert frame.pixel_spacing == (1.0, 1.0)
    assert frame.position == (0.0, 0.0, 0.0)


def test_empty_files():
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([])


def test_invalid_file():
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([b"not a dicom file"])


def test_duplicate_frames(dicom_files):
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([
            dicom_files[0],
            dicom_files[0],
        ])


def test_missing_geometry(dicom_files):
    dataset = pydicom.dcmread(
        BytesIO(dicom_files[0])
    )

    del dataset.ImagePositionPatient

    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([
            serialize(dataset),
        ])


def test_mixed_studies(dicom_files):
    dataset = pydicom.dcmread(
        BytesIO(dicom_files[1])
    )

    dataset.StudyInstanceUID = generate_uid()

    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([
            dicom_files[0],
            serialize(dataset),
        ])


def test_inconsistent_dimensions(dicom_files):
    dataset = pydicom.dcmread(
        BytesIO(dicom_files[1])
    )

    pixels = dataset.pixel_array[:128, :]

    dataset.Rows = 128
    dataset.PixelData = pixels.tobytes()

    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([
            dicom_files[0],
            serialize(dataset),
        ])


def test_dicom_to_pipeline(dicom_files):
    study = DicomLoader().load(dicom_files)

    pipeline = MLPipeline(
        UnconfiguredAdapter()
    )

    result = pipeline.analyze(study)

    assert result.status == "unavailable"
    assert result.error_code == "model_not_configured"


def test_oversized_frame_rejected_before_decode(dicom_files, monkeypatch):
    from app.ml.limits import MAX_FRAME_AXIS

    dataset = pydicom.dcmread(BytesIO(dicom_files[0]))
    dataset.Rows = MAX_FRAME_AXIS + 1
    content = serialize(dataset)

    def forbidden_decode(self):
        pytest.fail("Oversized frame reached pixel decoder")

    monkeypatch.setattr(pydicom.dataset.Dataset, "pixel_array", property(forbidden_decode))
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([content])


def test_cumulative_pixel_limit_before_decode(dicom_files, monkeypatch):
    from app.ml import limits

    monkeypatch.setattr(limits, "MAX_STUDY_PIXELS", 256 * 256)
    original = pydicom.dataset.Dataset.pixel_array.fget
    calls = []

    def count_decode(self):
        calls.append(True)
        return original(self)

    monkeypatch.setattr(pydicom.dataset.Dataset, "pixel_array", property(count_decode))
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load(dicom_files[:2])
    assert len(calls) == 1


def test_pixel_data_length_mismatch_before_decode(dicom_files, monkeypatch):
    dataset = pydicom.dcmread(BytesIO(dicom_files[0]))
    dataset.PixelData = b"\x00\x00"
    content = serialize(dataset)

    def forbidden_decode(self):
        pytest.fail("Inconsistent PixelData reached pixel decoder")

    monkeypatch.setattr(pydicom.dataset.Dataset, "pixel_array", property(forbidden_decode))
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([content])

def test_frame_of_reference_is_preserved(dicom_files):
    dataset = pydicom.dcmread(BytesIO(dicom_files[0]))
    study = DicomLoader().load(dicom_files)
    assert all(
        frame.frame_of_reference_uid == str(dataset.FrameOfReferenceUID)
        for frame in study.frames
    )


@pytest.mark.parametrize("attribute,value", [
    ("PhotometricInterpretation", "MONOCHROME1"),
    ("BitsStored", 17),
    ("HighBit", 14),
    ("PixelRepresentation", 2),
    ("RescaleSlope", 2),
    ("RescaleIntercept", 10),
])
def test_unverified_metadata_rejected_before_decode(
    dicom_files, monkeypatch, attribute, value
):
    dataset = pydicom.dcmread(BytesIO(dicom_files[0]))
    if attribute.startswith("Rescale"):
        dataset.RescaleSlope = 1
        dataset.RescaleIntercept = 0
    setattr(dataset, attribute, value)
    content = serialize(dataset)

    def forbidden_decode(self):
        pytest.fail("Unsupported metadata reached pixel decoder")

    monkeypatch.setattr(pydicom.dataset.Dataset, "pixel_array", property(forbidden_decode))
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([content])


def test_missing_frame_of_reference_rejected(dicom_files):
    dataset = pydicom.dcmread(BytesIO(dicom_files[0]))
    del dataset.FrameOfReferenceUID
    with pytest.raises(UnsupportedInputError):
        DicomLoader().load([serialize(dataset)])


def test_identity_rescaling_accepted(dicom_files):
    dataset = pydicom.dcmread(BytesIO(dicom_files[0]))
    dataset.RescaleSlope = 1
    dataset.RescaleIntercept = 0
    assert DicomLoader().load([serialize(dataset)]).frame_count == 1
