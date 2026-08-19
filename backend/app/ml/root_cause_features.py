"""
Turns a set of detected sensor anomalies (from anomaly_detection.py) into a
fixed-width feature vector the root-cause classifier can consume.

Kept deterministic and separate from the classifier itself so the same
extraction logic can be reused for both training-set generation and live
inference at request time.
"""
from __future__ import annotations

from app.ml.anomaly_detection import SensorAnomaly

# Every sensor type that appears anywhere in the fleet. Order matters -- it
# defines the feature vector's column order for both training and inference.
ALL_SENSOR_TYPES = [
    "temperature",
    "vibration",
    "pressure",
    "motor_current",
    "rpm",
    "coolant_pressure",
    "flow_rate",
]


def features_from_anomalies(anomalies: list[SensorAnomaly]) -> dict[str, float]:
    """
    One-hot-ish encoding: for each sensor type, whether it was flagged, its
    severity as a 0-1 float, and its trend direction as +1/-1/0. Missing
    sensors (not present on this machine, or not flagged) are zero-filled --
    the classifier must be robust to that, since real machines have different
    sensor loadouts.
    """
    by_type = {a.sensor_type: a for a in anomalies}
    feats: dict[str, float] = {}
    for st in ALL_SENSOR_TYPES:
        a = by_type.get(st)
        feats[f"{st}_flagged"] = 1.0 if a else 0.0
        feats[f"{st}_score"] = float(a.anomaly_score) if a else 0.0
        feats[f"{st}_trend"] = (1.0 if a.trend == "increasing" else -1.0 if a.trend == "decreasing" else 0.0) if a else 0.0
    return feats


FEATURE_NAMES = [f"{st}_{suffix}" for st in ALL_SENSOR_TYPES for suffix in ("flagged", "score", "trend")]


def feature_vector(anomalies: list[SensorAnomaly]) -> list[float]:
    feats = features_from_anomalies(anomalies)
    return [feats[name] for name in FEATURE_NAMES]
