"""Retrieval with a relevance threshold followed by context-grounded answer generation."""

import time
from typing import Dict, List

from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from . import config, supabase_store
from .ingest import get_embeddings, get_vectorstore

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "Answer ONLY using the context below. If the context does not contain the "
     "answer, reply exactly: \"I don't know based on the provided documents.\" "
     "Do not use outside knowledge. Cite sources as [source:page].\n\n"
     "Context:\n{context}"),
    ("human", "{question}"),
])


class RAGPipeline:
    def __init__(self, persist_dir=None, top_k=None, threshold=None):
        self.use_supabase = config.VECTOR_BACKEND == "supabase"
        self.store = None if self.use_supabase else get_vectorstore(persist_dir)
        self.embeddings = get_embeddings() if self.use_supabase else None
        self.top_k = top_k or config.TOP_K
        self.threshold = config.SCORE_THRESHOLD if threshold is None else threshold
        self.llm = ChatOllama(
            model=config.LLM_MODEL, base_url=config.OLLAMA_BASE_URL, temperature=0.0
        )

    def retrieve(self, question: str):
        if self.use_supabase:
            vector = self.embeddings.embed_query(question)
            return supabase_store.search(vector, self.top_k, self.threshold)
        results = self.store.similarity_search_with_relevance_scores(
            question, k=self.top_k
        )
        return [(d, s) for d, s in results if s >= self.threshold]

    def answer(self, question: str) -> Dict:
        t0 = time.perf_counter()
        hits = self.retrieve(question)
        t_retrieve = time.perf_counter() - t0

        if not hits:
            return {
                "answer": "I don't know based on the provided documents.",
                "sources": [],
                "latency": {"retrieval_s": round(t_retrieve, 3), "generation_s": 0.0},
            }

        context = "\n\n".join(
            f"[{d.metadata.get('source', '?')}:{d.metadata.get('page', 0)}] {d.page_content}"
            for d, _ in hits
        )
        t1 = time.perf_counter()
        resp = (PROMPT | self.llm).invoke({"context": context, "question": question})
        t_gen = time.perf_counter() - t1

        sources: List[Dict] = [
            {"source": d.metadata.get("source"), "page": d.metadata.get("page"),
             "score": round(s, 3)} for d, s in hits
        ]
        return {
            "answer": resp.content,
            "sources": sources,
            "latency": {"retrieval_s": round(t_retrieve, 3),
                        "generation_s": round(t_gen, 3)},
        }
