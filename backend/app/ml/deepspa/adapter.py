
from dataclasses import dataclass
from time import perf_counter

import numpy as np
import SimpleITK as sitk

from app.ml.contracts import Finding
from app.ml.encoding import mask_to_findings
from app.ml.errors import (
    IndeterminateResultError,
    UnsupportedInputError,
)
from app.ml.geometry import build_series_volume
from app.ml.inputs import StudyInput

from app.ml.deepspa.engine import (
    BMEEngine,
    PDFSEngine,
    VIBEEngine,
)
from app.ml.deepspa.preprocessing import (
    DeepSpAPreprocessor,
)
from app.ml.deepspa.spatial import (
    series_to_image,
    restore_bone_labels,
)
from app.ml.deepspa.registration import (
    register_vibe_to_pdfs,
)
from app.ml.deepspa.roi import extract_joint_roi
from app.ml.deepspa.bme import BMESegmenter


@dataclass(frozen=True, slots=True)
class ExperimentalResult:
    findings: list[Finding]
    original_mask: np.ndarray
    volume_mm3: float
    dice_before: float
    dice_after: float
    timings_ms: dict[str, float]


class DeepSpAAdapter:
    """Experimental DeepSpA analysis pipeline."""

    def __init__(
        self,
        bme_engine: BMEEngine,
        pdfs_engine: PDFSEngine,
        vibe_engine: VIBEEngine,
    ):
        self.bme_engine = bme_engine
        self.pdfs_engine = pdfs_engine
        self.vibe_engine = vibe_engine

        self.preprocessor = DeepSpAPreprocessor()
        self.segmenter = BMESegmenter(bme_engine)

    @staticmethod
    def _select_series(
        study: StudyInput,
    ) -> tuple[str, str]:

        pdfs_series = {
            frame.series_uid
            for frame in study.frames
            if frame.sequence == "pdfs"
        }

        vibe_series = {
            frame.series_uid
            for frame in study.frames
            if frame.sequence == "vibe"
        }

        if len(pdfs_series) != 1:
            raise UnsupportedInputError(
                "Expected exactly one PDFS series"
            )

        if len(vibe_series) != 1:
            raise UnsupportedInputError(
                "Expected exactly one VIBE series"
            )

        pdfs_uid = next(iter(pdfs_series))
        vibe_uid = next(iter(vibe_series))
        try:
            study.require_shared_frame_of_reference(pdfs_uid, vibe_uid)
        except ValueError:
            raise UnsupportedInputError(
                "PDFS and VIBE must share a known frame of reference"
            ) from None
        return pdfs_uid, vibe_uid

    @staticmethod
    def _labels_to_image(
        labels: np.ndarray,
        reference: sitk.Image,
    ) -> sitk.Image:

        image = sitk.GetImageFromArray(
            labels.astype(np.uint8)
        )

        image.CopyInformation(reference)

        return image

    def run_experimental(
        self,
        study: StudyInput,
    ) -> ExperimentalResult:

        total_start = perf_counter()
        timings = {}

        # 1. Select MRI sequences.
        pdfs_uid, vibe_uid = self._select_series(
            study
        )

        # 2. Reconstruct original volumes.
        start = perf_counter()

        pdfs = build_series_volume(
            study,
            pdfs_uid,
        )

        vibe = build_series_volume(
            study,
            vibe_uid,
        )

        pdfs_image = series_to_image(pdfs)
        vibe_image = series_to_image(vibe)

        timings["volume_reconstruction"] = (
            perf_counter() - start
        ) * 1000

        # 3. Prepare the bone model inputs.
        start = perf_counter()

        prepared_pdfs = self.preprocessor.prepare(
            pdfs
        )

        prepared_vibe = self.preprocessor.prepare(
            vibe
        )

        timings["preprocessing"] = (
            perf_counter() - start
        ) * 1000

        # 4. Bone segmentation.
        start = perf_counter()

        pdfs_labels = self.pdfs_engine.predict_labels(
            prepared_pdfs.pixels
        )

        timings["pdfs_inference"] = (
            perf_counter() - start
        ) * 1000

        start = perf_counter()

        vibe_labels = self.vibe_engine.predict_labels(
            prepared_vibe.pixels
        )

        timings["vibe_inference"] = (
            perf_counter() - start
        ) * 1000

        # 5. Restore original bone geometry.
        start = perf_counter()

        pdfs_labels = restore_bone_labels(
            pdfs_labels,
            prepared_pdfs,
            pdfs,
        )

        vibe_labels = restore_bone_labels(
            vibe_labels,
            prepared_vibe,
            vibe,
        )

        pdfs_mask = self._labels_to_image(
            pdfs_labels,
            pdfs_image,
        )

        vibe_mask = self._labels_to_image(
            vibe_labels,
            vibe_image,
        )

        timings["bone_backmapping"] = (
            perf_counter() - start
        ) * 1000

        # 6. Register VIBE to PDFS.
        start = perf_counter()

        registration = register_vibe_to_pdfs(
            pdfs_labels=pdfs_mask,
            vibe_labels=vibe_mask,
        )

        if registration.dice_after + 1e-6 < (
            registration.dice_before
        ):
            raise IndeterminateResultError(
                "Registration reduced mask overlap"
            )

        timings["registration"] = (
            perf_counter() - start
        ) * 1000

        # 7. Extract the joint region.
        start = perf_counter()

        roi = extract_joint_roi(
            pdfs_image=pdfs_image,
            pdfs_labels=pdfs_mask,
            aligned_vibe_labels=(
                registration.aligned_labels
            ),
        )

        timings["roi_extraction"] = (
            perf_counter() - start
        ) * 1000

        # 8. BME segmentation.
        start = perf_counter()

        segmentation = self.segmenter.segment(
            roi,
            pdfs_image,
        )

        timings["bme_segmentation"] = (
            perf_counter() - start
        ) * 1000

        # 9. Encode the original DICOM masks.
        start = perf_counter()

        original_mask = sitk.GetArrayFromImage(
            segmentation.original_mask
        )

        findings = mask_to_findings(
            mask=original_mask,
            volume=pdfs,
            feature="bme",
        )

        timings["encoding"] = (
            perf_counter() - start
        ) * 1000

        timings["total"] = (
            perf_counter() - total_start
        ) * 1000

        return ExperimentalResult(
            findings=findings,
            original_mask=original_mask,
            volume_mm3=segmentation.volume_mm3,
            dice_before=registration.dice_before,
            dice_after=registration.dice_after,
            timings_ms=timings,
        )

