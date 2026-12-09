"""Environment-driven settings for the model, database and revision limit."""

import os
from dotenv import load_dotenv

load_dotenv()

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
DB_URI = os.getenv(
    "DB_URI",
    "postgresql://postgres:postgres@localhost:5432/socialpilot?sslmode=disable",
)
MAX_REVISIONS = int(os.getenv("MAX_REVISIONS", "3"))
