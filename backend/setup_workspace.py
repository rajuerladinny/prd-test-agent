"""Operator command to prepare the configured PostgreSQL workspace."""
from pathlib import Path

from .orchestration.storage import connection
from .orchestration.checkpoints import setup_checkpoints


def setup():
    migrations = Path(__file__).parent / "orchestration/migrations"
    with connection() as conn:
        for path in sorted(migrations.glob("*.sql")):
            conn.execute(path.read_text())
    setup_checkpoints()
    print("Workspace migrations and checkpoints are ready.")


if __name__ == "__main__":
    setup()
