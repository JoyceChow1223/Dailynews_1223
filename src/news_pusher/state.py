from __future__ import annotations

from pathlib import Path
import json


def load_seen(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return set(raw)


def save_seen(path: Path, fingerprints: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(sorted(fingerprints), handle, ensure_ascii=False, indent=2)
