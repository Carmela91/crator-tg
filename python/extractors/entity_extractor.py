"""
Entity extraction from Telegram messages.

Extracts:
  - Telegram channels / mentions (@channel, t.me links)
  - Forwarded channels
  - External URLs
  - Onion services
  - Cryptocurrency wallet-like identifiers (heuristic)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Set

# t.me / telegram.me links
_TME_RE = re.compile(
    r"(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z0-9_]{3,})(?:/\d+)?",
    re.IGNORECASE,
)
# @mentions not part of emails
_MENTION_RE = re.compile(r"(?<![A-Za-z0-9._])@([A-Za-z][A-Za-z0-9_]{2,})")
# generic URLs
_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
# onion v2/v3
_ONION_RE = re.compile(
    r"(?:https?://)?([a-z2-7]{16}|[a-z2-7]{56})\.onion(?:/[^\s<>\"']*)?",
    re.IGNORECASE,
)
# BTC (legacy + bech32 rough) and ETH
_BTC_RE = re.compile(r"\b(?:bc1[a-zA-HJ-NP-Z0-9]{25,62}|[13][a-km-zA-HJ-NP-Z1-9]{24,34})\b")
_ETH_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")

_SKIP_USERNAMES = {
    "telegram",
    "telegrampassport",
    "bot",
    "gif",
    "img",
    "stickers",
}


@dataclass
class ExtractedEntities:
    channels: Set[str] = field(default_factory=set)      # @username
    urls: Set[str] = field(default_factory=set)
    onions: Set[str] = field(default_factory=set)
    wallets: Set[str] = field(default_factory=set)
    forwarded_from: Optional[str] = None                 # @username or id string

    def merge(self, other: "ExtractedEntities") -> None:
        self.channels |= other.channels
        self.urls |= other.urls
        self.onions |= other.onions
        self.wallets |= other.wallets
        if other.forwarded_from and not self.forwarded_from:
            self.forwarded_from = other.forwarded_from


class EntityExtractor:
    """Stateless extractor — safe to share across collectors."""

    def extract_from_text(self, text: str | None) -> ExtractedEntities:
        result = ExtractedEntities()
        if not text:
            return result

        for match in _TME_RE.finditer(text):
            username = match.group(1)
            if username.lower() not in _SKIP_USERNAMES and not username.lower().endswith("bot"):
                # skip joinchat / addstickers style paths
                if username.lower() in {"joinchat", "addstickers", "share", "proxy", "socks"}:
                    continue
                result.channels.add(f"@{username}")

        for match in _MENTION_RE.finditer(text):
            username = match.group(1)
            if username.lower() not in _SKIP_USERNAMES:
                result.channels.add(f"@{username}")

        for match in _URL_RE.finditer(text):
            url = match.group(0).rstrip(").,;]>'\"")
            if ".onion" in url.lower():
                result.onions.add(url)
            elif "t.me/" in url.lower() or "telegram.me/" in url.lower():
                continue  # already captured as channel
            else:
                result.urls.add(url)

        for match in _ONION_RE.finditer(text):
            onion = match.group(0)
            if not onion.lower().startswith("http"):
                onion = "http://" + onion
            result.onions.add(onion)

        for match in _BTC_RE.finditer(text):
            result.wallets.add(match.group(0))
        for match in _ETH_RE.finditer(text):
            result.wallets.add(match.group(0))

        return result

    def extract_forward(self, message: Any) -> Optional[str]:
        """Return @username or channel:<id> if message is a forward."""
        fwd = getattr(message, "fwd_from", None)
        if not fwd:
            return None

        # Telethon may expose forward.chat / forward.sender after enrichment;
        # raw fwd_from has from_id / from_name / channel_post
        from_id = getattr(fwd, "from_id", None)
        if from_id is not None:
            # PeerChannel / PeerUser
            channel_id = getattr(from_id, "channel_id", None)
            user_id = getattr(from_id, "user_id", None)
            if channel_id:
                return f"channel:{channel_id}"
            if user_id:
                return f"user:{user_id}"

        from_name = getattr(fwd, "from_name", None)
        if from_name:
            return f"name:{from_name}"
        return None

    def extract_message_entities(self, message: Any) -> ExtractedEntities:
        """Combine text regex + Telethon message entities + forwards."""
        text = getattr(message, "message", None) or getattr(message, "text", None) or ""
        result = self.extract_from_text(text)

        # Structured entities from Telegram
        for ent in getattr(message, "entities", None) or []:
            ent_type = type(ent).__name__
            try:
                if hasattr(message, "get_entities_text"):
                    pass
            except Exception:
                pass

            offset = getattr(ent, "offset", None)
            length = getattr(ent, "length", None)
            snippet = ""
            if offset is not None and length is not None and text:
                snippet = text[offset : offset + length]

            if "Mention" in ent_type and snippet:
                if snippet.startswith("@"):
                    result.channels.add(snippet)
                else:
                    result.channels.add(f"@{snippet.lstrip('@')}")
            elif "Url" in ent_type or "TextUrl" in ent_type:
                url = getattr(ent, "url", None) or snippet
                if url:
                    sub = self.extract_from_text(url)
                    result.merge(sub)

        fwd = self.extract_forward(message)
        if fwd:
            result.forwarded_from = fwd

        return result

    def extract_batch(self, messages: List[Any]) -> ExtractedEntities:
        merged = ExtractedEntities()
        for msg in messages:
            merged.merge(self.extract_message_entities(msg))
        return merged
