"""
The real (non-stub) root_cause_reasoner implementation, backed by an actual
LLM call with structured output. This is what build_investigation_graph()
is wired to in production (see app/services/investigation_service.py); the
stub used in tests/graph.py's own tests exists purely so the graph's
topology and control flow can be verified without an API key.
"""
from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agents.llm import ChatClient
from app.agents.state import InvestigationState
from app.database.seed import FAILURE_TYPES

SYSTEM_PROMPT = f"""You are a factory root-cause investigation assistant. You are given \
structured evidence gathered by deterministic tools (sensor anomalies, maintenance \
records, historical failures, manual excerpts, and an ML classifier's probability \
estimates). You do NOT have access to raw sensor data beyond what's summarized -- do \
not invent numbers or evidence that isn't in the list you're given.

Choose the single most likely root cause from this fixed vocabulary: {", ".join(FAILURE_TYPES)}, \
or "insufficient_evidence" if the evidence genuinely doesn't support a confident conclusion.

For every evidence item you decide to use, reference it by its exact source_id string. \
Never cite a source_id that wasn't given to you. Clearly separate evidence that SUPPORTS \
your conclusion from evidence that CONTRADICTS it -- if there is no contradictory evidence, \
say so explicitly rather than omitting the field.

Do not present your hypothesis as a confirmed fact. Recommended actions should be concrete \
and categorized as IMMEDIATE, DIAGNOSTIC, PREVENTIVE, or FOLLOW-UP.
"""


class RecommendedAction(BaseModel):
    category: str = Field(description="IMMEDIATE | DIAGNOSTIC | PREVENTIVE | FOLLOW-UP")
    action: str
    evidence: str = Field(description="brief reference to what evidence justifies this action")


class RootCauseHypothesis(BaseModel):
    root_cause: str
    rationale: str = Field(description="concise evidence summary, 2-4 sentences, no chain-of-thought")
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradictory_evidence_ids: list[str] = Field(default_factory=list)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)


def _format_evidence_for_prompt(state: InvestigationState) -> str:
    lines = []
    for e in state.get("evidence", []):
        lines.append(f"- [{e['source_id']}] ({e['evidence_type']}, relevance={e['relevance_score']:.2f}) {e['description']}")
    return "\n".join(lines) if lines else "(no evidence gathered)"


def llm_reason(state: InvestigationState, llm: ChatClient) -> dict:
    """Real reasoning implementation: formats evidence, calls the LLM with structured
    output, and returns a plain dict compatible with the graph's expected hypothesis shape."""
    structured_llm = llm.with_structured_output(RootCauseHypothesis)

    evidence_block = _format_evidence_for_prompt(state)
    ml_probs = state.get("ml_probabilities", {})
    ml_block = ", ".join(f"{k}: {v*100:.1f}%" for k, v in ml_probs.items()) or "(no ML prediction available)"

    human_prompt = f"""Machine type: {state.get('machine_type', 'unknown')}

EVIDENCE:
{evidence_block}

ML CLASSIFIER PROBABILITIES:
{ml_block}

Investigate this incident and produce your root-cause hypothesis."""

    result: RootCauseHypothesis = structured_llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=human_prompt)])
    return json.loads(result.model_dump_json())
