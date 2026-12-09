"""Command-line shortcut for asking one question against the ingested index."""

import json
import sys

from rag_engine.pipeline import RAGPipeline

if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or input("Question: ")
    print(json.dumps(RAGPipeline().answer(q), indent=2))
