# SocialPilot AI

A multi-agent planning and execution system built with LangGraph. You give it a high-level goal, a chain of specialised agents turns it into a plan, research notes, a strategy and a finished draft, and then it pauses so a human can approve the draft or send it back with feedback. All inference runs locally through Ollama, and every step is checkpointed in PostgreSQL.

## Architecture

![Architecture](docs/architecture.png)

| Node | What it does |
|---|---|
| `planner` | Splits the goal into 3 to 5 ordered steps, returned as a validated Pydantic object |
| `researcher` | Writes research notes (audience, trends, angles, pitfalls) for the plan |
| `strategist` | Produces an execution strategy; on later passes it revises the previous strategy using the reviewer's feedback |
| `generator` | Writes the final deliverable from the strategy |
| `human_review` | Pauses the graph with LangGraph `interrupt()` until a person approves or requests changes |

After a rejection the graph loops back to `strategist`, so feedback flows through strategy and generation again. The loop ends when the draft is approved or `MAX_REVISIONS` is reached.

## Web interface

The screenshots below are the real `static/index.html` rendered in a browser. The API responses in them are sample data, so your output will differ depending on your model and goal.

**Draft waiting for review.** Plan, strategy and draft appear, with approve and request-changes controls.

![Review screen](docs/ui-2-review.png)

**After approval.** The status badge switches to Approved and the review panel disappears.

![Approved screen](docs/ui-3-approved.png)

## Project structure

```
socialpilot-ai/
├── main.py                 terminal interface (run, review, resume)
├── socialpilot/
│   ├── agents.py           the five agent nodes
│   ├── graph.py            graph wiring and revision routing
│   ├── state.py            shared state schema
│   ├── llm.py              Ollama chat model factory
│   ├── config.py           environment settings
│   └── web.py              FastAPI server for the browser UI
├── static/index.html       browser UI
├── docker-compose.yml      PostgreSQL 16
├── requirements.txt
└── .env.example
```

## Requirements

- Python 3.10 or newer
- Docker (for PostgreSQL) or any reachable PostgreSQL 14+ instance
- [Ollama](https://ollama.com) with a model that supports structured output, such as `llama3.1:8b`. Very small models may fail to return the plan in the expected format.

## Setup

```bash
git clone https://github.com/gugulothkoushikteja-code-it/socialpilot-ai.git
cd socialpilot-ai

docker compose up -d
ollama pull llama3.1:8b

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

## Run

**Browser UI**

```bash
uvicorn socialpilot.web:app --port 8000
```

Open http://localhost:8000, enter a goal and click Run agents. A run can take several minutes on a local model because the page waits for the whole agent chain to finish before showing results.

**Terminal**

```bash
python main.py "Create a one-week Instagram campaign for a college coding club"
python main.py --thread-id <id>
```

The terminal prints the draft, asks `Approve? [y/N]`, and asks for feedback if you answer no. The `--thread-id` form continues a run that was saved in PostgreSQL.

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/runs` | Body `{"goal": "..."}`. Runs the agents until the review pause and returns the run |
| `GET` | `/api/runs/{thread_id}` | Returns the saved state of a run |
| `POST` | `/api/runs/{thread_id}/review` | Body `{"approved": true}` or `{"approved": false, "feedback": "..."}` |

A run object contains `thread_id`, `status` (`awaiting_review` or `complete`), `goal`, `plan`, `strategy`, `draft`, `revisions` and `approved`.

## Configuration

Set these in `.env`.

| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_MODEL` | `llama3.1:8b` | Model used by all agents |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address |
| `DB_URI` | `postgresql://postgres:postgres@localhost:5432/socialpilot?sslmode=disable` | PostgreSQL connection string |
| `MAX_REVISIONS` | `3` | Rejections allowed before the run ends with the latest draft |

## Behaviour and limitations

- The researcher uses only the model's own knowledge. It does not browse the web or call external tools.
- Human feedback is the only external input that changes the trajectory of a run.
- Requests to the web API are synchronous, so long runs keep the HTTP request open.
- The web server has no authentication and is intended for local use.
- When `MAX_REVISIONS` is reached the run finishes with the last draft even though it was never approved. The UI shows this as Finished instead of Approved.

## Tech stack

Python, LangGraph, LangChain, Ollama, PostgreSQL (`langgraph-checkpoint-postgres`), FastAPI, Docker
