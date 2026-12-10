
from time import perf_counter

import numpy as np
import SimpleITK as sitk

from app.ml.deepspa.roi import (
    extract_joint_roi,
    check_geometry,
)


def main():

    shape = (96, 96, 96)

    z, y, x = np.indices(shape)

    labels = np.zeros(
        shape,
        dtype=np.uint8,
    )

    # Synthetic right pelvis.
    labels[
        ((x - 24) / 10) ** 2
        + ((y - 48) / 18) ** 2
        + ((z - 48) / 20) ** 2
        <= 1
    ] = 1

    # Synthetic sacrum.
    labels[
        ((x - 48) / 9) ** 2
        + ((y - 48) / 14) ** 2
        + ((z - 48) / 17) ** 2
        <= 1
    ] = 2

    # Synthetic left pelvis.
    labels[
        ((x - 72) / 10) ** 2
        + ((y - 48) / 18) ** 2
        + ((z - 48) / 20) ** 2
        <= 1
    ] = 3

    vibe_labels = sitk.GetImageFromArray(
        labels
    )

    vibe_labels.SetSpacing(
        (1.5, 1.5, 1.5)
    )

    vibe_labels.SetOrigin(
        (10.0, 20.0, 30.0)
    )

    pdfs_labels = sitk.GetImageFromArray(
        (labels > 0).astype(np.uint8)
    )

    pdfs_labels.CopyInformation(
        vibe_labels
    )

    rng = np.random.default_rng(42)

    pixels = rng.uniform(
        0,
        1000,
        size=shape,
    ).astype(np.float32)

    pdfs_image = sitk.GetImageFromArray(
        pixels
    )

    pdfs_image.CopyInformation(
        vibe_labels
    )

    start = perf_counter()

    roi = extract_joint_roi(
        pdfs_image=pdfs_image,
        pdfs_labels=pdfs_labels,
        aligned_vibe_labels=vibe_labels,
    )

    elapsed = (
        perf_counter() - start
    ) * 1000

    print("=== ORIGINAL IMAGE ===")
    print("Size:", pdfs_image.GetSize())
    print("Spacing:", pdfs_image.GetSpacing())

    print("\n=== JOINT ROI ===")
    print("Size:", roi.image.GetSize())
    print("Spacing:", roi.image.GetSpacing())
    print("Origin:", roi.image.GetOrigin())
    print("Direction:", roi.image.GetDirection())

    bones = sitk.GetArrayFromImage(
        roi.bone_mask
    )

    joint = sitk.GetArrayFromImage(
        roi.joint_mask
    )

    print("Bone voxels:", np.count_nonzero(bones))
    print("Joint voxels:", np.count_nonzero(joint))
    print("Bone labels:", np.unique(bones))
    print(f"Processing time: {elapsed:.2f} ms")

    assert roi.image.GetSpacing() == (
        1.0, 1.0, 1.0
    )

    assert bones.any()
    assert joint.any()

    assert set(np.unique(bones)) <= {0, 1}
    assert set(np.unique(joint)) <= {0, 1}

    check_geometry(
        roi.image,
        roi.bone_mask,
    )

    check_geometry(
        roi.image,
        roi.joint_mask,
    )

    print("\nROI SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
