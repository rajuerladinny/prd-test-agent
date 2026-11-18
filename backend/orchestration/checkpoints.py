"""Native LangGraph PostgreSQL checkpoints for deterministic PRD analysis.

Each invocation uses a stable run UUID as thread_id. The checkpointer is
closed after execution; no connection is held across HTTP requests.
"""
import os
from contextlib import contextmanager
from fastapi import HTTPException
from langgraph.checkpoint.postgres import PostgresSaver
from .graph import build_graph


@contextmanager
def checkpointed_graph():
    dsn = os.getenv("ORCHESTRATION_DATABASE_URL")
    if not dsn:
        raise HTTPException(503, "Orchestration database is not configured")
    with PostgresSaver.from_conn_string(dsn) as saver:
        yield build_graph(checkpointer=saver)


def setup_checkpoints():
    """Operator-run initialization; do not migrate schemas on every request."""
    dsn = os.getenv("ORCHESTRATION_DATABASE_URL")
    if not dsn:
        raise RuntimeError("ORCHESTRATION_DATABASE_URL is required")
    with PostgresSaver.from_conn_string(dsn) as saver:
        saver.setup()


def analyze_with_checkpoint(run_id, prd):
    with checkpointed_graph() as graph:
        return graph.invoke({"prd": prd}, config={"configurable": {"thread_id": str(run_id)}})


def read_checkpoint(run_id):
    with checkpointed_graph() as graph:
        snapshot = graph.get_state({"configurable": {"thread_id": str(run_id)}})
        return snapshot.values or {}
