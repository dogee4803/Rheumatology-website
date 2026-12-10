
import argparse
from time import perf_counter

import numpy as np

from app.ml.deepspa.engine import (
    BMEEngine,
    PDFSEngine,
    VIBEEngine,
)


ENGINES = {
    "bme": BMEEngine,
    "pdfs": PDFSEngine,
    "vibe": VIBEEngine,
}


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("weights")

    parser.add_argument(
        "--model",
        choices=ENGINES.keys(),
        default="bme",
    )

    parser.add_argument(
        "--device",
        default="cpu",
    )

    args = parser.parse_args()

    engine_class = ENGINES[args.model]

    start = perf_counter()

    engine = engine_class(
        weights_path=args.weights,
        device=args.device,
    )

    load_time = perf_counter() - start

    print("=== MODEL ===")
    print("Model:", args.model)
    print("Device:", engine.device)
    print("Parameters:", engine.parameter_count)
    print("Output channels:", engine.out_channels)
    print("ROI size:", engine.roi_size)
    print("SHA256:", engine.sha256)
    print(f"Load time: {load_time:.3f} s")

    rng = np.random.default_rng(42)

    volume = rng.uniform(
        -1,
        1,
        size=engine.roi_size,
    ).astype(np.float32)

    if args.model == "bme":
        predict = engine.predict_scores
    else:
        predict = engine.predict_labels

    # Warmup
    predict(volume)

    print("\n=== INFERENCE ===")

    times = []

    for index in range(3):

        start = perf_counter()

        output = predict(volume)

        elapsed = (perf_counter() - start) * 1000

        times.append(elapsed)

        print(
            f"Run {index + 1}: {elapsed:.2f} ms"
        )

    print(f"Average: {np.mean(times):.2f} ms")

    print("\n=== OUTPUT ===")

    print("Shape:", output.shape)
    print("Data type:", output.dtype)
    print("Minimum:", output.min())
    print("Maximum:", output.max())

    if args.model == "bme":
        print("Mean:", output.mean())
    else:
        print("Unique labels:", np.unique(output))

    assert output.shape == volume.shape
    assert np.isfinite(output).all()

    if args.model == "bme":
        assert output.min() >= 0
        assert output.max() <= 1
    else:
        assert output.min() >= 0
        assert output.max() < engine.out_channels

    print("\nSMOKE TEST PASSED")


if __name__ == "__main__":
    main()
