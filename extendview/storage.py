"""Tiny helpers for the per-user data directory and atomic JSON writes."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


def data_dir() -> Path:
    """Return the directory that stores ExtendView's config, state and logs.

    Set ``EXTENDVIEW_DATA_DIR`` to override the default location
    (``%APPDATA%\\ExtendView``). Useful for portable installs and tests.
    """
    override = os.environ.get("EXTENDVIEW_DATA_DIR")
    if override:
        path = Path(override).expanduser()
    else:
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        path = base / "ExtendView"
    path.mkdir(parents=True, exist_ok=True)
    return path


def atomic_write_json(path: Path, payload: Any) -> None:
    """Serialize ``payload`` to ``path`` without leaving a half-written file.

    On Windows, replacing a file fails with ``PermissionError`` while another
    process holds it open without delete sharing (a backup tool, a log viewer,
    an external reader of the state file, ...). Retry briefly before giving up
    so a transient reader cannot lose a state update.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    tmp_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    last_error: OSError | None = None
    for attempt in range(6):
        try:
            os.replace(tmp_path, path)
            return
        except PermissionError as exc:
            last_error = exc
            time.sleep(0.015 * (attempt + 1))
    try:
        tmp_path.unlink(missing_ok=True)
    except OSError:
        pass
    if last_error is not None:
        raise last_error
