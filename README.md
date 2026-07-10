# CommuteAI — Disruption-Aware Commute Agent for Sri Lanka

**AGENTRIX 2026 · Team 23 AlphaZero**

An AI-powered commute assistant that helps Sri Lanka commuters find the best bus or train route, detects live disruptions, automatically replans when needed, and responds in Sinhala, Tamil, or English — with a voice read-aloud option.

---

## Features

- **Multilingual** — understands and responds in Sinhala, Tamil, and English
- **Live route discovery** — Google Maps Directions API (transit mode, bus + train alternatives)
- **Real train schedules** — scrapes [trainschedule.lk](https://trainschedule.lk) on demand, with LLM-assisted station name mapping
- **Bus timetable lookup** — next scheduled departure from a curated Sri Lanka bus timetable dataset, with a semantic-search (RAG) fallback over ~100 archived route timetables when the curated dataset has no match
- **Multi-criteria route ranking** — scores routes by deadline compliance, departure time, mode preference, and number of transfers
- **Disruption detection & auto-replanning** — detects delays and cancellations, retries up to 2 alternative routes
- **Ride-hailing fallback** — bike / tuk-tuk / car quotes when no transit route fits, or for the last-mile leg when transit drops the commuter more than 1 km from their actual destination
- **Text-to-speech** — per-message Read Aloud button (Google TTS) in the chat UI
- **Conversational intake** — collects origin, destination, departure time, and arrival deadline over multiple turns

---

## Architecture

```
User Query (Sinhala / Tamil / English)
        │
        ▼
  ┌─────────────┐
  │   Planner   │  NLU parse (Groq LLM) → route discovery (Google Maps)
  └──────┬──────┘
         │
  ┌──────▼──────┐
  │   Bus RAG   │  Enrich bus routes with next scheduled departure
  └──────┬──────┘
         │
  ┌──────▼──────┐
  │  Train RAG  │  Map station names → scrape trainschedule.lk
  └──────┬──────┘
         │
  ┌──────▼──────┐
  │   Ranker    │  Score & rank top-5 routes
  └──────┬──────┘
         │
  ┌──────▼──────┐
  │    Uber     │  Ride-hailing fallback quotes (if needed)
  └──────┬──────┘
         │
  ┌──────▼──────┐
  │   Monitor   │  Disruption check against live feed
  └──────┬──────┘
         │
    ┌────┴──────────────────┐
    │ CLEAR                 │ DISRUPTED
    ▼                       ▼
┌──────────┐         ┌────────────┐
│ Responder│         │ Replanner  │──► Monitor (loop, max 2)
└──────────┘         └────────────┘
                           │ (cap reached)
                           ▼
                       Responder
```

The graph is implemented with **LangGraph** `StateGraph`. All node I/O passes through a single `AgentState` TypedDict — no global state, no side channels.

### Key components

| Layer | Location |
|-------|----------|
| LangGraph orchestration | `src/commute_agent/graph/` |
| NLU (Groq llama-3.3-70b) | `src/commute_agent/nlu/` |
| RAG / ChromaDB retrieval | `src/commute_agent/rag/` |
| Streamlit UI | `src/commute_agent/ui/` |
| FastAPI backend | `src/commute_agent/api/` |

### RAG layer

Two Chroma collections, both embedded locally via ChromaDB's bundled ONNX
MiniLM-L6-v2 model — **no API key required**, no external embedding calls:

- **`sri_lanka_railways_routes`** — semantic search over `data/routes.json`
  (train schedules). Falls back to a keyword filter if the collection hasn't
  been ingested yet.
- **`sri_lanka_bus_timetables_docs`** — semantic search over the ~100
  already-collected bus-timetable documents in `data/processed/bus/**/*.md`
  (PDF-extracted; the narrative Sinhala text in these files has a font-encoding
  corruption from the original extraction, so the embedding text is built from
  the clean YAML frontmatter instead, and schedule samples are pulled from the
  markdown tables positionally rather than by header name). `bus_rag_node`
  queries this collection as a fallback whenever a bus route isn't found in
  the curated `data/bus_timetables.json` — it only ever adds a matched route
  name / archived sample schedule as supplementary info, never overwrites the
  live Google Maps departure/arrival times.

Ingest both with:

```bash
uv run ingest       # data/routes.json -> Chroma
uv run ingest-bus   # data/processed/bus/**/*.md -> Chroma
```

Without ingestion, the agent still works — the graph's live Google Maps /
trainschedule.lk / curated-JSON path never depended on Chroma; RAG is
additive enrichment, not a hard dependency.

---

## Quick Start

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager — `pip install uv`
- **Groq API key** (free at [console.groq.com](https://console.groq.com)) — required for NLU and response generation
- Google API key (optional — enables Google Maps route discovery and TTS; **not** needed for RAG/embeddings, which run locally)

### 1. Clone and install

```bash
git clone https://github.com/Agentrix-ComES/AGENTRIX26-TEAM23-AlphaZero.git
cd AGENTRIX26-TEAM23-AlphaZero
uv sync
```

### 2. Configure environment

```bash
cp .env.example .env
```

Set your keys in `.env`:

```env
GROQ_API_KEY=your_groq_api_key_here
GOOGLE_API_KEY=your_google_api_key_here   # optional
```

All other settings have working defaults.

### 3. (Optional) Ingest data into ChromaDB

```bash
uv run ingest       # data/routes.json -> Chroma
uv run ingest-bus   # data/processed/bus/**/*.md -> Chroma
```

Embeds locally (no API key needed) and persists the vector store to `data/chroma_db/`. Without this step the agent still works fully — route retrieval falls back to a keyword filter, and the bus RAG fallback simply has nothing extra to offer beyond the curated `data/bus_timetables.json`.

### 4. Run the agent

**Streamlit UI (recommended)**

```bash
uv run streamlit run src/commute_agent/ui/app.py
```

Opens at `http://localhost:8501`. Try one of the example queries below, or trigger a disruption first (see [Demo: Disruption Activation](#demo-disruption-activation)) to see the replanning flow.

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

---

## Example Queries

| Language | Query |
|----------|-------|
| English  | `I need to get from Colombo to Kandy by 10am, leaving around 7:30` |
| English  | `What buses go from Nugegoda to Galle?` |
| Sinhala  | `කොළඹ සිට මහනුවර දක්වා දුම්රිය ගමන් වේලාවන් මොනවාද?` |
| Tamil    | `கொழும்பிலிருந்து கண்டி செல்ல சிறந்த பேருந்து எது?` |

---

## Demo: Disruption Activation

Disruptions in `data/disruptions.json` are `active: false` at startup (except D001, which
ships active). Activate them for demos:

1. **API** — `POST /api/v1/disruptions/{id}/activate` (flips `active: true` for that
   disruption and invalidates the cache)
2. **Manually** — set `"active": true` in `data/disruptions.json`

Call `POST /api/v1/disruptions/clear` to reset all disruptions to inactive (also
invalidates the cache).

Pre-loaded scenarios:

| ID | Segment | Type |
|----|---------|------|
| D001 | Fort Railway Station → Kandy | 45-minute delay |
| D002 | Fort Railway Station → Kandy | Full cancellation |

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GROQ_API_KEY` | **Yes** | — | Groq API key for NLU and response generation |
| `GOOGLE_API_KEY` | No | — | Google Cloud key (Maps route discovery) |
| `GOOGLE_MAPS_API_KEY` | No | — | Dedicated Maps key (overrides `GOOGLE_API_KEY` for Maps) |
| `CHROMA_PERSIST_DIR` | No | `./data/chroma_db` | ChromaDB vector store location (local embeddings, no key needed) |
| `CACHE_TTL_SECONDS` | No | `300` | Route cache TTL in seconds |
| `MAX_REPLAN_ATTEMPTS` | No | `2` | Hard cap on disruption replanning loops |
| `LOG_LEVEL` | No | `INFO` | Logging verbosity |
| `API_HOST` / `API_PORT` | No | `0.0.0.0` / `8000` | FastAPI bind address |

---

## Data Files

| File | Description |
|------|-------------|
| `data/routes.json` | Train schedule reference data (used for ChromaDB ingestion) |
| `data/disruptions.json` | Simulated live disruption feed — set `active: true` to trigger |
| `data/bus_timetables.json` | Curated Sri Lanka bus timetables with departure schedules (20 routes) |
| `data/processed/bus/**/*.md` | Archived bus timetables (~100 routes, PDF-extracted) — ingested into Chroma via `uv run ingest-bus` as a RAG fallback for routes not in the curated dataset above |
| `data/stations.json` | 390 official Sri Lanka Railways station names from trainschedule.lk |

---

## Design Principles

- **Bounded replanning** — hard cap of 2 replan attempts enforced at two independent levels (graph routing function + replanner node) so the graph always terminates
- **Graceful degradation** — each node falls back silently on failures: scraping errors retain Google Maps times, missing timetable entries pass through unchanged, LLM parse failures trigger a clarification prompt
- **Loose coupling** — all prompts live in `config/prompts.yaml`, not hardcoded in nodes
- **TTL caching** — route and disruption results cached (5 min / 60 sec) to avoid redundant API calls
- **Multilingual at every layer** — NLU detects language, all responses return both native and English text, TTS always reads the English version
