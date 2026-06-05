"""
LangGraph Workflow
------------------
Defines the multi-agent graph with:
  - Conditional routing (Clarity → Research/Interrupt)
  - Validation loop (Validator → Research loop up to 3 times)
  - Human-in-the-loop interrupt for ambiguous queries
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt

from state.state import AgentState
from agents.clarity_agent import clarity_agent
from agents.research_agent import research_agent
from agents.validator_agent import validator_agent
from agents.synthesis_agent import synthesis_agent

# ---------------------------------------------------------------------------
# Node wrappers
# ---------------------------------------------------------------------------

def clarity_node(state: AgentState) -> dict:
    result = clarity_agent(state)
    if result.get("clarity_status") == "needs_clarification":
        question = result.get(
            "clarification_question",
            "Which company would you like to research?"
        )
        # Human-in-the-loop: pause graph, surface question to user
        clarification = interrupt(question)
        # Resume: treat clarification as the new query
        return {
            "user_query": clarification,
            "clarity_status": "clear",
            "clarification_question": "",
        }
    return result


def research_node(state: AgentState) -> dict:
    return research_agent(state)


def validator_node(state: AgentState) -> dict:
    return validator_agent(state)


def synthesis_node(state: AgentState) -> dict:
    return synthesis_agent(state)


# ---------------------------------------------------------------------------
# Routing functions
# ---------------------------------------------------------------------------

def route_after_clarity(state: AgentState) -> str:
    """After clarity: go to research (interrupt already handled inside node)."""
    return "research"


def route_after_research(state: AgentState) -> str:
    """After research: skip validator if confidence is high."""
    score = state.get("confidence_score", 0)
    if score >= 6:
        return "synthesis"
    return "validator"


def route_after_validator(state: AgentState) -> str:
    """After validation: loop back to research or proceed to synthesis."""
    result = state.get("validation_result", "insufficient")
    attempts = state.get("attempts", 0)

    if result == "sufficient":
        return "synthesis"
    if attempts < 3:
        return "research"   # retry loop
    return "synthesis"      # max attempts reached → go anyway


# ---------------------------------------------------------------------------
# Build the graph
# ---------------------------------------------------------------------------

def build_graph():
    builder = StateGraph(AgentState)

    # Add nodes
    builder.add_node("clarity", clarity_node)
    builder.add_node("research", research_node)
    builder.add_node("validator", validator_node)
    builder.add_node("synthesis", synthesis_node)

    # Entry point
    builder.set_entry_point("clarity")

    # Edges
    builder.add_conditional_edges(
        "clarity",
        route_after_clarity,
        {"research": "research"},
    )

    builder.add_conditional_edges(
        "research",
        route_after_research,
        {
            "validator": "validator",
            "synthesis": "synthesis",
        },
    )

    builder.add_conditional_edges(
        "validator",
        route_after_validator,
        {
            "research": "research",
            "synthesis": "synthesis",
        },
    )

    builder.add_edge("synthesis", END)

    # Memory checkpointer (enables multi-turn + interrupt resume)
    memory = MemorySaver()
    graph = builder.compile(checkpointer=memory)

    return graph


# Singleton — imported by app.py
workflow = build_graph()
