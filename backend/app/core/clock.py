from datetime import UTC, datetime


def now() -> datetime:
    return datetime.now(UTC)


def utc_now() -> str:
    return now().isoformat(timespec="microseconds")
