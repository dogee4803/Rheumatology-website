
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np


MRSequence = Literal["pdfs", "vibe"]


@dataclass(frozen=True, slots=True)
class FrameInput:
    study_uid: str
    series_uid: str
    sop_instance_uid: str

    pixels: np.ndarray

    position: tuple[float, float, float]

    orientation: tuple[
        float, float, float,
        float, float, float,
    ]

    pixel_spacing: tuple[float, float]
    sequence: MRSequence | None = None
    frame_of_reference_uid: str | None = None

    def __post_init__(self):
        if self.frame_of_reference_uid is not None and not self.frame_of_reference_uid.strip():
            raise ValueError("Empty frame of reference UID")

        if self.sequence not in (None, "pdfs", "vibe"):
            raise ValueError("Unsupported MRI sequence")
        if not all((
            self.study_uid,
            self.series_uid,
            self.sop_instance_uid,
        )):
            raise ValueError("Missing DICOM identifiers")

        if self.pixels.ndim != 2:
            raise ValueError("Expected a 2D pixel array")

        if self.pixels.size == 0:
            raise ValueError("Empty pixel array")

        if self.pixels.dtype.kind not in "iuf":
            raise ValueError("Invalid pixel data type")

        if not np.isfinite(self.pixels).all():
            raise ValueError("Non-finite pixel values")

        if len(self.position) != 3:
            raise ValueError("Invalid image position")

        if len(self.orientation) != 6:
            raise ValueError("Invalid image orientation")

        if len(self.pixel_spacing) != 2:
            raise ValueError("Invalid pixel spacing")

        if not np.isfinite(self.position).all():
            raise ValueError("Non-finite image position")

        if not np.isfinite(self.orientation).all():
            raise ValueError("Non-finite image orientation")

        if not np.isfinite(self.pixel_spacing).all():
            raise ValueError("Non-finite pixel spacing")

        if any(value <= 0 for value in self.pixel_spacing):
            raise ValueError("Pixel spacing must be positive")

        row = np.asarray(self.orientation[:3])
        column = np.asarray(self.orientation[3:])

        if not np.isclose(np.linalg.norm(row), 1.0, atol=1e-4):
            raise ValueError("Invalid row direction")

        if not np.isclose(np.linalg.norm(column), 1.0, atol=1e-4):
            raise ValueError("Invalid column direction")

        if not np.isclose(np.dot(row, column), 0.0, atol=1e-4):
            raise ValueError("Image directions must be orthogonal")

    @property
    def rows(self) -> int:
        return self.pixels.shape[0]

    @property
    def columns(self) -> int:
        return self.pixels.shape[1]


@dataclass(frozen=True, slots=True)
class StudyInput:
    frames: tuple[FrameInput, ...]

    def __post_init__(self):
        if not self.frames:
            raise ValueError("Study contains no frames")

        study_uids = {
            frame.study_uid
            for frame in self.frames
        }

        if len(study_uids) != 1:
            raise ValueError("Frames belong to different studies")

        instance_uids = {
            frame.sop_instance_uid
            for frame in self.frames
        }

        if len(instance_uids) != len(self.frames):
            raise ValueError("Duplicate frames")

        # Проверка последовательностей внутри серии
        series_sequences = {}
        series_references = {}

        for frame in self.frames:
            reference = series_references.setdefault(
                frame.series_uid, frame.frame_of_reference_uid
            )
            if reference != frame.frame_of_reference_uid:
                raise ValueError("Inconsistent frame of reference within series")

            previous = series_sequences.setdefault(
                frame.series_uid,
                frame.sequence,
            )

            if previous != frame.sequence:
                raise ValueError(
                    "Inconsistent sequence within series"
                )

    @property
    def study_uid(self) -> str:
        return self.frames[0].study_uid

    @property
    def series_count(self) -> int:
        return len({
            frame.series_uid
            for frame in self.frames
        })

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    def require_shared_frame_of_reference(self, *series_uids: str) -> str:
        """Conservative policy for the experimental registration pipeline."""
        requested = set(series_uids)
        selected = [frame for frame in self.frames if frame.series_uid in requested]
        if not requested or {frame.series_uid for frame in selected} != requested:
            raise ValueError("Missing series for spatial comparison")
        references = {frame.frame_of_reference_uid for frame in selected}
        if len(references) != 1 or None in references:
            raise ValueError("Expected a shared frame of reference")
        return next(iter(references))

    def with_sequences(
        self,
        assignments: Mapping[str, MRSequence],
    ) -> "StudyInput":

        known_series = {
            frame.series_uid
            for frame in self.frames
        }

        if set(assignments) - known_series:
            raise ValueError("Unknown series UID")

        frames = tuple(
            replace(
                frame,
                sequence=assignments.get(
                    frame.series_uid,
                    frame.sequence,
                ),
            )
            for frame in self.frames
        )

        return StudyInput(frames=frames)