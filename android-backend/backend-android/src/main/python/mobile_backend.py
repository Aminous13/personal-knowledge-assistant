"""In-process ASGI bridge and protected Android maintenance."""

import json
from pathlib import Path

from app.embedded import EmbeddedBackend
from app.db import transaction
from app.integrations.backup import backup, checksum, exclusive_instance, restore
from app.integrations.credentials import CredentialsError
from app.integrations.embeddings import EmbeddingGateway
from app.maintenance import prepare_database
from app.modules.knowledge_models import KnowledgeModels
from app.modules.model_connections import active_connection, connection_fields


class KeystoreCredentials:
    def __init__(self, vault):
        self.vault = vault

    def get(self, reference):
        if reference is None:
            return None
        try:
            return self.vault.get(reference)
        except Exception:
            raise CredentialsError("Android 密钥库读取失败。") from None

    def put(self, reference, secret):
        try:
            self.vault.put(reference, secret)
        except Exception:
            raise CredentialsError("Android 密钥库写入失败。") from None

    def delete(self, reference):
        try:
            self.vault.delete(reference)
        except Exception:
            raise CredentialsError("Android 密钥库删除失败。") from None


def database_path(directory):
    return Path(directory) / "personal-os.db"


class MobileBackend(EmbeddedBackend):
    def __init__(self, directory, vault, *, gateway=None):
        super().__init__(database_path(directory), KeystoreCredentials(vault), gateway=gateway)
        self.knowledge = KnowledgeModels(self.credentials, self.legacy_model,
                                        self.app.state.gateway, EmbeddingGateway())

    def legacy_model(self):
        with transaction(self.app.state.engine) as db:
            active = active_connection(db)
            return connection_fields(active)["model_name"], active.credential_reference if active else None

    def knowledge_request(self, raw):
        if self.closed:
            raise RuntimeError("后端已关闭。")
        return self.knowledge.request(raw)


def take_backup(directory):
    path = database_path(directory)
    with exclusive_instance(path):
        prepare_database(path)
        snapshot = backup(path, path.parent / "backups")
        return json.dumps({"path": str(snapshot), "sha256": checksum(snapshot)})


def install_backup(directory, candidate, digest, confirmed):
    if not confirmed:
        raise ValueError("请明确确认所选备份的 SHA-256。")
    path = database_path(directory)
    with exclusive_instance(path):
        restore(path, Path(candidate), digest, path.parent / "backups")
