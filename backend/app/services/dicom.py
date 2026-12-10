from collections import defaultdict
from io import BytesIO

import pydicom
from pydicom.dataset import Dataset
from pydicom.errors import InvalidDicomError

from app.schemas.study import DicomSeriesInfo, StudyInfo


class DicomValidationError(Exception):
    pass


class DicomService:
    def parse(self, content: bytes) -> Dataset:
        try:
            dataset = pydicom.dcmread(
                BytesIO(content),
                force=False,
            )
        except (InvalidDicomError, ValueError, OSError):
            raise DicomValidationError(
                "Invalid DICOM file"
            ) from None

        required_attributes = (
            "StudyInstanceUID",
            "SeriesInstanceUID",
            "SOPInstanceUID",
            "Modality",
            "Rows",
            "Columns",
            "PixelData",
        )

        for attribute in required_attributes:
            if attribute not in dataset:
                raise DicomValidationError(
                    f"Missing required DICOM attribute: {attribute}"
                )

        if dataset.Modality != "MR":
            raise DicomValidationError(
                "Only MR modality is supported"
            )

        if dataset.Rows <= 0 or dataset.Columns <= 0:
            raise DicomValidationError(
                "Invalid image dimensions"
            )

        if not dataset.PixelData:
            raise DicomValidationError(
                "DICOM pixel data is empty"
            )

        if int(dataset.get("NumberOfFrames", 1)) != 1:
            raise DicomValidationError(
                "Multi-frame DICOM is not supported yet"
            )

        return dataset

    def inspect(self, files: list[bytes]) -> StudyInfo:
        if not files:
            raise DicomValidationError(
                "No DICOM files provided"
            )

        datasets = [
            self.parse(content)
            for content in files
        ]

        study_uids = {
            dataset.StudyInstanceUID
            for dataset in datasets
        }

        if len(study_uids) != 1:
            raise DicomValidationError(
                "Files must belong to the same study"
            )

        instance_uids = {
            dataset.SOPInstanceUID
            for dataset in datasets
        }

        if len(instance_uids) != len(datasets):
            raise DicomValidationError(
                "Duplicate DICOM instances detected"
            )

        grouped_series = defaultdict(list)

        for dataset in datasets:
            grouped_series[
                dataset.SeriesInstanceUID
            ].append(dataset)

        series_info = []

        for images in grouped_series.values():
            first = images[0]

            dimensions = {
                (image.Rows, image.Columns)
                for image in images
            }

            if len(dimensions) != 1:
                raise DicomValidationError(
                    "Inconsistent dimensions within a series"
                )

            series_number = first.get("SeriesNumber")

            series_info.append(
                DicomSeriesInfo(
                    series_number=(
                        int(series_number)
                        if series_number is not None
                        else None
                    ),
                    image_count=len(images),
                    rows=int(first.Rows),
                    columns=int(first.Columns),
                )
            )

        return StudyInfo(
            series_count=len(series_info),
            image_count=len(datasets),
            series=series_info,
        )
