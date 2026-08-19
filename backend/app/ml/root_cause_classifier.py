"""
Trains a multi-class root-cause classifier (spec section 9).

Input:  a fixed feature vector derived from which sensors are anomalous, how
        severe, and their trend direction (see root_cause_features.py).
Output: a probability distribution over the 8 known failure types.

Training data is generated in-memory by replaying the SAME failure-signature
generator used to seed the demo database (app.database.seed), across many
random machine sensor loadouts and random noise seeds, so the classifier
never sees the actual demo incidents it will later be evaluated against.

This is explicitly a supporting signal for the agent, not an oracle: the
LLM treats these probabilities as evidence to weigh, not as ground truth
(spec section 9 / 13).
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from app.database.seed import FAILURE_SIGNATURES, FAILURE_TYPES, SENSOR_SPECS, _baseline_value, _drifted_value
from app.ml.anomaly_detection import detect_sensor_anomalies
from app.ml.root_cause_features import FEATURE_NAMES, feature_vector

SENSOR_LOADOUTS = [
    ["temperature", "vibration", "motor_current", "rpm"],
    ["pressure", "motor_current", "flow_rate", "vibration"],
    ["pressure", "temperature", "motor_current", "vibration"],
    ["temperature", "coolant_pressure", "motor_current", "pressure"],
]


def _simulate_incident_window(failure_type: str, sensor_types: list[str], hours: int = 48, interval_minutes: int = 15, seed: int | None = None):
    """Pure in-memory replay of the seed generator's drift logic for one (failure_type, sensor loadout) pair."""
    rng = random.Random(seed)
    sig = FAILURE_SIGNATURES[failure_type]
    applicable = {st: cfg for st, cfg in sig["sensors"].items() if st in sensor_types}
    if not applicable:
        # retarget like the DB seeder does, so every failure type is representable on every loadout
        fallback = sensor_types[0]
        applicable = {fallback: next(iter(sig["sensors"].values()))}

    n_points = (hours * 60) // interval_minutes
    drift_window_minutes = rng.randint(6 * 60, 14 * 60)
    drift_start_point = n_points - (drift_window_minutes // interval_minutes)

    now = datetime(2026, 1, 1)
    per_sensor: dict[str, pd.DataFrame] = {}
    for st in sensor_types:
        unit, nmin, nmax = SENSOR_SPECS[st]
        sig_cfg = applicable.get(st)
        rows = []
        for i in range(n_points):
            ts = now + timedelta(minutes=i * interval_minutes)
            base = _baseline_value(nmin, nmax, i)
            value = base
            if sig_cfg and i >= drift_start_point:
                local_progress = (i - drift_start_point) / max(1, (n_points - 1 - drift_start_point))
                if local_progress >= sig_cfg["start_frac"]:
                    p = (local_progress - sig_cfg["start_frac"]) / max(1e-6, (1 - sig_cfg["start_frac"]))
                    value = _drifted_value(nmin, nmax, base, sig_cfg["direction"], min(1.0, p), sig_cfg["end_mult"])
            rows.append((ts, round(value, 2)))
        per_sensor[st] = (pd.DataFrame(rows, columns=["timestamp", "value"]), nmin, nmax)
    return per_sensor


def generate_training_examples(n_per_class: int = 60) -> tuple[np.ndarray, np.ndarray]:
    X, y = [], []
    for failure_type in FAILURE_TYPES:
        for i in range(n_per_class):
            loadout = SENSOR_LOADOUTS[i % len(SENSOR_LOADOUTS)]
            per_sensor = _simulate_incident_window(failure_type, loadout, seed=hash((failure_type, i)) % (2**31))
            anomalies = []
            for st, (df, nmin, nmax) in per_sensor.items():
                # score only the last 48h window, same as production usage
                anomalies.extend(detect_sensor_anomalies(df, st, nmin, nmax))
            X.append(feature_vector(anomalies))
            y.append(failure_type)
    return np.array(X), np.array(y)


class RootCauseClassifier:
    def __init__(self):
        self.model: XGBClassifier | None = None
        self.classes_: list[str] = []

    def fit(self, X: np.ndarray, y: np.ndarray) -> dict:
        classes = sorted(set(y))
        self.classes_ = classes
        y_idx = np.array([classes.index(label) for label in y])

        X_train, X_test, y_train, y_test = train_test_split(X, y_idx, test_size=0.25, random_state=42, stratify=y_idx)

        self.model = XGBClassifier(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.1,
            objective="multi:softprob",
            num_class=len(classes),
            eval_metric="mlogloss",
            random_state=42,
        )
        self.model.fit(X_train, y_train)

        preds = self.model.predict(X_test)
        acc = accuracy_score(y_test, preds)
        report = classification_report(y_test, preds, target_names=classes, output_dict=True, zero_division=0)
        return {"test_accuracy": acc, "report": report, "n_train": len(X_train), "n_test": len(X_test)}

    def predict_proba(self, anomalies) -> dict[str, float]:
        if self.model is None:
            raise RuntimeError("Classifier not trained. Call fit() or load a saved model first.")
        x = np.array([feature_vector(anomalies)])
        probs = self.model.predict_proba(x)[0]
        return {str(cls): round(float(p), 4) for cls, p in sorted(zip(self.classes_, probs), key=lambda kv: -kv[1])}


if __name__ == "__main__":
    print("Generating synthetic training examples...")
    X, y = generate_training_examples(n_per_class=30)
    print(f"Dataset: {X.shape[0]} examples, {X.shape[1]} features, {len(set(y))} classes")

    clf = RootCauseClassifier()
    metrics = clf.fit(X, y)
    print(f"Test accuracy: {metrics['test_accuracy']:.3f}  (train={metrics['n_train']}, test={metrics['n_test']})")
    for cls, stats in metrics["report"].items():
        if isinstance(stats, dict) and "f1-score" in stats:
            print(f"  {cls:24s} precision={stats['precision']:.2f} recall={stats['recall']:.2f} f1={stats['f1-score']:.2f}")
