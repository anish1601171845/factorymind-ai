from sqlalchemy import select

from app.models import Incident, Machine
from app.tools.agent_tools import (
    _calculate_failure_probability,
    _create_investigation_report,
    _detect_sensor_anomalies_tool,
    _get_error_logs,
    _get_machine_status,
    _get_maintenance_history,
    _search_manual_tool,
)


def test_get_machine_status_returns_current_readings(db, sample_machine):
    result = _get_machine_status(sample_machine.id)
    assert result["machine_code"] == "M-101"
    assert "current_readings" in result
    assert len(result["current_readings"]) > 0


def test_get_machine_status_unknown_id_returns_error():
    result = _get_machine_status("00000000-0000-0000-0000-000000000000")
    assert "error" in result


def test_detect_sensor_anomalies_flags_known_incident(db, sample_machine, sample_incident):
    result = _detect_sensor_anomalies_tool(sample_machine.id, sample_incident.id)
    assert len(result["anomalies"]) > 0
    sensors_flagged = {a["sensor"] for a in result["anomalies"]}
    assert "vibration" in sensors_flagged or "motor_current" in sensors_flagged


def test_get_error_logs_scoped_to_incident(db, sample_machine, sample_incident):
    result = _get_error_logs(sample_machine.id, sample_incident.id)
    assert len(result["error_logs"]) >= 1
    assert result["error_logs"][0]["error_code"] == "E-204"  # bearing_degradation signature


def test_get_maintenance_history_returns_records(db, sample_machine):
    result = _get_maintenance_history(sample_machine.id)
    assert "maintenance_records" in result


def test_search_manual_returns_relevant_result(db, sample_machine):
    result = _search_manual_tool("bearing vibration increasing", sample_machine.machine_type)
    assert len(result["results"]) > 0
    assert "Bearing" in result["results"][0]["document_title"]


def test_calculate_failure_probability_predicts_correct_cause(db, sample_machine, sample_incident):
    result = _calculate_failure_probability(sample_machine.id, sample_incident.id)
    assert "bearing_degradation" in result["probabilities"]
    top = max(result["probabilities"].items(), key=lambda kv: kv[1])
    assert top[0] == "bearing_degradation"
    # keys must be JSON-serializable plain strings, not numpy types (regression test)
    assert all(isinstance(k, str) for k in result["probabilities"])


def test_create_investigation_report_validates_required_fields():
    valid = _create_investigation_report(
        {"root_cause": "x", "confidence": 0.5, "supporting_evidence": [], "contradictory_evidence": [], "recommended_actions": []}
    )
    assert "error" not in valid

    invalid = _create_investigation_report({"root_cause": "x"})
    assert "error" in invalid
