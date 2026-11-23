"""Windows knowledge helper, invoked through private process pipes."""

from contextlib import closing
import json
import os
import sqlite3
import sys

from app.config import DEFAULT_MODEL, MODEL_NAMES, default_database
from app.core.errors import Problem
from app.integrations.bailian import BailianGateway, GatewayError
from app.integrations.credentials import Credentials
from app.integrations.embeddings import EmbeddingGateway
from app.modules.knowledge_models import KnowledgeModels


def model_configuration(path):
    if not path.is_file():
        return DEFAULT_MODEL, None
    # The original workspace may be open. Read the active configuration with a
    # short read-only connection, then close it before contacting the provider.
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=3)) as db:
            active = db.execute(
                "SELECT model_name, credential_reference FROM model_connections WHERE is_active = 1"
            ).fetchone()
    except sqlite3.Error:
        raise Problem(503, "MODEL_SETTINGS_UNAVAILABLE", "无法读取原工作台的模型设置。") from None
    if active is not None and active[0] not in MODEL_NAMES:
        raise Problem(409, "AI_CONFIGURATION_ERROR", "原工作台的模型配置无效。")
    return active or (DEFAULT_MODEL, None)


def main():
    try:
        raw = sys.stdin.buffer.read(65_537)
        gateway = BailianGateway(os.getenv("PERSONAL_OS_BAILIAN_ENDPOINT"))
        vault = {} if sys.argv[1:] == ["--verify"] else Credentials()
        service = KnowledgeModels(vault, lambda: model_configuration(default_database()),
                                  gateway, EmbeddingGateway())
        result = service.request(raw)
    except GatewayError:
        result = json.dumps({"status": 503, "body": '{"code":"AI_CONFIGURATION_ERROR"}'})
    print(result, flush=True)


if __name__ == "__main__":
    main()
