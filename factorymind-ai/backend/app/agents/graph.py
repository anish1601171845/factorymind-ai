"""
LangGraph investigation workflow (spec section 12).

Design decision: evidence-GATHERING nodes (sensor_analyzer, history_analyzer,
manual_retriever, failure_predictor) call their tools deterministically in
code rather than through an LLM tool-selection loop. Spec section 38 asks
for deterministic programming wherever it's better, and "always gather
sensor anomalies, error logs, maintenance history, similar failures, manual
guidance, and ML probabilities for a new incident" is exactly that kind of
case -- there's no ambiguity about which evidence to collect first. The LLM
does the part that actually needs judgment: synthesizing that evidence into
a root-cause hypothesis (root_cause_reasoner), and the graph enforces a
DETERMINISTIC verification gate on the LLM's output before it's allowed to
become a final report.

The reasoning LLM is injected (see llm_generate param) so this graph's
topology, evidence assembly, and verification gate are all unit-testable
with a stub LLM and no API key -- only the reasoning node's *content*
quality depends on a real model.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime
from typing import Callable

from langgraph.graph import END, StateGraph

from app.agents.state import InvestigationState
from app.agents.verification import verify_investigation
from app.database.seed import FAILURE_TYPES
from app.ml.confidence import ConfidenceInputs, calculate_confidence, requires_human_review
from app.tools.agent_tools import (
    _calculate_failure_probability,
    _detect_sensor_anomalies_tool,
    _get_error_logs,
    _get_maintenance_history,
    _get_machine_status,
    _search_manual_tool,
    _search_similar_failures,
)

MAX_VERIFICATION_RETRIES = 2

# Signature for the injectable reasoning function: takes the assembled
# evidence + context, returns a hypothesis dict. Swappable for a stub in tests.
LLMReasonFn = Callable[[InvestigationState], dict]


def _trace(state: InvestigationState, node: str, tool: str | None, input_: dict, output: dict, started_at: float) -> dict:
    return {
        "agent": node,
        "tool": tool,
        "input": input_,
        "output": output,
        "latency_ms": int((time.time() - started_at) * 1000),
        "timestamp": datetime.utcnow().isoformat(),
    }


def make_incident_parser():
    def node(state: InvestigationState) -> InvestigationState:
        t0 = time.time()
        status = _get_machine_status(state["machine_id"])
        trace = state.get("trace", []) + [_trace(state, "incident_parser", "get_machine_status", {"machine_id": state["machine_id"]}, status, t0)]
        return {**state, "machine_type": status.get("machine_type", ""), "trace": trace, "status": "running", "retry_count": 0}

    return node


def make_sensor_analyzer():
    def node(state: InvestigationState) -> InvestigationState:
        t0 = time.time()
        result = _detect_sensor_anomalies_tool(state["machine_id"], state["incident_id"])
        anomalies = result.get("anomalies", [])
        trace = state.get("trace", []) + [_trace(state, "sensor_analyzer", "detect_sensor_anomalies", {"machine_id": state["machine_id"]}, result, t0)]
        return {**state, "anomalies": anomalies, "trace": trace}

    return node


def make_history_analyzer():
    def node(state: InvestigationState) -> InvestigationState:
        t0 = time.time()
        maint = _get_maintenance_history(state["machine_id"])
        symptom_terms = " ".join(a["sensor"] for a in state.get("anomalies", []))
        similar = _search_similar_failures(state["machine_id"], symptom_terms or "shutdown")
        errors = _get_error_logs(state["machine_id"], state["incident_id"])
        trace = state.get("trace", []) + [
            _trace(state, "history_analyzer", "get_maintenance_history+search_similar_failures", {"machine_id": state["machine_id"]}, {**maint, **similar}, t0)
        ]
        return {
            **state,
            "maintenance_records": maint.get("maintenance_records", []),
            "similar_failures": similar.get("similar_failures", []),
            "error_logs": errors.get("error_logs", []),
            "trace": trace,
        }

    return node


def make_manual_retriever():
    def node(state: InvestigationState) -> InvestigationState:
        t0 = time.time()
        anomaly_terms = ", ".join(f"{a['sensor']} {a['trend']}" for a in state.get("anomalies", []))
        query = anomaly_terms or "unexpected shutdown troubleshooting"
        result = _search_manual_tool(query, state.get("machine_type"))
        trace = state.get("trace", []) + [_trace(state, "manual_retriever", "search_manual", {"query": query}, result, t0)]
        return {**state, "manual_hits": result.get("results", []), "trace": trace}

    return node


def make_failure_predictor():
    def node(state: InvestigationState) -> InvestigationState:
        t0 = time.time()
        result = _calculate_failure_probability(state["machine_id"], state["incident_id"])
        trace = state.get("trace", []) + [_trace(state, "failure_predictor", "calculate_failure_probability", {}, result, t0)]
        return {**state, "ml_probabilities": result.get("probabilities", {}), "trace": trace}

    return node


def _assemble_evidence(state: InvestigationState) -> list[dict]:
    """Deterministically turns raw tool outputs into the standard EvidenceItem shape with stable ids."""
    evidence: list[dict] = []

    for i, a in enumerate(state.get("anomalies", [])):
        evidence.append(
            {
                "evidence_type": "sensor",
                "source_id": f"sensor_{i}",
                "description": f"{a['sensor']} {a['trend']} to {a['observed_value']} (normal {a['normal_range']}), severity={a['severity']}",
                "relevance_score": min(1.0, a["anomaly_score"]),
                "supports_hypothesis": True,  # provisional; the reasoner assigns real support/contradiction
            }
        )

    for i, m in enumerate(state.get("maintenance_records", [])):
        if m["result"] in ("flagged", "overdue"):
            evidence.append(
                {
                    "evidence_type": "maintenance",
                    "source_id": f"maint_{i}",
                    "description": f"{m['component']} maintenance {m['result']}: {m['notes']}",
                    "relevance_score": 0.6,
                    "supports_hypothesis": True,
                }
            )

    for i, f in enumerate(state.get("similar_failures", [])):
        evidence.append(
            {
                "evidence_type": "history",
                "source_id": f"hist_{i}",
                "description": f"similar past failure: {f['failure_type']} -- {f['symptoms']}",
                "relevance_score": 0.5,
                "supports_hypothesis": True,
            }
        )

    for i, m in enumerate(state.get("manual_hits", [])):
        evidence.append(
            {
                "evidence_type": "manual",
                "source_id": f"manual_{i}",
                "description": f"{m['document_title']}: {m['chunk'][:120]}...",
                "relevance_score": m["similarity"],
                "supports_hypothesis": True,
            }
        )

    top_prob_cause = None
    if state.get("ml_probabilities"):
        top_prob_cause = max(state["ml_probabilities"].items(), key=lambda kv: kv[1])
        evidence.append(
            {
                "evidence_type": "ml_prediction",
                "source_id": "ml_0",
                "description": f"classifier: {top_prob_cause[0]} at {top_prob_cause[1]*100:.1f}% probability",
                "relevance_score": top_prob_cause[1],
                "supports_hypothesis": True,
            }
        )

    return evidence


def make_root_cause_reasoner(llm_reason: LLMReasonFn):
    def node(state: InvestigationState) -> InvestigationState:
        t0 = time.time()
        evidence = _assemble_evidence(state)
        hypothesis = llm_reason({**state, "evidence": evidence})
        trace = state.get("trace", []) + [_trace(state, "root_cause_reasoner", "llm", {"evidence_count": len(evidence)}, hypothesis, t0)]
        return {**state, "evidence": evidence, "hypothesis": hypothesis, "trace": trace}

    return node


def make_evidence_checker():
    def node(state: InvestigationState) -> InvestigationState:
        hypothesis = state.get("hypothesis", {})
        evidence = state.get("evidence", [])
        supporting = hypothesis.get("supporting_evidence_ids", [])
        contradicting = hypothesis.get("contradictory_evidence_ids", [])

        by_id = {e["source_id"]: e for e in evidence}
        avg_relevance = (
            sum(by_id[e]["relevance_score"] for e in supporting if e in by_id) / len(supporting) if supporting else 0.0
        )
        ml_prob = state.get("ml_probabilities", {}).get(hypothesis.get("root_cause"), 0.0)
        max_anomaly = max((a["anomaly_score"] for a in state.get("anomalies", [])), default=0.0)
        historical_match = any(f["failure_type"] == hypothesis.get("root_cause") for f in state.get("similar_failures", []))

        confidence_result = calculate_confidence(
            ConfidenceInputs(
                ml_probability=ml_prob,
                max_anomaly_score=max_anomaly,
                evidence_count=len(supporting),
                avg_evidence_relevance=avg_relevance,
                historical_match_found=historical_match,
                contradictory_evidence_count=len(contradicting),
            )
        )
        return {**state, "confidence_result": confidence_result}

    return node


def make_verification_agent():
    def node(state: InvestigationState) -> InvestigationState:
        result = verify_investigation(
            state.get("hypothesis", {}), state.get("evidence", []), state.get("confidence_result", {}), FAILURE_TYPES
        )
        retry_count = state.get("retry_count", 0)
        trace = state.get("trace", []) + [
            {"agent": "verification_agent", "tool": None, "input": {}, "output": result.to_dict(), "latency_ms": 0, "timestamp": datetime.utcnow().isoformat()}
        ]
        if result.passed:
            new_status = "running"
        elif retry_count >= MAX_VERIFICATION_RETRIES:
            new_status = "awaiting_human_review"
        else:
            new_status = "verification_failed"
        return {**state, "verification_result": result.to_dict(), "status": new_status, "retry_count": retry_count + 1, "trace": trace}

    return node


def make_report_generator():
    def node(state: InvestigationState) -> InvestigationState:
        hypothesis = state.get("hypothesis", {})
        confidence_result = state.get("confidence_result", {})
        evidence = state.get("evidence", [])
        by_id = {e["source_id"]: e for e in evidence}

        report = {
            "root_cause": hypothesis.get("root_cause"),
            "confidence": confidence_result.get("system_confidence", 0.0),
            "confidence_label": confidence_result.get("label", "System confidence"),
            "supporting_evidence": [by_id[e]["description"] for e in hypothesis.get("supporting_evidence_ids", []) if e in by_id],
            "contradictory_evidence": [by_id[e]["description"] for e in hypothesis.get("contradictory_evidence_ids", []) if e in by_id],
            "recommended_actions": hypothesis.get("recommended_actions", []),
            "rationale": hypothesis.get("rationale", ""),
            "generated_at": datetime.utcnow().isoformat(),
        }
        return {**state, "report": report, "status": "completed"}

    return node


def make_human_review_node():
    def node(state: InvestigationState) -> InvestigationState:
        reason = "Verification failed after maximum retries; evidence may be insufficient or contradictory."
        report = {
            "root_cause": None,
            "confidence": state.get("confidence_result", {}).get("system_confidence", 0.0),
            "message": "Insufficient evidence -- escalate to qualified maintenance personnel.",
            "verification_failures": state.get("verification_result", {}).get("failures", []),
        }
        return {**state, "human_review_reason": reason, "report": report, "status": "awaiting_human_review"}

    return node


def _route_after_verification(state: InvestigationState) -> str:
    if state["status"] == "running":
        return "report_generator"
    if state["status"] == "awaiting_human_review":
        return "human_review"
    return "root_cause_reasoner"  # verification_failed -> retry reasoning with same evidence


def build_investigation_graph(llm_reason: LLMReasonFn):
    graph = StateGraph(InvestigationState)

    graph.add_node("incident_parser", make_incident_parser())
    graph.add_node("sensor_analyzer", make_sensor_analyzer())
    graph.add_node("history_analyzer", make_history_analyzer())
    graph.add_node("manual_retriever", make_manual_retriever())
    graph.add_node("failure_predictor", make_failure_predictor())
    graph.add_node("root_cause_reasoner", make_root_cause_reasoner(llm_reason))
    graph.add_node("evidence_checker", make_evidence_checker())
    graph.add_node("verification_agent", make_verification_agent())
    graph.add_node("report_generator", make_report_generator())
    graph.add_node("human_review", make_human_review_node())

    graph.set_entry_point("incident_parser")
    graph.add_edge("incident_parser", "sensor_analyzer")
    graph.add_edge("sensor_analyzer", "history_analyzer")
    graph.add_edge("history_analyzer", "manual_retriever")
    graph.add_edge("manual_retriever", "failure_predictor")
    graph.add_edge("failure_predictor", "root_cause_reasoner")
    graph.add_edge("root_cause_reasoner", "evidence_checker")
    graph.add_edge("evidence_checker", "verification_agent")
    graph.add_conditional_edges(
        "verification_agent",
        _route_after_verification,
        {"report_generator": "report_generator", "human_review": "human_review", "root_cause_reasoner": "root_cause_reasoner"},
    )
    graph.add_edge("report_generator", END)
    graph.add_edge("human_review", END)

    return graph.compile()
