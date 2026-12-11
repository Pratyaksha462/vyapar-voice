"""Reference data files (sample artisans, craft keywords, scheme passport).

They live in `data/` in the repo. In Docker, `/app/data` is the SQLite volume (it would hide any file
copied there), so the image carries the same files in `/app/reference_data` and this loader falls back to
it. Override with VYAPAR_REFERENCE_DIR. Files are read once and cached.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent


def _candidate_dirs() -> List[Path]:
    dirs: List[Path] = []
    override = os.getenv("VYAPAR_REFERENCE_DIR")
    if override:
        dirs.append(Path(override))
    dirs.extend([ROOT / "data", ROOT / "reference_data"])
    return dirs


def reference_path(filename: str) -> Optional[Path]:
    for directory in _candidate_dirs():
        path = directory / filename
        if path.is_file():
            return path
    return None


@lru_cache(maxsize=8)
def _load(filename: str) -> Dict[str, Any]:
    path = reference_path(filename)
    if path is None:
        raise FileNotFoundError(f"reference data file not found: {filename}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_sample_artisans() -> Dict[str, Any]:
    return _load("sample_artisans.json")


def load_crafts() -> Dict[str, Any]:
    return _load("crafts.json")


def load_schemes() -> Dict[str, Any]:
    return _load("schemes.json")


def clear_cache() -> None:
    _load.cache_clear()
