import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Machine(Base):
    __tablename__ = "machines"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    machine_code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    machine_type: Mapped[str] = mapped_column(String(80))  # e.g. "CNC Mill", "Conveyor Motor"
    manufacturer: Mapped[str] = mapped_column(String(120))
    model: Mapped[str] = mapped_column(String(120))
    installation_date: Mapped[date] = mapped_column(Date)
    location: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="running")  # running|warning|down
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    sensors: Mapped[list["Sensor"]] = relationship(back_populates="machine", cascade="all, delete-orphan")
    incidents: Mapped[list["Incident"]] = relationship(back_populates="machine", cascade="all, delete-orphan")


class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    machine_id: Mapped[str] = mapped_column(ForeignKey("machines.id"), index=True)
    sensor_type: Mapped[str] = mapped_column(String(40))  # temperature|vibration|pressure|motor_current|rpm|coolant_pressure|flow_rate
    unit: Mapped[str] = mapped_column(String(20))
    normal_min: Mapped[float] = mapped_column(Float)
    normal_max: Mapped[float] = mapped_column(Float)

    machine: Mapped["Machine"] = relationship(back_populates="sensors")
    readings: Mapped[list["SensorReading"]] = relationship(back_populates="sensor", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (Index("ix_sensor_readings_sensor_ts", "sensor_id", "timestamp"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    sensor_id: Mapped[str] = mapped_column(ForeignKey("sensors.id"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    value: Mapped[float] = mapped_column(Float)

    sensor: Mapped["Sensor"] = relationship(back_populates="readings")
