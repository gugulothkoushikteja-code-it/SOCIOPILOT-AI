# Context-Aware RAG and Semantic Retrieval Engine

A locally hosted Retrieval-Augmented Generation pipeline. Documents are split into chunks, embedded with an Ollama embedding model and stored either in ChromaDB (default) or in Supabase with pgvector. A question retrieves the most similar chunks, weak matches are filtered out by a relevance threshold, and a local LLM answers using only the retrieved context, with sources returned alongside the answer.

**Live demo:** https://gugulothkoushikteja-code-it.github.io/context-aware-rag/

The hosted page runs in demo mode: it shows sample output and a banner says so, because the real backend needs Ollama running on your own machine. Run the project locally (see Setup) and the same page talks to the real backend.


## Architecture

![Architecture](docs/architecture.png)

Measures that keep answers grounded:

- A relevance threshold (`SCORE_THRESHOLD`) discards weak chunks before they reach the model.
- If no chunk passes the threshold, the pipeline answers "I don't know based on the provided documents." without calling the LLM.
- The prompt tells the model to use only the supplied context, and the LLM runs at temperature 0.
- Every answer returns the source file, page and relevance score of the chunks used.

## Web interface

The screenshots below are the real page captured in demo mode, so the answers and scores come from a small built-in sample. With the backend running, they come from your own documents and local model.

**Answer with sources.** Each retrieved chunk is listed with its relevance score, and the timings are shown under the answer.

![Answer screen](docs/ui-1-answer.png)

**Question outside the documents.** Nothing passes the threshold, so the engine declines to answer.

![No answer screen](docs/ui-2-no-answer.png)

## Project structure

```
context-aware-rag/
├── rag_engine/
│   ├── ingest.py           load, chunk, embed, store
│   ├── pipeline.py         retrieval, threshold filter, answer generation
│   ├── supabase_store.py   pgvector inserts and similarity search on Supabase
│   ├── api.py              FastAPI service and UI route
│   ├── benchmark.py        chunk size and top-k sweep
│   └── config.py           environment settings
├── supabase/
│   ├── schema.sql          pgvector table, indexes, search function, access rules
│   ├── local_setup.sql     roles Supabase provides, for plain local PostgreSQL
│   └── reset.sql           drops what schema.sql created
├── static/index.html       browser UI
├── docker-compose.yml      local PostgreSQL with pgvector and the schema preloaded
├── ask.py                  one-off question from the terminal
├── data/                   put your documents here
├── requirements.txt
└── .env.example
```

## Requirements

- Python 3.10 or newer
- [Ollama](https://ollama.com) running locally

## Setup

```bash
git clone https://github.com/gugulothkoushikteja-code-it/context-aware-rag.git
cd context-aware-rag

ollama pull llama3.1:8b
ollama pull nomic-embed-text

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

## Vector storage: Supabase pgvector

By default vectors go to a local ChromaDB folder. To store them in Supabase instead:

1. Open your project dashboard at https://supabase.com/dashboard/project/cufoitnwjmeeviylhatv. The project API address is `https://cufoitnwjmeeviylhatv.supabase.co`.
2. Open SQL Editor (https://supabase.com/dashboard/project/cufoitnwjmeeviylhatv/sql/new), paste the contents of `supabase/schema.sql` and click Run. It enables the `vector` extension, creates the `documents` table with an HNSW cosine index, and adds the `match_documents` search function. The script can be run again safely.
3. Click Connect and copy the Session pooler connection string (port 5432).
4. Set these in `.env`, then rebuild the index:

```
VECTOR_BACKEND=supabase
SUPABASE_DB_URL=postgresql://postgres.cufoitnwjmeeviylhatv:<your-database-password>@<pooler-host>:5432/postgres?sslmode=require
```

```bash
python -m rag_engine.ingest --reset
```

How it behaves:

- Each chunk is stored once. A hash of the source and text is unique, so re-running ingestion skips duplicates and reports how many were new.
- Search calls `match_documents`, which returns cosine relevance scores and applies the same `TOP_K` and `SCORE_THRESHOLD` settings.
- The `embedding` column is `vector(768)`, which matches `nomic-embed-text`. A model with a different output size needs `vector(768)` changed in `supabase/schema.sql` and `EMBED_DIM` changed in `rag_engine/config.py`. Wrong sizes are rejected with a clear error.
- Embeddings and answers still come from your local Ollama, so only storage and search move to Supabase.
- `--reset` clears the `documents` table.

**Security.** The table has row level security enabled with no public policies, and access to the table and to `match_documents` is revoked from `anon` and `authenticated`. Only the server connection can use them. Keep the connection string out of the browser and out of git.

**Project URL and publishable key.** `.env.example` also lists `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` for this project. They identify the project's public REST API. The Python backend does not use them, because it connects directly through `SUPABASE_DB_URL`. A publishable key is designed to be visible in client code and is not a password, and it can do nothing here: row level security is on and `anon` has no privileges on these tables. Never commit the database password, a `service_role` key or a secret key (`sb_secret_...`). The database password lives only in your local `.env`, which is git-ignored. If you lose track of it, reset it under Project Settings, then Database.

**Local alternative.** `docker compose up -d` starts PostgreSQL with pgvector and the schema preloaded on port 5433. Use `SUPABASE_DB_URL=postgresql://postgres:postgres@localhost:5433/rag?sslmode=disable`. The preload only runs when the volume is first created, so run `docker compose down -v` after changing the SQL.

**Verification.** The SQL and the Python code were tested against PostgreSQL 16 with pgvector 0.6 on a fresh database: scripts applied twice without errors, ranking, threshold and metadata filtering checked, duplicate inserts skipped, and access from `anon` and `authenticated` denied. They were not run against a live Supabase project, and the benchmark script still measures the ChromaDB backend.

## Usage

**1. Add documents.** Copy `.pdf`, `.txt` or `.md` files into `data/`. Only the text of PDFs is read.

**2. Build the index.**

```bash
python -m rag_engine.ingest --reset
```

`--reset` deletes the existing index first. Without it, re-running ingestion adds the same chunks again, so use `--reset` whenever the documents or chunk settings change. Optional flags: `--chunk-size`, `--overlap`, `--data-dir`.

**3. Ask questions.**

```bash
python ask.py "What does the document say about X?"
```

or start the web interface and API:

```bash
uvicorn rag_engine.api:app --reload
```

Open http://localhost:8000 for the UI. The same service accepts API calls:

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What does the document say about X?", "top_k": 4}'
```

Response:

```json
{
  "answer": "...",
  "sources": [{"source": "data/handbook.pdf", "page": 12, "score": 0.812}],
  "latency": {"retrieval_s": 0.084, "generation_s": 3.912}
}
```

`GET /health` returns `{"status": "ok"}`.

## Configuration

Set these in `.env`.

| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODEL` | `llama3.1:8b` | Ollama model used for answers |
| `EMBED_MODEL` | `nomic-embed-text` | Ollama model used for embeddings |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |
| `CHUNK_SIZE` | `800` | Characters per chunk |
| `CHUNK_OVERLAP` | `120` | Characters shared between neighbouring chunks |
| `TOP_K` | `4` | Chunks retrieved per question |
| `SCORE_THRESHOLD` | `0.30` | Minimum cosine relevance score (0 to 1) a chunk needs |
| `VECTOR_BACKEND` | `chroma` | `chroma` or `supabase` |
| `SUPABASE_DB_URL` | empty | Connection string used when the backend is `supabase` |
| `SUPABASE_URL` | project address | Public API address of the Supabase project, not used by the Python backend |
| `SUPABASE_PUBLISHABLE_KEY` | project key | Public client key of the Supabase project, not used by the Python backend |
| `CHROMA_DIR` | `chroma_db` | Where the ChromaDB index is stored |
| `DATA_DIR` | `data` | Where documents are read from |

## Experiments

```bash
python -m rag_engine.benchmark --questions questions.txt
```

`questions.txt` holds one question per line. The script rebuilds an index for every chunk size in `--chunk-sizes` (default 400, 800, 1200), runs your questions at every value in `--top-ks` (default 2, 4, 6), and writes `benchmark_results.csv` with:

| Column | Meaning |
|---|---|
| `chunk_size`, `top_k`, `chunks` | The settings used and the number of chunks created |
| `avg_retrieval_s` | Mean time to retrieve chunks |
| `avg_generation_s` | Mean time for the LLM to answer |
| `rss_mb` | Memory used by the Python process |

`rss_mb` measures the Python process only. Memory used by the Ollama server is not included. To compare quantised models, change `LLM_MODEL` to different tags (for example a `q4` and a `q8` variant) and run the benchmark once per tag. The benchmark measures speed and memory, not answer quality or hallucination rate.

## Limitations

- Text only: images inside PDFs are ignored, and scanned PDFs without a text layer produce no chunks.
- The embedding model is fixed by `EMBED_MODEL`; changing it requires re-ingesting with `--reset`.
- There is no reranking, and no conversation memory between questions.
- The API has no authentication and is intended for local use.

## Publishing the demo site

The demo page is `docs/index.html`, a copy of `static/index.html`. To host it with GitHub Pages:

1. Open the repository on GitHub, then Settings, then Pages.
2. Under Build and deployment, set Source to Deploy from a branch, choose branch `main` and folder `/docs`, and save.
3. After a minute the site is live at `https://gugulothkoushikteja-code-it.github.io/context-aware-rag/`.
4. On the repository home page, click the gear icon next to About and paste that address into Website.

After editing `static/index.html`, copy it over `docs/index.html` before committing.

## Tech stack

Python, LangChain, ChromaDB, Supabase (PostgreSQL, pgvector), Ollama, FastAPI, pypdf
