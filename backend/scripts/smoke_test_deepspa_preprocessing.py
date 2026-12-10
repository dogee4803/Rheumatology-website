
import numpy as np

from app.ml.inputs import FrameInput, StudyInput
from app.ml.geometry import build_series_volume
from app.ml.deepspa.preprocessing import (
    DeepSpAPreprocessor,
)


def main():

    rng = np.random.default_rng(42)

    frames = tuple(
        FrameInput(
            study_uid="1.2.3",
            series_uid="1.2.3.1",
            sop_instance_uid=f"1.2.3.1.{index + 1}",
            pixels=rng.integers(
                0,
                3000,
                size=(32, 48),
                dtype=np.uint16,
            ),
            position=(
                0.0,
                0.0,
                index * 3.0,
            ),
            orientation=(
                1.0, 0.0, 0.0,
                0.0, 1.0, 0.0,
            ),
            pixel_spacing=(1.0, 1.0),
            sequence="pdfs",
        )
        for index in range(10)
    )

    study = StudyInput(frames=frames)

    volume = build_series_volume(
        study,
        "1.2.3.1",
    )

    print("=== ORIGINAL VOLUME ===")
    print("Shape (ZYX):", volume.shape)
    print("Spacing:", volume.spacing)
    print("Minimum:", volume.pixels.min())
    print("Maximum:", volume.pixels.max())
    print("Affine (LPS):")
    print(volume.affine)

    preprocessor = DeepSpAPreprocessor()

    prepared = preprocessor.prepare(volume)

    print("\n=== PREPARED VOLUME ===")
    print("Shape (XYZ):", prepared.shape)
    print("Spacing:", prepared.spacing)
    print("Data type:", prepared.pixels.dtype)
    print("Minimum:", prepared.pixels.min())
    print("Maximum:", prepared.pixels.max())
    print("Affine (RAS):")
    print(prepared.affine)

    assert prepared.pixels.ndim == 3
    assert prepared.pixels.dtype == np.float32
    assert np.isfinite(prepared.pixels).all()

    np.testing.assert_allclose(
        prepared.spacing,
        (1.5, 1.5, 1.5),
        atol=1e-5,
    )

    np.testing.assert_allclose(
        prepared.source_affine,
        volume.affine,
    )

    assert prepared.source_shape == volume.shape
    assert prepared.pixels.min() >= -1.00001
    assert prepared.pixels.max() <= 1.00001

    print("\nPREPROCESSING SMOKE TEST PASSED")


if __name__ == "__main__":
    main()

