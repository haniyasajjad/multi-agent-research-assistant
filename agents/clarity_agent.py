"""
Clarity Agent — pure rule-based, zero LLM calls.
"""

import re
from state.state import AgentState

# These patterns flag a query as vague REGARDLESS of word count
# Checked before the "4+ words = clear" shortcut
_VAGUE_PATTERNS = [
    r"^(tell me (something|more|about it))$",
    r"^(what|who|how|where|why)\??$",
    r"^(the company|this company|that company)$",
    r"^(more|elaborate|explain|details?)$",
    r"^(it|them|they|their)\b",
    # Catches "tell me about the company", "what is this company", etc.
    r".*\b(the|this|that)\s+(company|business|firm|startup|brand)\b.*",
    r"^(tell me about (them|it|this|that))$",
    r"^(what (is|are) (it|this|that|them))$",
]

_KNOWN_COMPANIES = {
    "nvidia", "apple", "google", "microsoft", "amazon", "tesla", "meta",
    "netflix", "samsung", "intel", "amd", "ibm", "oracle", "adobe", "salesforce",
    "spotify", "uber", "airbnb", "twitter", "snapchat", "linkedin", "paypal",
    "visa", "mastercard", "jpmorgan", "goldman", "walmart", "target", "shopify",
    "zoom", "slack", "dropbox", "stripe", "coinbase", "openai", "anthropic",
    "deepmind", "qualcomm", "arm", "tsmc", "asml", "siemens", "volkswagen",
    "toyota", "bmw", "ford", "gm", "boeing", "airbus", "pfizer", "moderna",
    "novartis", "roche", "huawei", "xiaomi", "baidu", "alibaba",
    "tencent", "bytedance", "tiktok", "infosys", "wipro", "tcs",
}

_FOLLOWUP_KEYWORDS = {
    "competitor", "competitors", "rival", "rivals", "ceo", "cfo", "founder",
    "stock", "revenue", "profit", "product", "products", "service", "news",
    "history", "employee", "employees", "headquarter", "headquarters",
    "acquisition", "merger", "partnership", "lawsuit",
}


def clarity_agent(state: AgentState) -> dict:
    query = state.get("user_query", "").strip()
    last_company = state.get("last_company", "").strip()

    if not query:
        return {
            "clarity_status": "needs_clarification",
            "clarification_question": "What company would you like to research?",
        }

    q_lower = query.lower().strip()
    words = q_lower.split()

    # ── Rule 1: Known single-word company name → always clear ─────────────
    if len(words) == 1 and words[0] in _KNOWN_COMPANIES:
        return {"clarity_status": "clear", "clarification_question": ""}

    # ── Rule 2: Check vague patterns FIRST (before word-count shortcut) ───
    # This catches "tell me about the company" (5 words) before the >= 4 rule
    for pat in _VAGUE_PATTERNS:
        if re.match(pat, q_lower):
            if not last_company:
                return {
                    "clarity_status": "needs_clarification",
                    "clarification_question": "Which company would you like me to research? Please give me a specific company name.",
                }
            # Has conversation history — treat as follow-up, pass through
            return {"clarity_status": "clear", "clarification_question": ""}

    # ── Rule 3: 4+ words and no vague pattern → assume clear ──────────────
    if len(words) >= 4:
        return {"clarity_status": "clear", "clarification_question": ""}

    # ── Rule 4: Follow-up keyword + we have company context ───────────────
    if any(kw in q_lower for kw in _FOLLOWUP_KEYWORDS) and last_company:
        return {"clarity_status": "clear", "clarification_question": ""}

    # ── Rule 5: 1-2 generic words, no history ─────────────────────────────
    if len(words) <= 2 and not last_company:
        generic = {"company", "business", "firm", "corp", "startup", "brand"}
        if any(w in generic for w in words):
            return {
                "clarity_status": "needs_clarification",
                "clarification_question": "Could you give me a specific company name to research?",
            }

    # ── Default: clear ─────────────────────────────────────────────────────
    return {"clarity_status": "clear", "clarification_question": ""}