class Problem(Exception):
    def __init__(self, status: int, code: str, detail: str, **extensions):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.extensions = extensions


def conflict(code: str, detail: str, **extensions) -> Problem:
    return Problem(409, code, detail, **extensions)
