"""Path rules shared by all scanners."""

from __future__ import annotations

import os
from fnmatch import filter as name_filter
from pathlib import Path

UPSTREAM_APPS = {"frappe", "erpnext", "hrms"}  # installed from their own version-16 branch
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__"}  # never app source
OUTPUT_DIRS = {"env", "dist", "build"}  # generated, unless they are Python packages


def _is_excluded(folder: str, name: str, in_package: bool) -> bool:
    """True for dependencies, caches, virtualenvs and build output."""
    if name in SKIP_DIRS:
        return True
    if name not in OUTPUT_DIRS:
        return False
    path = os.path.join(folder, name)
    if os.path.isfile(os.path.join(path, "pyvenv.cfg")):
        return True
    return not in_package and not os.path.isfile(os.path.join(path, "__init__.py"))


def _note(failures: list[str] | None, text: str) -> None:
    """Record a failure once, although several passes visit the same path."""
    if failures is not None and text not in failures:
        failures.append(text)


def find_files(root: Path, pattern: str, failures: list[str] | None = None) -> list[Path]:
    """Files under root whose name matches, sorted; folders that cannot be listed are recorded."""
    found: list[Path] = []
    packages: set[str] = set()  # folders below an __init__.py (assets in `public` do not count)

    def unreadable(exc: OSError) -> None:
        """os.walk ignores folders it cannot list unless it is told otherwise."""
        _note(failures, f"{exc.filename}: cannot read folder ({exc.__class__.__name__})")

    for folder, subfolders, names in os.walk(root, onerror=unreadable):
        in_package = os.path.basename(folder) != "public" and (
            folder in packages or "__init__.py" in names
        )
        subfolders[:] = [n for n in subfolders if not _is_excluded(folder, n, in_package)]
        if in_package:
            packages.update(os.path.join(folder, n) for n in subfolders)
        found += [Path(folder, name) for name in name_filter(names, pattern)]
    return sorted(found)


def is_regular_file(path: Path, failures: list[str] | None = None) -> bool:
    """False, and recorded, for named pipes (reading one blocks), devices and broken links."""
    if os.path.isfile(path):
        return True
    _note(failures, f"{path}: not a readable regular file")
    return False
