from app.agents.graph import build_investigation_graph


def _good_stub_reason(state):
    evidence = state["evidence"]
    sensor_ev = [e for e in evidence if e["evidence_type"] == "sensor"]
    ml_ev = [e for e in evidence if e["evidence_type"] == "ml_prediction"]
    supporting = [e["source_id"] for e in sensor_ev] + [e["source_id"] for e in ml_ev]
    root_cause = state["ml_probabilities"] and max(state["ml_probabilities"].items(), key=lambda kv: kv[1])[0]
    return {
        "root_cause": root_cause,
        "rationale": "test",
        "supporting_evidence_ids": supporting,
        "contradictory_evidence_ids": [],
        "recommended_actions": [{"category": "IMMEDIATE", "action": "inspect", "evidence": "anomaly"}],
    }


def _hallucinating_stub_reason(state):
    return {
        "root_cause": "bearing_degradation",
        "rationale": "always cites fake evidence",
        "supporting_evidence_ids": ["fake_1", "fake_2"],
        "contradictory_evidence_ids": [],
        "recommended_actions": [],
    }


def test_graph_completes_with_grounded_reasoning(sample_machine, sample_incident):
    graph = build_investigation_graph(_good_stub_reason)
    result = graph.invoke({"incident_id": sample_incident.id, "machine_id": sample_machine.id})
    assert result["status"] == "completed"
    assert result["report"]["root_cause"] == "bearing_degradation"
    assert result["report"]["confidence"] > 0
    assert "incident_parser" in [t["agent"] for t in result["trace"]]


def test_graph_escalates_to_human_review_on_persistent_hallucination(sample_machine, sample_incident):
    graph = build_investigation_graph(_hallucinating_stub_reason)
    result = graph.invoke({"incident_id": sample_incident.id, "machine_id": sample_machine.id})
    assert result["status"] == "awaiting_human_review"
    assert result["report"]["root_cause"] is None
    assert "escalate" in result["report"]["message"].lower()
    # must not loop forever
    assert result["retry_count"] <= 4
