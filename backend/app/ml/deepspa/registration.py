
from dataclasses import dataclass

import numpy as np
import SimpleITK as sitk

from app.ml.errors import IndeterminateResultError
from app.ml.limits import check_volume_shape


@dataclass(frozen=True, slots=True)
class RegistrationResult:
    transform: sitk.Transform
    aligned_labels: sitk.Image
    dice_before: float
    dice_after: float
    stop_condition: str


def binary_mask(
    image: sitk.Image,
    labels: tuple[int, ...],
) -> sitk.Image:

    check_volume_shape(image.GetSize())
    pixels = sitk.GetArrayFromImage(image)

    mask = np.isin(
        pixels,
        labels,
    ).astype(np.uint8)

    if not mask.any():
        raise IndeterminateResultError(
            "Empty bone segmentation"
        )

    result = sitk.GetImageFromArray(mask)
    result.CopyInformation(image)

    return result


def dice_score(
    first: sitk.Image,
    second: sitk.Image,
) -> float:

    a = sitk.GetArrayFromImage(first) > 0
    b = sitk.GetArrayFromImage(second) > 0

    if a.shape != b.shape:
        raise ValueError("Mask shape mismatch")

    denominator = np.count_nonzero(a) + np.count_nonzero(b)

    if denominator == 0:
        raise IndeterminateResultError(
            "Both masks are empty"
        )

    intersection = np.count_nonzero(a & b)

    return float(2 * intersection / denominator)


def register_vibe_to_pdfs(
    pdfs_labels: sitk.Image,
    vibe_labels: sitk.Image,
) -> RegistrationResult:

    # PDFS is the fixed image.
    fixed_mask = binary_mask(
        pdfs_labels,
        (1,),
    )

    # VIBE is the moving image.
    moving_mask = binary_mask(
        vibe_labels,
        (1, 2, 3),
    )

    # Measure overlap before registration.
    identity = sitk.Transform(
        3,
        sitk.sitkIdentity,
    )

    before = sitk.Resample(
        moving_mask,
        fixed_mask,
        identity,
        sitk.sitkNearestNeighbor,
        0,
        sitk.sitkUInt8,
    )

    dice_before = dice_score(
        fixed_mask,
        before,
    )

    fixed = sitk.Cast(
        fixed_mask,
        sitk.sitkFloat32,
    )

    moving = sitk.Cast(
        moving_mask,
        sitk.sitkFloat32,
    )

    # Initialize using mask centers of mass.
    initial = sitk.CenteredTransformInitializer(
        fixed,
        moving,
        sitk.AffineTransform(3),
        sitk.CenteredTransformInitializerFilter.MOMENTS,
    )

    registration = sitk.ImageRegistrationMethod()

    registration.SetMetricAsMeanSquares()
    registration.SetInterpolator(sitk.sitkLinear)

    registration.SetOptimizerAsRegularStepGradientDescent(
        learningRate=1.0,
        minStep=0.001,
        numberOfIterations=100,
        gradientMagnitudeTolerance=1e-6,
    )

    registration.SetOptimizerScalesFromPhysicalShift()

    registration.SetShrinkFactorsPerLevel(
        [2, 1]
    )

    registration.SetSmoothingSigmasPerLevel(
        [1, 0]
    )

    registration.SmoothingSigmasAreSpecifiedInPhysicalUnitsOn()

    registration.SetInitialTransform(
        initial,
        inPlace=True,
    )

    try:
        registration.Execute(
            fixed,
            moving,
        )

    except RuntimeError:
        raise IndeterminateResultError(
            "Image registration failed"
        ) from None

    transform = sitk.AffineTransform(initial)

    parameters = np.asarray(
        transform.GetParameters()
    )

    if not np.isfinite(parameters).all():
        raise IndeterminateResultError(
            "Invalid registration parameters"
        )

    matrix = np.asarray(
        transform.GetMatrix()
    ).reshape(3, 3)

    if np.linalg.det(matrix) <= 0:
        raise IndeterminateResultError(
            "Invalid affine transformation"
        )

    # Resample original VIBE labels to PDFS.
    aligned_labels = sitk.Resample(
        vibe_labels,
        pdfs_labels,
        transform,
        sitk.sitkNearestNeighbor,
        0,
        sitk.sitkUInt8,
    )

    aligned_mask = binary_mask(
        aligned_labels,
        (1, 2, 3),
    )

    dice_after = dice_score(
        fixed_mask,
        aligned_mask,
    )

    return RegistrationResult(
        transform=transform,
        aligned_labels=aligned_labels,
        dice_before=dice_before,
        dice_after=dice_after,
        stop_condition=(
            registration.GetOptimizerStopConditionDescription()
        ),
    )

