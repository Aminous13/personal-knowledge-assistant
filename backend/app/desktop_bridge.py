"""Private JSON-lines adapter for the bundled Windows application."""

import json
import sys

from app.config import default_database
from app.embedded import EmbeddedBackend
from app.integrations.credentials import Credentials, CredentialsError


def main():
    backend = EmbeddedBackend(default_database().resolve(), Credentials())
    try:
        for line in sys.stdin:
            try:
                command = json.loads(line)
                if command.get("operation") == "setCredential":
                    backend.set_credential(command["secret"], command.get("model"))
                    result = '{"status":204,"body":""}'
                else:
                    result = backend.request(command["method"], command["path"],
                                             command.get("body"), command.get("key"))
            except (ValueError, CredentialsError) as error:
                result = json.dumps({"status": 400, "body": json.dumps({"detail": str(error)})})
            print(result, flush=True)
    finally:
        backend.close()


if __name__ == "__main__":
    main()
