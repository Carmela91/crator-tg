"""Telethon wrapper — ethical access to public Telegram channels only."""

from __future__ import annotations

import logging
from typing import Any, AsyncIterator, Optional

from telethon import TelegramClient
from telethon.errors import (
    ChannelPrivateError,
    FloodWaitError,
    UsernameInvalidError,
    UsernameNotOccupiedError,
)
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.tl.types import Channel, Chat, User

from collector.rate_limiter import RateLimiter
from exceptions import ChannelAccessError, PrivateChannelError, TelegramAuthError
from utils.config import Configuration

logger = logging.getLogger("CRATOR-TG")


def _parse_proxy(proxy_url: Optional[str]):
    """Parse socks5://host:port into Telethon proxy tuple, or None."""
    if not proxy_url:
        return None
    try:
        from urllib.parse import urlparse
        import socks

        parsed = urlparse(proxy_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 9050
        scheme = (parsed.scheme or "socks5").lower()
        if scheme.startswith("socks5"):
            return (socks.SOCKS5, host, port)
        if scheme.startswith("socks4"):
            return (socks.SOCKS4, host, port)
        if scheme in ("http", "https"):
            return (socks.HTTP, host, port)
    except Exception as exc:
        logger.warning("Invalid proxy '%s': %s — ignoring", proxy_url, exc)
    return None


class TelegramHandler:
    """
    Thin async wrapper around Telethon.
    Mirrors Multiseeds TorHandler: transport + request discipline.
    """

    def __init__(self, config: Optional[Configuration] = None):
        self.config = config or Configuration()
        self.rate_limiter = RateLimiter(self.config.wait_request())
        self.public_only = self.config.public_only()
        self.n_requests = 0
        self._client: Optional[TelegramClient] = None

        api_id = self.config.api_id()
        api_hash = self.config.api_hash()
        if not api_id or not api_hash:
            raise TelegramAuthError(
                "Missing Telegram API credentials. "
                "Set TG_API_ID and TG_API_HASH in resources/.env "
                "(see resources/.env.example)."
            )

        proxy = _parse_proxy(self.config.proxy())
        self._client = TelegramClient(
            self.config.session_path(),
            api_id,
            api_hash,
            proxy=proxy,
        )

    @property
    def client(self) -> TelegramClient:
        if not self._client:
            raise TelegramAuthError("Telegram client not initialized.")
        return self._client

    async def connect(self) -> None:
        logger.info("Connecting Telethon session: %s", self.config.session_name())
        await self.client.connect()
        if not await self.client.is_user_authorized():
            logger.info("Session not authorized — starting interactive login.")
            await self.client.start()
        me = await self.client.get_me()
        uname = getattr(me, "username", None) or me.id
        logger.info("Authorized as: %s (id=%s)", uname, me.id)

    async def disconnect(self) -> None:
        if self._client and self._client.is_connected():
            await self._client.disconnect()
            logger.info("Telethon session disconnected.")

    async def _guarded(self, coro_factory):
        """API call with rate limit + single FloodWait retry."""
        await self.rate_limiter.wait()
        try:
            result = await coro_factory()
            self.n_requests += 1
            return result
        except FloodWaitError as fw:
            await self.rate_limiter.handle_flood(fw.seconds)
            result = await coro_factory()
            self.n_requests += 1
            return result

    async def resolve_channel(self, seed: str) -> Any:
        """Resolve a public channel entity. Raises PrivateChannelError if not public."""
        target = seed.strip()
        logger.debug("Resolving channel: %s", target)

        try:
            entity = await self._guarded(lambda: self.client.get_entity(target))
        except (UsernameInvalidError, UsernameNotOccupiedError) as exc:
            raise ChannelAccessError(f"Invalid or missing username: {target}") from exc
        except ChannelPrivateError as exc:
            raise PrivateChannelError(f"Private/inaccessible channel: {target}") from exc
        except ValueError as exc:
            raise ChannelAccessError(f"Cannot resolve: {target} ({exc})") from exc

        if self.public_only:
            if isinstance(entity, Channel):
                if getattr(entity, "username", None) is None:
                    raise PrivateChannelError(
                        f"Channel has no public username (skipped): {target}"
                    )
            elif isinstance(entity, Chat):
                raise PrivateChannelError(f"Basic group is not a public channel: {target}")
            elif isinstance(entity, User):
                if not getattr(entity, "username", None):
                    raise PrivateChannelError(f"User has no public username: {target}")

        return entity

    async def get_channel_info(self, entity: Any) -> dict:
        """Collect channel metadata for graph node attributes."""
        info = {
            "channel_id": getattr(entity, "id", None),
            "username": getattr(entity, "username", None),
            "title": getattr(entity, "title", None) or getattr(entity, "first_name", None),
            "description": None,
            "subscribers": None,
            "is_broadcast": bool(getattr(entity, "broadcast", False)),
            "is_megagroup": bool(getattr(entity, "megagroup", False)),
            "is_public": bool(getattr(entity, "username", None)),
        }

        try:
            if isinstance(entity, Channel):
                full = await self._guarded(lambda: self.client(GetFullChannelRequest(entity)))
                full_chat = getattr(full, "full_chat", None)
                if full_chat:
                    info["description"] = getattr(full_chat, "about", None)
                    info["subscribers"] = getattr(full_chat, "participants_count", None)
        except FloodWaitError as fw:
            await self.rate_limiter.handle_flood(fw.seconds)
        except Exception as exc:
            logger.debug("get_channel_info partial failure: %s", exc)

        return info

    async def iter_messages(self, entity: Any, limit: int) -> AsyncIterator[Any]:
        """Yield recent messages from a channel (newest first)."""
        await self.rate_limiter.wait()
        count = 0
        try:
            async for message in self.client.iter_messages(entity, limit=limit):
                self.n_requests += 1
                count += 1
                yield message
        except FloodWaitError as fw:
            await self.rate_limiter.handle_flood(fw.seconds)
            async for message in self.client.iter_messages(entity, limit=max(0, limit - count)):
                self.n_requests += 1
                yield message
        except ChannelPrivateError as exc:
            raise PrivateChannelError(f"Cannot read messages: {exc}") from exc
