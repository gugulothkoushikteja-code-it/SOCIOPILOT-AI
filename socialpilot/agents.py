"""Agent nodes: planner, researcher, strategist, generator and the human review checkpoint."""

from typing import List

from langchain_core.prompts import ChatPromptTemplate
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from .llm import get_llm
from .state import AgentState


class Plan(BaseModel):
    steps: List[str] = Field(description="3-5 short, ordered sub-tasks")


def planner(state: AgentState) -> AgentState:
    llm = get_llm(0.2).with_structured_output(Plan)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You break high-level goals into 3-5 concrete sequential steps."),
        ("human", "Goal: {goal}"),
    ])
    plan = (prompt | llm).invoke({"goal": state["goal"]})
    return {"plan": plan.steps, "revisions": 0, "approved": False, "feedback": ""}


def researcher(state: AgentState) -> AgentState:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a research analyst. Produce concise bullet-point notes "
                   "(audience, trends, angles, pitfalls) relevant to the plan."),
        ("human", "Goal: {goal}\nPlan:\n{plan}"),
    ])
    out = (prompt | get_llm(0.3)).invoke(
        {"goal": state["goal"], "plan": "\n".join(f"- {s}" for s in state["plan"])}
    )
    return {"research": out.content}


def strategist(state: AgentState) -> AgentState:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a strategist. Turn research into a clear execution strategy "
                   "(tone, channels, structure, key messages). If reviewer feedback "
                   "exists, revise the previous strategy to address it."),
        ("human", "Goal: {goal}\nResearch:\n{research}\n"
                  "Previous strategy:\n{strategy}\nReviewer feedback:\n{feedback}"),
    ])
    out = (prompt | get_llm(0.4)).invoke({
        "goal": state["goal"],
        "research": state.get("research", ""),
        "strategy": state.get("strategy", "(none)"),
        "feedback": state.get("feedback") or "(none)",
    })
    return {"strategy": out.content}


def generator(state: AgentState) -> AgentState:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a content generator. Produce the final deliverable "
                   "following the strategy exactly."),
        ("human", "Goal: {goal}\nStrategy:\n{strategy}"),
    ])
    out = (prompt | get_llm(0.7)).invoke(
        {"goal": state["goal"], "strategy": state["strategy"]}
    )
    return {"draft": out.content}


def human_review(state: AgentState) -> AgentState:
    decision = interrupt({
        "draft": state["draft"],
        "revisions": state.get("revisions", 0),
    })
    if decision.get("approved"):
        return {"approved": True}
    return {
        "approved": False,
        "feedback": decision.get("feedback", ""),
        "revisions": state.get("revisions", 0) + 1,
    }
