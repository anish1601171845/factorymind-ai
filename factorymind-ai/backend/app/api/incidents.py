from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db_helpers import safe_get
from app.database.session import get_db
from app.models import Incident
from app.schemas.api import IncidentOut

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentOut])
def list_incidents(status_filter: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Incident).order_by(Incident.started_at.desc())
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter)
    return db.execute(stmt).scalars().all()


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: str, db: Session = Depends(get_db)):
    inc = safe_get(db, Incident, incident_id)
    if not inc:
        raise HTTPException(404, "incident not found")
    return inc
