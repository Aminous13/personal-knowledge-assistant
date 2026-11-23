from hmac import compare_digest, digest
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, time

from app.core.errors import Problem
from app.core.idempotency import fingerprint


class LocalSession:
    def __init__(self, token=None, startup_code=None):
        self.token = token
        self.expires = float("inf") if token is not None else 0
        self.startup_code = startup_code
        self.startup_expires = monotonic() + 120
        self.lock = Lock()

    def redeem(self, code):
        with self.lock:
            if (self.startup_code is None or monotonic() > self.startup_expires
                    or not compare_digest(code.encode(), self.startup_code.encode())):
                raise Problem(401, "LOCAL_SESSION_INVALID", "启动码无效、过期或已使用。")
            self.startup_code = None
            self.token = token_urlsafe(32)
            self.expires = monotonic() + 8 * 3600
            return self.token

    def authorized(self, value):
        return bool(self.token and monotonic() <= self.expires
                    and compare_digest(value.encode(), f"Bearer {self.token}".encode()))


class Confirmations:
    def __init__(self, secret):
        self.secret = secret.encode()

    def signature(self, expires, payload):
        return digest(self.secret, f"{expires}.{fingerprint(payload)}".encode(), "sha256").hex()

    def issue(self, payload):
        expires = str(int(time()) + 300)
        return f"{expires}.{self.signature(expires, payload)}"

    def valid(self, token, payload):
        if not token:
            return False
        expires, separator, signature = token.partition(".")
        return bool(separator and expires.isascii() and expires.isdecimal() and len(expires) <= 12
                    and int(expires) >= time()
                    and compare_digest(signature.encode(), self.signature(expires, payload).encode()))
