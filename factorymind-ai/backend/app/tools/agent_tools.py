"""
LangGraph tools (spec section 11). Each function here is wrapped with
@tool below so an LLM agent can select and call them. The functions
themselves are plain, testable Python -- no LLM involvement in the logic,
only in the decision of *which* tool to call and *how to interpret* the
result (spec section 38: deterministic where deterministic is better).
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
from langchain_core.tools import tool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.ml.anomaly_detection import detect_sensor_anomalies as ml_detect_sensor_anomalies
from app.ml.root_cause_classifier import RootCauseClassifier
from app.models import (
    ErrorLog,
    HistoricalFailure,
    Incident,
    Machine,
    MaintenanceRecord,
    Sensor,
    SensorReading,
)
from app.rag.search import search_manual as rag_search_manual

DEFAULT_LOOKBACK_HOURS = 48


def _db() -> Session:
    return SessionLocal()


# ---------------------------------------------------------------------------
# Plain (undecorated) implementations -- unit-testable without a LangChain
# ToolCall wrapper. The @tool-decorated versions below just adapt these for
# the agent runtime.
# ---------------------------------------------------------------------------

def _get_machine_status(machine_id: str) -> dict:
    db = _db()
    try:
        m = db.get(Machine, machine_id)
        if not m:
            return {"error": f"machine {machine_id} not found"}
        latest_readings = {}
        for sensor in m.sensors:
            latest = (
                db.execute(
                    select(SensorReading).where(SensorReading.sensor_id == sensor.id).order_by(SensorReading.timestamp.desc()).limit(1)
                ).scalar_one_or_none()
            )
            if latest:
                latest_readings[sensor.sensor_type] = {"value": latest.value, "unit": sensor.unit, "timestamp": latest.timestamp.isoformat()}
        return {
            "machine_code": m.machine_code,
            "name": m.name,
            "machine_type": m.machine_type,
            "status": m.status,
            "location": m.location,
            "current_readings": latest_readings,
        }
    finally:
        db.close()


def _get_sensor_history(machine_id: str, start_time: str, end_time: str) -> dict:
    db = _db()
    try:
        start_dt, end_dt = datetime.fromisoformat(start_time), datetime.fromisoformat(end_time)
        m = db.get(Machine, machine_id)
        if not m:
            return {"error": f"machine {machine_id} not found"}
        out = {}
        for sensor in m.sensors:
            rows = db.execute(
                select(SensorReading.timestamp, SensorReading.value)
                .where(SensorReading.sensor_id == sensor.id, SensorReading.timestamp >= start_dt, SensorReading.timestamp <= end_dt)
                .order_by(SensorReading.timestamp)
            ).all()
            out[sensor.sensor_type] = [{"timestamp": ts.isoformat(), "value": v} for ts, v in rows]
        return out
    finally:
        db.close()


def _detect_sensor_anomalies_tool(machine_id: str, incident_id: str | None = None, lookback_hours: int = DEFAULT_LOOKBACK_HOURS) -> dict:
    db = _db()
    try:
        m = db.get(Machine, machine_id)
        if not m:
            return {"error": f"machine {machine_id} not found"}

        if incident_id:
            inc = db.get(Incident, incident_id)
            end_time = inc.started_at if inc else datetime.utcnow()
        else:
            end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=lookback_hours)

        all_anomalies = []
        for sensor in m.sensors:
            rows = db.execute(
                select(SensorReading.timestamp, SensorReading.value)
                .where(SensorReading.sensor_id == sensor.id, SensorReading.timestamp >= start_time, SensorReading.timestamp <= end_time)
                .order_by(SensorReading.timestamp)
            ).all()
            df = pd.DataFrame(rows, columns=["timestamp", "value"])
            anomalies = ml_detect_sensor_anomalies(df, sensor.sensor_type, sensor.normal_min, sensor.normal_max)
            all_anomalies.extend(a.to_dict() for a in anomalies)

        return {"machine_code": m.machine_code, "window_hours": lookback_hours, "anomalies": all_anomalies}
    finally:
        db.close()


def _get_error_logs(machine_id: str, incident_id: str | None = None) -> dict:
    db = _db()
    try:
        stmt = select(ErrorLog).where(ErrorLog.machine_id == machine_id)
        if incident_id:
            stmt = stmt.where(ErrorLog.incident_id == incident_id)
        logs = db.execute(stmt.order_by(ErrorLog.timestamp)).scalars().all()
        return {
            "error_logs": [
                {"timestamp": l.timestamp.isoformat(), "error_code": l.error_code, "severity": l.severity, "message": l.message}
                for l in logs
            ]
        }
    finally:
        db.close()


def _get_maintenance_history(machine_id: str, limit: int = 10) -> dict:
    db = _db()
    try:
        records = db.execute(
            select(MaintenanceRecord).where(MaintenanceRecord.machine_id == machine_id).order_by(MaintenanceRecord.performed_at.desc()).limit(limit)
        ).scalars().all()
        return {
            "maintenance_records": [
                {
                    "performed_at": r.performed_at.isoformat(),
                    "type": r.maintenance_type,
                    "component": r.component,
                    "result": r.result,
                    "notes": r.technician_notes,
                }
                for r in records
            ]
        }
    finally:
        db.close()


def _search_similar_failures(machine_id: str, symptoms: str, top_k: int = 3) -> dict:
    """Deterministic keyword-overlap match against this machine's historical failures.
    (Kept simple and dependency-free; could be upgraded to embedding search like search_manual.)"""
    db = _db()
    try:
        failures = db.execute(select(HistoricalFailure).where(HistoricalFailure.machine_id == machine_id)).scalars().all()
        symptom_words = set(symptoms.lower().split())

        def score(f: HistoricalFailure) -> int:
            return len(symptom_words & set(f.symptoms.lower().split()))

        ranked = sorted(failures, key=score, reverse=True)[:top_k]
        return {
            "similar_failures": [
                {
                    "failure_type": f.failure_type,
                    "root_cause": f.root_cause,
                    "symptoms": f.symptoms,
                    "resolution": f.resolution,
                    "occurred_at": f.occurred_at.isoformat(),
                }
                for f in ranked
                if score(f) > 0
            ]
        }
    finally:
        db.close()


def _search_manual_tool(query: str, machine_type: str | None = None) -> dict:
    db = _db()
    try:
        results = rag_search_manual(db, query, machine_type=machine_type)
        return {"results": [r.to_dict() for r in results]}
    finally:
        db.close()


_classifier_cache: RootCauseClassifier | None = None


def _get_trained_classifier() -> RootCauseClassifier:
    global _classifier_cache
    if _classifier_cache is None:
        from app.ml.root_cause_classifier import generate_training_examples

        X, y = generate_training_examples(n_per_class=30)
        _classifier_cache = RootCauseClassifier()
        _classifier_cache.fit(X, y)
    return _classifier_cache


def _calculate_failure_probability(machine_id: str, incident_id: str) -> dict:
    anomaly_result = _detect_sensor_anomalies_tool(machine_id, incident_id)
    from app.ml.anomaly_detection import SensorAnomaly

    anomalies = [
        SensorAnomaly(
            sensor_type=a["sensor"],
            severity=a["severity"],
            anomaly_score=a["anomaly_score"],
            observed_value=a["observed_value"],
            normal_range=a["normal_range"],
            timestamp=datetime.fromisoformat(a["timestamp"]),
            trend=a["trend"],
            basis=a["basis"],
        )
        for a in anomaly_result.get("anomalies", [])
    ]
    if not anomalies:
        return {"probabilities": {}, "note": "No anomalies detected in the investigation window; classifier requires anomaly evidence."}
    clf = _get_trained_classifier()
    probs = clf.predict_proba(anomalies)
    return {"probabilities": probs}


def _create_investigation_report(data: dict) -> dict:
    """Formats final structured output. The LLM supplies the content; this
    function only validates shape and stamps a generated_at time -- it does
    not invent or alter facts."""
    required = {"root_cause", "confidence", "supporting_evidence", "contradictory_evidence", "recommended_actions"}
    missing = required - set(data.keys())
    if missing:
        return {"error": f"report missing required fields: {sorted(missing)}"}
    return {**data, "generated_at": datetime.utcnow().isoformat()}


# ---------------------------------------------------------------------------
# LangChain @tool wrappers (what the agent actually sees)
# ---------------------------------------------------------------------------

@tool
def get_machine_status(machine_id: str) -> dict:
    """Get a machine's current status, identity, and latest sensor readings."""
    return _get_machine_status(machine_id)


@tool
def get_sensor_history(machine_id: str, start_time: str, end_time: str) -> dict:
    """Get raw sensor readings for a machine between two ISO timestamps."""
    return _get_sensor_history(machine_id, start_time, end_time)


@tool
def detect_sensor_anomalies(machine_id: str, incident_id: str | None = None) -> dict:
    """Run ML anomaly detection over the investigation window for a machine/incident. Returns structured, scored anomalies -- never invent anomaly scores yourself."""
    return _detect_sensor_anomalies_tool(machine_id, incident_id)


@tool
def get_error_logs(machine_id: str, incident_id: str | None = None) -> dict:
    """Get error/fault logs for a machine, optionally scoped to one incident."""
    return _get_error_logs(machine_id, incident_id)


@tool
def get_maintenance_history(machine_id: str) -> dict:
    """Get recent maintenance records for a machine."""
    return _get_maintenance_history(machine_id)


@tool
def search_similar_failures(machine_id: str, symptoms: str) -> dict:
    """Search this machine's historical failure records for similar symptoms."""
    return _search_similar_failures(machine_id, symptoms)


@tool
def search_manual(query: str, machine_type: str | None = None) -> dict:
    """Search maintenance manuals, troubleshooting guides, and safety procedures via semantic search."""
    return _search_manual_tool(query, machine_type)


@tool
def calculate_failure_probability(machine_id: str, incident_id: str) -> dict:
    """Get ML-classifier probability estimates across known failure types, based on detected anomalies. Treat as evidence, not ground truth."""
    return _calculate_failure_probability(machine_id, incident_id)


@tool
def create_investigation_report(data: dict) -> dict:
    """Finalize the structured investigation report. Requires root_cause, confidence, supporting_evidence, contradictory_evidence, recommended_actions."""
    return _create_investigation_report(data)


ALL_TOOLS = [
    get_machine_status,
    get_sensor_history,
    detect_sensor_anomalies,
    get_error_logs,
    get_maintenance_history,
    search_similar_failures,
    search_manual,
    calculate_failure_probability,
    create_investigation_report,
]
