from typing import TypedDict, List, Dict, Any, Optional


class AgentState(TypedDict):
    # Core query tracking
    user_query: str
    original_query: str

    # Conversation history — list of {"role": "user"/"assistant", "content": "..."}
    messages: List[Dict[str, str]]

    # Context carry-over for follow-up questions
    last_company: str
    last_topic: str

    # Clarity Agent output
    clarity_status: str          # "clear" | "needs_clarification"
    clarification_question: str  # What to ask the user

    # Research Agent output
    research_findings: str
    confidence_score: int        # 0-10

    # Validator Agent output
    validation_result: str       # "sufficient" | "insufficient"
    attempts: int                # retry counter (max 3)

    # Synthesis Agent output
    final_response: str

    # Internal flags
    error: Optional[str]
