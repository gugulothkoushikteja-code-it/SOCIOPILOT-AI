"""Supabase pgvector storage: deduplicated chunk inserts and similarity search through match_documents."""

import hashlib
from typing import List, Sequence

import psycopg
from langchain_core.documents import Document
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import config

INSERT_CHUNK = """
insert into public.documents (source, chunk_index, content, metadata, content_hash, embedding)
values (%s, %s, %s, %s, %s, %s::extensions.vector)
on conflict (content_hash) do nothing
"""

SEARCH = """
select id, content, metadata, score
from public.match_documents(%s::extensions.vector, %s::integer, %s::double precision)
"""


def connect() -> psycopg.Connection:
    if not config.SUPABASE_DB_URL:
        raise RuntimeError("SUPABASE_DB_URL is not set")
    return psycopg.connect(
        config.SUPABASE_DB_URL, autocommit=True, prepare_threshold=None, row_factory=dict_row
    )


def vector_literal(vector: Sequence[float]) -> str:
    if len(vector) != config.EMBED_DIM:
        raise ValueError(
            f"Embedding has {len(vector)} dimensions but the documents table expects {config.EMBED_DIM}"
        )
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


def content_hash(source: str, text: str) -> str:
    return hashlib.sha256(f"{source}\n{text}".encode("utf-8")).hexdigest()


def insert_chunks(chunks: List[Document], vectors: List[Sequence[float]]) -> int:
    rows = []
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        source = str(chunk.metadata.get("source", "unknown"))
        rows.append((
            source,
            i,
            chunk.page_content,
            Jsonb(chunk.metadata),
            content_hash(source, chunk.page_content),
            vector_literal(vector),
        ))
    inserted = 0
    with connect() as conn, conn.cursor() as cur:
        for row in rows:
            cur.execute(INSERT_CHUNK, row)
            inserted += cur.rowcount
    return inserted


def search(query_vector: Sequence[float], top_k: int, threshold: float) -> List[tuple]:
    with connect() as conn:
        rows = conn.execute(SEARCH, (vector_literal(query_vector), top_k, threshold)).fetchall()
    return [
        (Document(page_content=r["content"], metadata=r["metadata"]), float(r["score"]))
        for r in rows
    ]


def clear() -> None:
    with connect() as conn:
        conn.execute("delete from public.documents")
