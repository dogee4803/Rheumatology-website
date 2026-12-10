import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.enums import StudyStatus


class Study(Base):
    __tablename__ = "studies"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "study_instance_uid",
            name="uq_studies_user_dicom_uid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    study_instance_uid: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    modality: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="MR",
        server_default="MR",
    )

    status: Mapped[StudyStatus] = mapped_column(
        Enum(StudyStatus, name="study_status"),
        nullable=False,
        default=StudyStatus.uploaded,
        server_default=StudyStatus.uploaded.value,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    series: Mapped[list["DicomSeries"]] = relationship(
        back_populates="study",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )


class DicomSeries(Base):
    __tablename__ = "dicom_series"

    __table_args__ = (
        UniqueConstraint(
            "study_id",
            "series_instance_uid",
            name="uq_dicom_series_study_uid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    study_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("studies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    series_instance_uid: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    series_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    study: Mapped["Study"] = relationship(
        back_populates="series",
        lazy="raise",
    )

    instances: Mapped[list["DicomInstance"]] = relationship(
        back_populates="series",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )


class DicomInstance(Base):
    __tablename__ = "dicom_instances"

    __table_args__ = (
        UniqueConstraint(
            "series_id",
            "sop_instance_uid",
            name="uq_dicom_instances_series_uid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    series_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dicom_series.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    sop_instance_uid: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    instance_number: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    rows: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    columns: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    storage_key: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        unique=True,
    )

    file_size: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    series: Mapped["DicomSeries"] = relationship(
        back_populates="instances",
        lazy="raise",
    )
