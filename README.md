#  Multi-Agent Business Research Assistant

A LangGraph-powered multi-agent system for business intelligence research.

## Architecture

```
START
  ↓
Clarity Agent ──── ambiguous? ──► INTERRUPT (ask user)
  │                                    │
  │ clear                          user replies
  ↓                                    ↓
Research Agent ◄─────────────────────────
  │
  ├── confidence ≥ 6 ──────────────────────────────────────────► Synthesis Agent → END
  │
  └── confidence < 6 ──► Validator Agent
                              │
                              ├── sufficient ──────────────────► Synthesis Agent → END
                              │
                              └── insufficient + attempts < 3 ──► Research Agent (loop)
                                  insufficient + attempts = 3 ──► Synthesis Agent → END
```

## Stack

| Component | Tool | Cost |
|-----------|------|------|
| LLM | Groq  | Free |
| Search | Tavily | Free (1000 credits/month) |
| Agent Framework | LangGraph | Open source |
| UI | Streamlit | Open source |

---

## Setup (5 minutes)

### 1. Clone / download and enter the project folder
```bash
cd multi_agent_research_assistant
```

### 2. Create a virtual environment
```bash
python3 -m venv venv
source venv/bin/activate      # Mac/Linux
# venv\Scripts\activate       # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Get your free API keys

**Groq (Free)**
1. Go to qroq
2. Click "Get API key" → "Create API key"
3. Copy the key

**Tavily (Free)**
1. Go to https://tavily.com/
2. Sign up → Dashboard → Copy API key

### 5. Create your `.env` file
```bash
cp .env.example .env
```
Then open `.env` and replace the placeholder values:
```
GROQ_API_KEY=...your_key_here
TAVILY_API_KEY=...your_key_here
```

### 6. Run the app
```bash
streamlit run app.py
```
Opens at `http://localhost:8501`

---

## Testing Guide

### Test 1 — Happy Path (Clear Query)
```
Input: "Tell me about Nvidia"
Expected flow: Clarity(clear) → Research → Validator → Synthesis
Expected: Full Nvidia business report
```

### Test 2 — Follow-up Question (Context Carry-over)
After Test 1:
```
Input: "What about their competitors?"
Expected flow: Query enriched to "Nvidia competitors and rivals"
Expected: Report on AMD, Intel, etc.
```

### Test 3 — Follow-up Ambiguity Trigger
After Test 2:
```
Input: "Tell me more"
Expected flow: Clarity(needs_clarification) → INTERRUPT
Expected: Bot asks "Which company would you like to research?"
You reply: "AMD"
Expected: Full AMD report
```

### Test 4 — Validation Loop
```
Input: "xyzcompanythathopefullydoesntexist12345"
Expected flow: Research finds nothing → confidence < 6 → Validator(insufficient) 
              → Research again (attempt 2) → Validator → ... → Synthesis with low-data response
Expected: Attempts counter increments, eventually produces a response
```

### Test 5 — Multi-turn Conversation Memory
```
Turn 1: "Tell me about Tesla"
Turn 2: "Who is the CEO?"         → enriched to "Tesla CEO and leadership"
Turn 3: "What's their stock like?" → enriched to "Tesla stock performance"
```

### Test 6 — Direct Ambiguous Input
```
Input: "Tell me about the company"
Expected: Interrupt triggers, asks which company
You reply: "Apple"
Expected: Apple report
```

---

## Agent Activity Panel

The right sidebar shows real-time agent activity:
- Which agent is running
- Confidence score (0-10)
- Validation result (sufficient/insufficient)
- Retry attempts
- Currently tracked company

---

## File Structure

```
multi_agent_research_assistant/
├── app.py                    ← Streamlit UI + graph runner
├── requirements.txt
├── .env.example
│
├── agents/
│   ├── clarity_agent.py      ← Hybrid rule+LLM ambiguity detection
│   ├── research_agent.py     ← Tavily search + LLM compilation + query enrichment
│   ├── validator_agent.py    ← Quality check + retry routing
│   └── synthesis_agent.py    ← Final report generation
│
├── graph/
│   └── workflow.py           ← LangGraph StateGraph + interrupt + routing
│
├── tools/
│   └── tavily_search.py      ← Tavily API wrapper
│
├── state/
│   └── state.py              ← AgentState TypedDict schema
│
└── utils/
    └── prompts.py            ← All LLM prompt templates
```

---

## Key Design Decisions

1. **Hybrid Clarity Detection**: Rule-based pre-check (fast, no API call) + LLM fallback for edge cases. Described as "hybrid rule + LLM-based ambiguity detection" in evaluation.

2. **Human-in-the-Loop**: Uses LangGraph's `interrupt()` primitive — pauses the graph, surfaces a question to the user, resumes via `Command(resume=...)`. This is the most impressive LangGraph feature to demonstrate.

3. **Follow-up Enrichment**: A dedicated LLM step rewrites short follow-ups into self-contained search queries using conversation history — enables natural multi-turn conversations.

4. **Validation Loop**: Validator retries research up to 3 times before forcing synthesis — demonstrates conditional routing and loops in LangGraph.

5. **MemorySaver**: LangGraph's built-in checkpointer maintains state across turns without a database.
