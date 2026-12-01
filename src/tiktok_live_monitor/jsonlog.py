"""Append-only JSONL log and a final summary file."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class JsonlLog:
    def __init__(self, path: Path | None) -> None:
        self._file = None
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = path.open("a", encoding="utf-8")

    def write(self, record: dict[str, object]) -> None:
        if self._file is None:
            return
        payload = {"ts": datetime.now(timezone.utc).isoformat(), **record}
        self._file.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._file.flush()

    def close(self) -> None:
        if self._file is None:
            return
        self._file.close()
        self._file = None


def write_summary(path: Path | None, snapshot: dict[str, object]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
