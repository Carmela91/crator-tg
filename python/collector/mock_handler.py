"""
Mock Telegram handler for offline dry-run (no API / no network).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, AsyncIterator, Dict, List, Optional

from exceptions import PrivateChannelError
from utils.config import Configuration

logger = logging.getLogger("CRATOR-TG")

_MOCK_CHANNELS: Dict[str, dict] = {
    "@seed_alpha": {
        "channel_id": 1001,
        "username": "seed_alpha",
        "title": "Seed Alpha (mock)",
        "description": "Primary research seed",
        "subscribers": 12000,
        "is_broadcast": True,
        "is_megagroup": False,
        "is_public": True,
        "messages": [
            "Welcome. Follow @beta_news and https://t.me/gamma_osint for updates.",
            "External ref https://example.org/report and mirror t.me/beta_news",
            "Forward-style note about @gamma_osint community hub.",
        ],
    },
    "@beta_news": {
        "channel_id": 1002,
        "username": "beta_news",
        "title": "Beta News (mock)",
        "description": "Secondary hub",
        "subscribers": 5400,
        "is_broadcast": True,
        "is_megagroup": False,
        "is_public": True,
        "messages": [
            "Cross-post from @seed_alpha and @delta_labs",
            "Onion sample http://abcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwx.onion/item",
            "Support wallet 0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb0",
        ],
    },
    "@gamma_osint": {
        "channel_id": 1003,
        "username": "gamma_osint",
        "title": "Gamma OSINT (mock)",
        "description": "OSINT notes",
        "subscribers": 3100,
        "is_broadcast": True,
        "is_megagroup": False,
        "is_public": True,
        "messages": [
            "Mentions @beta_news and https://research.example/tg",
            "Also see @delta_labs for tooling discussion.",
        ],
    },
    "@delta_labs": {
        "channel_id": 1004,
        "username": "delta_labs",
        "title": "Delta Labs (mock)",
        "description": "Leaf node",
        "subscribers": 900,
        "is_broadcast": True,
        "is_megagroup": False,
        "is_public": True,
        "messages": [
            "Leaf channel — limited expansion. Site https://delta.example",
        ],
    },
}


def _key(seed: str) -> str:
    s = seed.strip()
    if s.startswith("@"):
        return s.lower()
    if "t.me/" in s:
        return "@" + s.rstrip("/").split("/")[-1].lower()
    return ("@" + s.lstrip("@")).lower()


class MockTelegramHandler:
    """Drop-in stand-in for TelegramHandler during --dry-run."""

    def __init__(self, config: Optional[Configuration] = None):
        self.config = config or Configuration()
        self.public_only = self.config.public_only()
        self.n_requests = 0
        self._msg_counter = 0

    async def connect(self) -> None:
        logger.info("DRY-RUN: MockTelegramHandler connected (no network).")

    async def disconnect(self) -> None:
        logger.info("DRY-RUN: MockTelegramHandler disconnected.")

    async def resolve_channel(self, seed: str) -> Any:
        key = _key(seed)
        self.n_requests += 1
        data = _MOCK_CHANNELS.get(key)
        if data and data.get("private") and self.public_only:
            raise PrivateChannelError(f"Private/inaccessible channel: {seed}")
        if not data:
            logger.debug("DRY-RUN: unknown seed %s - synthetic empty public channel", seed)
            return SimpleNamespace(
                id=abs(hash(key)) % 100000,
                username=key.lstrip("@"),
                title=f"Synthetic {key}",
                broadcast=True,
                megagroup=False,
                _mock_key=key,
                _messages=[f"Ping @seed_alpha from {key}"],
            )
        return SimpleNamespace(
            id=data["channel_id"],
            username=data.get("username"),
            title=data.get("title"),
            broadcast=data.get("is_broadcast", True),
            megagroup=data.get("is_megagroup", False),
            _mock_key=key,
            _messages=list(data.get("messages") or []),
        )

    async def get_channel_info(self, entity: Any) -> dict:
        self.n_requests += 1
        key = getattr(entity, "_mock_key", None)
        if not key and getattr(entity, "username", None):
            key = f"@{entity.username}".lower()
        data = _MOCK_CHANNELS.get(key or "", {})
        return {
            "channel_id": getattr(entity, "id", None),
            "username": getattr(entity, "username", None),
            "title": getattr(entity, "title", None),
            "description": data.get("description"),
            "subscribers": data.get("subscribers"),
            "is_broadcast": bool(getattr(entity, "broadcast", False)),
            "is_megagroup": bool(getattr(entity, "megagroup", False)),
            "is_public": bool(getattr(entity, "username", None)),
        }

    async def iter_messages(self, entity: Any, limit: int) -> AsyncIterator[Any]:
        texts: List[str] = list(getattr(entity, "_messages", []) or [])
        for i, text in enumerate(texts[:limit]):
            self.n_requests += 1
            self._msg_counter += 1
            fwd = None
            if "Forward-style" in text or "Cross-post" in text:
                fwd = SimpleNamespace(
                    from_id=SimpleNamespace(channel_id=1001),
                    from_name=None,
                )
            yield SimpleNamespace(
                id=self._msg_counter,
                message=text,
                text=text,
                date=datetime.now(timezone.utc),
                views=100 + i,
                forwards=i,
                fwd_from=fwd,
                entities=[],
            )

