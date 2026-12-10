import numpy as np
import pytest

from app.ml.errors import UnsupportedInputError
from app.ml import limits


def test_upload_count_limit():
    with pytest.raises(UnsupportedInputError):
        limits.check_upload_budget([b"x"] * (limits.MAX_FILES + 1))


def test_upload_byte_limit(monkeypatch):
    monkeypatch.setattr(limits, "MAX_UPLOAD_BYTES", 4)
    limits.check_upload_budget([b"12", b"34"])
    with pytest.raises(UnsupportedInputError):
        limits.check_upload_budget([b"12", b"345"])


def test_frame_axis_limit():
    with pytest.raises(UnsupportedInputError):
        limits.check_frame_budget(limits.MAX_FRAME_AXIS + 1, 1, 0)


def test_study_pixel_budget(monkeypatch):
    monkeypatch.setattr(limits, "MAX_STUDY_PIXELS", 32)
    total = limits.check_frame_budget(4, 4, 0)
    assert limits.check_frame_budget(4, 4, total) == 32
    with pytest.raises(UnsupportedInputError):
        limits.check_frame_budget(4, 4, 32)


def test_volume_limits():
    assert limits.check_volume_shape((512, 512, 32)) == (512, 512, 32)
    for shape in ((512, 512, 33), (513, 1, 1), (0, 4, 4), (4, 4), (1.5, 4, 4)):
        with pytest.raises(UnsupportedInputError):
            limits.check_volume_shape(shape)


def test_resampling_accepts_anisotropic_rotated_grid():
    affine = np.eye(4)
    affine[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 3]]
    affine[:3, 3] = [10, 20, 30]
    limits.check_resampling_budget((48, 32, 10), affine, 1.5)


def test_resampling_rejects_excessive_physical_extent():
    affine = np.diag([1000.0, 1.0, 1.0, 1.0])
    with pytest.raises(UnsupportedInputError):
        limits.check_resampling_budget((4, 4, 4), affine, 1.5)


def test_resampling_rejects_excessive_voxel_count():
    affine = np.diag([6.0, 6.0, 6.0, 1.0])
    with pytest.raises(UnsupportedInputError):
        limits.check_resampling_budget((80, 80, 80), affine, 1.5)


@pytest.mark.parametrize("value", [0.0, np.nan, np.inf, 1e200])
def test_invalid_resampling_geometry(value):
    affine = np.diag([value, 1.0, 1.0, 1.0])
    with pytest.raises(UnsupportedInputError):
        limits.check_resampling_budget((4, 4, 4), affine, 1.5)


def test_roi_dimensions():
    assert limits.checked_roi_size((79.2, 85.4, 118.2)) == (80, 86, 119)
    for lengths in ((513, 1, 1), (512, 512, 33), (1, 1, np.inf), (0, 1, 1)):
        with pytest.raises(UnsupportedInputError):
            limits.checked_roi_size(lengths)
