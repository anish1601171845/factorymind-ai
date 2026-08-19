from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db_helpers import safe_get
from app.database.session import get_db
from app.models import Machine, Sensor, SensorReading
from app.schemas.api import MachineOut, SensorSeriesOut

router = APIRouter(prefix="/api/machines", tags=["machines"])


@router.get("", response_model=list[MachineOut])
def list_machines(db: Session = Depends(get_db)):
    return db.execute(select(Machine).order_by(Machine.machine_code)).scalars().all()


@router.get("/{machine_id}", response_model=MachineOut)
def get_machine(machine_id: str, db: Session = Depends(get_db)):
    m = safe_get(db, Machine, machine_id)
    if not m:
        raise HTTPException(404, "machine not found")
    return m


@router.get("/{machine_id}/sensors", response_model=list[SensorSeriesOut])
def get_machine_sensors(machine_id: str, hours: int = 48, db: Session = Depends(get_db)):
    from datetime import datetime, timedelta

    m = safe_get(db, Machine, machine_id)
    if not m:
        raise HTTPException(404, "machine not found")

    cutoff = datetime.utcnow() - timedelta(hours=hours)
    out = []
    for sensor in m.sensors:
        rows = db.execute(
            select(SensorReading.timestamp, SensorReading.value)
            .where(SensorReading.sensor_id == sensor.id, SensorReading.timestamp >= cutoff)
            .order_by(SensorReading.timestamp)
        ).all()
        out.append(
            SensorSeriesOut(
                sensor_type=sensor.sensor_type,
                unit=sensor.unit,
                normal_min=sensor.normal_min,
                normal_max=sensor.normal_max,
                readings=[{"timestamp": ts, "value": v} for ts, v in rows],
            )
        )
    return out
