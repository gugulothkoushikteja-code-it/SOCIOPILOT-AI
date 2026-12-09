"""FastAPI server exposing the agent graph to the browser UI with PostgreSQL-backed state."""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from pydantic import BaseModel, Field

from .config import DB_URI
from .graph import build_graph

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
holder = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
        checkpointer.setup()
        holder["graph"] = build_graph(checkpointer)
        yield


app = FastAPI(title="SocialPilot AI", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class NewRun(BaseModel):
    goal: str = Field(min_length=5)


class Review(BaseModel):
    approved: bool
    feedback: str = ""


def config_for(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def view(thread_id: str) -> dict:
    snapshot = holder["graph"].get_state(config_for(thread_id))
    if not snapshot.values:
        raise HTTPException(status_code=404, detail="Unknown thread_id")
    values = snapshot.values
    return {
        "thread_id": thread_id,
        "status": "awaiting_review" if snapshot.next else "complete",
        "goal": values.get("goal"),
        "plan": values.get("plan", []),
        "research": values.get("research", ""),
        "strategy": values.get("strategy", ""),
        "draft": values.get("draft", ""),
        "revisions": values.get("revisions", 0),
        "approved": values.get("approved", False),
    }


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/runs")
def create_run(body: NewRun):
    thread_id = str(uuid.uuid4())
    holder["graph"].invoke({"goal": body.goal}, config_for(thread_id))
    return view(thread_id)


@app.get("/api/runs/{thread_id}")
def get_run(thread_id: str):
    return view(thread_id)


@app.post("/api/runs/{thread_id}/review")
def review_run(thread_id: str, body: Review):
    holder["graph"].invoke(
        Command(resume={"approved": body.approved, "feedback": body.feedback}),
        config_for(thread_id),
    )
    return view(thread_id)
