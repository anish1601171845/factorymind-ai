"""Shared state passed between LangGraph nodes for one investigation run."""
from __future__ import annotations

from typing import Any, TypedDict


class EvidenceItem(TypedDict):
    evidence_type: str  # sensor | maintenance | history | manual | ml_prediction
    source_id: str | None
    description: str
    relevance_score: float
    supports_hypothesis: bool


class InvestigationState(TypedDict, total=False):
    # inputs
    incident_id: str
    machine_id: str
    machine_type: str

    # gathered evidence (populated by deterministic tool-calling nodes)
    anomalies: list[dict]
    error_logs: list[dict]
    maintenance_records: list[dict]
    similar_failures: list[dict]
    manual_hits: list[dict]
    ml_probabilities: dict[str, float]

    # assembled evidence for the LLM / verifier
    evidence: list[EvidenceItem]

    # reasoning outputs
    hypothesis: dict[str, Any]  # {root_cause, rationale, supporting_evidence_ids, contradictory_evidence_ids}
    confidence_result: dict[str, Any]
    verification_result: dict[str, Any]

    # control flow
    status: str  # running | awaiting_human_review | verification_failed | completed | error
    retry_count: int
    human_review_reason: str | None

    # agent trace (for observability persistence)
    trace: list[dict]

    # final output
    report: dict[str, Any]
