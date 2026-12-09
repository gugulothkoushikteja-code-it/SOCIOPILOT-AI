"""Shared state schema passed between all agent nodes."""

from typing import List, TypedDict


class AgentState(TypedDict, total=False):
    goal: str
    plan: List[str]
    research: str
    strategy: str
    draft: str
    feedback: str
    approved: bool
    revisions: int
