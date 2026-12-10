
from dataclasses import dataclass

import numpy as np

from app.ml.errors import UnsupportedInputError
from app.ml.inputs import FrameInput, StudyInput
from app.ml.limits import check_volume_shape


@dataclass(frozen=True, slots=True)
class SeriesVolume:
    series_uid: str
    frames: tuple[FrameInput, ...]
    pixels: np.ndarray
    spacing: tuple[float, float, float]
    affine: np.ndarray

    @property
    def shape(self):
        return self.pixels.shape

    def voxel_to_patient(
        self,
        z: float,
        y: float,
        x: float,
    ) -> np.ndarray:

        point = np.array([z, y, x, 1.0])

        return (self.affine @ point)[:3]

    def patient_to_voxel(
        self,
        x: float,
        y: float,
        z: float,
    ) -> np.ndarray:

        point = np.array([x, y, z, 1.0])

        return np.linalg.solve(
            self.affine,
            point,
        )[:3]


def build_series_volume(
    study: StudyInput,
    series_uid: str,
) -> SeriesVolume:

    frames = [
        frame
        for frame in study.frames
        if frame.series_uid == series_uid
    ]

    if len(frames) < 2:
        raise UnsupportedInputError(
            "At least two slices are required"
        )

    reference = frames[0]
    check_volume_shape((len(frames), *reference.pixels.shape))

    orientation = np.asarray(
        reference.orientation,
        dtype=np.float64,
    )

    # DICOM: first direction follows columns,
    # second direction follows rows.
    x_direction = orientation[:3]
    y_direction = orientation[3:]

    normal = np.cross(
        x_direction,
        y_direction,
    )

    normal /= np.linalg.norm(normal)

    row_spacing, column_spacing = (
        reference.pixel_spacing
    )

    # Check compatibility of all slices.
    for frame in frames:

        if frame.pixels.shape != reference.pixels.shape:
            raise UnsupportedInputError(
                "Inconsistent slice dimensions"
            )

        if frame.pixels.dtype != reference.pixels.dtype:
            raise UnsupportedInputError(
                "Inconsistent pixel data types"
            )

        if not np.allclose(
            frame.orientation,
            reference.orientation,
            atol=1e-4,
            rtol=0,
        ):
            raise UnsupportedInputError(
                "Inconsistent slice orientation"
            )

        if not np.allclose(
            frame.pixel_spacing,
            reference.pixel_spacing,
            atol=1e-4,
            rtol=0,
        ):
            raise UnsupportedInputError(
                "Inconsistent pixel spacing"
            )

    # Sort slices by physical position.
    def slice_position(frame):
        return float(
            np.dot(frame.position, normal)
        )

    frames.sort(key=slice_position)

    positions = np.asarray([
        slice_position(frame)
        for frame in frames
    ])

    distances = np.diff(positions)

    if np.any(distances <= 1e-4):
        raise UnsupportedInputError(
            "Duplicate spatial slice positions"
        )

    slice_spacing = float(
        np.median(distances)
    )

    # Reject irregular slice spacing.
    if not np.allclose(
        distances,
        slice_spacing,
        atol=0.01,
        rtol=0,
    ):
        raise UnsupportedInputError(
            "Irregular slice spacing"
        )

    origin = np.asarray(
        frames[0].position,
        dtype=np.float64,
    )

    # Reject slices that do not form
    # a regular orthogonal volume.
    for index, frame in enumerate(frames):

        expected_position = (
            origin
            + normal * index * slice_spacing
        )

        if not np.allclose(
            frame.position,
            expected_position,
            atol=0.01,
            rtol=0,
        ):
            raise UnsupportedInputError(
                "Inconsistent spatial grid"
            )

    volume = np.stack(
        [frame.pixels for frame in frames],
        axis=0,
    )

    # Transformation from array indices
    # (z, y, x) to DICOM patient coordinates.
    affine = np.eye(4, dtype=np.float64)

    affine[:3, 0] = normal * slice_spacing
    affine[:3, 1] = y_direction * row_spacing
    affine[:3, 2] = x_direction * column_spacing
    affine[:3, 3] = origin

    return SeriesVolume(
        series_uid=series_uid,
        frames=tuple(frames),
        pixels=volume,
        spacing=(
            slice_spacing,
            row_spacing,
            column_spacing,
        ),
        affine=affine,
    )
