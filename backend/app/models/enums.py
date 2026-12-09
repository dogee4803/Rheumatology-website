import enum


class UserRole(str, enum.Enum):
    patient = "patient"
    curator = "curator"
    admin = "admin"


class ConsentType(str, enum.Enum):
    user_agreement = "user_agreement"
    personal_data_consent = "personal_data_consent"
    medical_disclaimer = "medical_disclaimer"


class StudyStatus(str, enum.Enum):
    uploaded = "uploaded"
    processing = "processing"
    completed = "completed"
    unavailable = "unavailable"
    failed = "failed"