"""Seed list loader for CRATOR-TG."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

from utils.config import RESOURCE_DIR

SEED_FILE = RESOURCE_DIR / "seeds.txt"

# Accept @name, t.me/name, https://t.me/name, telegram.me/name
_TG_PATTERN = re.compile(
    r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]+)/?$|^@([A-Za-z0-9_]+)$|^([A-Za-z0-9_]{4,})$",
    re.IGNORECASE,
)


def normalize_seed(raw: str) -> str | None:
    """Normalize a seed string to @username form, or None if invalid."""
    text = raw.strip()
    if not text or text.startswith("#"):
        return None

    match = _TG_PATTERN.match(text)
    if not match:
        return None

    username = next(g for g in match.groups() if g)
    return f"@{username.lstrip('@')}"


def get_seeds(seeds_path: str | Path | None = None) -> List[str]:
    """
    Read seeds from resources/seeds.txt (or custom path).
    Returns unique normalized @username list.
    """
    path = Path(seeds_path) if seeds_path else SEED_FILE
    if not path.is_file():
        raise FileNotFoundError(f"Seed file not found: {path}")

    seeds: List[str] = []
    seen = set()
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            norm = normalize_seed(line)
            if norm and norm.lower() not in seen:
                seen.add(norm.lower())
                seeds.append(norm)
    return seeds
