from io import BytesIO

import numpy as np
from PIL import Image
from pydicom.pixels import apply_modality_lut, apply_voi_lut

from app.services.dicom import DicomService, DicomValidationError


class DicomRenderingService:
    MAX_PIXELS = 4096 * 4096

    def __init__(self):
        self.dicom_service = DicomService()

    def render_png(self, content: bytes) -> bytes:
        dataset = self.dicom_service.parse(content)

        if dataset.Rows * dataset.Columns > self.MAX_PIXELS:
            raise DicomValidationError(
                "Image dimensions exceed rendering limits"
            )

        photometric = dataset.get(
            "PhotometricInterpretation"
        )

        if photometric not in (
            "MONOCHROME1",
            "MONOCHROME2",
        ):
            raise DicomValidationError(
                "Unsupported photometric interpretation"
            )

        if dataset.get("SamplesPerPixel") != 1:
            raise DicomValidationError(
                "Only grayscale images are supported"
            )

        try:
            pixels = dataset.pixel_array

            pixels = apply_modality_lut(
                pixels,
                dataset,
            )

            pixels = apply_voi_lut(
                pixels,
                dataset,
            )

            pixels = np.asarray(
                pixels,
                dtype=np.float64,
            )

        except Exception:
            raise DicomValidationError(
                "Unable to decode DICOM pixel data"
            ) from None

        if pixels.ndim != 2:
            raise DicomValidationError(
                "Expected a two-dimensional image"
            )

        if pixels.shape != (
            dataset.Rows,
            dataset.Columns,
        ):
            raise DicomValidationError(
                "Unexpected pixel array dimensions"
            )

        if not np.isfinite(pixels).all():
            raise DicomValidationError(
                "Invalid pixel values"
            )

        minimum = pixels.min()
        maximum = pixels.max()

        if maximum == minimum:
            normalized = np.zeros(
                pixels.shape,
                dtype=np.uint8,
            )
        else:
            normalized = (
                (pixels - minimum)
                / (maximum - minimum)
                * 255
            )

            normalized = np.clip(
                normalized,
                0,
                255,
            ).astype(np.uint8)

        if photometric == "MONOCHROME1":
            normalized = 255 - normalized

        image = Image.fromarray(normalized)

        with BytesIO() as buffer:
            image.save(buffer, format="PNG")
            return buffer.getvalue()
