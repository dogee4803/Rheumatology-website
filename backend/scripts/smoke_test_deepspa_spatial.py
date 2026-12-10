
import numpy as np

from app.ml.inputs import FrameInput, StudyInput
from app.ml.geometry import build_series_volume

from app.ml.deepspa.preprocessing import (
    PreparedVolume,
    DeepSpAPreprocessor,
)

from app.ml.deepspa.spatial import (
    AXIS_PERMUTATION,
    LPS_TO_RAS,
    series_to_image,
    restore_bone_labels,
)


def main():

    rng = np.random.default_rng(42)

    frames = tuple(
        FrameInput(
            study_uid="1.2.3",
            series_uid="1.2.3.1",
            sop_instance_uid=f"1.2.3.1.{i + 1}",
            pixels=rng.integers(
                0,
                3000,
                size=(32, 48),
                dtype=np.uint16,
            ),
            position=(
                10.0,
                20.0,
                30.0 + i * 3.0,
            ),
            orientation=(
                1.0, 0.0, 0.0,
                0.0, 1.0, 0.0,
            ),
            pixel_spacing=(1.0, 1.0),
            sequence="pdfs",
        )
        for i in range(10)
    )

    volume = build_series_volume(
        StudyInput(frames=frames),
        "1.2.3.1",
    )

    image = series_to_image(volume)

    print("=== SIMPLEITK IMAGE ===")
    print("Size:", image.GetSize())
    print("Spacing:", image.GetSpacing())
    print("Origin:", image.GetOrigin())
    print("Direction:", image.GetDirection())

    # Test physical coordinates.
    np.testing.assert_allclose(
        image.TransformIndexToPhysicalPoint(
            (4, 5, 6)
        ),
        volume.voxel_to_patient(6, 5, 4),
    )

    # Test exact restoration without resampling.
    mask = np.zeros(
        volume.shape,
        dtype=np.uint8,
    )

    mask[2:5, 4:8, 10:15] = 1

    labels_xyz = mask.transpose(2, 1, 0)

    prepared = PreparedVolume(
        pixels=volume.pixels.transpose(
            2, 1, 0
        ).astype(np.float32),

        affine=(
            LPS_TO_RAS
            @ volume.affine
            @ AXIS_PERMUTATION
        ),

        source_shape=volume.shape,
        source_affine=volume.affine.copy(),
    )

    restored = restore_bone_labels(
        labels_xyz,
        prepared,
        volume,
    )

    np.testing.assert_array_equal(
        restored,
        mask,
    )

    print("\nExact restoration: PASSED")

    # Test restoration after actual preprocessing.
    prepared = DeepSpAPreprocessor().prepare(
        volume
    )

    labels = np.zeros(
        prepared.shape,
        dtype=np.uint8,
    )

    labels[6, 8, 4] = 1

    restored = restore_bone_labels(
        labels,
        prepared,
        volume,
    )

    # Prepared XYZ index (6, 8, 4)
    # corresponds to original ZYX (2, 12, 9).
    assert restored[2, 12, 9] == 1

    assert restored.shape == volume.shape

    print("\n=== RESAMPLED MASK ===")
    print("Prepared shape:", labels.shape)
    print("Restored shape:", restored.shape)
    print("Unique labels:", np.unique(restored))
    print("Marked voxels:", np.count_nonzero(restored))

    print("\nSPATIAL SMOKE TEST PASSED")


if __name__ == "__main__":
    main()

