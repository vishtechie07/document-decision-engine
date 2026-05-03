from typing import Optional


DEFAULT_RULES = {
    "eligibility": {
        "min_confidence": 0.6,
        "reject_keywords": ["fraud", "terminated", "blacklisted"],
        "min_evidence_chunks": 2,
    },
    "risk_assessment": {
        "min_confidence": 0.7,
        "high_risk_keywords": [
            "penalty", "violation", "breach", "lawsuit", "terminated", "default",
        ],
        "min_evidence_chunks": 3,
    },
    "compliance": {
        "min_confidence": 0.8,
        "required_sections": ["signature", "date", "parties", "terms"],
        "min_evidence_chunks": 2,
    },
    "extraction": {
        "min_confidence": 0.5,
        "min_evidence_chunks": 1,
    },
}


def apply_rules(
    decision_type: str,
    llm_output: dict,
    chunks: list,
    custom_rules: Optional[dict] = None,
) -> dict:
    rules = DEFAULT_RULES.get(decision_type, DEFAULT_RULES["extraction"]).copy()
    if custom_rules:
        rules.update(custom_rules)

    result = {
        "rules_applied": [],
        "flags": [],
        "override_decision": None,
        "confidence_modifier": 1.0,
    }

    min_chunks = rules.get("min_evidence_chunks", 1)
    if len(chunks) < min_chunks:
        result["flags"].append(
            f"Insufficient evidence: found {len(chunks)}, need {min_chunks}",
        )
        result["override_decision"] = "insufficient_data"
        result["rules_applied"].append("min_evidence_check: FAILED")
    else:
        result["rules_applied"].append("min_evidence_check: PASSED")

    confidence = float(llm_output.get("confidence", 0))
    min_conf = rules.get("min_confidence", 0.5)
    if confidence < min_conf:
        result["flags"].append(f"Low confidence: {confidence} < {min_conf}")
        if not result["override_decision"]:
            result["override_decision"] = "review_required"
        result["rules_applied"].append("min_confidence_check: FAILED")
    else:
        result["rules_applied"].append("min_confidence_check: PASSED")

    all_text = " ".join(c["content"].lower() for c in chunks)
    reject_keywords = rules.get("reject_keywords", [])
    found_reject = [kw for kw in reject_keywords if kw.lower() in all_text]
    if found_reject:
        result["flags"].append(f"Rejection keywords found: {found_reject}")
        result["confidence_modifier"] *= 0.7
        result["rules_applied"].append(
            f"reject_keyword_scan: FLAGGED ({found_reject})",
        )
    else:
        result["rules_applied"].append("reject_keyword_scan: CLEAR")

    risk_keywords = rules.get("high_risk_keywords", [])
    found_risk = [kw for kw in risk_keywords if kw.lower() in all_text]
    if found_risk:
        result["flags"].append(f"High-risk keywords found: {found_risk}")
        result["confidence_modifier"] *= 0.8
        result["rules_applied"].append(
            f"risk_keyword_scan: FLAGGED ({found_risk})",
        )

    required_sections = rules.get("required_sections", [])
    missing = [s for s in required_sections if s.lower() not in all_text]
    if missing:
        result["flags"].append(f"Missing required sections: {missing}")
        result["rules_applied"].append(
            f"required_sections_check: MISSING ({missing})",
        )
        if not result["override_decision"]:
            result["override_decision"] = "review_required"

    return result
