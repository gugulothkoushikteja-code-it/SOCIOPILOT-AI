"""Loads documents, splits them into chunks, embeds them and stores them in ChromaDB."""

import argparse
import shutil
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from . import config, supabase_store


def get_embeddings() -> OllamaEmbeddings:
    return OllamaEmbeddings(model=config.EMBED_MODEL, base_url=config.OLLAMA_BASE_URL)


def get_vectorstore(persist_dir: str = None) -> Chroma:
    return Chroma(
        collection_name="docs",
        embedding_function=get_embeddings(),
        persist_directory=persist_dir or config.CHROMA_DIR,
        collection_metadata={"hnsw:space": "cosine"},
    )


def load_documents(data_dir: str):
    docs = []
    for path in sorted(Path(data_dir).rglob("*")):
        if path.suffix.lower() == ".pdf":
            docs.extend(PyPDFLoader(str(path)).load())
        elif path.suffix.lower() in {".txt", ".md"}:
            docs.extend(TextLoader(str(path), encoding="utf-8").load())
    return docs


def chunk_documents(docs, chunk_size: int, overlap: int):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=overlap, add_start_index=True
    )
    return splitter.split_documents(docs)


def ingest(data_dir=None, chunk_size=None, overlap=None, persist_dir=None, reset=False):
    data_dir = data_dir or config.DATA_DIR
    chunk_size = chunk_size or config.CHUNK_SIZE
    overlap = config.CHUNK_OVERLAP if overlap is None else overlap
    persist_dir = persist_dir or config.CHROMA_DIR

    use_supabase = config.VECTOR_BACKEND == "supabase"
    if reset:
        if use_supabase:
            supabase_store.clear()
        elif Path(persist_dir).exists():
            shutil.rmtree(persist_dir)

    docs = load_documents(data_dir)
    if not docs:
        raise SystemExit(f"No .pdf/.txt/.md files found in '{data_dir}'.")
    chunks = chunk_documents(docs, chunk_size, overlap)
    if use_supabase:
        vectors = get_embeddings().embed_documents([c.page_content for c in chunks])
        added = supabase_store.insert_chunks(chunks, vectors)
        print(f"Supabase: {added} new chunks stored, {len(chunks) - added} duplicates skipped.")
    else:
        get_vectorstore(persist_dir).add_documents(chunks)
    print(f"Ingested {len(docs)} pages/docs -> {len(chunks)} chunks "
          f"(size={chunk_size}, overlap={overlap}).")
    return len(chunks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--chunk-size", type=int, default=None)
    ap.add_argument("--overlap", type=int, default=None)
    ap.add_argument("--reset", action="store_true", help="wipe the index first")
    a = ap.parse_args()
    ingest(a.data_dir, a.chunk_size, a.overlap, reset=a.reset)
