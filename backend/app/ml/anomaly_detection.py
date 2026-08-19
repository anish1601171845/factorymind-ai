"""
Anomaly detection over per-sensor engineered features.

detect_sensor_anomalies() is the deterministic (non-LLM) numerical analysis step
required by spec section 8. The LLM never computes anomaly scores itself — it
only consumes this structured output as evidence.

DESIGN NOTE (learned the hard way while testing against synthetic data with a
realistic diurnal cycle): a pure "z-score of recent window vs. long-history
mean" approach produces false positives whenever the recent window happens to
sit in a different phase of a legitimate daily cycle than the long-run
average -- e.g. motor current is naturally lower on a night shift. Purely
statistical out-of-distribution scoring can't tell that apart from a real
fault.

So the primary anomaly signal here is physically grounded and unambiguous:
sustained excursion outside the sensor's published normal operating range
(normal_min/normal_max), or a sustained monotonic drift trending toward that
boundary. Isolation Forest is used as a secondary layer to rank severity and
surface borderline/precursor cases, not as the sole gate -- this mirrors how
real control-chart/SCADA alarm systems are built, and it's also the honest
answer to "why not just use an anomaly score?" in an interview.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from app.ml.features import build_sensor_feature_frame

FEATURE_COLUMNS = ["rolling_mean_4", "rolling_std_4", "rate_of_change", "deviation_from_normal"]


@dataclass
class SensorAnomaly:
    sensor_type: str
    severity: str  # low|medium|high
    anomaly_score: float  # 0-1+, IF-derived severity signal
    observed_value: float
    normal_range: str
    timestamp: datetime
    trend: str = "flat"
    basis: str = "out_of_range"  # "out_of_range" | "sustained_drift"

    def to_dict(self) -> dict:
        return {
            "sensor": self.sensor_type,
            "severity": self.severity,
            "anomaly_score": round(self.anomaly_score, 3),
            "observed_value": self.observed_value,
            "normal_range": self.normal_range,
            "timestamp": self.timestamp.isoformat(),
            "trend": self.trend,
            "basis": self.basis,
        }


def _isolation_forest_scores(feat_df: pd.DataFrame, contamination: float = 0.05) -> np.ndarray:
    """Fit-and-score in one pass over the given frame; returns 0-1+ severity scores (higher = more anomalous)."""
    X = feat_df[FEATURE_COLUMNS].to_numpy()
    if len(X) < 10:
        return np.zeros(len(X))
    # n_estimators=60 is plenty for a 4-feature space this small and cuts fit time
    # substantially vs. the sklearn default of 100-200 -- this function gets called
    # once per (sensor, incident) pair, so it adds up fast in batch/training use.
    model = IsolationForest(n_estimators=60, contamination=contamination, random_state=42, n_jobs=-1)
    model.fit(X)
    raw = model.decision_function(X)  # higher = more normal
    lo, hi = raw.min(), raw.max()
    span = max(1e-6, hi - lo)
    return np.clip((hi - raw) / span, 0.0, 1.5)


def _severity_from_score(score: float) -> str:
    if score >= 0.75:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"


def detect_sensor_anomalies(
    readings: pd.DataFrame,
    sensor_type: str,
    normal_min: float,
    normal_max: float,
    min_points: int = 12,
    drift_window: int = 6,
    drift_threshold_pct: float = 12.0,
) -> list[SensorAnomaly]:
    """
    readings: DataFrame['timestamp','value'] scoped to the relevant investigation
    window (e.g. last 24-48h before an incident) -- NOT full sensor history.

    Flags the most recent point as anomalous if EITHER:
      (a) it is outside [normal_min, normal_max], or
      (b) the last `drift_window` points show a monotonic, sustained trend
          whose total change exceeds `drift_threshold_pct` of the normal range
          (catches developing faults before they cross the hard boundary).

    Isolation Forest score is attached for severity ranking/evidence strength,
    not used as the flagging gate.
    """
    if len(readings) < min_points:
        return []

    df = readings.sort_values("timestamp").reset_index(drop=True)
    feat_df = build_sensor_feature_frame(df, normal_min, normal_max)
    feat_df["anomaly_score"] = _isolation_forest_scores(feat_df)

    latest = feat_df.iloc[-1]
    span = max(1e-6, normal_max - normal_min)

    out_of_range = bool(latest["value"] < normal_min or latest["value"] > normal_max)

    window = feat_df.tail(drift_window)
    sustained_drift = False
    if len(window) >= drift_window:
        deltas = window["value"].diff().dropna()
        monotonic_up = (deltas >= -1e-9).all() and deltas.sum() > 0
        monotonic_down = (deltas <= 1e-9).all() and deltas.sum() < 0
        total_change_pct = abs(window["value"].iloc[-1] - window["value"].iloc[0]) / span * 100
        sustained_drift = (monotonic_up or monotonic_down) and total_change_pct >= drift_threshold_pct

    if not (out_of_range or sustained_drift):
        return []

    trend = "flat"
    if len(window) >= 2:
        trend = "increasing" if window["value"].iloc[-1] > window["value"].iloc[0] else "decreasing"

    score = float(latest["anomaly_score"])
    # An actual boundary breach is evidence on its own; floor its severity even if
    # the IF score happens to be modest (small sample noise near the edges).
    if out_of_range:
        score = max(score, 0.8)

    return [
        SensorAnomaly(
            sensor_type=sensor_type,
            severity=_severity_from_score(score),
            anomaly_score=score,
            observed_value=round(float(latest["value"]), 2),
            normal_range=f"{normal_min}-{normal_max}",
            timestamp=latest["timestamp"],
            trend=trend,
            basis="out_of_range" if out_of_range else "sustained_drift",
        )
    ]
