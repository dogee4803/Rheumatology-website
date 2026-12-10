"""Provisional resource limits for the experimental, single-study ML path.

These are engineering caps, not a validated MRI input profile or a memory SLA.
"""

from math import ceil, isfinite, prod
from operator import index

import numpy as np

from app.ml.errors import UnsupportedInputError


MAX_FILES = 128
MAX_UPLOAD_BYTES = 128 * 1024**2
MAX_FRAME_AXIS = 512
MAX_STUDY_PIXELS = 16 * 1024**2
MAX_VOLUME_AXIS = 512
MAX_VOLUME_VOXELS = 8 * 1024**2

# Restrict the experimental loader to native, non-deflated pixel encodings.
NATIVE_TRANSFER_SYNTAXES = frozenset({
    "1.2.840.10008.1.2",    # Implicit VR Little Endian
    "1.2.840.10008.1.2.1",  # Explicit VR Little Endian
    "1.2.840.10008.1.2.2",  # Explicit VR Big Endian (retired)
})


def check_upload_budget(files: list[bytes]) -> None:
    if not files or len(files) > MAX_FILES:
        raise UnsupportedInputError("Unsupported number of DICOM files")
    if sum(map(len, files)) > MAX_UPLOAD_BYTES:
        raise UnsupportedInputError("DICOM upload exceeds ML byte limit")


def check_frame_budget(rows: int, columns: int, total: int) -> int:
    if not (0 < rows <= MAX_FRAME_AXIS and 0 < columns <= MAX_FRAME_AXIS):
        raise UnsupportedInputError("DICOM frame exceeds ML dimension limit")
    total += rows * columns
    if total > MAX_STUDY_PIXELS:
        raise UnsupportedInputError("Study exceeds decoded pixel limit")
    return total


def check_volume_shape(shape) -> tuple[int, int, int]:
    try:
        dims = tuple(index(value) for value in shape)
    except (TypeError, ValueError):
        raise UnsupportedInputError("Invalid volume dimensions") from None
    if len(dims) != 3 or any(n <= 0 or n > MAX_VOLUME_AXIS for n in dims):
        raise UnsupportedInputError("Volume exceeds ML dimension limit")
    if prod(dims) > MAX_VOLUME_VOXELS:
        raise UnsupportedInputError("Volume exceeds ML voxel limit")
    return dims


def check_resampling_budget(shape, affine, target_spacing: float) -> None:
    """Bound the output grid before MONAI Spacing allocates it.

    For diagonal=False, MONAI keeps the orthogonal rotation obtained from
    the source affine and replaces its scale. Cholesky gives the resulting
    upper-triangular scale/shear in that basis. Bound the voxel-center
    extent with a small rounding margin, without constructing a grid.
    """
    dims = check_volume_shape(shape)
    affine = np.asarray(affine, dtype=np.float64)
    if (
        affine.shape != (4, 4)
        or not np.isfinite(affine).all()
        or not np.array_equal(affine[3], [0, 0, 0, 1])
        or not isfinite(target_spacing)
        or target_spacing <= 0
    ):
        raise UnsupportedInputError("Invalid resampling geometry")

    matrix = affine[:3, :3]
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            upper = np.linalg.cholesky(matrix.T @ matrix).T
            extent = np.abs(upper) @ (np.asarray(dims, dtype=float) - 1)
            bound = extent / target_spacing + 2.0
    except (np.linalg.LinAlgError, FloatingPointError):
        raise UnsupportedInputError("Invalid resampling geometry") from None

    if not np.isfinite(bound).all() or np.any(bound > MAX_VOLUME_AXIS):
        raise UnsupportedInputError("Resampled volume exceeds ML dimension limit")
    check_volume_shape(tuple(ceil(float(n)) for n in bound))


def checked_roi_size(lengths) -> tuple[int, int, int]:
    """Convert physical bounding-box lengths to a bounded 1 mm grid."""
    lengths = tuple(float(n) for n in lengths)
    if len(lengths) != 3 or any(
        not isfinite(n) or n <= 0 or n > MAX_VOLUME_AXIS for n in lengths
    ):
        raise UnsupportedInputError("ROI exceeds ML dimension limit")
    return check_volume_shape(tuple(ceil(n) for n in lengths))
