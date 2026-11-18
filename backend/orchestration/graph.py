"""PRD analysis graph with typed source-grounded report and bounded retries."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy
from .prd_analysis import analyze_prd


class GraphState(TypedDict, total=False):
    prd: str
    requirements: list[str]
    analysis: dict
    status: str
    error: str


def analyze(state: GraphState) -> GraphState:
    try:
        report = analyze_prd(state["prd"])
        return {
            "requirements": [item.text for item in report.requirements],
            "analysis": report.model_dump(mode="json"),
            "status": "awaiting_approval",
            "error": "",
        }
    except ValueError as exc:
        return {"requirements": [], "analysis": {}, "status": "failed", "error": str(exc)}


def build_graph(checkpointer=None):
    builder = StateGraph(GraphState)
    builder.add_node("analyze_prd", analyze,
                     retry_policy=RetryPolicy(max_attempts=3, initial_interval=0.5, backoff_factor=2.0))
    builder.add_edge(START, "analyze_prd")
    builder.add_edge("analyze_prd", END)
    return builder.compile(checkpointer=checkpointer)


graph = build_graph()
