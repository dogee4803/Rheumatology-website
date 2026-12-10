
import argparse
from time import perf_counter

import numpy as np
import SimpleITK as sitk

from app.ml.deepspa.engine import BMEEngine
from app.ml.deepspa.bme import BMESegmenter
from app.ml.deepspa.roi import JointROI


class TestEngine:
    """Synthetic predictions for geometry testing only."""

    def predict_scores(self, volume):

        scores = np.zeros(
            volume.shape,
            dtype=np.float32,
        )

        # Inside bone, above threshold.
        scores[9, 8, 7] = 0.9
        scores[10, 8, 7] = 0.31

        # Inside bone, at threshold.
        scores[11, 8, 7] = 0.3

        # Outside bone.
        scores[1, 1, 1] = 0.99

        return scores


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--weights",
        default=None,
    )

    parser.add_argument(
        "--device",
        default="cpu",
    )

    args = parser.parse_args()

    rng = np.random.default_rng(42)

    # Original image in ZYX order.
    original = sitk.GetImageFromArray(
        rng.uniform(
            0,
            3000,
            size=(48, 56, 64),
        ).astype(np.float32)
    )

    original.SetSpacing(
        (1.0, 1.0, 1.0)
    )

    original.SetOrigin(
        (10.0, 20.0, 30.0)
    )

    # Extract a synthetic ROI from the original grid.
    image = sitk.RegionOfInterest(
        original,
        size=[48, 40, 32],
        index=[4, 5, 6],
    )

    bone_array = np.zeros(
        (32, 40, 48),
        dtype=np.uint8,
    )

    bone_array[
        4:25,
        4:30,
        4:35,
    ] = 1

    bone_mask = sitk.GetImageFromArray(
        bone_array
    )

    bone_mask.CopyInformation(image)

    roi = JointROI(
        image=image,
        bone_mask=bone_mask,
        joint_mask=bone_mask,
        reference=image,
    )

    if args.weights:
        engine = BMEEngine(
            weights_path=args.weights,
            device=args.device,
        )

        print("Mode: trained BME model")

    else:
        engine = TestEngine()

        print("Mode: synthetic geometry test")

    segmenter = BMESegmenter(engine)

    start = perf_counter()

    result = segmenter.segment(
        roi,
        original,
    )

    elapsed = (
        perf_counter() - start
    ) * 1000

    restored = sitk.GetArrayFromImage(
        result.original_mask
    )

    print("\n=== BME RESULT ===")

    print(
        "ROI scores shape:",
        result.roi_scores.shape,
    )

    print(
        "ROI mask size:",
        result.roi_mask.GetSize(),
    )

    print(
        "Original mask size:",
        result.original_mask.GetSize(),
    )

    print(
        "Predicted volume mm3:",
        result.volume_mm3,
    )

    print(
        "Marked original voxels:",
        np.count_nonzero(restored),
    )

    print(f"Processing time: {elapsed:.2f} ms")

    assert restored.shape == (48, 56, 64)

    assert set(np.unique(restored)) <= {0, 1}

    if not args.weights:

        # ROI index XYZ (9, 8, 7)
        # maps to original ZYX (13, 13, 13).
        assert restored[13, 13, 13] == 1

        assert restored[13, 13, 14] == 1

        # Score equal to threshold is excluded.
        assert restored[13, 13, 15] == 0

        # High score outside bone is excluded.
        assert restored[7, 6, 5] == 0

        assert result.volume_mm3 == 2.0

        assert np.count_nonzero(restored) == 2

    print("\nBME SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
