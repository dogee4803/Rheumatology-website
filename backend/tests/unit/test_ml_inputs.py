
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

def test_sequence_assignment():
    first = make_frame()

    second = make_frame(
        series_uid="1.2.3.2",
        sop_instance_uid="1.2.3.2.1",
    )

    study = StudyInput(
        frames=(first, second)
    )

    updated = study.with_sequences({
        "1.2.3.1": "pdfs",
        "1.2.3.2": "vibe",
    })

    assert updated.frames[0].sequence == "pdfs"
    assert updated.frames[1].sequence == "vibe"

    assert study.frames[0].sequence is None
    assert study.frames[1].sequence is None


def test_unknown_series_assignment():
    study = StudyInput(
        frames=(make_frame(),)
    )

    with pytest.raises(ValueError):
        study.with_sequences({
            "9.9.9": "pdfs",
        })


def test_invalid_sequence_label():
    with pytest.raises(ValueError):
        make_frame(sequence="unknown")


def test_inconsistent_series_sequence():
    first = make_frame(
        sequence="pdfs"
    )

    second = make_frame(
        sop_instance_uid="1.2.3.1.2",
        sequence="vibe",
    )

    with pytest.raises(ValueError):
        StudyInput(frames=(first, second))

def test_inconsistent_frame_of_reference_in_series():
    first = make_frame(frame_of_reference_uid="1.2.3.100")
    second = make_frame(
        sop_instance_uid="1.2.3.1.2", frame_of_reference_uid="1.2.3.200"
    )
    with pytest.raises(ValueError):
        StudyInput(frames=(first, second))


@pytest.mark.parametrize("second_reference", [None, "1.2.3.200"])
def test_shared_frame_of_reference_rejects_unknown_or_different(second_reference):
    first = make_frame(frame_of_reference_uid="1.2.3.100")
    second = make_frame(
        series_uid="1.2.3.2", sop_instance_uid="1.2.3.2.1",
        frame_of_reference_uid=second_reference,
    )
    study = StudyInput(frames=(first, second))
    with pytest.raises(ValueError):
        study.require_shared_frame_of_reference("1.2.3.1", "1.2.3.2")


def test_shared_frame_of_reference_preserved_after_assignment():
    first = make_frame(frame_of_reference_uid="1.2.3.100")
    second = make_frame(
        series_uid="1.2.3.2", sop_instance_uid="1.2.3.2.1",
        frame_of_reference_uid="1.2.3.100",
    )
    study = StudyInput(frames=(first, second)).with_sequences({
        "1.2.3.1": "pdfs", "1.2.3.2": "vibe"
    })
    assert study.require_shared_frame_of_reference("1.2.3.1", "1.2.3.2") == "1.2.3.100"
