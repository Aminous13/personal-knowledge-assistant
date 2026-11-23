from app.db import migrate, schema_head
from app.integrations.backup import backup, verify_database


def prepare_database(path, backup_directory=None):
    """Check the live database while the caller holds the instance lock."""
    if not path.exists():
        migrate(path)
    else:
        current = verify_database(path, allow_older=True)
        if current == schema_head():
            return
        backup(path, backup_directory or path.parent / "backups", allow_older=True)
        migrate(path)
    verify_database(path)
