# AGENTRIX 2026 — Team 23 AlphaZero
## Disruption-Aware Commute Agent for Sri Lanka Public Transport

An AI agent that helps commuters on the Colombo–Kandy and Colombo–Galle railway lines find the best route, detect real-time disruptions, and automatically replan — responding in Sinhala, Tamil, or English.

---

## Quick Start

### Prerequisites
- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager (`pip install uv`)
- Google API key with Gemini access

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd AGENTRIX26-TEAM23-AlphaZero
uv sync
uv sync --extra dev        # include pytest, ruff, mypy
```

### 2. Configure environment

```bash
cp .env.example .env
```

Open `.env` and set your key:

```
GOOGLE_API_KEY=your_google_api_key_here
```

All other defaults work as-is for development.

### 3. Ingest route data into ChromaDB

```bash
uv run ingest
```

This reads `data/routes.json`, embeds each route description with Google text-embedding-004, and persists the Chroma vector store to `data/chroma_db/`.

> **Note:** Until `rag/embedder.py` is wired (see TODOs), the ingest script uses the keyword-filter fallback and `chroma_db/` will not be created. The agent still works in stub mode.

### 4. Run the agent

**Streamlit UI (recommended for demo)**

```bash
uv run streamlit run src/commute_agent/ui/app.py
```

Opens at `http://localhost:8501`. Use the sidebar to activate demo disruptions and try example queries.

**FastAPI backend**

```bash
uv run uvicorn commute_agent.api.main:app --reload --host 0.0.0.0 --port 8000
```

API docs at `http://localhost:8000/docs`.

**CLI smoke test**

```bash
uv run run-agent
```

### 5. Run tests

```bash
pytest tests/ -v
```

Tests that require real Gemini/Chroma calls are `pytest.skip`-ed by default and labelled with their checkpoint hour (Hour 4 / 7 / 9). Enable them as stubs are replaced with real implementations.

---

## Architecture

```
User Query (Sinhala / Tamil / English)
        │
        ▼
  ┌─────────────┐
  │   Planner   │  NLU parse → route retrieval
  └──────┬──────┘
         │
         ▼
  ┌─────────────┐
  │   Monitor   │  Disruption check
  └──────┬──────┘
         │
    ┌────┴────────────────┐
    │ CLEAR               │ DISRUPTED (≤ 2 attempts)
    ▼                     ▼
┌──────────┐       ┌────────────┐
│ Responder│       │ Replanner  │──► Monitor (loop)
└──────────┘       └────────────┘
    │                    │ (cap reached)
    ▼                    ▼
  [END]             Responder ──► [END]
```

### Key components

| Layer | Location | Owned by |
|-------|----------|----------|
| LangGraph orchestration | `src/commute_agent/graph/` | Member 2 |
| NLU (Gemini 1.5 Flash) | `src/commute_agent/nlu/` | Member 3 |
| RAG / ChromaDB retrieval | `src/commute_agent/rag/` | Member 1 |
| Streamlit UI | `src/commute_agent/ui/` | Member 4 |
| Tests, docs, diagrams | `tests/` | Member 5 |

### Design principles
- **Loose coupling** — all personas and prompts live in `config/*.yaml`, not in code
- **Bounded replanning** — hard cap of 2 replan attempts enforced at two levels (graph edge + replanner node) for Technical Defense justifiability
- **Fault tolerance** — disruption tool catches errors and returns CLEAR rather than crashing; all LLM calls wrapped with Tenacity retry
- **TTL cache** — route and disruption results cached with configurable TTL to avoid redundant API calls
- **Multilingual** — every response produces both a native-language (`final_response_native`) and English (`final_response_en`) field

---

## Project Structure

```
AGENTRIX26-TEAM23-AlphaZero/
├── pyproject.toml              # uv-managed deps + CLI scripts
├── .env.example                # copy to .env and fill in GOOGLE_API_KEY
├── config/
│   ├── agents.yaml             # Agent persona definitions (role / goal / guardrails)
│   ├── prompts.yaml            # All LLM prompt templates
│   └── settings.yaml           # retrieval top_k, cache TTL, station lists
├── data/
│   ├── routes.json             # 6 pre-seeded routes (Kandy ×3, Galle ×3)
│   ├── disruptions.json        # 5 demo disruption scenarios (all inactive by default)
│   └── raw/                    # Drop Sri Lanka Railways PDFs here for extraction
├── src/commute_agent/
│   ├── core/                   # Config, logging (Rich), exceptions, guardrails
│   ├── domain/                 # RouteOption, DisruptionStatus, enums
│   ├── nlu/                    # ParsedIntent, parser.py, responder.py
│   ├── rag/                    # Chroma client, embedder, ingest, retrieval
│   ├── tools/                  # TTL cache, route_tool, disruption_tool wrappers
│   ├── graph/                  # AgentState, builder (run_commute_agent), 4 nodes
│   ├── api/                    # FastAPI: /api/v1/query, /health
│   ├── ui/                     # Streamlit app + 4 reusable components
│   └── scripts/                # ingest_timetables.py (PDF → JSON → Chroma)
└── tests/
    ├── test_retrieval.py
    ├── test_nlu.py             # 15 multilingual test queries pre-written
    ├── test_graph.py
    └── test_integration.py
```

---

## Demo Disruption Activation

Disruptions in `data/disruptions.json` are all `active: false` at startup. To simulate disruptions during the demo:

1. **Via Streamlit sidebar** — click the "Activate Delay (D001)" or "Activate Cancellation (D002)" buttons
2. **Via API** — `POST /api/v1/disruptions/{id}/activate`
3. **Manually** — open `data/disruptions.json` and set `"active": true` for any scenario, then restart

To reset: click "Clear All Disruptions" in the sidebar (also invalidates the cache).

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `GOOGLE_API_KEY` | *(required)* | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-1.5-flash` | LLM model ID |
| `EMBEDDING_MODEL` | `models/text-embedding-004` | Embedding model |
| `CHROMA_PERSIST_DIR` | `./data/chroma_db` | Vector store location |
| `CACHE_TTL_SECONDS` | `300` | Route cache lifetime (seconds) |
| `MAX_REPLAN_ATTEMPTS` | `2` | Hard cap on replanning loops |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | FastAPI bind address |

---

## TODOs (stub → real implementation)

| File | What to implement | Owner |
|------|------------------|-------|
| `nlu/parser.py` `_call_llm_with_retry()` | Real Gemini API call | Member 3 |
| `nlu/responder.py` `_generate_*_response()` | Real Gemini API calls | Member 3 |
| `rag/embedder.py` `embed_texts()` | Uncomment `GoogleGenerativeAIEmbeddings` | Member 1 |
| `rag/retrieval.py` `retrieve_routes()` | Replace keyword filter with Chroma query | Member 1 |
| `api/routes.py` disruption endpoint | Wire `active` flag toggle + cache clear | Member 5 |
| `scripts/ingest_timetables.py` | pdfplumber extraction (30-min timebox) | Member 1 |

---

## Team

**AGENTRIX 2026 — Team 23 AlphaZero**

| Member | Role |
|--------|------|
| Member 1 | RAG pipeline (ChromaDB, embeddings, retrieval) |
| Member 2 | LangGraph orchestration (graph, state, nodes) |
| Member 3 | NLU (Gemini parser & multilingual responder) |
| Member 4 | Streamlit UI |
| Member 5 | Tests, documentation, diagrams, demo video |
