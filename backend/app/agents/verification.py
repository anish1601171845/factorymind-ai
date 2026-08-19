"""
Verification agent (spec section 14) -- the deterministic, checkable half.

An LLM pass can add judgment-based checks on top of this (e.g. "does the
recommendation match the manual's guidance"), but the checks below are
factual/structural and don't need an LLM to get right, which also makes
them unit-testable without any API key. If any check fails, the caller
should route the investigation back for revision rather than finalize it.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class VerificationResult:
    passed: bool
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"passed": self.passed, "failures": self.failures, "warnings": self.warnings}


def verify_investigation(
    hypothesis: dict,
    evidence: list[dict],
    confidence_result: dict,
    known_root_causes: list[str],
) -> VerificationResult:
    """
    hypothesis: {"root_cause": str, "rationale": str,
                 "supporting_evidence_ids": [...], "contradictory_evidence_ids": [...]}
    evidence: the full assembled evidence list this investigation gathered
    confidence_result: output of ml.confidence.calculate_confidence
    known_root_causes: the fixed vocabulary of failure types the system knows about
    """
    failures: list[str] = []
    warnings: list[str] = []

    evidence_by_id = {e.get("source_id") or e.get("description"): e for e in evidence}

    root_cause = hypothesis.get("root_cause")
    if not root_cause:
        failures.append("hypothesis has no root_cause")
    elif root_cause not in known_root_causes and root_cause != "insufficient_evidence":
        failures.append(f"root_cause '{root_cause}' is not in the known vocabulary -- possible hallucinated category")

    # 1. Every factual statement supported -- every cited supporting-evidence id must exist
    supporting_ids = hypothesis.get("supporting_evidence_ids", [])
    if not supporting_ids and root_cause != "insufficient_evidence":
        failures.append("hypothesis cites zero supporting evidence for a non-'insufficient_evidence' conclusion")
    for eid in supporting_ids:
        if eid not in evidence_by_id:
            failures.append(f"cited supporting evidence id '{eid}' does not exist in the gathered evidence -- possible invented evidence")

    contradictory_ids = hypothesis.get("contradictory_evidence_ids", [])
    for eid in contradictory_ids:
        if eid not in evidence_by_id:
            failures.append(f"cited contradictory evidence id '{eid}' does not exist in the gathered evidence -- possible invented evidence")

    # 2. Confidence proportional to evidence -- catch a high root-cause confidence
    #    resting on very little or contradicted evidence.
    n_support = len(supporting_ids)
    n_contradict = len(contradictory_ids)
    sys_conf = confidence_result.get("system_confidence", 0.0)
    if sys_conf >= 0.75 and n_support < 2:
        failures.append(f"system_confidence={sys_conf} is high but only {n_support} supporting evidence item(s) were cited")
    if sys_conf >= 0.6 and n_contradict >= 2:
        failures.append(f"system_confidence={sys_conf} is not proportional to {n_contradict} contradictory evidence item(s)")

    # 3. Overlap check -- an id shouldn't be claimed as both supporting and contradictory
    overlap = set(supporting_ids) & set(contradictory_ids)
    if overlap:
        failures.append(f"evidence id(s) {sorted(overlap)} cited as BOTH supporting and contradictory")

    # 4. Correlation-vs-causation guard (lightweight, structural): if the ONLY
    #    supporting evidence is a single historical-similarity match with no
    #    sensor/ML evidence, flag as a warning rather than a hard failure --
    #    it's suspicious but not necessarily wrong.
    support_types = {evidence_by_id[eid]["evidence_type"] for eid in supporting_ids if eid in evidence_by_id}
    if support_types == {"history"}:
        warnings.append("conclusion rests solely on historical pattern-matching with no direct sensor/ML evidence for this incident")

    return VerificationResult(passed=len(failures) == 0, failures=failures, warnings=warnings)
