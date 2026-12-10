
import numpy as np

from app.ml.inputs import FrameInput, StudyInput
from app.ml.errors import UnsupportedInputError
from app.ml.deepspa.adapter import DeepSpAAdapter


class TestBoneEngine:

    def __init__(self, labels):
        self.labels = labels

    def predict_labels(self, volume):

        assert volume.shape == self.labels.shape

        return self.labels.copy()


class TestBMEEngine:

    def predict_scores(self, volume):

        return np.full(
            volume.shape,
            0.9,
            dtype=np.float32,
        )


def make_study():

    shape = (48, 56, 64)

    z, y, x = np.indices(shape)

    labels = np.zeros(
        shape,
        dtype=np.uint8,
    )

    # Right pelvis.
    labels[
        ((x - 16) / 8) ** 2
        + ((y - 28) / 12) ** 2
        + ((z - 24) / 14) ** 2
        <= 1
    ] = 1

    # Sacrum.
    labels[
        ((x - 32) / 6) ** 2
        + ((y - 28) / 10) ** 2
        + ((z - 24) / 12) ** 2
        <= 1
    ] = 2

    # Left pelvis.
    labels[
        ((x - 48) / 8) ** 2
        + ((y - 28) / 12) ** 2
        + ((z - 24) / 14) ** 2
        <= 1
    ] = 3

    rng = np.random.default_rng(42)

    frames = []

    for series_index, sequence in enumerate(
        ("pdfs", "vibe"),
        start=1,
    ):

        series_uid = f"1.2.3.{series_index}"

        for index in range(shape[0]):

            pixels = rng.integers(
                0,
                3000,
                size=shape[1:],
                dtype=np.uint16,
            )

            frame = FrameInput(
                study_uid="1.2.3",
                series_uid=series_uid,
                sop_instance_uid=(
                    f"{series_uid}.{index + 1}"
                ),
                pixels=pixels,
                position=(
                    0.0,
                    0.0,
                    index * 1.5,
                ),
                orientation=(
                    1.0, 0.0, 0.0,
                    0.0, 1.0, 0.0,
                ),
                pixel_spacing=(1.5, 1.5),
                sequence=sequence,
                frame_of_reference_uid="1.2.3.100",
            )

            frames.append(frame)

    return StudyInput(frames=tuple(frames)), labels


def main():

    study, labels = make_study()

    pdfs_labels = (
        labels > 0
    ).astype(np.uint8)

    adapter = DeepSpAAdapter(
        bme_engine=TestBMEEngine(),
        pdfs_engine=TestBoneEngine(
            pdfs_labels.transpose(2, 1, 0)
        ),
        vibe_engine=TestBoneEngine(
            labels.transpose(2, 1, 0)
        ),
    )

    result = adapter.run_experimental(study)

    print("=== EXPERIMENTAL RESULT ===")
    print("Study frames:", study.frame_count)
    print("Study series:", study.series_count)
    print("Dice before:", result.dice_before)
    print("Dice after:", result.dice_after)
    print("Mask shape:", result.original_mask.shape)
    print("Marked frames:", len(result.findings))
    print("Synthetic volume mm3:", result.volume_mm3)

    print("\n=== TIMINGS ===")

    for stage, elapsed in result.timings_ms.items():

        print(f"{stage}: {elapsed:.2f} ms")

    assert result.original_mask.shape == (
        48, 56, 64
    )

    assert result.original_mask.any()
    assert result.findings
    assert result.volume_mm3 > 0
    assert result.dice_after > 0.95

    # Verify that encoded masks correspond
    # to the original PDFS slices.
    decoded = np.zeros_like(
        result.original_mask
    )

    pdfs_frames = [
        frame
        for frame in study.frames
        if frame.sequence == "pdfs"
    ]

    frame_indices = {
        frame.sop_instance_uid: index
        for index, frame in enumerate(pdfs_frames)
    }

    for finding in result.findings:

        assert finding.feature == "bme"
        assert finding.mask.series_uid == "1.2.3.1"

        index = frame_indices[
            finding.mask.sop_instance_uid
        ]

        flat = decoded[index].ravel()

        for start, length in finding.mask.runs:
            flat[start:start + length] = 1

    np.testing.assert_array_equal(
        decoded,
        result.original_mask,
    )

    print("\nRLE round-trip: PASSED")

    # Missing sequence must be rejected.
    incomplete_study = StudyInput(
        frames=tuple(pdfs_frames)
    )

    try:
        adapter.run_experimental(
            incomplete_study
        )

    except UnsupportedInputError:
        print("Missing sequence rejection: PASSED")

    else:
        raise AssertionError(
            "Incomplete study was accepted"
        )

    print("\nADAPTER SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
