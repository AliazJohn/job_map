# Implementation Plan

## Goal Description
Replace the Neo4j graph layer with an in‑process **NetworkX** graph while integrating **gpt-4o-mini** as the LLM for skill extraction. The system will continue to ingest JDs and Resumes, map skills to ESCO, and perform weighted graph traversal using NetworkX APIs. The API key for the LLM will be read from the environment (`OPENAI_API_KEY`).

## User Review Required
[!IMPORTANT]
- Confirm that storing the entire ESCO Knowledge Graph in memory (NetworkX) is acceptable for the expected data volume (IT roles, ~10‑20k ESCO skills). 
- Approve the environment variable name for the LLM API key (default `OPENAI_API_KEY`).
- Approve the addition of a new configuration key `graph_backend: "networkx"` in `settings.yaml`.

## Open Questions
- Do you need a persistence mechanism for the NetworkX graph beyond a pickle file (e.g., auto‑reload on startup)?
- Should we expose an admin endpoint to recompute edge weights or reload the graph without restarting the service?

## Proposed Changes
---
### Core / Configuration
- **app/config/settings.yaml** – add `graph_backend: "networkx"` and `llm_model: "gpt-4o-mini"`.
- **app/core/config.py** – extend `Settings` dataclass to read the new keys and expose `OPENAI_API_KEY` via `os.getenv`.

### Graph Layer
- **services/scoring/graph_interface.py** – define `IGraphProvider` protocol (if not already present).
- **services/scoring/networkx_provider.py** – new implementation using NetworkX `DiGraph`.
  - Load ESCO CSVs via `graph/loader.py` into a NetworkX graph.
  - Serialize to `data/esco_graph.gpickle` after initial load; deserialize on app start.
  - Implement methods: `add_node`, `add_edge`, `shortest_path_length`, `weighted_path`.
- **services/scoring/neo4j_provider.py** – keep existing implementation but make it optional (selected via config).

### LLM Integration
- **services/ingestion/llm_extractor.py** – switch to OpenAI client targeting `gpt-4o-mini`.
  - Read API key from `os.getenv('OPENAI_API_KEY')`.
  - Provide a thin wrapper `LLMClient` with method `extract_skills(text) -> List[SkillExtraction]`.
- Add dependency `openai>=1.0` to `requirements.txt`.

### Ingestion Pipeline Adjustments
- **services/ingestion/graph_writer.py** – use the injected `IGraphProvider` to add `HAS_SKILL` edges between JD/Resume nodes (represented as NetworkX nodes) and ESCO skill nodes.
- Persist JD and Resume nodes in NetworkX with attributes (`type: "job"|"resume"`, `entity_id`).

### Scoring Engine Adjustments
- **services/scoring/matcher.py** – replace Neo4j Cypher queries with NetworkX shortest‑path calls (`nx.single_source_dijkstra_path_length`).
  - When edge weights are all `1`, fallback to BFS for performance (`nx.single_source_shortest_path_length`).
- Update similarity conversion to work with distances returned by NetworkX.

### Persistence Layer Adjustments
- **db/models/** – no changes; relational tables still hold meta‑data.
- **graph/loader.py** – add a function `load_into_networkx(csv_dir) -> nx.DiGraph`.

### Tests & CI
- Add unit tests for `NetworkXProvider` (graph creation, edge weight handling, shortest‑path correctness).
- Mock OpenAI calls using `responses` library for deterministic tests.

### Documentation
- Update `docs/architecture.md` to reflect the NetworkX component.
- Add usage note about required environment variable.

## Verification Plan
### Automated Tests
- Run all existing unit tests plus new tests for NetworkX provider (expected > 90% coverage).
- Execute a full ingestion‑scoring pipeline on a small fixture (1 JD, 2 resumes) and assert that scores are generated.

### Manual Verification
- Start the FastAPI server locally, POST a JD and a zip of resumes, then call the scoring endpoint.
- Verify that the `/health` endpoint reports the graph backend as "networkx".
- Inspect the generated `data/esco_graph.gpickle` file to ensure it contains the expected nodes/edges.

---
