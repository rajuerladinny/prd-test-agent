"""First LangGraph workflow: deterministic PRD parsing, with a human approval boundary.

No generated code is executed, no GitHub writes occur, and no LLM is called.
"""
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


def build_graph():
    builder = StateGraph(GraphState)
    builder.add_node("analyze_prd", analyze)
    builder.add_edge(START, "analyze_prd")
    builder.add_edge("analyze_prd", END)
    return builder.compile()


graph = build_graph()
