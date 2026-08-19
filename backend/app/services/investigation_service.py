"""
Orchestrates a full investigation: builds the graph (real LLM reasoning
if a key is configured, otherwise raises clearly), runs it, and persists
the Investigation, InvestigationEvidence, and AgentRun rows for the
observability UI (spec sections 12, 25).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from functools import partial

from sqlalchemy.orm import Session

from app.agents.graph import build_investigation_graph
from app.core.config import get_settings
from app.models import AgentRun, Investigation, InvestigationEvidence


def _build_production_graph():
    from app.agents.llm import get_default_llm
    from app.agents.reasoning import llm_reason

    llm = get_default_llm()
    return build_investigation_graph(partial(llm_reason, llm=llm))


def run_investigation(db: Session, incident_id: str, machine_id: str) -> Investigation:
    settings = get_settings()
    has_key = (settings.llm_provider == "anthropic" and settings.anthropic_api_key) or (
        settings.llm_provider == "openai" and settings.openai_api_key
    )
    if not has_key:
        raise RuntimeError(
            f"No API key configured for LLM_PROVIDER={settings.llm_provider}. "
            "Set ANTHROPIC_API_KEY or OPENAI_API_KEY (and LLM_PROVIDER) in .env to run a real investigation."
        )

    graph = _build_production_graph()
    return _run_and_persist(db, graph, incident_id, machine_id)


def run_investigation_with_graph(db: Session, graph, incident_id: str, machine_id: str) -> Investigation:
    """Same as run_investigation but with an already-built graph -- lets tests
    inject a stub-LLM graph and exercise persistence without an API key."""
    return _run_and_persist(db, graph, incident_id, machine_id)


def _run_and_persist(db: Session, graph, incident_id: str, machine_id: str) -> Investigation:
    investigation = Investigation(
        id=str(uuid.uuid4()),
        incident_id=incident_id,
        status="running",
        started_at=datetime.utcnow(),
    )
    db.add(investigation)
    db.flush()

    result = graph.invoke({"incident_id": incident_id, "machine_id": machine_id})

    for t in result.get("trace", []):
        db.add(
            AgentRun(
                id=str(uuid.uuid4()),
                investigation_id=investigation.id,
                agent=t["agent"],
                tool=t.get("tool"),
                input=t.get("input", {}),
                output=t.get("output", {}),
                latency_ms=t.get("latency_ms"),
                timestamp=datetime.fromisoformat(t["timestamp"]),
            )
        )

    hypothesis = result.get("hypothesis", {})
    supporting = set(hypothesis.get("supporting_evidence_ids", []))
    contradicting = set(hypothesis.get("contradictory_evidence_ids", []))
    for e in result.get("evidence", []):
        if e["source_id"] not in supporting and e["source_id"] not in contradicting:
            continue  # only persist evidence the reasoner actually cited
        db.add(
            InvestigationEvidence(
                id=str(uuid.uuid4()),
                investigation_id=investigation.id,
                evidence_type=e["evidence_type"],
                source_id=e["source_id"],
                description=e["description"],
                relevance_score=e["relevance_score"],
                supports_hypothesis=e["source_id"] in supporting,
            )
        )

    investigation.status = result["status"]
    investigation.completed_at = datetime.utcnow()
    investigation.root_cause = result.get("report", {}).get("root_cause")
    investigation.confidence = result.get("report", {}).get("confidence")
    investigation.report = result.get("report")

    db.commit()
    db.refresh(investigation)
    return investigation
