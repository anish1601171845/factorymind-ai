from app.agents.verification import verify_investigation
from app.database.seed import FAILURE_TYPES

EVIDENCE = [
    {"source_id": "ev1", "evidence_type": "sensor", "description": "vibration anomaly"},
    {"source_id": "ev2", "evidence_type": "sensor", "description": "temperature anomaly"},
    {"source_id": "ev3", "evidence_type": "ml_prediction", "description": "classifier says bearing 96%"},
    {"source_id": "ev4", "evidence_type": "maintenance", "description": "bearing inspection overdue"},
]
CONF_HIGH = {"system_confidence": 0.9}
CONF_LOW = {"system_confidence": 0.3}


def test_well_grounded_hypothesis_passes():
    h = {"root_cause": "bearing_degradation", "supporting_evidence_ids": ["ev1", "ev2", "ev3", "ev4"], "contradictory_evidence_ids": []}
    result = verify_investigation(h, EVIDENCE, CONF_HIGH, FAILURE_TYPES)
    assert result.passed
    assert result.failures == []


def test_hallucinated_evidence_id_fails():
    h = {"root_cause": "bearing_degradation", "supporting_evidence_ids": ["ev1", "ev_made_up"], "contradictory_evidence_ids": []}
    result = verify_investigation(h, EVIDENCE, CONF_HIGH, FAILURE_TYPES)
    assert not result.passed
    assert any("does not exist" in f for f in result.failures)


def test_overconfident_thin_evidence_fails():
    h = {"root_cause": "bearing_degradation", "supporting_evidence_ids": ["ev1"], "contradictory_evidence_ids": []}
    result = verify_investigation(h, EVIDENCE, CONF_HIGH, FAILURE_TYPES)
    assert not result.passed


def test_hallucinated_root_cause_category_fails():
    h = {"root_cause": "gremlins", "supporting_evidence_ids": ["ev1"], "contradictory_evidence_ids": []}
    result = verify_investigation(h, EVIDENCE, CONF_LOW, FAILURE_TYPES)
    assert not result.passed
    assert any("not in the known vocabulary" in f for f in result.failures)


def test_same_evidence_id_both_ways_fails():
    h = {"root_cause": "bearing_degradation", "supporting_evidence_ids": ["ev1"], "contradictory_evidence_ids": ["ev1"]}
    result = verify_investigation(h, EVIDENCE, CONF_LOW, FAILURE_TYPES)
    assert not result.passed
    assert any("BOTH" in f for f in result.failures)


def test_insufficient_evidence_conclusion_does_not_require_support():
    h = {"root_cause": "insufficient_evidence", "supporting_evidence_ids": [], "contradictory_evidence_ids": []}
    result = verify_investigation(h, EVIDENCE, CONF_LOW, FAILURE_TYPES)
    assert result.passed
