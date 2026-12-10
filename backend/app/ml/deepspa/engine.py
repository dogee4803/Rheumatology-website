
from hashlib import file_digest
from pathlib import Path

import numpy as np
import torch

from monai.inferers import SlidingWindowInferer
from monai.networks.nets import UNet


class BMEEngine:
    """DeepSpA bone marrow edema inference engine."""

    def __init__(
        self,
        weights_path: str | Path,
        device: str = "cpu",
    ):
        self.weights_path = Path(weights_path)

        if not self.weights_path.is_file():
            raise FileNotFoundError(
                "Model weights not found"
            )

        self.device = torch.device(device)

        if device == "mps":
            if not torch.backends.mps.is_available():
                raise RuntimeError("MPS is unavailable")

        if device.startswith("cuda"):
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA is unavailable")

        # Model artifact identification
        with self.weights_path.open("rb") as file:
            self.sha256 = file_digest(
                file,
                "sha256",
            ).hexdigest()

        # Original DeepSpA architecture
        self.model = UNet(
            spatial_dims=3,
            in_channels=1,
            out_channels=2,
            channels=(64, 128, 256, 512),
            strides=(2, 2, 2),
            num_res_units=3,
        )

        # Load trained parameters
        checkpoint = torch.load(
            self.weights_path,
            map_location="cpu",
            weights_only=True,
        )

        self.model.load_state_dict(
            checkpoint["network"],
            strict=True,
        )

        self.model.to(self.device)
        self.model.eval()

        # Original sliding window configuration
        self.inferer = SlidingWindowInferer(
            roi_size=(64, 64, 64),
            sw_batch_size=4,
            overlap=0.375,
        )

    @property
    def parameter_count(self) -> int:
        return sum(
            parameter.numel()
            for parameter in self.model.parameters()
        )

    def predict_scores(
        self,
        volume: np.ndarray,
    ) -> np.ndarray:
        """
        Return voxel-level BME scores.

        Expects an already preprocessed 3D volume.
        Does not perform clinical classification.
        """

        if volume.ndim != 3:
            raise ValueError("Expected a 3D volume")

        if volume.size == 0:
            raise ValueError("Empty input volume")

        if not np.isfinite(volume).all():
            raise ValueError("Non-finite input values")

        if volume.min() < -1.00001:
            raise ValueError("Input below expected range")

        if volume.max() > 1.00001:
            raise ValueError("Input above expected range")

        volume = np.ascontiguousarray(
            volume,
            dtype=np.float32,
        )

        # Add batch and channel dimensions
        tensor = torch.from_numpy(volume)

        tensor = tensor.unsqueeze(0).unsqueeze(0)
        tensor = tensor.to(self.device)

        # Neural network inference
        with torch.inference_mode():

            logits = self.inferer(
                tensor,
                self.model,
            )

            probabilities = torch.softmax(
                logits,
                dim=1,
            )

            scores = probabilities[0, 1]

            result = scores.cpu().numpy()

        if result.shape != volume.shape:
            raise RuntimeError("Unexpected output shape")

        if not np.isfinite(result).all():
            raise RuntimeError("Invalid model output")

        return result
