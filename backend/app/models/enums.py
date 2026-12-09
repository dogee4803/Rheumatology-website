import enum


class UserRole(str, enum.Enum):
    patient = "patient"
    curator = "curator"
    admin = "admin"
