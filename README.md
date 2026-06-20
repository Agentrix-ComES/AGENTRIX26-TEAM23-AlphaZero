# AGENTRIX 2026 — Team 23 AlphaZero
## Disruption-Aware Commute Agent for Sri Lanka Public Transport

An AI agent that helps commuters in Sri Lanka to find the best route based on publicly available bus and train schedules, detect real-time disruptions, and automatically replan.

---

## Quick Start

### Prerequisites
- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager (`pip install uv`)
- Google API key with Gemini access

### 1. Clone and install dependencies

```bash
git clone https://github.com/Agentrix-ComES/AGENTRIX26-TEAM23-AlphaZero.git
cd AGENTRIX26-TEAM23-AlphaZero
uv sync
uv sync --extra dev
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

### 4. Run the agent

**Streamlit UI**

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
    │ CLEAR               │ DISRUPTED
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

