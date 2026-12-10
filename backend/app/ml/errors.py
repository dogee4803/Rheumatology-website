class MLError(Exception):
    """Base exception for ML processing."""


class UnsupportedInputError(MLError):
    """The study is incompatible with the model."""


class IndeterminateResultError(MLError):
    """The model cannot produce a reliable result."""