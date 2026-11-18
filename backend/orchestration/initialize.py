"""Run: python -m backend.orchestration.initialize

Requires a dedicated PostgreSQL database and migration 001_runs.sql applied.
"""
from .checkpoints import setup_checkpoints


if __name__ == "__main__":
    setup_checkpoints()
    print("LangGraph PostgreSQL checkpoint tables initialized.")
