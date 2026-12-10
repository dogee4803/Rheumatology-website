
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Feature = Literal["bme", "erosion"]

class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )


# Идентификация обученной модели
class ModelIdentity(Contract):
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    adapter_version: str = Field(min_length=1)


# Оценка уверенности
class Confidence(Contract):
    value: float
    scale_min: float
    scale_max: float
    meaning: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_scale(self):
        if self.scale_min >= self.scale_max:
            raise ValueError("Invalid score scale")

        if not self.scale_min <= self.value <= self.scale_max:
            raise ValueError("Score outside its scale")

        return self


# Пространственная маска на исходном срезе
class FrameMask(Contract):
    series_uid: str = Field(min_length=1)
    sop_instance_uid: str = Field(min_length=1)
    rows: int = Field(gt=0)
    columns: int = Field(gt=0)

    runs: list[tuple[int, int]] = Field(min_length=1)

    @model_validator(mode="after")
    def check_runs(self):
        end = 0

        for start, length in self.runs:
            if (
                start < end
                or length <= 0
                or start + length > self.rows * self.columns
            ):
                raise ValueError("Invalid mask coordinates")

            end = start + length

        return self


# Обнаруженная находка
class Finding(Contract):
    feature: Feature
    side: Literal["left", "right"] | None = None
    mask: FrameMask


# Успешный анализ
class CompletedResult(Contract):
    schema_version: Literal["0.2"] = "0.2"
    status: Literal["completed"] = "completed"

    model: ModelIdentity

    assessed_features: list[Feature] = Field(
        min_length=1
    )

    classification: Literal[
        "findings_present",
        "no_findings",
    ]

    confidence: Confidence
    findings: list[Finding]

    @model_validator(mode="after")
    def check_findings(self):
        assessed = set(self.assessed_features)

        if len(assessed) != len(self.assessed_features):
            raise ValueError(
                "Duplicate assessed features"
            )

        if (
            self.classification == "findings_present"
        ) != bool(self.findings):
            raise ValueError(
                "Classification and findings disagree"
            )

        for finding in self.findings:
            if finding.feature not in assessed:
                raise ValueError(
                    "Finding was not assessed by the model"
                )

        return self


# Анализ недоступен
class UnavailableResult(Contract):
    schema_version: Literal["0.2"] = "0.2"
    status: Literal["unavailable"] = "unavailable"

    model: ModelIdentity | None = None

    error_code: Literal[
        "model_not_configured",
        "unsupported_input",
        "inference_failed",
        "indeterminate_result",
        "invalid_output",
    ]


# Общий тип результата ML-модуля
MLResult = Annotated[
    CompletedResult | UnavailableResult,
    Field(discriminator="status"),
]
