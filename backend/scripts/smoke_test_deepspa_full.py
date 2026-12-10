
import argparse
from pathlib import Path
from time import perf_counter

from app.ml.deepspa.adapter import DeepSpAAdapter

from app.ml.deepspa.engine import (
    BMEEngine,
    PDFSEngine,
    VIBEEngine,
)

from app.ml.errors import (
    UnsupportedInputError,
    IndeterminateResultError,
)

from scripts.smoke_test_deepspa_adapter import (
    make_study,
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--weights-dir",
        required=True,
    )

    parser.add_argument(
        "--device",
        default="cpu",
    )

    args = parser.parse_args()

    weights_dir = Path(args.weights_dir)

    print("=== LOADING MODELS ===")

    start = perf_counter()

    bme = BMEEngine(
        weights_dir / "bme_f1.pt",
        device=args.device,
    )

    print("BME loaded")

    pdfs = PDFSEngine(
        weights_dir / "bone_pdfs_f1.pt",
        device=args.device,
    )

    print("PDFS loaded")

    vibe = VIBEEngine(
        weights_dir / "bone_vibe_f1.pt",
        device=args.device,
    )

    print("VIBE loaded")

    print(
        f"Total loading time: "
        f"{perf_counter() - start:.3f} s"
    )

    print("\n=== MODEL IDENTITIES ===")
    print("BME SHA256:", bme.sha256)
    print("PDFS SHA256:", pdfs.sha256)
    print("VIBE SHA256:", vibe.sha256)

    adapter = DeepSpAAdapter(
        bme_engine=bme,
        pdfs_engine=pdfs,
        vibe_engine=vibe,
    )

    # Synthetic input, not a medical study.
    study, _ = make_study()

    print("\n=== INPUT ===")
    print("Frames:", study.frame_count)
    print("Series:", study.series_count)
    print("Device:", args.device)
    print("Synthetic input: True")

    print("\n=== RUNNING FULL PIPELINE ===")

    start = perf_counter()

    try:

        result = adapter.run_experimental(study)

    except (
        UnsupportedInputError,
        IndeterminateResultError,
    ) as error:

        elapsed = (
            perf_counter() - start
        ) * 1000

        print("\n=== ANALYSIS UNAVAILABLE ===")
        print("Reason:", str(error))
        print(f"Elapsed: {elapsed:.2f} ms")

        print(
            "No medical conclusion produced."
        )

        return

    print("\n=== EXPERIMENTAL RESULT ===")

    print("Dice before:", result.dice_before)
    print("Dice after:", result.dice_after)
    print("Mask shape:", result.original_mask.shape)
    print("Marked frames:", len(result.findings))
    print("Experimental volume:", result.volume_mm3)

    print("\n=== TIMINGS ===")

    for stage, elapsed in result.timings_ms.items():

        print(f"{stage}: {elapsed:.2f} ms")

    print(
        "\nFULL EXPERIMENTAL PIPELINE COMPLETED"
    )

    print(
        "Not a clinically validated result."
    )


if __name__ == "__main__":
    main()
