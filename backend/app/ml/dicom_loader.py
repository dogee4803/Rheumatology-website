
from app.ml.errors import UnsupportedInputError
from app.ml.inputs import FrameInput, StudyInput
from app.services.dicom import (
    DicomService,
    DicomValidationError,
)


class DicomLoader:
    """Convert DICOM files into ML input objects."""

    def __init__(self):
        self.dicom_service = DicomService()

    def load(self, files: list[bytes]) -> StudyInput:
        if not files:
            raise UnsupportedInputError(
                "No DICOM files provided"
            )

        frames = []
        series_dimensions = {}

        for content in files:
            try:
                dataset = self.dicom_service.parse(content)

                # Only single-channel grayscale images
                if int(dataset.SamplesPerPixel) != 1:
                    raise ValueError(
                        "Expected grayscale image"
                    )

                pixels = dataset.pixel_array

                frame = FrameInput(
                    study_uid=str(dataset.StudyInstanceUID),
                    series_uid=str(dataset.SeriesInstanceUID),
                    sop_instance_uid=str(dataset.SOPInstanceUID),

                    pixels=pixels,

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
