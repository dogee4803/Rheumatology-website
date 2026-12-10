
import numpy as np
import SimpleITK as sitk

from app.ml.geometry import SeriesVolume
from app.ml.deepspa.preprocessing import PreparedVolume


LPS_TO_RAS = np.diag([
    -1.0, -1.0, 1.0, 1.0
])

AXIS_PERMUTATION = np.eye(4)[
    :, [2, 1, 0, 3]
]


def image_from_xyz(
    pixels: np.ndarray,
    affine_lps: np.ndarray,
) -> sitk.Image:
    """Create a SimpleITK image from an XYZ array."""

    if pixels.ndim != 3:
        raise ValueError("Expected 3D image")

    if affine_lps.shape != (4, 4):
        raise ValueError("Expected 4x4 affine")

    if not np.isfinite(affine_lps).all():
        raise ValueError("Invalid affine")

    matrix = affine_lps[:3, :3]

    spacing = np.linalg.norm(
        matrix,
        axis=0,
    )

    if np.any(spacing <= 0):
        raise ValueError("Invalid spacing")

    direction = matrix / spacing

    if not np.allclose(
        direction.T @ direction,
        np.eye(3),
        atol=1e-4,
        rtol=0,
    ):
        raise ValueError("Non-orthogonal image grid")

    # SimpleITK expects NumPy data in ZYX order.
    image = sitk.GetImageFromArray(
        np.ascontiguousarray(
            pixels.transpose(2, 1, 0)
        )
    )

    image.SetSpacing(
        tuple(float(v) for v in spacing)
    )

    image.SetOrigin(
        tuple(float(v) for v in affine_lps[:3, 3])
    )

    image.SetDirection(
        tuple(float(v) for v in direction.ravel())
    )

    return image


def series_to_image(
    volume: SeriesVolume,
) -> sitk.Image:
    """Convert the original DICOM volume to SimpleITK."""

    pixels_xyz = volume.pixels.transpose(
        2, 1, 0
    )

    affine_xyz = (
        volume.affine @ AXIS_PERMUTATION
    )

    return image_from_xyz(
        pixels_xyz,
        affine_xyz,
    )


def prepared_labels_to_image(
    labels: np.ndarray,
    prepared: PreparedVolume,
) -> sitk.Image:
    """Convert model labels from RAS to LPS."""

    if labels.shape != prepared.shape:
        raise ValueError("Label shape mismatch")

    if labels.dtype.kind not in "iu":
        raise ValueError("Expected integer labels")

    if labels.min() < 0 or labels.max() > 255:
        raise ValueError("Invalid label range")

    affine_lps = (
        LPS_TO_RAS @ prepared.affine
    )

    return image_from_xyz(
        labels.astype(np.uint8),
        affine_lps,
    )


def restore_bone_labels(
    labels: np.ndarray,
    prepared: PreparedVolume,
    original: SeriesVolume,
) -> np.ndarray:
    """Restore labels to the original DICOM grid."""

    if prepared.source_shape != original.shape:
        raise ValueError("Source shape mismatch")

    if not np.allclose(
        prepared.source_affine,
        original.affine,
        atol=1e-5,
        rtol=0,
    ):
        raise ValueError("Source affine mismatch")

    source = prepared_labels_to_image(
        labels,
        prepared,
    )

    reference = series_to_image(original)

    restored = sitk.Resample(
        source,
        reference,
        sitk.Transform(3, sitk.sitkIdentity),
        sitk.sitkNearestNeighbor,
        0,
        sitk.sitkUInt8,
    )

    result = sitk.GetArrayFromImage(restored)

    if result.shape != original.shape:
        raise RuntimeError("Unexpected restored shape")

    return result

