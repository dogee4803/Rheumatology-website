
from pydicom.uid import MRImageStorage, UID

from app.ml.errors import UnsupportedInputError
from app.ml.inputs import FrameInput, StudyInput
from app.ml.limits import (
    NATIVE_TRANSFER_SYNTAXES,
    check_frame_budget,
    check_upload_budget,
)
from app.services.dicom import (
    DicomService,
    DicomValidationError,
)


def _check_supported_metadata(dataset) -> str:
    """Reject unverified intensity encodings instead of silently ignoring them."""
    if str(dataset.SOPClassUID) != str(MRImageStorage):
        raise UnsupportedInputError("Only classic MR image storage is supported")
    if dataset.PhotometricInterpretation != "MONOCHROME2":
        raise UnsupportedInputError("Unsupported photometric interpretation")

    for name in (
        "ModalityLUTSequence",
        "RealWorldValueMappingSequence",
        "PixelValueTransformationSequence",
        "SharedFunctionalGroupsSequence",
        "PerFrameFunctionalGroupsSequence",
    ):
        if name in dataset:
            raise UnsupportedInputError("Unverified intensity or frame transformation")

    has_slope = "RescaleSlope" in dataset
    has_intercept = "RescaleIntercept" in dataset
    if has_slope != has_intercept or (
        has_slope and (
            float(dataset.RescaleSlope) != 1.0
            or float(dataset.RescaleIntercept) != 0.0
        )
    ):
        raise UnsupportedInputError("Unverified intensity rescaling")

    for name in (
        "StudyInstanceUID", "SeriesInstanceUID", "SOPInstanceUID", "FrameOfReferenceUID"
    ):
        uid = UID(str(getattr(dataset, name)))
        if not uid.is_valid:
            raise UnsupportedInputError("Invalid DICOM identifier")
    return str(dataset.FrameOfReferenceUID)


class DicomLoader:
    """Convert DICOM files into ML input objects."""

    def __init__(self):
        self.dicom_service = DicomService()

    def load(self, files: list[bytes]) -> StudyInput:
        check_upload_budget(files)

        frames = []
        series_dimensions = {}
        total_pixels = 0

        for content in files:
            try:
                dataset = self.dicom_service.parse(content)

                # Only single-channel grayscale images
                if int(dataset.SamplesPerPixel) != 1:
                    raise ValueError(
                        "Expected grayscale image"
                    )

                # Bound declared decoded dimensions before accessing pixel_array.
                rows, columns = int(dataset.Rows), int(dataset.Columns)
                total_pixels = check_frame_budget(rows, columns, total_pixels)

                syntax = str(dataset.file_meta.TransferSyntaxUID)
                if syntax not in NATIVE_TRANSFER_SYNTAXES:
                    raise UnsupportedInputError(
                        "Unsupported transfer syntax for experimental ML"
                    )

                bits = int(dataset.BitsAllocated)
                if bits not in (8, 16, 32):
                    raise UnsupportedInputError("Unsupported pixel bit depth")

                stored_bits = int(dataset.BitsStored)
                if (
                    not 1 <= stored_bits <= bits
                    or int(dataset.HighBit) != stored_bits - 1
                    or int(dataset.PixelRepresentation) not in (0, 1)
                ):
                    raise UnsupportedInputError("Invalid pixel representation")

                reference_uid = _check_supported_metadata(dataset)

                expected_bytes = rows * columns * (bits // 8)
                # Native PixelData is padded to even length.
                if len(dataset.PixelData) != expected_bytes + expected_bytes % 2:
                    raise UnsupportedInputError("Pixel data length mismatch")

                pixels = dataset.pixel_array

                frame = FrameInput(
                    study_uid=str(dataset.StudyInstanceUID),
                    series_uid=str(dataset.SeriesInstanceUID),
                    sop_instance_uid=str(dataset.SOPInstanceUID),

                    pixels=pixels,
                    frame_of_reference_uid=reference_uid,

                    position=tuple(
                        float(value)
                        for value in dataset.ImagePositionPatient
                    ),

                    orientation=tuple(
                        float(value)
                        for value in dataset.ImageOrientationPatient
                    ),

                    pixel_spacing=tuple(
                        float(value)
                        for value in dataset.PixelSpacing
                    ),
                )

                dimensions = (
                    frame.rows,
                    frame.columns,
                )

                expected_dimensions = (
                    int(dataset.Rows),
                    int(dataset.Columns),
                )

                if dimensions != expected_dimensions:
                    raise ValueError(
                        "Pixel dimensions mismatch"
                    )

                previous_dimensions = series_dimensions.setdefault(
                    frame.series_uid,
                    dimensions,
                )

                if previous_dimensions != dimensions:
                    raise ValueError(
                        "Inconsistent series dimensions"
                    )

                frames.append(frame)

            except (
                DicomValidationError,
                AttributeError,
                ValueError,
                TypeError,
                RuntimeError,
                OSError,
            ):
                raise UnsupportedInputError(
                    "Invalid or unsupported DICOM frame"
                ) from None

        try:
            return StudyInput(frames=tuple(frames))

        except ValueError:
            raise UnsupportedInputError(
                "Invalid DICOM study"
            ) from None
