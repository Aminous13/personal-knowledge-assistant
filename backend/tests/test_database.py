from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
import pytest

from app.db import database_engine, migrate, transaction
from app.db.models import Goal, Task


def test_migration_and_composite_parent_foreign_key(tmp_path):
    path = tmp_path / "test.db"
    migrate(path)
    engine = database_engine(path)
    try:
        assert set(inspect(engine).get_table_names()) == {
            "alembic_version", "goals", "tasks", "availability_rules", "availability_exceptions",
            "planning_proposals", "planning_items", "planning_applications", "user_settings",
            "model_connections", "audit_events",
        }
        with transaction(engine, write=True) as db:
            first, second = Goal(title="First"), Goal(title="Second")
            db.add_all([first, second])
            db.flush()
            parent = Task(goal_id=first.id, title="Parent")
            db.add(parent)
            db.flush()
            parent_id, second_id = parent.id, second.id
        with pytest.raises(IntegrityError), transaction(engine, write=True) as db:
            db.add(Task(goal_id=second_id, parent_id=parent_id, title="Cross-goal child"))
    finally:
        engine.dispose()
