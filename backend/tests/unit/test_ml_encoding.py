
import numpy as np
import pytest

from app.ml.encoding import (
    encode_rle,
    mask_to_findings,
)

from app.ml.geometry import build_series_volume
from app.ml.inputs import FrameInput, StudyInput


def make_volume():

    frames = tuple(
        FrameInput(
            study_uid="1.2.3",
            series_uid="1.2.3.1",
            sop_instance_uid=f"1.2.3.1.{i + 1}",
            pixels=np.zeros(
                (4, 4),
                dtype=np.uint16,
            ),
            position=(0.0, 0.0, i * 3.0),
            orientation=(
                1.0, 0.0, 0.0,
                0.0, 1.0, 0.0,
            ),
            pixel_spacing=(1.0, 1.0),
        )
        for i in range(3)
    )

    return build_series_volume(
        StudyInput(frames=frames),
        "1.2.3.1",
    )


def test_rle_encoding():

    mask = np.array([
        [0, 0, 0, 0],
        [0, 1, 1, 0],
        [0, 1, 1, 0],
        [0, 0, 0, 0],
    ], dtype=np.uint8)

    assert encode_rle(mask) == [
        (5, 2),
        (9, 2),
    ]


def test_empty_mask():

    mask = np.zeros(
        (4, 4),
        dtype=np.uint8,
    )

    assert encode_rle(mask) == []


def test_full_mask():

    mask = np.ones(
        (4, 4),
        dtype=np.uint8,
    )

    assert encode_rle(mask) == [(0, 16)]


def test_mask_boundaries():

    mask = np.zeros(
        (4, 4),
        dtype=np.uint8,
    )

    mask[0, 0] = 1
    mask[3, 3] = 1

    assert encode_rle(mask) == [
        (0, 1),
        (15, 1),
    ]


def test_invalid_mask():

    mask = np.full(
        (4, 4),
        2,
        dtype=np.uint8,
    )

    with pytest.raises(ValueError):
        encode_rle(mask)


def test_mask_to_findings():

    volume = make_volume()

    mask = np.zeros(
        volume.shape,
        dtype=np.uint8,
    )

    mask[1, 1:3, 1:3] = 1
    mask[2, 0, 0] = 1

    findings = mask_to_findings(
        mask,
        volume,
        "bme",
    )

    assert len(findings) == 2

    assert findings[0].feature == "bme"

    assert findings[0].mask.sop_instance_uid == (
        "1.2.3.1.2"
    )

    assert findings[0].mask.runs == [
        (5, 2),
        (9, 2),
    ]

    assert findings[1].mask.sop_instance_uid == (
        "1.2.3.1.3"
    )

    assert findings[1].mask.runs == [(0, 1)]


def test_no_findings():

    volume = make_volume()

    mask = np.zeros(
        volume.shape,
        dtype=np.uint8,
    )

    assert mask_to_findings(
        mask,
        volume,
        "bme",
    ) == []


def test_invalid_volume_shape():

    volume = make_volume()

    mask = np.zeros(
        (5, 4, 4),
        dtype=np.uint8,
    )

    with pytest.raises(ValueError):
        mask_to_findings(
            mask,
            volume,
            "bme",
        )
