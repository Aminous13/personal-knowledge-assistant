import hashlib
import hmac
import os
import re
import shutil
import sqlite3
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory, mkstemp
from uuid import uuid4

from alembic.util import CommandError
from sqlalchemy.exc import SQLAlchemyError

from app.core.clock import now, utc_now
from app.db import migrate, schema_head, supported_schema_revisions


class MaintenanceError(RuntimeError):
    pass


_MANAGED_NAME = re.compile(r"snapshot-\d{8}T\d{12}Z-[a-f0-9]{32}\.sqlite3", re.ASCII)
_DIGEST = re.compile(r"[a-fA-F0-9]{64}", re.ASCII)
_IO_ERRORS = (OSError, sqlite3.Error, SQLAlchemyError, CommandError)
_RETENTION = 7


@contextmanager
def exclusive_instance(path: Path):
    """Hold the same non-blocking process lock for serving and all maintenance."""
    path = path.resolve()
    lock_path = path.with_name(f".{path.name}.instance.lock")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        lock = lock_path.open("a+b")
    except OSError as exc:
        raise MaintenanceError("The database instance lock could not be opened.") from exc

    with lock:
        try:
            if os.name == "nt":
                from msvcrt import LK_NBLCK, locking

                lock.seek(0)
                locking(lock.fileno(), LK_NBLCK, 1)
            else:
                from fcntl import LOCK_EX, LOCK_NB, flock

                flock(lock.fileno(), LOCK_EX | LOCK_NB)
        except OSError as exc:
            raise MaintenanceError("The database is already in use or could not be locked.") from exc
        yield


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _checksum_path(path: Path) -> Path:
    return path.with_name(f"{path.name}.sha256")


def _recorded_checksum(path: Path) -> str:
    try:
        with _checksum_path(path).open("r", encoding="ascii") as stream:
            digest = stream.read(512).strip()
    except UnicodeError as exc:
        raise MaintenanceError("The backup checksum file is invalid.") from exc
    if not _DIGEST.fullmatch(digest):
        raise MaintenanceError("The backup checksum file is invalid.")
    return digest.lower()


def _sidecars(path: Path):
    return tuple(path.with_name(path.name + suffix) for suffix in ("-wal", "-shm", "-journal"))


def _check_no_sidecars(path: Path):
    if any(sidecar.exists() or sidecar.is_symlink() for sidecar in _sidecars(path)):
        raise MaintenanceError("The database has separate journal files and cannot be safely replaced.")


@contextmanager
def _temporary_database(directory: Path, prefix: str):
    descriptor, name = mkstemp(dir=directory, prefix=prefix, suffix=".tmp")
    os.close(descriptor)
    path = Path(name)
    try:
        yield path
    finally:
        for artifact in (*_sidecars(path), path):
            artifact.unlink(missing_ok=True)


@contextmanager
def _connect(path: Path, *, write: bool = False):
    mode = "rw" if write else "ro"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True)) as connection:
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("PRAGMA foreign_keys=ON")
        yield connection


def _schema(connection: sqlite3.Connection):
    return connection.execute(
        """SELECT type, name, tbl_name, sql FROM sqlite_schema
           WHERE name NOT GLOB 'sqlite_*' ORDER BY type, name"""
    ).fetchall()


@lru_cache(maxsize=32)
def _canonical_schema(revision: str, workspace: Path):
    with TemporaryDirectory(prefix=".schema-", dir=workspace) as directory:
        reference = Path(directory) / "reference.sqlite3"
        migrate(reference, revision=revision)
        with _connect(reference) as connection:
            return _schema(connection)


def _verify(path: Path, allowed: frozenset[str], *, smoke: bool = False) -> str:
    with _connect(path) as connection:
        version_rows = connection.execute("SELECT version_num FROM alembic_version").fetchall()
        if len(version_rows) != 1 or version_rows[0][0] not in allowed:
            raise MaintenanceError("The database schema revision is unsupported.")
        revision = version_rows[0][0]
        if _schema(connection) != _canonical_schema(revision, path.parent):
            raise MaintenanceError("The database schema does not match the recorded Alembic revision.")
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise MaintenanceError("The database failed its SQLite integrity check.")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise MaintenanceError("The database failed its foreign-key check.")
        if smoke:
            connection.execute("SELECT id, status FROM goals ORDER BY id LIMIT 1").fetchone()
            connection.execute("SELECT id, goal_id, status FROM tasks ORDER BY id LIMIT 1").fetchone()
            connection.execute("SELECT id, weekday FROM availability_rules ORDER BY id LIMIT 1").fetchone()
            pending = connection.execute(
                "SELECT 1 FROM planning_proposals WHERE generation_status IN ('pending','running') LIMIT 1"
            ).fetchone()
            if pending is not None:
                raise MaintenanceError("The restored database still has executable planning requests.")
    return revision


def _online_snapshot(source: Path, destination: Path):
    with _connect(source) as original, _connect(destination, write=True) as snapshot:
        original.backup(snapshot)
        if snapshot.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise MaintenanceError("SQLite could not make the snapshot self-contained.")
    _check_no_sidecars(destination)


def verify_database(path: Path, *, allow_older: bool = False) -> str:
    allowed = supported_schema_revisions() if allow_older else frozenset({schema_head()})
    try:
        return _verify(path.resolve(), allowed)
    except _IO_ERRORS as exc:
        raise MaintenanceError("SQLite database verification failed.") from exc


def _verified_managed_snapshot(path: Path, allowed: frozenset[str]) -> bool:
    sidecar = _checksum_path(path)
    if path.is_symlink() or sidecar.is_symlink() or not path.is_file() or not sidecar.is_file():
        return False
    try:
        if not hmac.compare_digest(_recorded_checksum(path), checksum(path)):
            return False
        _check_no_sidecars(path)
        _verify(path, allowed)
    except (*_IO_ERRORS, MaintenanceError):
        return False
    return True


def _prune(directory: Path, newest: Path):
    allowed = supported_schema_revisions()
    candidates = sorted(
        (path for path in directory.iterdir() if path != newest and _MANAGED_NAME.fullmatch(path.name)),
        reverse=True,
    )
    valid = (path for path in candidates if _verified_managed_snapshot(path, allowed))
    for index, path in enumerate(valid, start=1):
        if index >= _RETENTION:
            path.unlink()
            _checksum_path(path).unlink()


def backup(path: Path, directory: Path, *, allow_older: bool = False) -> Path:
    """Publish a verified snapshot while the caller holds the instance lock."""
    try:
        path, directory = path.resolve(), directory.resolve()
        directory.mkdir(parents=True, exist_ok=True)
        allowed = supported_schema_revisions() if allow_older else frozenset({schema_head()})
        revision = _verify(path, allowed)
        timestamp = now().strftime("%Y%m%dT%H%M%S%fZ")
        snapshot = directory / f"snapshot-{timestamp}-{uuid4().hex}.sqlite3"
        sidecar = _checksum_path(snapshot)
        with _temporary_database(directory, ".snapshot-") as staged:
            _online_snapshot(path, staged)
            _verify(staged, frozenset({revision}))
            with _temporary_database(directory, ".digest-") as digest_file:
                digest_file.write_text(checksum(staged) + "\n", encoding="ascii")
                digest_file.replace(sidecar)
                try:
                    staged.replace(snapshot)
                finally:
                    if not snapshot.exists():
                        sidecar.unlink(missing_ok=True)
        _prune(directory, snapshot)
        return snapshot
    except _IO_ERRORS as exc:
        raise MaintenanceError("The SQLite backup could not be completed.") from exc


def _interrupt_restored_queue(path: Path):
    finished = utc_now()
    with _connect(path, write=True) as connection, connection:
        connection.execute(
            """UPDATE planning_proposals
               SET generation_status='interrupted', review_status=NULL,
                   finished_at=?, updated_at=?, revision=revision+1,
                   last_error_code='RESTORE_INTERRUPTED', last_error_summary=?
               WHERE generation_status IN ('pending','running')""",
            (finished, finished, "恢复备份后已中断，可手动重试。"),
        )


def _make_self_contained(path: Path):
    with _connect(path, write=True) as connection:
        if connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise MaintenanceError("SQLite is busy and its journal could not be checkpointed.")
        if connection.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise MaintenanceError("SQLite could not close the active journal.")
    _check_no_sidecars(path)


def _replace_live(path: Path, staged: Path, previous: Path | None, expected: frozenset[str]):
    with _temporary_database(path.parent, ".rollback-") as rollback:
        if previous is not None:
            shutil.copyfile(previous, rollback)
            if not hmac.compare_digest(_recorded_checksum(previous), checksum(rollback)):
                raise MaintenanceError("The rollback snapshot checksum no longer matches.")
            _verify(rollback, supported_schema_revisions())
        try:
            staged.replace(path)
            _verify(path, expected, smoke=True)
        except BaseException:
            if not staged.exists():
                try:
                    _check_no_sidecars(path)
                    if previous is None:
                        path.unlink(missing_ok=True)
                    else:
                        rollback.replace(path)
                        _verify(path, supported_schema_revisions())
                except (*_IO_ERRORS, MaintenanceError) as exc:
                    if previous is None:
                        raise MaintenanceError("Automatic rollback could not remove the failed restore.") from exc
                    raise MaintenanceError(f"Automatic rollback failed. The verified snapshot is at {previous}.") from exc
            raise


def restore(path: Path, source: Path, sha256: str, directory: Path) -> Path | None:
    """Install a confirmed snapshot while the caller holds the stopped instance lock."""
    try:
        path, source, directory = path.resolve(), source.resolve(), directory.resolve()
        if source.parent != directory or not source.is_file():
            raise MaintenanceError("The restore source must be a file in the selected backup directory.")
        if path.exists() and source.samefile(path):
            raise MaintenanceError("The live database cannot be used as the restore source.")
        if not _DIGEST.fullmatch(sha256):
            raise MaintenanceError("A 64-character SHA-256 checksum is required.")
        _check_no_sidecars(source)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _temporary_database(path.parent, ".restore-") as staged:
            shutil.copyfile(source, staged)
            if not hmac.compare_digest(sha256.lower(), checksum(staged)):
                raise MaintenanceError("The snapshot SHA-256 checksum does not match.")
            head = schema_head()
            expected = frozenset({head})
            revision = _verify(staged, supported_schema_revisions())
            if revision != head:
                migrate(staged)
                _verify(staged, expected)
            _interrupt_restored_queue(staged)
            _make_self_contained(staged)
            _verify(staged, expected, smoke=True)

            previous = backup(path, directory, allow_older=True) if path.exists() else None
            if previous is None:
                _check_no_sidecars(path)
            else:
                _make_self_contained(path)
            _replace_live(path, staged, previous, expected)
        return previous
    except _IO_ERRORS as exc:
        raise MaintenanceError("The SQLite restore could not be completed.") from exc
