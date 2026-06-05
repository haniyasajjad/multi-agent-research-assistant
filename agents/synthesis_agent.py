"""
Synthesis Agent — THE ONLY agent that calls the LLM.
One Groq call per user query. That's it.
"""

import os
import re
from langchain_core.messages import SystemMessage, HumanMessage
from state.state import AgentState
from utils.llm import get_llm
from utils.prompts import SYNTHESIS_SYSTEM, SYNTHESIS_USER


def _format_history(messages: list) -> str:
    if not messages:
        return "(none)"
    recent = messages[-6:]
    return "\n".join(f"{m['role'].upper()}: {m['content']}" for m in recent)


def _extract_company_from_response(text: str) -> str:
    match = re.search(r"##\s*🏢\s*(.+?)\s*[—–-]", text)
    if match:
        return match.group(1).strip()
    return ""


def synthesis_agent(state: AgentState) -> dict:
    query = state.get("user_query", "")
    findings = state.get("research_findings", "No research data available.")
    messages = state.get("messages", [])
    last_company = state.get("last_company", "")

    history_text = _format_history(messages)

    try:
        llm = get_llm(temperature=0.4)

        response = llm.invoke([
            SystemMessage(content=SYNTHESIS_SYSTEM),
            HumanMessage(content=SYNTHESIS_USER.format(
                query=query,
                findings=findings[:5000],
                history=history_text,
            )),
        ])

        # Safely extract text (handles both str and list responses)
        raw = response.content
        if isinstance(raw, list):
            final_response = " ".join(
                p.text if hasattr(p, "text") else str(p) for p in raw
            ).strip()
        else:
            final_response = str(raw).strip()

        if not final_response:
            raise ValueError("LLM returned empty content")

        extracted = _extract_company_from_response(final_response)
        updated_company = extracted if extracted else last_company

        return {
            "final_response": final_response,
            "last_company": updated_company,
        }

    except Exception as e:
        # Hard fallback: format raw findings directly — never shows empty
        fallback = (
            f"## 🏢 Research Summary\n\n"
            f"**Query:** {query}\n\n"
            f"### Findings\n\n"
            f"{findings[:3000]}\n\n"
            f"---\n*Synthesis note: {str(e)[:120]}*"
        )
        return {
            "final_response": fallback,
            "last_company": last_company,
        }
