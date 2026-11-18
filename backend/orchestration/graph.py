"""Deterministic PRD-analysis graph; no generated code is executed."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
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
    builder.add_node("analyze_prd", analyze)
    builder.add_edge(START, "analyze_prd")
    builder.add_edge("analyze_prd", END)
    return builder.compile(checkpointer=checkpointer)


graph = build_graph()
