"""
debug_test.py — Run this before Streamlit to verify everything works.
Usage: python debug_test.py
"""

import os, sys
from dotenv import load_dotenv
load_dotenv()

print("=" * 60)
print("STEP 0: Checking API keys")
print("=" * 60)

groq_key  = os.getenv("GROQ_API_KEY", "")
tavily_key = os.getenv("TAVILY_API_KEY", "")

ok = True
if not groq_key or "your_" in groq_key:
    print("❌  GROQ_API_KEY not set in .env"); ok = False
else:
    print(f"✅  GROQ_API_KEY  : {groq_key[:12]}...")

if not tavily_key or "your_" in tavily_key:
    print("❌  TAVILY_API_KEY not set in .env"); ok = False
else:
    print(f"✅  TAVILY_API_KEY: {tavily_key[:12]}...")

if not ok:
    sys.exit(1)

# ── Tavily ────────────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 1: Tavily search")
print("=" * 60)
try:
    from tools.tavily_search import search_company
    r = search_company("Nvidia company overview", max_results=3)
    print(f"✅  {r['count']} results  |  preview: {r['formatted'][:150]}...")
except Exception as e:
    print(f"❌  {e}"); sys.exit(1)

# ── Groq LLM ──────────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 2: Groq LLM")
print("=" * 60)
try:
    from utils.llm import get_llm
    from langchain_core.messages import HumanMessage
    llm = get_llm()
    resp = llm.invoke([HumanMessage(content="Reply with exactly: LLM OK")])
    print(f"✅  Groq responded: {str(resp.content).strip()}")
except Exception as e:
    print(f"❌  {e}"); sys.exit(1)

# ── Clarity Agent ─────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 3: Clarity Agent (rule-based, no API)")
print("=" * 60)
try:
    from agents.clarity_agent import clarity_agent
    base = dict(user_query="", messages=[], last_company="", last_topic="",
                clarity_status="", clarification_question="", research_findings="",
                confidence_score=0, validation_result="", attempts=0,
                final_response="", original_query="", error=None)

    r1 = clarity_agent({**base, "user_query": "Tell me about Nvidia"})
    r2 = clarity_agent({**base, "user_query": "the company"})
    r3 = clarity_agent({**base, "user_query": "What about competitors?", "last_company": "Nvidia"})
    print(f'✅  "Tell me about Nvidia"       → {r1["clarity_status"]}')
    print(f'✅  "the company" (no history)   → {r2["clarity_status"]}  | Q: {r2.get("clarification_question","")}')
    print(f'✅  "competitors" + Nvidia hist  → {r3["clarity_status"]}')
except Exception as e:
    print(f"❌  {e}"); import traceback; traceback.print_exc()

# ── Research Agent ────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 4: Research Agent (Tavily only, no LLM)")
print("=" * 60)
findings = ""
confidence = 0
try:
    from agents.research_agent import research_agent
    state = {**base, "user_query": "Tell me about Nvidia", "clarity_status": "clear"}
    r = research_agent(state)
    findings  = r.get("research_findings", "")
    confidence = r.get("confidence_score", 0)
    print(f"✅  confidence={confidence}  |  findings={len(findings)} chars  |  company='{r.get('last_company')}'")
    print(f"    Preview: {findings[:200]}...")
except Exception as e:
    print(f"❌  {e}"); import traceback; traceback.print_exc()

# ── Validator Agent ───────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 5: Validator Agent (rule-based, no API)")
print("=" * 60)
try:
    from agents.validator_agent import validator_agent
    state_v = {**base, "user_query": "Tell me about Nvidia",
               "research_findings": findings or "Nvidia is a GPU company.",
               "confidence_score": confidence or 7}
    r = validator_agent(state_v)
    print(f"✅  validation_result='{r['validation_result']}'  |  attempts={r['attempts']}")
except Exception as e:
    print(f"❌  {e}"); import traceback; traceback.print_exc()

# ── Synthesis Agent ───────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 6: Synthesis Agent (1 Groq call)")
print("=" * 60)
final = ""
try:
    from agents.synthesis_agent import synthesis_agent
    state_s = {**base, "user_query": "Tell me about Nvidia", "last_company": "Nvidia",
               "research_findings": findings or "Nvidia makes GPUs for gaming and AI.",
               "confidence_score": 8, "validation_result": "sufficient"}
    r = synthesis_agent(state_s)
    final = r.get("final_response", "")
    print(f"✅  final_response={len(final)} chars")
    print(f"    Preview:\n{final[:400]}")
except Exception as e:
    print(f"❌  {e}"); import traceback; traceback.print_exc()

# ── Full graph ────────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("STEP 7: Full LangGraph end-to-end")
print("=" * 60)
try:
    from graph.workflow import workflow
    config = {"configurable": {"thread_id": "debug-001"}}
    input_state = {**base, "user_query": "Tell me about Apple", "original_query": "Tell me about Apple"}
    result = workflow.invoke(input_state, config=config)

    # Handle StateSnapshot or plain dict
    if isinstance(result, dict):
        state = result
    elif hasattr(result, "values"):
        state = dict(result.values())
    else:
        state = {}
    final = state.get("final_response", "")

    if final:
        print(f"✅  FULL GRAPH SUCCESS  |  {len(final)} chars")
        print(f"    Preview:\n{final[:350]}")
    else:
        print(f"⚠️   Graph ran but final_response empty")
        print(f"    Keys: {list(state.keys())}")
        print(f"    confidence={state.get('confidence_score')}  validation={state.get('validation_result')}")
        print(f"    findings len={len(state.get('research_findings',''))}")
except Exception as e:
    print(f"❌  {type(e).__name__}: {e}"); import traceback; traceback.print_exc()

print("\n" + "=" * 60)
print("Done! Fix any ❌ above, then:  streamlit run app.py")
print("=" * 60)
