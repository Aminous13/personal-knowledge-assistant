from pathlib import Path
import os


DEFAULT_MODEL = "qwen3.7-plus"
MODEL_NAMES = ("qwen3.7-plus", "qwen3.7-max", "qwen3.7-flash", "qwen3.8-flash")


def default_database():
    if configured := os.getenv("PERSONAL_OS_DB"):
        return Path(configured)
    app_data = Path(os.getenv("LOCALAPPDATA", str(Path.home() / ".local" / "share")))
    return app_data / "AI Personal OS" / "personal-os.db"
