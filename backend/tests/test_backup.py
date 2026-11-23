import hashlib
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest


NOW = "2020-01-01T04:00:00.000000+00:00"


@pytest.fixture
def maintenance():
    from app.integrations import backup

    return backup


@pytest.fixture
def database(tmp_path):
    from app.db import migrate

    path = tmp_path / "live.sqlite3"
    migrate(path)
    return path


def read_rows(path, sql):
    uri = path.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        return connection.execute(sql).fetchall()


def add_goal(connection, title):
    connection.execute(
        """INSERT INTO goals (id, title, description, success_criteria, status,
           revision, created_at, updated_at) VALUES (?, ?, '', '', 'active', 1, ?, ?)""",
        (title, title, NOW, NOW),
    )


def add_proposal(connection, status):
    connection.execute(
        """INSERT INTO planning_proposals
           (id, idempotency_key, request_fingerprint, goal_id, mode, generation_status, attempt_id,
            attempt_count, model_provider, model_name, prompt_version, request_snapshot,
            revision, created_at, updated_at)
           VALUES (?, ?, 'fingerprint', 'old', 'decompose', ?, ?, ?, 'mock', 'test', '1', '{}', 1, ?, ?)""",
        (status, status, status, "attempt" if status == "running" else None, int(status == "running"), NOW, NOW),
    )


def create_snapshot(maintenance, database):
    with closing(sqlite3.connect(database)) as connection, connection:
        add_goal(connection, "old")
    with maintenance.exclusive_instance(database):
        return maintenance.backup(database, database.parent / "backups")


def test_instance_lock_rejects_second_holder_and_releases(maintenance, tmp_path):
    database = tmp_path / "live.sqlite3"
    with maintenance.exclusive_instance(database):
        result = subprocess.run(
            [sys.executable, "-c", """
import sys
from pathlib import Path
from app.integrations.backup import MaintenanceError, exclusive_instance

try:
    with exclusive_instance(Path(sys.argv[1])):
        sys.exit(2)
except MaintenanceError as exc:
    print(exc)
""", str(database)],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 0, result.stderr
        assert "in use" in result.stdout
    with maintenance.exclusive_instance(database):
        assert not database.exists()


def test_online_backup_captures_committed_wal_data(maintenance, database):
    directory = database.parent / "backups"
    with closing(sqlite3.connect(database)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.execute("PRAGMA wal_autocheckpoint=0")
        with writer:
            add_goal(writer, "from-wal")
        assert database.with_name(database.name + "-wal").stat().st_size > 0
        with maintenance.exclusive_instance(database):
            snapshot = maintenance.backup(database, directory)

    expected_sha256 = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    digest_file = snapshot.with_name(snapshot.name + ".sha256")
    assert digest_file.read_text("ascii").split()[0] == expected_sha256
    assert read_rows(snapshot, "SELECT title FROM goals") == [("from-wal",)]
    assert not snapshot.with_name(snapshot.name + "-wal").exists()


def test_backup_retains_latest_seven_and_keeps_unmanaged_files(maintenance, database):
    directory = database.parent / "backups"
    directory.mkdir()
    unmanaged = directory / "keep.sqlite3"
    unmanaged.write_text("user file", encoding="utf8")
    with maintenance.exclusive_instance(database):
        snapshots = [maintenance.backup(database, directory) for _ in range(8)]

    assert unmanaged.read_text(encoding="utf8") == "user file"
    assert set(directory.glob("*.sqlite3")) == {unmanaged, *snapshots[1:]}
    assert set(directory.glob("*.sha256")) == {
        path.with_name(path.name + ".sha256") for path in snapshots[1:]
    }


def test_restore_interrupts_pending_and_running_with_revision_change(maintenance, database):
    directory = database.parent / "backups"
    with closing(sqlite3.connect(database)) as connection, connection:
        add_goal(connection, "old")
        add_proposal(connection, "pending")
        add_proposal(connection, "running")
    with maintenance.exclusive_instance(database):
        snapshot = maintenance.backup(database, directory)
        with closing(sqlite3.connect(database)) as connection, connection:
            add_goal(connection, "new")
        digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        rollback = maintenance.restore(database, snapshot, digest, directory)

    assert rollback is not None
    assert read_rows(rollback, "SELECT title FROM goals ORDER BY title") == [("new",), ("old",)]
    assert read_rows(database, "SELECT title FROM goals") == [("old",)]
    rows = read_rows(
        database,
        "SELECT generation_status, review_status, revision, finished_at IS NOT NULL, "
        "updated_at > created_at FROM planning_proposals ORDER BY id",
    )
    assert rows == [("interrupted", None, 2, 1, 1), ("interrupted", None, 2, 1, 1)]
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == digest


def test_restore_preserves_committed_data_in_a_crash_left_wal(maintenance, database):
    snapshot = create_snapshot(maintenance, database)
    statement = (
        "INSERT INTO goals (id, title, status, revision, created_at, updated_at) "
        "VALUES ('crash', 'crash', 'active', 1, ?, ?)"
    )
    subprocess.run(
        [sys.executable, "-c", """
import os
import sqlite3
import sys

db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA journal_mode=WAL')
db.execute('PRAGMA wal_autocheckpoint=0')
db.execute(sys.argv[2], (sys.argv[3], sys.argv[3]))
db.commit()
os._exit(0)
""", str(database), statement, NOW],
        check=True,
        timeout=10,
    )
    wal = database.with_name(database.name + "-wal")
    assert wal.stat().st_size > 0

    with maintenance.exclusive_instance(database):
        rollback = maintenance.restore(database, snapshot, maintenance.checksum(snapshot), snapshot.parent)

    assert read_rows(rollback, "SELECT title FROM goals ORDER BY title") == [("crash",), ("old",)]
    assert read_rows(database, "SELECT title FROM goals") == [("old",)]
    assert not wal.exists()
    assert not database.with_name(database.name + "-shm").exists()


@pytest.mark.parametrize("invalid", ["digest", "malformed", "schema", "revision", "foreign_keys"])
def test_restore_rejects_invalid_snapshot_and_preserves_live_database(maintenance, database, invalid):
    snapshot = create_snapshot(maintenance, database)
    if invalid == "malformed":
        snapshot.write_bytes(b"not sqlite")
    invalid_sql = {
        "schema": "DROP TABLE audit_events",
        "revision": "UPDATE alembic_version SET version_num='unknown_revision'",
        "foreign_keys": "UPDATE planning_proposals SET goal_id='none'",
    }
    if invalid in invalid_sql:
        with closing(sqlite3.connect(snapshot)) as connection, connection:
            if invalid == "foreign_keys":
                add_proposal(connection, "pending")
            connection.execute(invalid_sql[invalid])
    digest = hashlib.sha256(snapshot.read_bytes()).hexdigest() if invalid != "digest" else "0" * 64
    before = database.read_bytes()
    with maintenance.exclusive_instance(database):
        with pytest.raises(maintenance.MaintenanceError):
            maintenance.restore(database, snapshot, digest, snapshot.parent)
    assert database.read_bytes() == before


@pytest.mark.parametrize("had_database", [True, False])
def test_validation_failure_after_restore_rolls_back(maintenance, database, monkeypatch, had_database):
    snapshot = create_snapshot(maintenance, database)
    if had_database:
        with closing(sqlite3.connect(database)) as connection, connection:
            add_goal(connection, "new")
    else:
        database.unlink()

    verify = maintenance._verify

    def fail_on_installed(target, *args, **kwargs):
        if target == database and read_rows(target, "SELECT title FROM goals") == [("old",)]:
            raise sqlite3.DatabaseError("injected verification failure")
        return verify(target, *args, **kwargs)

    monkeypatch.setattr(maintenance, "_verify", fail_on_installed)
    with maintenance.exclusive_instance(database):
        with pytest.raises(maintenance.MaintenanceError):
            maintenance.restore(database, snapshot, maintenance.checksum(snapshot), snapshot.parent)

    if had_database:
        assert read_rows(database, "SELECT title FROM goals ORDER BY title") == [("new",), ("old",)]
    else:
        assert not database.exists()


def test_restore_rejects_snapshot_outside_selected_directory(maintenance, database):
    snapshot = create_snapshot(maintenance, database)
    with maintenance.exclusive_instance(database):
        with pytest.raises(maintenance.MaintenanceError, match="backup directory"):
            maintenance.restore(database, snapshot, maintenance.checksum(snapshot), database.parent)


def test_restore_can_install_database_at_an_unused_path(maintenance, database):
    snapshot = create_snapshot(maintenance, database)
    target = database.with_name("fresh.sqlite3")

    with maintenance.exclusive_instance(target):
        result = maintenance.restore(target, snapshot, maintenance.checksum(snapshot), snapshot.parent)

    assert result is None
    assert read_rows(target, "SELECT title FROM goals") == [("old",)]
