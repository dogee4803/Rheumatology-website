
from pathlib import Path

import numpy as np
import torch

from monai.inferers import SlidingWindowInferer
from monai.networks.nets import UNet

from app.ml.deepspa.weights import verify_weights
from app.ml.limits import check_volume_shape


class UNetEngine:
    """Common inference engine for DeepSpA models."""

    def __init__(
        self,
        weights_path: str | Path,
        out_channels: int,
        model_key: str,
        roi_size: tuple[int, int, int],
        device: str = "cpu",
    ):
        self.weights_path = Path(weights_path)
        self.out_channels = out_channels
        self.roi_size = roi_size

        if not self.weights_path.is_file():
            raise FileNotFoundError(
                "Model weights not found"
            )

        self.device = torch.device(device)

        if self.device.type == "mps":
            if not torch.backends.mps.is_available():
                raise RuntimeError("MPS is unavailable")

        if self.device.type == "cuda":
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA is unavailable")

        # Original DeepSpA architecture
        self.model = UNet(
            spatial_dims=3,
            in_channels=1,
            out_channels=out_channels,
            channels=(64, 128, 256, 512),
            strides=(2, 2, 2),
            num_res_units=3,
        )

        # Verify the exact checkpoint before deserializing it.
        with self.weights_path.open("rb") as file:
            self.sha256 = verify_weights(file, model_key)
            checkpoint = torch.load(
                file,
                map_location="cpu",
                weights_only=True,
            )

        self.model.load_state_dict(
            checkpoint["network"],
            strict=True,
        )

        self.model.to(self.device)
        self.model.eval()

        self.inferer = SlidingWindowInferer(
            roi_size=roi_size,
            sw_batch_size=4,
            overlap=0.375,
        )

    @property
    def parameter_count(self) -> int:
        return sum(
            parameter.numel()
            for parameter in self.model.parameters()
        )

    def _prepare_input(
        self,
        volume: np.ndarray,
    ) -> torch.Tensor:

        if volume.ndim != 3:
            raise ValueError("Expected a 3D volume")

        # SlidingWindowInferer pads small inputs to the ROI dimensions.
        check_volume_shape(volume.shape)
        check_volume_shape(tuple(max(n, r) for n, r in zip(
            volume.shape, self.roi_size, strict=True,
        )))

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

        tensor = torch.from_numpy(volume)

        return (
            tensor
            .unsqueeze(0)
            .unsqueeze(0)
            .to(self.device)
        )

    @torch.inference_mode()
    def _predict_logits(
        self,
        volume: np.ndarray,
    ) -> torch.Tensor:

        tensor = self._prepare_input(volume)

        logits = self.inferer(
            tensor,
            self.model,
        )

        expected_shape = (
            1,
            self.out_channels,
            *volume.shape,
        )

        if tuple(logits.shape) != expected_shape:
            raise RuntimeError("Unexpected output shape")

        if not torch.isfinite(logits).all().item():
            raise RuntimeError("Invalid model output")

        return logits


class BMEEngine(UNetEngine):
    """Bone marrow edema score prediction."""

    def __init__(
        self,
        weights_path: str | Path,
        device: str = "cpu",
    ):
        super().__init__(
            weights_path=weights_path,
            out_channels=2,
            model_key="bme",
            roi_size=(64, 64, 64),
            device=device,
        )

    @torch.inference_mode()
    def predict_scores(
        self,
        volume: np.ndarray,
    ) -> np.ndarray:

        logits = self._predict_logits(volume)

        probabilities = torch.softmax(
            logits,
            dim=1,
        )

        scores = probabilities[0, 1]

        return scores.cpu().numpy()


class BoneEngine(UNetEngine):
    """Common bone segmentation implementation."""

    @torch.inference_mode()
    def predict_labels(
        self,
        volume: np.ndarray,
    ) -> np.ndarray:

        logits = self._predict_logits(volume)

        # Match the original bundle postprocessing:
        # float16 conversion followed by argmax.
        logits = logits.to(torch.float16)

        labels = torch.argmax(
            logits,
            dim=1,
        )[0]

        return (
            labels
            .to(torch.uint8)
            .cpu()
            .numpy()
        )


class PDFSEngine(BoneEngine):
    """Bone segmentation for PDFS MRI."""

    def __init__(
        self,
        weights_path: str | Path,
        device: str = "cpu",
    ):
        super().__init__(
            weights_path=weights_path,
            out_channels=2,
            model_key="pdfs",
            roi_size=(96, 96, 96),
            device=device,
        )


class VIBEEngine(BoneEngine):
    """Bone segmentation for VIBE MRI."""

    def __init__(
        self,
        weights_path: str | Path,
        device: str = "cpu",
    ):
        super().__init__(
            weights_path=weights_path,
            out_channels=7,
            model_key="vibe",
            roi_size=(96, 96, 96),
            device=device,
        )
