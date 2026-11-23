from sqlalchemy import select

from app.config import DEFAULT_MODEL
from app.core.errors import Problem
from app.db import revise
from app.db.models import ModelConnection
from app.integrations.credentials import CredentialsError
from app.modules.preferences import version


def active_connection(db):
    return db.scalar(select(ModelConnection).where(ModelConnection.is_active.is_(True)))


def save_connection(db, expected, model, *, credential_reference=...):
    row = active_connection(db)
    version(row, expected)
    if row is None:
        row = ModelConnection(model_name=model, credential_reference=None if credential_reference is ... else credential_reference)
        db.add(row)
        db.flush()
    else:
        reference = row.credential_reference if credential_reference is ... else credential_reference
        if (row.model_name, row.credential_reference) != (model, reference):
            revise(db, row, expected, "REVISION_CONFLICT", model_name=model, credential_reference=reference)
    return row


def connection_fields(row):
    return {
        "id": row.id if row else None, "provider": "bailian", "model_name": row.model_name if row else DEFAULT_MODEL,
        "revision": row.revision if row else 0,
        "created_at": row.created_at if row else None, "updated_at": row.updated_at if row else None,
    }


def load_key(credentials, reference, *, required=False):
    try:
        key = credentials.get(reference)
    except CredentialsError:
        if required:
            raise Problem(409, "AI_CONFIGURATION_ERROR", "无法读取本机模型凭据。") from None
        return None
    if required and not key:
        raise Problem(409, "AI_CONFIGURATION_ERROR", "百炼凭据尚未配置。")
    return key
