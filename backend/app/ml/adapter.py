
from abc import ABC, abstractmethod

from app.ml.contracts import MLResult, UnavailableResult
from app.ml.inputs import StudyInput


class ModelAdapter(ABC):
    """Common interface for MRI analysis models."""

    @abstractmethod
    def analyze(self, study: StudyInput) -> MLResult:
        """Analyze a study and return a standardized result."""
        raise NotImplementedError


class UnconfiguredAdapter(ModelAdapter):
    """Adapter used when no trained model is configured."""

    def analyze(self, study: StudyInput) -> MLResult:
        return UnavailableResult(
            error_code="model_not_configured",
        )

