"""FastAPI service exposing the RAG pipeline and the browser UI."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .pipeline import RAGPipeline

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="Context-Aware RAG Engine")
_pipeline = None


def get_pipeline() -> RAGPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RAGPipeline()
    return _pipeline


class Query(BaseModel):
    question: str = Field(min_length=3)
    top_k: int | None = None


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/query")
def query(q: Query):
    try:
        p = get_pipeline()
        if q.top_k:
            p.top_k = q.top_k
        return p.answer(q.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
