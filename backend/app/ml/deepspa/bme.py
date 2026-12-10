
from dataclasses import dataclass

import numpy as np
import SimpleITK as sitk
import torch

from monai.transforms import (
    Compose,
    NormalizeIntensity,
    GaussianSmooth,
    ScaleIntensity,
)

from app.ml.errors import IndeterminateResultError
from app.ml.limits import check_volume_shape
from app.ml.deepspa.engine import BMEEngine
from app.ml.deepspa.roi import JointROI, check_geometry


BME_THRESHOLD = 0.3


@dataclass(frozen=True, slots=True)
class BMEResult:
    roi_scores: np.ndarray
    roi_mask: sitk.Image
    original_mask: sitk.Image
    volume_mm3: float


class BMESegmenter:
    """Experimental DeepSpA BME segmentation stage."""

    def __init__(self, engine: BMEEngine):
        self.engine = engine

        self.transforms = Compose([
            NormalizeIntensity(),
            GaussianSmooth(sigma=0.4),
            ScaleIntensity(
                minv=-1.0,
                maxv=1.0,
            ),
        ])

    def prepare(
        self,
        roi: JointROI,
    ) -> np.ndarray:

        check_volume_shape(roi.image.GetSize())
        # ROI is already resampled to 1 mm.
        if not np.allclose(
            roi.image.GetSpacing(),
            (1.0, 1.0, 1.0),
            atol=1e-5,
            rtol=0,
        ):
            raise ValueError("Expected 1 mm ROI spacing")

        check_geometry(
            roi.image,
            roi.bone_mask,
        )

        # SimpleITK ZYX -> model XYZ.
        pixels = np.ascontiguousarray(
            sitk.GetArrayFromImage(
                roi.image
            ).transpose(2, 1, 0),
            dtype=np.float32,
        )

        if not np.isfinite(pixels).all():
            raise ValueError("Invalid image intensities")

        if pixels.max() == pixels.min():
            raise IndeterminateResultError(
                "Constant intensity ROI"
            )

        tensor = torch.from_numpy(
            pixels
        ).unsqueeze(0)

        with torch.inference_mode():
            prepared = self.transforms(tensor)

        result = np.ascontiguousarray(
            prepared[0].cpu().numpy(),
            dtype=np.float32,
        )

        if not np.isfinite(result).all():
            raise RuntimeError(
                "Invalid preprocessed ROI"
            )

        return result

    def segment(
        self,
        roi: JointROI,
        original_image: sitk.Image,
    ) -> BMEResult:

        check_volume_shape(original_image.GetSize())
        prepared = self.prepare(roi)

        bone_mask = sitk.GetArrayFromImage(
            roi.bone_mask
        ).transpose(2, 1, 0)

        if not np.isin(bone_mask, (0, 1)).all():
            raise ValueError("Invalid bone mask labels")

        if not bone_mask.any():
            raise IndeterminateResultError(
                "Empty bone mask"
            )

        # Run the trained BME model.
        scores = self.engine.predict_scores(
            prepared
        )

        if scores.shape != prepared.shape:
            raise RuntimeError("Unexpected BME output shape")

        if not np.isfinite(scores).all():
            raise RuntimeError("Invalid BME scores")

        if scores.min() < 0 or scores.max() > 1:
            raise RuntimeError("BME scores outside scale")

        # Mask scores outside the segmented bones.
        filtered_scores = np.where(
            bone_mask > 0,
            scores,
            0.0,
        ).astype(np.float32)

        # Original DeepSpA threshold.
        binary = (
            filtered_scores > BME_THRESHOLD
        ).astype(np.uint8)

        # Convert XYZ back to SimpleITK ZYX.
        roi_mask = sitk.GetImageFromArray(
            np.ascontiguousarray(
                binary.transpose(2, 1, 0)
            )
        )

        roi_mask.CopyInformation(
            roi.image
        )

        # Restore the mask to the original PDFS grid.
        original_mask = sitk.Resample(
            roi_mask,
            original_image,
            sitk.Transform(
                3,
                sitk.sitkIdentity,
            ),
            sitk.sitkNearestNeighbor,
            0,
            sitk.sitkUInt8,
        )

        restored = sitk.GetArrayFromImage(
            original_mask
        )

        if binary.any() and not restored.any():
            raise IndeterminateResultError(
                "BME mask lost during backmapping"
            )

        # Physical volume in cubic millimeters.
        voxel_volume = float(
            np.prod(roi.image.GetSpacing())
        )

        volume_mm3 = (
            np.count_nonzero(binary)
            * voxel_volume
        )

        return BMEResult(
            roi_scores=filtered_scores,
            roi_mask=roi_mask,
            original_mask=original_mask,
            volume_mm3=float(volume_mm3),
        )
