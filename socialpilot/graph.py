"""LangGraph state graph wiring the agents together, including the revision cycle."""

from langgraph.graph import END, START, StateGraph

from .agents import generator, human_review, planner, researcher, strategist
from .config import MAX_REVISIONS
from .state import AgentState


def route_after_review(state: AgentState) -> str:
    if state.get("approved") or state.get("revisions", 0) >= MAX_REVISIONS:
        return END
    return "strategist"


def build_graph(checkpointer):
    g = StateGraph(AgentState)
    g.add_node("planner", planner)
    g.add_node("researcher", researcher)
    g.add_node("strategist", strategist)
    g.add_node("generator", generator)
    g.add_node("human_review", human_review)

    g.add_edge(START, "planner")
    g.add_edge("planner", "researcher")
    g.add_edge("researcher", "strategist")
    g.add_edge("strategist", "generator")
    g.add_edge("generator", "human_review")
    g.add_conditional_edges("human_review", route_after_review,
                            {"strategist": "strategist", END: END})
    return g.compile(checkpointer=checkpointer)
