import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True)
    performed_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    maintenance_type: Mapped[str] = mapped_column(String(60))  # scheduled|corrective|inspection
    component: Mapped[str] = mapped_column(String(80))  # bearing|motor|pump|cooling_system|electrical|sensor
    technician_notes: Mapped[str] = mapped_column(Text)
    result: Mapped[str] = mapped_column(String(40))  # ok|replaced|adjusted|flagged|overdue

    machine: Mapped["Machine"] = relationship()  # noqa: F821


class HistoricalFailure(Base):
    __tablename__ = "historical_failures"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True)
    failure_type: Mapped[str] = mapped_column(String(80), index=True)
    symptoms: Mapped[str] = mapped_column(Text)
    root_cause: Mapped[str] = mapped_column(String(80))
    resolution: Mapped[str] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    machine: Mapped["Machine"] = relationship()  # noqa: F821
