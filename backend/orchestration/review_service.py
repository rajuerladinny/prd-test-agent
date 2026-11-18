"""Owner-scoped requirement reviews backed by PostgreSQL.

The source of truth is the saved LangGraph analysis, not a client-submitted report.
"""
from uuid import UUID
from fastapi import HTTPException
from . import storage
from .prd_analysis import AnalysisReport
from .review import RequirementDecision, ReviewRequest, ReviewReport, review_requirements
from .service import get_checkpoint


def save_review(run_id: UUID, owner: str, decisions: list[RequirementDecision]) -> ReviewReport:
    checkpoint = get_checkpoint(run_id, owner)
    if not checkpoint.get("analysis"):
        raise HTTPException(409, "Run does not contain structured PRD analysis")
    analysis = AnalysisReport.model_validate(checkpoint["analysis"])
    try:
        # Validate all incoming decisions before opening the write transaction.
        review_requirements(ReviewRequest(analysis=analysis, decisions=decisions))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    with storage.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM orchestration_runs WHERE id = %s AND owner_id = %s FOR UPDATE",
                (run_id, owner),
            )
            row = cur.fetchone()
            if row is None:
                raise HTTPException(404, "Run not found")
            if row["status"] != "awaiting_approval":
                raise HTTPException(409, "Run is not awaiting requirement review")
            for decision in decisions:
                cur.execute(
                    """INSERT INTO orchestration_requirement_reviews
                    (run_id, requirement_id, decision, reason)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (run_id, requirement_id) DO UPDATE
                    SET decision = EXCLUDED.decision, reason = EXCLUDED.reason,
                        updated_at = now()""",
                    (run_id, decision.requirement_id, decision.decision, decision.reason),
                )
    return read_review(run_id, owner)


def read_review(run_id: UUID, owner: str) -> ReviewReport:
    checkpoint = get_checkpoint(run_id, owner)
    if not checkpoint.get("analysis"):
        raise HTTPException(409, "Run does not contain structured PRD analysis")
    analysis = AnalysisReport.model_validate(checkpoint["analysis"])
    with storage.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT r.requirement_id, r.decision, r.reason
                FROM orchestration_requirement_reviews r
                JOIN orchestration_runs run ON run.id = r.run_id
                WHERE r.run_id = %s AND run.owner_id = %s""",
                (run_id, owner),
            )
            decisions = [
                RequirementDecision(requirement_id=row["requirement_id"],
                                    decision=row["decision"], reason=row["reason"])
                for row in cur.fetchall()
            ]
    try:
        return review_requirements(ReviewRequest(analysis=analysis, decisions=decisions))
    except ValueError as exc:
        raise HTTPException(409, "Stored review no longer matches the run analysis") from exc
