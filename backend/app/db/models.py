from datetime import datetime
from uuid import uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Repair(Base):
    __tablename__ = "repairs"

    __table_args__ = (
        UniqueConstraint(
            "dealership_id",
            "repair_order_id",
            name="uq_dealership_repair_order",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    dealership_id: Mapped[str] = mapped_column(String(100), nullable=False)
    repair_order_id: Mapped[str] = mapped_column(String(100), nullable=False)
    vehicle_vin: Mapped[str] = mapped_column(String(17), nullable=False)

    symptom: Mapped[str] = mapped_column(Text, nullable=False)
    diagnosis: Mapped[str | None] = mapped_column(Text)
    fix: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(
        String(30),
        default="received",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RepairAudio(Base):
    __tablename__ = "repair_audio"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    repair_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("repairs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    object_key: Mapped[str] = mapped_column(
        String(500),
        unique=True,
        nullable=False,
    )

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    transcription_status: Mapped[str] = mapped_column(
        String(30),
        default="not_started",
        server_default="not_started",
        nullable=False,
    )

    transcript: Mapped[str | None] = mapped_column(Text)
    transcription_error: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


from sqlalchemy import JSON


class RepairExtraction(Base):
    __tablename__ = "repair_extractions"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    audio_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("repair_audio.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )

    data: Mapped[dict] = mapped_column(JSON, nullable=False)

    review_flags: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )

    review_status: Mapped[str] = mapped_column(
        String(30),
        default="needs_review",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
