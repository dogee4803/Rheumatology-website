
from dataclasses import replace

import numpy as np
import pytest

from app.ml.errors import UnsupportedInputError
from app.ml.geometry import build_series_volume
from app.ml.inputs import FrameInput, StudyInput


SERIES_UID = "1.2.3.1"


def make_frame(index, **overrides):
    data = {
        "study_uid": "1.2.3",
        "series_uid": SERIES_UID,
        "sop_instance_uid": f"1.2.3.1.{index + 1}",
        "pixels": np.full(
            (4, 4),
            index,
            dtype=np.uint16,
        ),
        "position": (0.0, 0.0, index * 3.0),
        "orientation": (
            1.0, 0.0, 0.0,
            0.0, 1.0, 0.0,
        ),
        "pixel_spacing": (1.0, 1.0),
    }

    data.update(overrides)

    return FrameInput(**data)


def make_study(*frames):
    return StudyInput(frames=frames)


def test_volume_shape_and_sorting():
    study = make_study(
        make_frame(2),
        make_frame(0),
        make_frame(1),
    )

    volume = build_series_volume(
        study,
        SERIES_UID,
    )

    assert volume.shape == (3, 4, 4)
    assert volume.spacing == (3.0, 1.0, 1.0)

    assert volume.pixels[:, 0, 0].tolist() == [
        0, 1, 2
    ]


def test_voxel_to_patient():
    study = make_study(
        make_frame(0),
        make_frame(1),
        make_frame(2),
    )

    volume = build_series_volume(
        study,
        SERIES_UID,
    )

    np.testing.assert_allclose(
        volume.voxel_to_patient(2, 1, 3),
        [3.0, 1.0, 6.0],
    )


def test_patient_to_voxel():
    study = make_study(
        make_frame(0),
        make_frame(1),
        make_frame(2),
    )

    volume = build_series_volume(
        study,
        SERIES_UID,
    )

    np.testing.assert_allclose(
        volume.patient_to_voxel(3, 1, 6),
        [2.0, 1.0, 3.0],
    )


def test_rotated_volume():
    orientation = (
        0.0, 1.0, 0.0,
        0.0, 0.0, 1.0,
    )

    frames = tuple(
        make_frame(
            index,
            orientation=orientation,
            position=(
                10.0 + index * 3.0,
                20.0,
                30.0,
            ),
            pixel_spacing=(2.0, 3.0),
        )
        for index in range(3)
    )

    volume = build_series_volume(
        StudyInput(frames=frames),
        SERIES_UID,
    )

    np.testing.assert_allclose(
        volume.voxel_to_patient(1, 1, 1),
        [13.0, 23.0, 32.0],
    )

    np.testing.assert_allclose(
        volume.patient_to_voxel(13, 23, 32),
        [1.0, 1.0, 1.0],
    )


def test_duplicate_positions():
    study = make_study(
        make_frame(0),
        make_frame(
            1,
            position=(0.0, 0.0, 0.0),
        ),
    )

    with pytest.raises(UnsupportedInputError):
        build_series_volume(study, SERIES_UID)


def test_irregular_spacing():
    study = make_study(
        make_frame(0),
        make_frame(1),
        make_frame(
            2,
            position=(0.0, 0.0, 8.0),
        ),
    )

    with pytest.raises(UnsupportedInputError):
        build_series_volume(study, SERIES_UID)


def test_inconsistent_orientation():
    study = make_study(
        make_frame(0),
        make_frame(
            1,
            orientation=(
                0.0, 1.0, 0.0,
                0.0, 0.0, 1.0,
            ),
        ),
    )

    with pytest.raises(UnsupportedInputError):
        build_series_volume(study, SERIES_UID)


def test_inconsistent_pixel_spacing():
    study = make_study(
        make_frame(0),
        make_frame(
            1,
            pixel_spacing=(2.0, 2.0),
        ),
    )

    with pytest.raises(UnsupportedInputError):
        build_series_volume(study, SERIES_UID)


def test_shifted_slice():
    study = make_study(
        make_frame(0),
        make_frame(
            1,
            position=(1.0, 0.0, 3.0),
        ),
    )

    with pytest.raises(UnsupportedInputError):
        build_series_volume(study, SERIES_UID)


def test_single_slice():
    study = make_study(make_frame(0))

    with pytest.raises(UnsupportedInputError):
        build_series_volume(study, SERIES_UID)


def test_series_isolation():
    first = make_frame(0)
    second = make_frame(1)

    other = replace(
        make_frame(2),
        series_uid="1.2.3.2",
    )

    study = make_study(
        first,
        second,
        other,
    )

    volume = build_series_volume(
        study,
        SERIES_UID,
    )

    assert volume.shape == (2, 4, 4)
    assert len(volume.frames) == 2
