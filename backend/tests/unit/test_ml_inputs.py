
import numpy as np
import pytest

from app.ml.inputs import FrameInput, StudyInput


def make_frame(**overrides):
    data = {
        "study_uid": "1.2.3",
        "series_uid": "1.2.3.1",
        "sop_instance_uid": "1.2.3.1.1",
        "pixels": np.zeros((256, 256), dtype=np.uint16),
        "position": (0.0, 0.0, 0.0),
        "orientation": (
            1.0, 0.0, 0.0,
            0.0, 1.0, 0.0,
        ),
        "pixel_spacing": (1.0, 1.0),
    }

    data.update(overrides)

    return FrameInput(**data)


def test_valid_frame():
    frame = make_frame()

    assert frame.rows == 256
    assert frame.columns == 256


def test_invalid_dimensions():
    with pytest.raises(ValueError):
        make_frame(
            pixels=np.zeros((10, 256, 256))
        )


def test_empty_pixels():
    with pytest.raises(ValueError):
        make_frame(
            pixels=np.zeros((0, 0))
        )


def test_invalid_spacing():
    with pytest.raises(ValueError):
        make_frame(pixel_spacing=(0.0, 1.0))


def test_invalid_orientation():
    with pytest.raises(ValueError):
        make_frame(
            orientation=(
                1.0, 0.0, 0.0,
                1.0, 0.0, 0.0,
            )
        )


def test_non_finite_pixels():
    with pytest.raises(ValueError):
        make_frame(
            pixels=np.full((4, 4), np.nan)
        )


def test_valid_study():
    first = make_frame()

    second = make_frame(
        sop_instance_uid="1.2.3.1.2",
        position=(0.0, 0.0, 3.0),
    )

    study = StudyInput(
        frames=(first, second)
    )

    assert study.frame_count == 2
    assert study.series_count == 1


def test_multiple_series():
    first = make_frame()

    second = make_frame(
        series_uid="1.2.3.2",
        sop_instance_uid="1.2.3.2.1",
    )

    study = StudyInput(
        frames=(first, second)
    )

    assert study.series_count == 2


def test_empty_study():
    with pytest.raises(ValueError):
        StudyInput(frames=())


def test_duplicate_frames():
    frame = make_frame()

    with pytest.raises(ValueError):
        StudyInput(frames=(frame, frame))


def test_mixed_studies():
    first = make_frame()

    second = make_frame(
        study_uid="4.5.6",
        sop_instance_uid="4.5.6.1.1",
    )

    with pytest.raises(ValueError):
        StudyInput(frames=(first, second))

