from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import Incident, Investigation, Machine
from app.rag.search import search_manual
from app.schemas.api import FactoryAnalyticsOut, RagSearchRequest, RagSearchResultOut

router = APIRouter(tags=["analytics"])


@router.get("/api/analytics/factory", response_model=FactoryAnalyticsOut)
def factory_analytics(db: Session = Depends(get_db)):
    total = db.execute(select(func.count()).select_from(Machine)).scalar_one()
    by_status = dict(db.execute(select(Machine.status, func.count()).group_by(Machine.status)).all())
    active_incidents = db.execute(select(func.count()).select_from(Incident).where(Incident.status != "resolved")).scalar_one()
    open_investigations = db.execute(
        select(func.count()).select_from(Investigation).where(Investigation.status.in_(["running", "awaiting_human_review"]))
    ).scalar_one()
    return FactoryAnalyticsOut(
        total_machines=total,
        running=by_status.get("running", 0),
        warning=by_status.get("warning", 0),
        down=by_status.get("down", 0),
        active_incidents=active_incidents,
        open_investigations=open_investigations,
    )


@router.post("/api/rag/search", response_model=list[RagSearchResultOut])
def rag_search(req: RagSearchRequest, db: Session = Depends(get_db)):
    results = search_manual(db, req.query, machine_type=req.machine_type)
    return [RagSearchResultOut(**r.to_dict()) for r in results]
