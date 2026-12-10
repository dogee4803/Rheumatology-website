
import numpy as np

from app.ml.contracts import Feature, Finding, FrameMask
from app.ml.geometry import SeriesVolume


def validate_binary_mask(mask: np.ndarray) -> None:
    if mask.size == 0:
        raise ValueError("Empty mask array")

    if mask.dtype.kind not in "biu":
        raise ValueError("Expected integer or boolean mask")

    if not np.isin(mask, (0, 1)).all():
        raise ValueError("Mask must be binary")


def encode_rle(
    mask: np.ndarray,
) -> list[tuple[int, int]]:

    if mask.ndim != 2:
        raise ValueError("Expected a 2D mask")

    validate_binary_mask(mask)

    # Flatten in row-major order.
    flat = mask.ravel(order="C")

    # Add zeros at both boundaries.
    padded = np.concatenate([
        np.zeros(1, dtype=np.int8),
        flat.astype(np.int8),
        np.zeros(1, dtype=np.int8),
    ])

    transitions = np.diff(padded)

    starts = np.flatnonzero(transitions == 1)
    ends = np.flatnonzero(transitions == -1)

    return [
        (int(start), int(end - start))
        for start, end in zip(starts, ends, strict=True)
    ]


def mask_to_findings(
    mask: np.ndarray,
    volume: SeriesVolume,
    feature: Feature,
) -> list[Finding]:

    if mask.shape != volume.shape:
        raise ValueError("Mask and volume shape mismatch")

    validate_binary_mask(mask)

    findings = []

    for index, frame in enumerate(volume.frames):

        runs = encode_rle(mask[index])

        if not runs:
            continue

        finding = Finding(
            feature=feature,
            side=None,
            mask=FrameMask(
                series_uid=frame.series_uid,
                sop_instance_uid=frame.sop_instance_uid,
                rows=frame.rows,
                columns=frame.columns,
                runs=runs,
            ),
        )

        findings.append(finding)

    return findings
