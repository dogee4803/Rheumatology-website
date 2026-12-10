from pathlib import Path

from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import (
    ExplicitVRLittleEndian,
    MRImageStorage,
    generate_uid,
)
import numpy as np


OUTPUT_DIR = Path("storage/test_dicom")


def generate_pixels(index: int) -> bytes:
    y, x = np.indices((256, 256))

    pixels = np.zeros(
        (256, 256),
        dtype=np.float64,
    )

    outer = (
        ((x - 128) / 100) ** 2
        + ((y - 128) / 85) ** 2
    ) <= 1

    pixels[outer] = 800

    left = (
        ((x - 85) / 30) ** 2
        + ((y - 128) / 55) ** 2
    ) <= 1

    right = (
        ((x - 171) / 30) ** 2
        + ((y - 128) / 55) ** 2
    ) <= 1

    pixels[left] = 1800
    pixels[right] = 1800

    center = (
        (x - 128) ** 2
        + (y - 128) ** 2
    ) <= (15 + index) ** 2

    pixels[center] = 3000

    rng = np.random.default_rng(index)

    noise = rng.normal(
        loc=0,
        scale=60,
        size=pixels.shape,
    )

    pixels = np.clip(
        pixels + noise,
        0,
        4095,
    )

    return pixels.astype("<u2").tobytes()

def generate_study():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    study_uid = generate_uid()
    series_uid = generate_uid()
    reference_uid = generate_uid()

    for index in range(10):
        instance_uid = generate_uid()

        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = MRImageStorage
        file_meta.MediaStorageSOPInstanceUID = instance_uid
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian

        path = OUTPUT_DIR / f"slice_{index:03d}.dcm"

        dataset = FileDataset(
            str(path),
            {},
            file_meta=file_meta,
            preamble=b"\x00" * 128,
        )

        dataset.SOPClassUID = MRImageStorage
        dataset.SOPInstanceUID = instance_uid
        dataset.StudyInstanceUID = study_uid
        dataset.SeriesInstanceUID = series_uid
        dataset.FrameOfReferenceUID = reference_uid

        dataset.PatientName = "Synthetic^Patient"
        dataset.PatientID = "TEST-001"
        dataset.SeriesDescription = "Synthetic rendering test"
        dataset.BurnedInAnnotation = "NO"

        dataset.Modality = "MR"
        dataset.SeriesNumber = 1
        dataset.InstanceNumber = index + 1

        dataset.Rows = 256
        dataset.Columns = 256
        dataset.SamplesPerPixel = 1
        dataset.PhotometricInterpretation = "MONOCHROME2"

        dataset.BitsAllocated = 16
        dataset.BitsStored = 16
        dataset.HighBit = 15
        dataset.PixelRepresentation = 0

        dataset.PixelSpacing = [1.0, 1.0]
        dataset.SliceThickness = 3.0
        dataset.ImagePositionPatient = [0, 0, index * 3]
        dataset.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]

        dataset.PixelData = generate_pixels(index)

        dataset.save_as(
            str(path),
            enforce_file_format=True,
        )

        print(f"Created: {path}")


if __name__ == "__main__":
    generate_study()
