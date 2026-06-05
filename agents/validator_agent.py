"""
Validator Agent — pure rule-based, zero LLM calls.
"""

from state.state import AgentState

MAX_ATTEMPTS = 3


def validator_agent(state: AgentState) -> dict:
    confidence = state.get("confidence_score", 0)
    findings = state.get("research_findings", "")
    attempts = state.get("attempts", 0) + 1

    # Sufficient: confidence high OR findings long enough
    if confidence >= 6 or len(findings) > 400:
        return {"validation_result": "sufficient", "attempts": attempts}

    # Insufficient but can retry
    if attempts < MAX_ATTEMPTS:
        return {"validation_result": "insufficient", "attempts": attempts}

    # Max attempts — force through
    return {"validation_result": "sufficient", "attempts": attempts}
