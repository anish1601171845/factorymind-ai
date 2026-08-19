"""Tests for app.ml.anomaly_detection -- the core deterministic-plus-ML
anomaly signal (spec section 8, 33)."""
from __future__ import annotations

import pandas as pd

from app.ml.anomaly_detection import detect_sensor_anomalies


def _flat_series(n=40, value=2.5):
    ts = pd.date_range("2026-01-01", periods=n, freq="15min")
    return pd.DataFrame({"timestamp": ts, "value": [value] * n})


def _ramping_series(n=40, start=2.5, end=6.0):
    ts = pd.date_range("2026-01-01", periods=n, freq="15min")
    values = [start + (end - start) * i / (n - 1) for i in range(n)]
    return pd.DataFrame({"timestamp": ts, "value": values})


def test_flat_series_within_normal_range_is_not_flagged():
    df = _flat_series(value=2.5)
    result = detect_sensor_anomalies(df, "vibration", normal_min=1.5, normal_max=3.2)
    assert result == []


def test_out_of_range_value_is_flagged():
    df = _flat_series(n=39, value=2.5)
    df = pd.concat([df, pd.DataFrame({"timestamp": [df["timestamp"].iloc[-1] + pd.Timedelta(minutes=15)], "value": [6.5]})], ignore_index=True)
    result = detect_sensor_anomalies(df, "vibration", normal_min=1.5, normal_max=3.2)
    assert len(result) == 1
    assert result[0].basis == "out_of_range"
    assert result[0].severity == "high"


def test_sustained_drift_flagged_before_crossing_hard_boundary():
    # Flat baseline, then a sharp monotonic rise concentrated in the final
    # drift_window points -- stays inside [1.5, 3.2] the whole time, but the
    # sustained drift within that window should still be caught as a precursor.
    ts = pd.date_range("2026-01-01", periods=40, freq="15min")
    values = [2.5] * 34 + [2.5, 2.6, 2.7, 2.8, 2.9, 3.0]  # last 6 points ramp up
    df = pd.DataFrame({"timestamp": ts, "value": values})
    result = detect_sensor_anomalies(df, "vibration", normal_min=1.5, normal_max=3.2, drift_window=6, drift_threshold_pct=12.0)
    assert len(result) == 1
    assert result[0].basis == "sustained_drift"


def test_too_few_points_returns_no_anomalies():
    df = _flat_series(n=5, value=10.0)  # way out of range, but below min_points
    result = detect_sensor_anomalies(df, "temperature", normal_min=1.0, normal_max=2.0, min_points=12)
    assert result == []


def test_healthy_seeded_machine_has_no_anomalies(db):
    """Regression test for the false-positive bug found during development:
    a genuinely healthy machine's last 48h window must not be flagged."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.models import Machine, SensorReading

    m = db.execute(select(Machine).where(Machine.machine_code == "M-102")).scalar_one()
    assert m.status in ("running", "warning")  # M-102 was seeded without an incident

    end_time = max(r.timestamp for s in m.sensors for r in s.readings)
    start_time = end_time - timedelta(hours=48)

    any_flagged = False
    for sensor in m.sensors:
        rows = db.execute(
            select(SensorReading.timestamp, SensorReading.value)
            .where(SensorReading.sensor_id == sensor.id, SensorReading.timestamp >= start_time, SensorReading.timestamp <= end_time)
            .order_by(SensorReading.timestamp)
        ).all()
        df = pd.DataFrame(rows, columns=["timestamp", "value"])
        if detect_sensor_anomalies(df, sensor.sensor_type, sensor.normal_min, sensor.normal_max):
            any_flagged = True
    assert not any_flagged
