"""
Structured confidence calculation (spec section 15).

The LLM never invents a confidence number. This function combines:
  - ML classifier probability for the LLM's chosen root cause
  - anomaly strength (max severity score among supporting anomalies)
  - evidence count and average relevance
  - historical similarity (whether a matching historical failure exists)
  - a penalty for contradictory evidence

into a single "system confidence" in [0, 1]. This is explicitly a measure
of how well-supported the conclusion is by the assembled evidence, not a
statistically calibrated probability of the failure being correct --
callers must label it "System confidence" in the UI, never "Probability of
actual failure" (per spec section 15).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ConfidenceInputs:
    ml_probability: float  # classifier's probability for the chosen root cause, 0-1
    max_anomaly_score: float  # strongest supporting anomaly's score, 0-1(+)
    evidence_count: int  # number of supporting evidence items
    avg_evidence_relevance: float  # 0-1
    historical_match_found: bool
    contradictory_evidence_count: int


WEIGHTS = {
    "ml_probability": 0.35,
    "anomaly_strength": 0.25,
    "evidence_density": 0.15,
    "evidence_relevance": 0.15,
    "historical_match": 0.10,
}

CONTRADICTION_PENALTY_PER_ITEM = 0.15
MAX_CONTRADICTION_PENALTY = 0.5


def calculate_confidence(inputs: ConfidenceInputs) -> dict:
    anomaly_strength = min(1.0, inputs.max_anomaly_score)
    # evidence density: diminishing returns past ~4 solid pieces of evidence
    evidence_density = min(1.0, inputs.evidence_count / 4)
    historical_component = 1.0 if inputs.historical_match_found else 0.0

    raw_score = (
        WEIGHTS["ml_probability"] * inputs.ml_probability
        + WEIGHTS["anomaly_strength"] * anomaly_strength
        + WEIGHTS["evidence_density"] * evidence_density
        + WEIGHTS["evidence_relevance"] * inputs.avg_evidence_relevance
        + WEIGHTS["historical_match"] * historical_component
    )

    penalty = min(MAX_CONTRADICTION_PENALTY, inputs.contradictory_evidence_count * CONTRADICTION_PENALTY_PER_ITEM)
    final_score = max(0.0, raw_score - penalty)

    return {
        "system_confidence": round(final_score, 3),
        "components": {
            "ml_probability": round(inputs.ml_probability, 3),
            "anomaly_strength": round(anomaly_strength, 3),
            "evidence_density": round(evidence_density, 3),
            "evidence_relevance": round(inputs.avg_evidence_relevance, 3),
            "historical_match": historical_component,
            "contradiction_penalty": round(penalty, 3),
        },
        "label": "System confidence",  # never render as "probability of actual failure"
    }


def requires_human_review(confidence_result: dict, threshold: float = 0.4) -> bool:
    return confidence_result["system_confidence"] < threshold
