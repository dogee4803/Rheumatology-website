import argparse
from time import perf_counter

import numpy as np

from app.ml.deepspa.engine import BMEEngine


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("weights")
    parser.add_argument(
        "--device",
        default="cpu",
    )

    args = parser.parse_args()

    start = perf_counter()

    engine = BMEEngine(
        weights_path=args.weights,
        device=args.device,
    )

    load_time = perf_counter() - start

    print("=== MODEL ===")
    print("Device:", engine.device)
    print("Parameters:", engine.parameter_count)
    print("SHA256:", engine.sha256)
    print(f"Load time: {load_time:.3f} s")

    rng = np.random.default_rng(42)

    volume = rng.uniform(
        -1,
        1,
        size=(64, 64, 64),
    ).astype(np.float32)

    # Warmup
    engine.predict_scores(volume)

    print("\n=== INFERENCE ===")

    for index in range(3):

        start = perf_counter()

        scores = engine.predict_scores(volume)

        elapsed = (perf_counter() - start) * 1000

        print(
            f"Run {index + 1}: {elapsed:.2f} ms"
        )

    print("\n=== OUTPUT ===")
    print("Shape:", scores.shape)
    print("Data type:", scores.dtype)
    print("Minimum:", scores.min())
    print("Maximum:", scores.max())
    print("Mean:", scores.mean())


if __name__ == "__main__":
    main()