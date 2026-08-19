from app.ml.confidence import ConfidenceInputs, calculate_confidence, requires_human_review


def test_strong_evidence_yields_high_confidence_no_review():
    result = calculate_confidence(ConfidenceInputs(0.96, 1.0, 4, 0.85, True, 0))
    assert result["system_confidence"] > 0.8
    assert not requires_human_review(result)


def test_weak_evidence_yields_low_confidence_and_review():
    result = calculate_confidence(ConfidenceInputs(0.3, 0.4, 1, 0.3, False, 1))
    assert result["system_confidence"] < 0.4
    assert requires_human_review(result)


def test_contradictory_evidence_penalizes_confidence():
    strong = calculate_confidence(ConfidenceInputs(0.9, 0.9, 3, 0.8, True, 0))
    contradicted = calculate_confidence(ConfidenceInputs(0.9, 0.9, 3, 0.8, True, 4))
    assert contradicted["system_confidence"] < strong["system_confidence"]
    assert contradicted["components"]["contradiction_penalty"] > 0


def test_label_is_always_system_confidence_not_probability():
    result = calculate_confidence(ConfidenceInputs(0.5, 0.5, 2, 0.5, False, 0))
    assert result["label"] == "System confidence"
