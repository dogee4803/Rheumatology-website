
import numpy as np
import pytest

from app.ml.adapter import ModelAdapter, UnconfiguredAdapter
from app.ml.contracts import UnavailableResult
from app.ml.inputs import FrameInput, StudyInput


def make_study():
    frame = FrameInput(
        study_uid="1.2.3",
        series_uid="1.2.3.1",
        sop_instance_uid="1.2.3.1.1",
        pixels=np.zeros((256, 256), dtype=np.uint16),
        position=(0.0, 0.0, 0.0),
        orientation=(
            1.0, 0.0, 0.0,
            0.0, 1.0, 0.0,
        ),
        pixel_spacing=(1.0, 1.0),
    )

    return StudyInput(frames=(frame,))


def test_abstract_adapter_cannot_be_instantiated():
    with pytest.raises(TypeError):
        ModelAdapter()


def test_unconfigured_adapter():
    study = make_study()
    adapter = UnconfiguredAdapter()

    result = adapter.analyze(study)

    assert isinstance(result, UnavailableResult)
    assert result.status == "unavailable"
    assert result.error_code == "model_not_configured"
    assert result.model is None
