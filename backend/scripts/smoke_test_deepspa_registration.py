
from time import perf_counter

import numpy as np
import SimpleITK as sitk

from app.ml.deepspa.registration import (
    register_vibe_to_pdfs,
)


def main():

    # Create an asymmetric synthetic bone mask.
    fixed_array = np.zeros(
        (48, 48, 48),
        dtype=np.uint8,
    )

    fixed_array[10:30, 12:28, 8:16] = 1
    fixed_array[14:34, 15:31, 24:34] = 1
    fixed_array[18:25, 16:23, 16:24] = 1

    fixed = sitk.GetImageFromArray(
        fixed_array
    )

    fixed.SetSpacing(
        (1.0, 1.0, 1.0)
    )

    # Simulate VIBE with a known physical displacement.
    moving = sitk.GetImageFromArray(
        fixed_array.copy()
    )

    moving.SetSpacing(
        (1.0, 1.0, 1.0)
    )

    expected_translation = (
        5.0,
        -3.0,
        2.0,
    )

    moving.SetOrigin(
        expected_translation
    )

    start = perf_counter()

    result = register_vibe_to_pdfs(
        pdfs_labels=fixed,
        vibe_labels=moving,
    )

    elapsed = (perf_counter() - start) * 1000

    transform = result.transform

    print("=== REGISTRATION ===")
    print("Dice before:", result.dice_before)
    print("Dice after:", result.dice_after)
    print("Translation:", transform.GetTranslation())
    print("Matrix:", transform.GetMatrix())
    print("Stop condition:", result.stop_condition)
    print(f"Time: {elapsed:.2f} ms")

    point = (20.0, 20.0, 20.0)

    transformed_point = transform.TransformPoint(
        point
    )

    expected_point = (
        np.asarray(point)
        + np.asarray(expected_translation)
    )

    np.testing.assert_allclose(
        transformed_point,
        expected_point,
        atol=1.0,
    )

    assert result.dice_after > result.dice_before
    assert result.dice_after > 0.95

    assert (
        result.aligned_labels.GetSize()
        == fixed.GetSize()
    )

    assert (
        result.aligned_labels.GetOrigin()
        == fixed.GetOrigin()
    )

    assert (
        result.aligned_labels.GetDirection()
        == fixed.GetDirection()
    )

    assert (
        result.aligned_labels.GetSpacing()
        == fixed.GetSpacing()
    )

    print("\nREGISTRATION SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
