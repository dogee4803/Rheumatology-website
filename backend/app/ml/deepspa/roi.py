
from dataclasses import dataclass

import numpy as np
import SimpleITK as sitk

from scipy.ndimage import (
    binary_dilation,
    generate_binary_structure,
)

from app.ml.errors import IndeterminateResultError


@dataclass(frozen=True, slots=True)
class JointROI:
    image: sitk.Image
    bone_mask: sitk.Image
    joint_mask: sitk.Image
    reference: sitk.Image


def check_geometry(
    first: sitk.Image,
    second: sitk.Image,
):
    if first.GetSize() != second.GetSize():
        raise ValueError("Image size mismatch")

    for getter in (
        "GetOrigin",
        "GetSpacing",
        "GetDirection",
    ):
        a = getattr(first, getter)()
        b = getattr(second, getter)()

        if not np.allclose(
            a,
            b,
            atol=1e-5,
            rtol=0,
        ):
            raise ValueError("Image geometry mismatch")


def extract_joint_roi(
    pdfs_image: sitk.Image,
    pdfs_labels: sitk.Image,
    aligned_vibe_labels: sitk.Image,
) -> JointROI:

    check_geometry(
        pdfs_image,
        pdfs_labels,
    )

    check_geometry(
        pdfs_image,
        aligned_vibe_labels,
    )

    labels = sitk.GetArrayFromImage(
        aligned_vibe_labels
    )

    # Anatomical labels from the VIBE model.
    right_pelvis = labels == 1
    sacrum = labels == 2
    left_pelvis = labels == 3

    if not all((
        right_pelvis.any(),
        sacrum.any(),
        left_pelvis.any(),
    )):
        raise IndeterminateResultError(
            "Required anatomical structures are missing"
        )

    # Original DeepSpA dilation structure.
    structure = generate_binary_structure(
        3,
        1,
    )

    expanded_sacrum = binary_dilation(
        sacrum,
        structure=structure,
        iterations=30,
    )

    expanded_right = binary_dilation(
        right_pelvis,
        structure=structure,
        iterations=10,
    )

    expanded_left = binary_dilation(
        left_pelvis,
        structure=structure,
        iterations=10,
    )

    # Joint region defined by proximity.
    right_joint = (
        expanded_sacrum & expanded_right
    )

    left_joint = (
        expanded_sacrum & expanded_left
    )

    if not right_joint.any() or not left_joint.any():
        raise IndeterminateResultError(
            "Joint region could not be located"
        )

    joint = right_joint | left_joint

    joint_image = sitk.GetImageFromArray(
        joint.astype(np.uint8)
    )

    joint_image.CopyInformation(
        pdfs_image
    )

    # Calculate oriented bounding box.
    stats = sitk.LabelShapeStatisticsImageFilter()

    stats.ComputeOrientedBoundingBoxOn()
    stats.Execute(joint_image)

    if not stats.HasLabel(1):
        raise IndeterminateResultError(
            "Empty joint region"
        )

    spacing = (1.0, 1.0, 1.0)

    size = tuple(
        int(np.ceil(length))
        for length in
        stats.GetOrientedBoundingBoxSize(1)
    )

    if any(value <= 0 for value in size):
        raise IndeterminateResultError(
            "Invalid ROI dimensions"
        )

    direction = np.asarray(
        stats.GetOrientedBoundingBoxDirection(1)
    ).reshape(3, 3).T

    reference = sitk.Image(
        list(size),
        sitk.sitkUInt8,
    )

    reference.SetSpacing(spacing)

    reference.SetOrigin(
        stats.GetOrientedBoundingBoxOrigin(1)
    )

    reference.SetDirection(
        tuple(direction.ravel())
    )

    # Preserve only the relevant PDFS bone class.
    bone_array = (
        sitk.GetArrayFromImage(pdfs_labels) == 1
    ).astype(np.uint8)

    if not bone_array.any():
        raise IndeterminateResultError(
            "Empty PDFS bone mask"
        )

    bone_image = sitk.GetImageFromArray(
        bone_array
    )

    bone_image.CopyInformation(
        pdfs_image
    )

    identity = sitk.Transform(
        3,
        sitk.sitkIdentity,
    )

    # Match the original ROI resampling method.
    cropped_image = sitk.Resample(
        pdfs_image,
        reference,
        identity,
        sitk.sitkNearestNeighbor,
        0,
        sitk.sitkFloat32,
    )

    cropped_bones = sitk.Resample(
        bone_image,
        reference,
        identity,
        sitk.sitkNearestNeighbor,
        0,
        sitk.sitkUInt8,
    )

    cropped_joint = sitk.Resample(
        joint_image,
        reference,
        identity,
        sitk.sitkNearestNeighbor,
        0,
        sitk.sitkUInt8,
    )

    if not sitk.GetArrayViewFromImage(
        cropped_bones
    ).any():
        raise IndeterminateResultError(
            "ROI contains no bone tissue"
        )

    if not sitk.GetArrayViewFromImage(
        cropped_joint
    ).any():
        raise IndeterminateResultError(
            "ROI contains no joint region"
        )

    return JointROI(
        image=cropped_image,
        bone_mask=cropped_bones,
        joint_mask=cropped_joint,
        reference=reference,
    )
