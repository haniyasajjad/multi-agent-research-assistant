"""
Research Agent
--------------
1. Enriches follow-up queries using simple rule-based logic (no LLM call)
2. Runs Tavily search
3. Formats findings as a clean text brief (no LLM — saves API calls)
4. Assigns confidence score
"""

import os
import re
from state.state import AgentState
from tools.tavily_search import search_company


_FOLLOWUP_MAP = {
    ("competitor", "rival"):       "{company} competitors and rivals",
    ("ceo", "founder", "leader"):  "{company} CEO founder leadership team",
    ("stock", "share", "price"):   "{company} stock price performance financials",
    ("revenue", "profit", "earn"): "{company} revenue profit earnings financial results",
    ("product", "service"):        "{company} products services portfolio",
    ("news", "recent", "latest"):  "{company} latest news recent developments",
    ("employee", "staff", "hire"): "{company} employees headcount layoffs hiring",
    ("history", "founded", "origin"): "{company} company history founding story",
    ("acquisition", "merger"):     "{company} acquisitions mergers partnerships",
    ("more",):                     "{company} company overview recent news financials",
}


def _enrich_query(query: str, last_company: str) -> str:
    """Rule-based follow-up query enrichment — no LLM needed."""
    q = query.lower().strip()

    if not last_company:
        return query

    # Check if it's a follow-up (short or contains follow-up signals)
    is_short = len(q.split()) <= 4
    has_pronoun = any(w in q for w in ("their", "its", "them", "they", "it"))

    if not (is_short or has_pronoun):
        return query   # Long specific query — use as-is

    for keywords, template in _FOLLOWUP_MAP.items():
        if any(kw in q for kw in keywords):
            return template.format(company=last_company)

    # Generic follow-up — just append company name
    if is_short or has_pronoun:
        return f"{last_company} {query}"

    return query


def _extract_company_name(query: str) -> str:
    """Best-effort company name extraction."""
    stop_words = {
        "tell", "me", "about", "what", "is", "are", "the", "a", "an",
        "who", "how", "explain", "describe", "give", "information",
        "details", "regarding", "overview", "latest", "news", "on",
        "research", "find", "show", "i", "want", "to", "know",
    }
    words = [w for w in query.split() if w.lower() not in stop_words]
    return " ".join(words[:3]).strip() if words else query


def _format_findings(search_data: dict, query: str) -> str:
    """Format Tavily results into a clean brief for synthesis."""
    results = search_data.get("results", [])
    tavily_answer = search_data.get("formatted", "")

    lines = [f"Research Query: {query}\n"]

    if tavily_answer:
        lines.append(tavily_answer[:300])
        lines.append("")

    for i, r in enumerate(results, 1):
        title = r.get("title", "No title")
        url = r.get("url", "")
        content = r.get("content", "")[:600]
        lines.append(f"[Source {i}] {title}")
        if url:
            lines.append(f"Source: {url}")
        lines.append(content)
        lines.append("")

    return "\n".join(lines)


def _calculate_confidence(search_data: dict, findings: str) -> int:
    count = search_data.get("count", 0)
    length = len(findings)

    if count == 0 or length < 100:
        return 2
    if count >= 4 and length >= 1000:
        return 9
    if count >= 3 and length >= 600:
        return 8
    if count >= 2 and length >= 300:
        return 6
    return 5


def research_agent(state: AgentState) -> dict:
    query = state.get("user_query", "").strip()
    last_company = state.get("last_company", "")
    attempts = state.get("attempts", 0)

    # Enrich follow-up queries
    enriched_query = _enrich_query(query, last_company)

    # Tavily search
    search_data = search_company(enriched_query, max_results=5)

    # Format findings
    findings = _format_findings(search_data, enriched_query)

    # Confidence score
    confidence = _calculate_confidence(search_data, findings)

    # Update last_company
    new_last_company = last_company
    if not last_company or len(query.split()) > 3:
        extracted = _extract_company_name(query)
        if extracted:
            new_last_company = extracted

    return {
        "research_findings": findings,
        "confidence_score": confidence,
        "last_company": new_last_company,
        "last_topic": enriched_query,
        "attempts": attempts,
    }
