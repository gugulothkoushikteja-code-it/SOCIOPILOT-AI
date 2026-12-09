"""Sweeps chunk size and top-k, recording latency and memory to a CSV file."""

import argparse
import csv
import itertools
import os
import statistics

import psutil

from . import config
from .ingest import ingest
from .pipeline import RAGPipeline


def rss_mb() -> float:
    return psutil.Process(os.getpid()).memory_info().rss / 1e6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", required=True)
    ap.add_argument("--chunk-sizes", type=int, nargs="+", default=[400, 800, 1200])
    ap.add_argument("--top-ks", type=int, nargs="+", default=[2, 4, 6])
    ap.add_argument("--out", default="benchmark_results.csv")
    a = ap.parse_args()

    questions = [q.strip() for q in open(a.questions, encoding="utf-8") if q.strip()]
    rows = []
    for cs in a.chunk_sizes:
        persist = f"chroma_bench_{cs}"
        n_chunks = ingest(chunk_size=cs, overlap=cs // 7, persist_dir=persist, reset=True)
        for k in a.top_ks:
            pipe = RAGPipeline(persist_dir=persist, top_k=k)
            ret, gen = [], []
            for q in questions:
                r = pipe.answer(q)
                ret.append(r["latency"]["retrieval_s"])
                gen.append(r["latency"]["generation_s"])
            row = {
                "chunk_size": cs, "top_k": k, "chunks": n_chunks,
                "avg_retrieval_s": round(statistics.mean(ret), 3),
                "avg_generation_s": round(statistics.mean(gen), 3),
                "rss_mb": round(rss_mb(), 1),
            }
            print(row)
            rows.append(row)

    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {a.out}")


if __name__ == "__main__":
    main()
