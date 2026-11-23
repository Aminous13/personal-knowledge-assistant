from contextlib import contextmanager
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import URL, create_engine, event, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.core.errors import Problem, conflict
from app.db.models import new_id


def database_engine(path: Path):
    engine = create_engine(URL.create("sqlite+pysqlite", database=str(path.resolve())), connect_args={"timeout": 5})

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.isolation_level = None
        connection.execute("PRAGMA foreign_keys = ON")

    return engine


@contextmanager
def transaction(engine, *, write=False):
    try:
        with Session(engine, expire_on_commit=False) as session, session.begin():
            session.connection().exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
            yield session
    except OperationalError as exc:
        code = getattr(exc.orig, "sqlite_errorcode", 0) & 0xFF
        if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise Problem(503, "DATABASE_BUSY", "数据库暂忙，请稍后重试。") from None
        raise


def get(session, model, key):
    row = session.get(model, key)
    if row is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "资源不存在。")
    return row


def check_revision(row, expected, code):
    if row.revision != expected:
        raise conflict(code, "资源版本已变更。", current_revision=row.revision)


def revise(session, row, expected, code, **fields):
    check_revision(row, expected, code)
    model = type(row)
    primary_key = "key" if hasattr(row, "key") else "id"
    identity = getattr(row, primary_key)
    result = session.execute(
        update(model)
        .where(getattr(model, primary_key) == identity, model.revision == expected)
        .values(**fields, revision=expected + 1, updated_at=utc_now())
    )
    if result.rowcount != 1:
        raise conflict(code, "资源版本已变更。")
    session.refresh(row)


def migration_config():
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parent / "migrations").replace("%", "%%"))
    return config


def schema_head() -> str:
    return ScriptDirectory.from_config(migration_config()).get_current_head()


def supported_schema_revisions() -> frozenset[str]:
    return frozenset(revision.revision for revision in ScriptDirectory.from_config(migration_config()).walk_revisions())


def migrate(path: Path, revision: str = "head"):
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = database_engine(path)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode = WAL")
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            config = migration_config()
            config.attributes["connection"] = connection
            command.upgrade(config, revision)
            connection.commit()
    finally:
        engine.dispose()
