from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db_helpers import safe_get
from app.database.session import get_db
from app.models import AgentRun, Incident, Investigation, InvestigationEvidence
from app.schemas.api import AgentRunOut, InvestigationEvidenceOut, InvestigationOut

router = APIRouter(tags=["investigations"])


@router.post("/api/incidents/{incident_id}/investigate", response_model=InvestigationOut)
def investigate_incident(incident_id: str, db: Session = Depends(get_db)):
    from app.services.investigation_service import run_investigation

    inc = safe_get(db, Incident, incident_id)
    if not inc:
        raise HTTPException(404, "incident not found")

    try:
        investigation = run_investigation(db, incident_id=incident_id, machine_id=inc.machine_id)
    except RuntimeError as e:
        # No LLM key configured -- fail clearly rather than silently returning a fake report.
        raise HTTPException(503, str(e))
    return investigation


@router.get("/api/investigations/{investigation_id}", response_model=InvestigationOut)
def get_investigation(investigation_id: str, db: Session = Depends(get_db)):
    inv = safe_get(db, Investigation, investigation_id)
    if not inv:
        raise HTTPException(404, "investigation not found")
    return inv


@router.get("/api/investigations/{investigation_id}/evidence", response_model=list[InvestigationEvidenceOut])
def get_investigation_evidence(investigation_id: str, db: Session = Depends(get_db)):
    inv = safe_get(db, Investigation, investigation_id)
    if not inv:
        raise HTTPException(404, "investigation not found")
    return db.execute(select(InvestigationEvidence).where(InvestigationEvidence.investigation_id == investigation_id)).scalars().all()


@router.get("/api/investigations/{investigation_id}/trace", response_model=list[AgentRunOut])
def get_investigation_trace(investigation_id: str, db: Session = Depends(get_db)):
    inv = safe_get(db, Investigation, investigation_id)
    if not inv:
        raise HTTPException(404, "investigation not found")
    return (
        db.execute(select(AgentRun).where(AgentRun.investigation_id == investigation_id).order_by(AgentRun.timestamp))
        .scalars()
        .all()
    )
