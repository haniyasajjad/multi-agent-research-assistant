"""
app.py — Streamlit frontend for the Multi-Agent Research Assistant
"""

import os
import uuid
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Business Research Assistant",
    page_icon="🔍",
    layout="wide",
)

# ── Import graph (after env loaded) ─────────────────────────────────────────
from graph.workflow import workflow
from langgraph.types import Command

# ── Session state initialisation ────────────────────────────────────────────
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "last_company" not in st.session_state:
    st.session_state.last_company = ""

if "waiting_for_clarification" not in st.session_state:
    st.session_state.waiting_for_clarification = False

if "clarification_question" not in st.session_state:
    st.session_state.clarification_question = ""

if "agent_log" not in st.session_state:
    st.session_state.agent_log = []


# ── Helpers ──────────────────────────────────────────────────────────────────

def get_config():
    return {"configurable": {"thread_id": st.session_state.thread_id}}


def add_to_log(message: str):
    st.session_state.agent_log.append(message)


def _extract_state(result) -> dict:
    """
    Normalize LangGraph outputs into a plain dict.
    Compatible across LangGraph versions.
    """

    if result is None:
        return {}

    # Most common case
    if isinstance(result, dict):
        return result

    # StateSnapshot object (LangGraph newer versions)
    if hasattr(result, "values"):
        values_attr = result.values

        # If .values is already a dict
        if isinstance(values_attr, dict):
            return values_attr

        # If callable, call it
        if callable(values_attr):
            try:
                returned = values_attr()

                # Sometimes returns dict directly
                if isinstance(returned, dict):
                    return returned

            except Exception:
                pass

    # Last resort
    try:
        return vars(result)
    except Exception:
        return {}


def _extract_interrupt_question(exc: Exception) -> str:
    """
    LangGraph raises GraphInterrupt (a subclass of Exception) when interrupt() is called.
    The interrupt value (our question string) is buried in exc.args.
    Handles multiple LangGraph version formats.
    """
    try:
        args = exc.args
        if not args:
            return "Which company would you like to research?"

        val = args[0]

        # Format 1: args[0] is a tuple/list of Interrupt objects with .value
        if hasattr(val, "__iter__") and not isinstance(val, str):
            for item in val:
                if hasattr(item, "value"):
                    return str(item.value)
            # Maybe it's a list of strings
            items = list(val)
            if items:
                return str(items[0])

        # Format 2: args[0] is directly the question string
        if isinstance(val, str):
            return val

        # Format 3: args[0] is an Interrupt object
        if hasattr(val, "value"):
            return str(val.value)

    except Exception:
        pass

    return "Which company would you like to research?"


def run_graph(user_input: str):
    """
    Run the LangGraph workflow.
    Returns:
      - str: the assistant's response
      - None: an interrupt was triggered (app should show clarification UI)
    """
    config = get_config()

    input_state = {
        "user_query": user_input,
        "original_query": user_input,
        "messages": st.session_state.chat_history.copy(),
        "last_company": st.session_state.last_company,
        "last_topic": "",
        "clarity_status": "",
        "clarification_question": "",
        "research_findings": "",
        "confidence_score": 0,
        "validation_result": "",
        "attempts": 0,
        "final_response": "",
        "error": None,
    }

    add_to_log(f"▶ Query: `{user_input[:55]}`")

    try:
        if st.session_state.waiting_for_clarification:
            add_to_log("↩ Resuming from interrupt")
            result = workflow.invoke(Command(resume=user_input), config=config)
            st.session_state.waiting_for_clarification = False
        else:
            result = workflow.invoke(input_state, config=config)

    except Exception as e:
        exc_type = type(e).__name__
        exc_msg = str(e)

        # Detect LangGraph interrupt — it raises GraphInterrupt exception
        is_interrupt = (
            "GraphInterrupt" in exc_type
            or "interrupt" in exc_type.lower()
            or "Interrupt" in exc_type
            or ("interrupt" in exc_msg.lower() and len(exc_msg) < 300)
        )

        if is_interrupt:
            question = _extract_interrupt_question(e)
            st.session_state.waiting_for_clarification = True
            st.session_state.clarification_question = question
            add_to_log(f"⏸ Interrupt: {question[:60]}")
            return None

        add_to_log(f"❌ Error ({exc_type}): {exc_msg[:80]}")
        return f"⚠️ An error occurred: {exc_msg}"

    # ── Extract state from result ──────────────────────────────────────────
    state = _extract_state(result)

    # Check if the graph paused mid-run via interrupt (non-exception path in newer LG)
    # In some versions invoke() returns with __interrupt__ key in state
    if state.get("__interrupt__"):
        interrupts = state["__interrupt__"]
        question = "Which company would you like to research?"
        if interrupts:
            first = interrupts[0]
            question = getattr(first, "value", str(first))
        st.session_state.waiting_for_clarification = True
        st.session_state.clarification_question = question
        add_to_log(f"⏸ Interrupt (state path): {question[:60]}")
        return None

    # ── Pull values from state ─────────────────────────────────────────────
    final = state.get("final_response", "")
    last_co = state.get("last_company", "")
    conf = state.get("confidence_score", "?")
    val_result = state.get("validation_result", "?")
    attempts = state.get("attempts", "?")
    error = state.get("error")

    if last_co:
        st.session_state.last_company = last_co

    add_to_log(f"✅ Confidence: {conf}/10 | Validation: {val_result} | Attempts: {attempts}")
    if last_co:
        add_to_log(f"🏢 Company: {last_co}")
    if error:
        add_to_log(f"⚠️ Agent warning: {str(error)[:60]}")

    if final:
        return final

    # Fallback: something ran but synthesis didn't populate final_response
    # This can happen if the graph bailed early — show what we have
    findings = state.get("research_findings", "")
    if findings:
        add_to_log("⚠️ Synthesis empty — returning raw findings as fallback")
        return f"**Research Findings** (synthesis step incomplete):\n\n{findings}"

    add_to_log(f"⚠️ Empty state keys: {list(state.keys())}")
    return "⚠️ The research agents ran but produced no output. Check your API keys in `.env` and try again."


# ── UI Layout ────────────────────────────────────────────────────────────────

st.title("🔍 Multi-Agent Business Research Assistant")
st.markdown(
    "Powered by **LangGraph** · **Gemini 2.0 Flash** · **Tavily Search**  \n"
    "Ask about any company. Supports follow-up questions with full conversation context."
)
st.divider()

# Two-column layout: chat (left) + debug panel (right)
col_chat, col_debug = st.columns([3, 1])

# ── Debug / Agent Log Panel ───────────────────────────────────────────────────
with col_debug:
    st.subheader("🤖 Agent Log")
    if st.session_state.agent_log:
        for entry in reversed(st.session_state.agent_log[-20:]):
            st.caption(entry)
    else:
        st.caption("Agent activity will appear here.")

    st.divider()
    if st.session_state.last_company:
        st.metric("Last Company", st.session_state.last_company)
    st.caption(f"Thread ID: `{st.session_state.thread_id[:8]}...`")

    if st.button("🔄 New Conversation"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.chat_history = []
        st.session_state.last_company = ""
        st.session_state.waiting_for_clarification = False
        st.session_state.clarification_question = ""
        st.session_state.agent_log = []
        st.rerun()

# ── Chat Interface ────────────────────────────────────────────────────────────
with col_chat:

    # Display conversation history
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # ── Clarification prompt ──────────────────────────────────────────────────
    if st.session_state.waiting_for_clarification:
        with st.chat_message("assistant"):
            st.warning(
                f"🤔 **Clarification needed:**\n\n{st.session_state.clarification_question}"
            )

        clarification_input = st.chat_input(
            "Your clarification...",
            key="clarification_input",
        )

        if clarification_input:
            # Add both sides to history
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": f"🤔 {st.session_state.clarification_question}",
            })
            st.session_state.chat_history.append({
                "role": "user",
                "content": clarification_input,
            })

            with st.spinner("🔍 Researching..."):
                response = run_graph(clarification_input)

            if response:
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": response,
                })

            st.rerun()

    # ── Normal query input ────────────────────────────────────────────────────
    else:
        # Example chips for first-time users
        if not st.session_state.chat_history:
            st.markdown("**Try asking:**")
            example_cols = st.columns(3)
            examples = [
                "Tell me about Nvidia",
                "What is Apple's latest news?",
                "Research Microsoft for me",
            ]
            for i, ex in enumerate(examples):
                with example_cols[i]:
                    if st.button(ex, use_container_width=True):
                        st.session_state._prefill = ex
                        st.rerun()

        # Handle prefill from example button
        prefill = st.session_state.pop("_prefill", "")

        user_input = st.chat_input(
            placeholder="Ask about a company (e.g. 'Tell me about Tesla')...",
        )

        # Use prefill if no direct input
        if not user_input and prefill:
            user_input = prefill

        if user_input:
            # Show user message immediately
            st.session_state.chat_history.append({
                "role": "user",
                "content": user_input,
            })

            with st.chat_message("user"):
                st.markdown(user_input)

            # Run the graph
            with st.chat_message("assistant"):
                with st.spinner("🤖 Agents working..."):
                    response = run_graph(user_input)

                if response is None:
                    # Interrupt was triggered — rerun to show clarification UI
                    st.rerun()
                elif response:
                    st.markdown(response)
                    st.session_state.chat_history.append({
                        "role": "assistant",
                        "content": response,
                    })
