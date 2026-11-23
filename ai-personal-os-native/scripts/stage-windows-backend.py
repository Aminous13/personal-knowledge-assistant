"""Stage a relocatable Python interpreter, production dependencies and the backend."""

from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
import re
import shutil
import sys
import sysconfig


def stage(source, target):
    base = Path(sys.base_prefix)
    site = Path(sysconfig.get_path("purelib")).resolve()
    target.mkdir(parents=True, exist_ok=True)
    for entry in [base / "python.exe", *base.glob("*.dll"), base / "LICENSE.txt"]:
        shutil.copy2(entry, target)
    excluded = shutil.ignore_patterns("__pycache__", "*.pyc", "test", "tkinter", "idlelib", "ensurepip", "site-packages")
    for folder in ("Lib", "DLLs"):
        shutil.copytree(base / folder, target / folder, dirs_exist_ok=True, ignore=excluded)
    shutil.copytree(source / "app", target / "app", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    requirements = distribution("ai-personal-os-backend").requires or []
    copied = set()
    while requirements:
        requirement = requirements.pop()
        if ";" in requirement and "extra" in requirement.split(";", 1)[1]:
            continue
        name = re.match(r"[a-zA-Z0-9_.-]+", requirement).group()
        if name.lower() in copied:
            continue
        try:
            package = distribution(name)
        except PackageNotFoundError:
            if ";" in requirement:
                continue
            raise
        copied.add(name.lower())
        requirements.extend(package.requires or [])
        for entry in package.files or []:
            original = Path(package.locate_file(entry)).resolve()
            if not original.is_relative_to(site) or not original.is_file() or original.suffix == ".pyc":
                continue
            destination = target / "Lib/site-packages" / original.relative_to(site)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, destination)
    version = f"{sys.version_info.major}{sys.version_info.minor}"
    (target / f"python{version}._pth").write_text(".\nDLLs\nLib\nLib/site-packages\n", encoding="ascii")


if __name__ == "__main__":
    stage(*(Path(argument).resolve() for argument in sys.argv[1:]))
