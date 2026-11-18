"""Deterministic PRD-analysis graph with bounded retry for transient failures.

Invalid PRDs are terminal validation failures; they are never retried.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy
from backend.drafting import criteria


class GraphState(TypedDict, total=False):
    prd: str
    requirements: list[str]
    status: str
    error: str


def analyze(state: GraphState) -> GraphState:
    try:
        requirements = criteria(state["prd"])
        return {"requirements": requirements, "status": "awaiting_approval", "error": ""}
    except ValueError as exc:
        return {"requirements": [], "status": "failed", "error": str(exc)}


def build_graph(checkpointer=None):
    builder = StateGraph(GraphState)
    builder.add_node("analyze_prd", analyze,
                     retry_policy=RetryPolicy(max_attempts=3, initial_interval=0.5, backoff_factor=2.0))
    builder.add_edge(START, "analyze_prd")
    builder.add_edge("analyze_prd", END)
    return builder.compile(checkpointer=checkpointer)


graph = build_graph()
