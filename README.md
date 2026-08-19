# FactoryMind AI

An AI-powered factory downtime investigation and root-cause analysis platform.

When an industrial machine shuts down unexpectedly, an engineer normally has to
manually cross-reference sensor readings, error logs, maintenance history,
equipment manuals, and past incidents to figure out what happened. FactoryMind
AI automates that investigation: it combines deterministic sensor analytics,
ML anomaly detection, a trained root-cause classifier, RAG retrieval over
maintenance manuals, and an agentic LangGraph workflow to produce an
evidence-backed hypothesis -- with every claim traceable to a specific piece
of evidence, and a hard verification gate that catches invented evidence
before it reaches a report.

## Why this isn't a generic chatbot

Every number an engineer would see in this UI is computed, not generated:

- **Anomaly scores** come from Isolation Forest + a physically-grounded
  out-of-range/sustained-drift gate (`app/ml/anomaly_detection.py`), not an LLM.
- **Root-cause probabilities** come from an XGBoost classifier trained on
  synthetic failure signatures (`app/ml/root_cause_classifier.py`).
- **System confidence** is a deterministic weighted formula over ML
  probability, anomaly strength, evidence density/relevance, historical
  match, and a contradiction penalty (`app/ml/confidence.py`) -- the LLM
  never invents a confidence number.
- **Manual retrieval** is real pgvector cosine-similarity search over
  ingested, chunked documents (`app/rag/search.py`).
- **The verification agent** (`app/agents/verification.py`) runs
  structural checks -- does every cited evidence id actually exist, is
  confidence proportional to evidence, is a claimed root cause even in the
  known vocabulary -- and sends the investigation back for revision (up to
  a retry cap, then escalates to human review) if any check fails.

The LLM's job is narrower than it looks: given evidence that was gathered
deterministically, decide which failure type it points to and write a
concise rationale. It cannot skip evidence-gathering, invent an anomaly
score, or bypass verification.

## Architecture

```
React Frontend (Vite/TS/Tailwind)
        |  REST (fetch/axios)
        v
FastAPI Backend
   |-- Machine / Incident services  (app/api/*.py)
   |-- Sensor Analytics             (app/ml/features.py, anomaly_detection.py)
   |-- RAG Service                  (app/rag/*.py)
   |-- ML Service                   (app/ml/root_cause_classifier.py, confidence.py)
   |-- Agent Service                (app/agents/*.py, app/tools/agent_tools.py)
        v
   LangGraph investigation workflow
        |
        +-- incident_parser --> sensor_analyzer --> history_analyzer
        |                                                |
        +-- manual_retriever <-------------------------- +
        |         |
        +-- failure_predictor
        |         |
        +-- root_cause_reasoner (LLM)  <-----retry on verification failure-----+
        |         |                                                            |
        +-- evidence_checker (deterministic confidence)                       |
        |         |                                                            |
        +-- verification_agent (deterministic structural checks) -------------+
                   |
          passed?--+--no, retries exhausted--> human_review --> END
                   |
                  yes
                   v
            report_generator --> END
```

PostgreSQL + pgvector stores machines, sensors, sensor readings, incidents,
error logs, maintenance records, historical failures, documents/chunks/
embeddings, investigations, evidence, and agent-run traces (see
`backend/app/models/`).

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide, React Router (see `frontend/`) -- **or** Streamlit, calling the backend Python services directly (see `streamlit_app/`, and "Deploying to Streamlit Community Cloud" below) |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy 2.0 (not needed for the Streamlit path, which imports `app.*` directly) |
| Agent orchestration | LangGraph, LangChain (Anthropic/OpenAI via config) |
| Database | PostgreSQL 16 + pgvector |
| ML | scikit-learn (Isolation Forest), XGBoost |
| Testing | Pytest |
| Infra | Docker Compose |

## Agent workflow

The graph deliberately splits work into a **deterministic evidence-gathering
phase** (sensor_analyzer, history_analyzer, manual_retriever,
failure_predictor -- always run in a fixed order, since there's no ambiguity
about what evidence an investigation needs) and a **judgment phase**
(root_cause_reasoner, the only LLM call in the graph). This follows the
brief's own engineering principle: use deterministic code wherever
deterministic code is better, and reserve the LLM for genuine synthesis.

If `verification_agent` finds a problem -- a cited evidence id that doesn't
exist, confidence disproportionate to evidence, an overlap between
supporting/contradictory citations, or a root-cause label outside the known
failure-type vocabulary -- the graph routes back to `root_cause_reasoner` for
up to 2 retries, then escalates to `human_review`, which returns "Insufficient
evidence -- escalate to qualified maintenance personnel" rather than a
low-confidence guess. This path is exercised by
`tests/test_graph.py::test_graph_escalates_to_human_review_on_persistent_hallucination`.

## RAG architecture

5 synthetic manuals (bearing/vibration, motor/electrical, cooling/lubrication,
pump/safety, sensor faults -- `data/manuals/`) are chunked
(`app/rag/chunking.py`) and embedded into pgvector.

**Embedding provider is pluggable** (`EMBEDDING_PROVIDER` in `.env`):
- `local` (default) -- a dependency-free feature-hashing embedding
  (`app/rag/embeddings.py`). This exists because the sandbox this project
  was built in has no network access to huggingface.co; it's real,
  deterministic, and works offline, but it's lexical (bag-of-words with
  hashing), not a trained semantic embedding.
- `st` -- sentence-transformers (`all-MiniLM-L6-v2`), better retrieval
  quality, requires downloading the model on first run.
- `openai` -- OpenAI's `text-embedding-3-small`, requires `OPENAI_API_KEY`.

All three produce vectors of the same configured dimension, so swapping
providers doesn't require a schema change. Retrieval was verified against 6
realistic investigation queries even with the local hashing embedding and
got the correct document as the top hit on all 6 -- see the "What's actually
tested" section below.

`search_manual()` filters by `machine_type`, but always includes documents
with `machine_type IS NULL` (general troubleshooting guides) alongside
machine-specific ones -- a document scoped to a *different* machine type is
excluded, per the spec's requirement.

## ML architecture

**Anomaly detection** (`app/ml/anomaly_detection.py`) deliberately does NOT
use a pure "z-score vs. long-run baseline" approach. Early in development
that approach produced false positives on healthy machines, because the
synthetic sensor data has a realistic diurnal cycle and a short recent
window can land in a different cycle phase than the long-run average --
exactly the kind of thing that also happens on real factory floors (night
shift vs. day shift current draw). The primary signal is instead physically
grounded: a sustained excursion outside the sensor's published normal range,
or a sustained monotonic drift trending toward that boundary. Isolation
Forest is used as a secondary severity/ranking signal, not the sole gate.

**Root-cause classification** (`app/ml/root_cause_classifier.py`) is an
XGBoost multi-class classifier trained on synthetic replays of each of the 8
failure signatures across varied sensor loadouts. It is explicitly *evidence
for the LLM to weigh*, not an oracle -- the reasoner sees its probabilities
alongside sensor/maintenance/manual/historical evidence and is instructed
not to treat any single source as ground truth.

**Why not let the LLM calculate anomaly scores or probabilities?** Because
they're computable exactly and cheaply with real algorithms, and an LLM
asked to eyeball "is 5.7mm/s anomalous for a 1.5-3.2mm/s sensor" will be
less consistent and auditable than IsolationForest.decision_function().

## Evaluation methodology

`evaluation/evaluators/run_eval.py` generates a held-out set of synthetic
incidents (8 per failure type x 8 types = 64) with known ground truth,
using a different random-seed range than the classifier's training data so
there's no train/test leakage. It runs the full deterministic pipeline
(anomaly detection -> feature extraction -> classification -> confidence
scoring) against each one and computes metrics from the actual results --
nothing here is hand-picked.

**Latest run:**

| Metric | Value |
|---|---|
| Root-cause accuracy | 73.4% (vs. 12.5% random-guess baseline across 8 classes) |
| Anomaly detection recall | 100% (every synthetic incident had a real injected fault; all were flagged) |
| Confidence calibration | Correct predictions average 0.748 confidence vs. 0.665 for incorrect ones |
| Classifier train/test accuracy | 78.3% |

73% is not a suspiciously perfect number -- it reflects genuine, physically
reasonable confusion (e.g. bearing_degradation vs. lubrication_failure, both
of which manifest as vibration+temperature signatures). See "Known
limitations" below and `evaluation/reports/latest_eval.json` for the full
per-incident breakdown.

**A bug the harness itself caught**: the first version of the eval generator
indexed sensor-loadout selection by the same counter as failure-type
selection. Since 4 (loadout count) evenly divides 8 (failure-type count),
this silently locked every instance of 2 of the 8 failure types onto the one
sensor loadout that happened to be missing their signature sensor, tanking
those two classes to 0% for a reason that had nothing to do with the
classifier. Fixed by mirroring the training generator's per-class loadout
indexing.

## Failure handling

- `/api/incidents/{id}/investigate` returns **503**, not a fabricated
  result, if no LLM API key is configured (`app/api/investigations.py`).
- A malformed UUID in a path parameter (e.g. `/api/machines/not-a-uuid`)
  returns a clean **404** rather than an unhandled 500 -- and, critically,
  the failed lookup no longer poisons the SQLAlchemy session for the rest
  of the request (`app/core/db_helpers.py::safe_get`, regression-tested in
  `tests/test_api.py`).
- Empty anomaly-detection results, empty RAG search results, and machines
  with no historical failures all return empty lists/structures rather
  than raising.

## Installation

### Local development (no Docker)

```bash
# 1. Postgres + pgvector (see docker-compose.yml for the exact image/config,
#    or install pgvector locally: https://github.com/pgvector/pgvector)
createdb factorymind
psql factorymind -c "CREATE EXTENSION vector;"

# 2. Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # edit DATABASE_URL / API keys as needed
python -m app.database.seed     # generates 10 machines, 4 weeks of sensor data
python -m app.rag.ingest        # chunks + embeds the manuals into pgvector
uvicorn app.main:app --reload   # http://localhost:8000

# 3. Frontend (separate terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173, proxies /api to :8000
```

### Docker

```bash
cp .env.example .env   # edit as needed
docker compose up --build
# frontend: http://localhost:5173
# backend:  http://localhost:8000
```

> **Note on this repo's build process:** the Docker configuration was written
> and its logic verified (the `docker-compose.yml` was YAML-validated, and a
> real path-resolution bug in the RAG ingestion step -- `parents[N]`
> traversal that only breaks once `backend/`'s contents are copied one level
> deeper inside the container -- was caught by simulating both path depths
> and fixed with an explicit `FACTORYMIND_DATA_DIR` override) but a Docker
> daemon was not available in the sandbox this was built in, so `docker
> compose up` itself has not been run end-to-end. Please run it and file an
> issue if anything doesn't come up cleanly.

### Environment variables (`.env.example`)

```
DATABASE_URL=postgresql+psycopg://factorymind:factorymind@localhost:5432/factorymind
LLM_PROVIDER=anthropic          # or "openai"
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
EMBEDDING_PROVIDER=local        # or "st" (sentence-transformers) or "openai"
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DIM=384
```

Running an actual investigation (`POST /api/incidents/{id}/investigate`)
requires `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to be set, matching
`LLM_PROVIDER`. Without one, the endpoint returns 503 with a clear message
rather than a fabricated report.

## Demo walkthrough

1. `python -m app.database.seed` creates 10 machines (`M-101`..`M-110`),
   4 weeks of 15-minute sensor readings, and randomly assigns ~60% of
   machines an active incident from one of 8 failure signatures (bearing
   degradation, motor overheating, pump blockage, electrical fault, sensor
   malfunction, lubrication failure, excessive vibration, cooling system
   failure). All labels are stored in `Incident.actual_root_cause`, which
   the agent never sees at inference time.
2. Open the dashboard -- KPI cards show real counts from the seeded data.
3. Click into a `DOWN` machine's incident, e.g. M-101's bearing-degradation
   incident, and hit "Run Investigation."
4. The LangGraph workflow gathers evidence, an LLM (if configured) proposes
   a root cause, the deterministic verifier checks it, and the panel shows
   supporting/contradictory evidence, system confidence, and categorized
   recommended actions -- or a "Human inspection required" message if
   evidence was insufficient or verification failed after retries.

## API documentation

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/machines` | list machines |
| GET | `/api/machines/{id}` | machine detail |
| GET | `/api/machines/{id}/sensors?hours=48` | sensor time series |
| GET | `/api/incidents` | list incidents (optional `status_filter`) |
| GET | `/api/incidents/{id}` | incident detail |
| POST | `/api/incidents/{id}/investigate` | run the LangGraph investigation |
| GET | `/api/investigations/{id}` | investigation result |
| GET | `/api/investigations/{id}/evidence` | cited evidence for an investigation |
| GET | `/api/investigations/{id}/trace` | agent/tool execution trace |
| GET | `/api/analytics/factory` | fleet-wide KPI counts |
| POST | `/api/rag/search` | `{query, machine_type?}` -> manual search results |

Interactive docs at `http://localhost:8000/docs` (FastAPI's built-in Swagger UI).

## What's actually tested (and how)

Everything in this repo was tested against a **real running Postgres 16 +
pgvector instance** in the build sandbox -- not sqlite, not mocks -- because
UUID and pgvector column types don't behave identically on sqlite, and an
earlier version of this README's claims would have been wrong if it had
been.

- **34/34 pytest tests pass** (`backend/tests/`): anomaly detection
  (including a regression test for the false-positive bug described above),
  confidence scoring, the verification agent (5 adversarial cases:
  hallucinated evidence ids, overconfident-thin-evidence, hallucinated
  root-cause category, evidence cited as both supporting and contradictory,
  and the "insufficient_evidence" escape hatch), all 8 agent tools against
  real seeded data, the full LangGraph workflow with a stub LLM (both the
  happy path and the human-review escalation path), and the FastAPI routes
  including the UUID/session-poisoning regression.
- **RAG retrieval** was checked against 6 realistic queries and got the
  correct document as the top hit on all 6, with machine-type scoping
  verified.
- **The anomaly detector** was swept across all 10 seeded machines (5 with
  real injected incidents, 5 healthy) and scored 10/10 correct with zero
  false positives -- after an earlier version that used naive z-scores was
  caught producing false positives on healthy machines and fixed.
- **The root-cause classifier** correctly predicts the true cause at
  95-98% probability on the real seeded incidents, and 73.4% top-1 accuracy
  across the 64-incident held-out evaluation set.
- **The frontend** builds cleanly with `tsc -b && vite build` (zero
  TypeScript errors) and was run against the live backend through Vite's
  dev proxy.
- **Not tested**: the real LLM-backed reasoning node
  (`app/agents/reasoning.py`) end-to-end, since no Anthropic/OpenAI API key
  was available in the build sandbox -- the graph topology, evidence
  assembly, and verification gate around it are fully tested via a stub
  reasoning function; `docker compose up` itself (see the Docker note
  above); and no browser-based/Vitest frontend tests were written (the
  build-compile check plus manual proxy testing was the verification used
  here).

## Deploying to Streamlit Community Cloud

The `streamlit_app/` directory is a full replacement for the React frontend
that calls the backend's Python services directly (no separate FastAPI
process needed) -- this is the easiest path to free hosting since Streamlit
Community Cloud runs a single Python app.

1. **Get a hosted Postgres with pgvector.** [Neon](https://neon.tech) and
   [Supabase](https://supabase.com) both have free tiers with pgvector
   available. Create a database, then run:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   Copy the connection string (make sure it includes `?sslmode=require` and
   uses the `postgresql+psycopg://` scheme, not bare `postgresql://`).

2. **Push this repo to GitHub** (with `.streamlit/secrets.toml` excluded --
   it's gitignored already).

3. **Create the app on [share.streamlit.io](https://share.streamlit.io)**,
   pointing at `streamlit_app/app.py` as the main file. Streamlit Cloud
   reads `requirements.txt` from the repo root, which is already set up here.

4. **Add secrets** in the app's dashboard under Settings -> Secrets, using
   `.streamlit/secrets.toml.example` as the template -- paste your Neon/
   Supabase connection string as `DATABASE_URL` and your `ANTHROPIC_API_KEY`
   or `OPENAI_API_KEY`.

5. **Load the demo data.** Once the app is live, open the **Admin** page and
   click **Load Demo Factory** -- this seeds the hosted database and ingests
   the manuals into pgvector. You only need to do this once (or again if you
   want to reset the data).

### What was actually verified for this path

Everything above was tested in the build sandbox against a real local
Postgres+pgvector instance using Streamlit's own `AppTest` framework (headless
script execution, not just an eyeballed read of the code): all 5 pages
render with zero exceptions, the "Load Demo Factory" button seeds and ingests
data end-to-end, "Run Investigation" fails with a clean in-app error (not a
crash) when no LLM key is configured, and "Run Evaluation" produces real
computed metrics inline. **Not verified**: an actual deployment to Streamlit
Community Cloud itself, or a real hosted Neon/Supabase connection (no
external network access to those services from the build sandbox) -- the
`DATABASE_URL` handling is the same SQLAlchemy/psycopg connection string
logic already exercised locally, but a first-time connection to a new hosted
instance can surface things a local Postgres won't (cold-start latency,
connection limits on free tiers, SSL negotiation quirks). Budget a few
minutes for troubleshooting on first deploy.



- The local hashing-based embedding is lexical, not semantic -- it will
  miss a manual passage that's relevant but uses different vocabulary than
  the query. Switch `EMBEDDING_PROVIDER` to `st` or `openai` for real
  semantic retrieval if you have network access / an API key.
- The root-cause classifier confuses failure types that share a sensor
  signature (bearing_degradation vs. lubrication_failure; both
  vibration+temperature). This is realistic, not a bug -- it's exactly the
  kind of ambiguity the LLM reasoner is meant to resolve using additional
  evidence (maintenance history, manual guidance) that the classifier alone
  doesn't see.
- `search_similar_failures` uses simple keyword overlap rather than
  embedding search; it's dependency-free and fast but less semantically
  aware than `search_manual`.
- The synthetic training/eval data is generated from the same 8
  hand-authored failure signatures used to seed the demo database. A
  production system would need real historical failure data to validate
  against.
- No authentication/authorization layer -- this is a local
  demo/portfolio build, not hardened for multi-tenant production use.

## Future improvements

- Real LLM-backed end-to-end evaluation (currently only the deterministic
  pipeline is measured; hallucination rate and evidence-citation accuracy
  at the reasoning layer specifically would need a configured API key to run).
- Cost/token tracking on `AgentRun` (columns exist in the schema --
  `prompt_tokens`, `completion_tokens` -- but aren't populated by the stub
  reasoning path used in this build's tests; wiring them up requires the
  real LLM client's usage metadata).
- Redundant-sensor cross-validation for the sensor_malfunction failure type.
- Vitest component tests and a Playwright/E2E pass on the frontend.
