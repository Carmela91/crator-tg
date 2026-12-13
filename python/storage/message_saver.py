"""Save raw messages as JSONL for reproducibility."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("CRATOR-TG")


class MessageSaver:
    def __init__(self, messages_dir: str | Path):
        self.messages_dir = Path(messages_dir)
        self.messages_dir.mkdir(parents=True, exist_ok=True)

    def _safe_name(self, channel_key: str) -> str:
        return channel_key.lstrip("@").replace("/", "_").replace(":", "_")

    def channel_path(self, channel_key: str) -> Path:
        return self.messages_dir / f"{self._safe_name(channel_key)}.jsonl"

    def save_message(self, channel_key: str, message: Any, extra: Optional[dict] = None) -> None:
        record = {
            "channel": channel_key,
            "msg_id": getattr(message, "id", None),
            "date": str(getattr(message, "date", None)),
            "text": getattr(message, "message", None) or getattr(message, "text", None),
            "views": getattr(message, "views", None),
            "forwards": getattr(message, "forwards", None),
            "fwd_from": str(getattr(message, "fwd_from", None)),
            "extra": extra or {},
        }
        path = self.channel_path(channel_key)
        try:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        except OSError as exc:
            logger.error("Failed saving message for %s: %s", channel_key, exc)
