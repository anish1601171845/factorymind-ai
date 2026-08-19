import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True)
    incident_code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    incident_type: Mapped[str] = mapped_column(String(60))  # unexpected_shutdown|warning|degraded_performance
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open|investigating|resolved
    # Hidden from the agent at inference time; used ONLY by the evaluation harness to score accuracy.
    actual_root_cause: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    machine: Mapped["Machine"] = relationship(back_populates="incidents")  # noqa: F821
    error_logs: Mapped[list["ErrorLog"]] = relationship(back_populates="incident", cascade="all, delete-orphan")
    investigations: Mapped[list["Investigation"]] = relationship(back_populates="incident", cascade="all, delete-orphan")  # noqa: F821


class ErrorLog(Base):
    __tablename__ = "error_logs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True)
    incident_id: Mapped[str | None] = mapped_column(ForeignKey("incidents.id"), nullable=True, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    error_code: Mapped[str] = mapped_column(String(20))
    severity: Mapped[str] = mapped_column(String(20))  # info|warning|critical
    message: Mapped[str] = mapped_column(Text)

    incident: Mapped["Incident"] = relationship(back_populates="error_logs")
