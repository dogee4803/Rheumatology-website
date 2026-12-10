
from dataclasses import dataclass

import numpy as np
import torch

from monai.data import MetaTensor
from monai.transforms import (
    Compose,
    Spacing,
    NormalizeIntensity,
    GaussianSmooth,
    ScaleIntensity,
)

from app.ml.geometry import SeriesVolume
from app.ml.errors import UnsupportedInputError
from app.ml.limits import check_resampling_budget, check_volume_shape


@dataclass(frozen=True, slots=True)
class PreparedVolume:
    pixels: np.ndarray
    affine: np.ndarray
    source_shape: tuple[int, int, int]
    source_affine: np.ndarray

    @property
    def shape(self):
        return self.pixels.shape

    @property
    def spacing(self):
        return tuple(
            np.linalg.norm(
                self.affine[:3, :3],
                axis=0,
            )
        )


class DeepSpAPreprocessor:
    """Preprocessing for DeepSpA bone models."""

    def __init__(self):
        self.transforms = Compose([
            Spacing(
                pixdim=(1.5, 1.5, 1.5),
                diagonal=False,
                scale_extent=False,
                mode="bilinear",
                align_corners=True,
            ),
            NormalizeIntensity(),
            GaussianSmooth(sigma=0.4),
            ScaleIntensity(
                minv=-1.0,
                maxv=1.0,
            ),
        ])

    def prepare(
        self,
        volume: SeriesVolume,
    ) -> PreparedVolume:

        # Check the future grid before copying pixels or calling MONAI.
        check_volume_shape(volume.shape)
        # Convert array order: ZYX -> XYZ
        permutation = np.eye(4)[:, [2, 1, 0, 3]]
        lps_to_ras = np.diag([-1.0, -1.0, 1.0, 1.0])
        affine_ras = lps_to_ras @ volume.affine @ permutation
        check_resampling_budget(volume.shape[::-1], affine_ras, 1.5)

        pixels = np.ascontiguousarray(
            volume.pixels.transpose(2, 1, 0),
            dtype=np.float32,
        )

        if not np.isfinite(pixels).all():
            raise UnsupportedInputError(
                "Invalid image intensities"
            )

        if pixels.max() == pixels.min():
            raise UnsupportedInputError(
                "Constant intensity volume"
            )

        # Add channel dimension and geometry.
        tensor = MetaTensor(
            torch.from_numpy(pixels).unsqueeze(0),
            affine=affine_ras,
        )

        # Original DeepSpA preprocessing.
        with torch.inference_mode():
            prepared = self.transforms(tensor)

        check_volume_shape(prepared.shape[1:])
        result = (
            prepared[0]
            .cpu()
            .numpy()
        )

        if not np.isfinite(result).all():
            raise RuntimeError(
                "Invalid preprocessed volume"
            )

        return PreparedVolume(
            pixels=np.ascontiguousarray(
                result,
                dtype=np.float32,
            ),
            affine=prepared.affine.cpu().numpy().copy(),
            source_shape=volume.shape,
            source_affine=volume.affine.copy(),
        )
