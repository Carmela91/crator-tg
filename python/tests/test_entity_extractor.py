"""Unit tests for EntityExtractor (no Telegram network required)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extractors.entity_extractor import EntityExtractor
from utils.seeds import normalize_seed, get_seeds


class EntityExtractorTest(unittest.TestCase):
    def setUp(self):
        self.ex = EntityExtractor()

    def test_mentions_and_tme(self):
        text = "See @AlphaChannel and https://t.me/BetaNews plus t.me/gamma_x"
        ents = self.ex.extract_from_text(text)
        self.assertIn("@AlphaChannel", ents.channels)
        self.assertIn("@BetaNews", ents.channels)
        self.assertIn("@gamma_x", ents.channels)

    def test_url_onion_wallet(self):
        text = (
            "site https://example.com/path "
            "dark http://abcdefghijklmnopqrstuvwxyz1234567890abcde.onion/x "
            "pay 0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb0"
        )
        ents = self.ex.extract_from_text(text)
        self.assertTrue(any("example.com" in u for u in ents.urls))
        self.assertTrue(any(".onion" in o for o in ents.onions))
        self.assertTrue(any(w.startswith("0x") for w in ents.wallets))

    def test_message_forward(self):
        fwd = SimpleNamespace(from_id=SimpleNamespace(channel_id=12345), from_name=None)
        msg = SimpleNamespace(
            message="hello @OtherChan",
            entities=[],
            fwd_from=fwd,
            date=None,
            text=None,
        )
        ents = self.ex.extract_message_entities(msg)
        self.assertEqual(ents.forwarded_from, "channel:12345")
        self.assertIn("@OtherChan", ents.channels)

    def test_normalize_seed(self):
        self.assertEqual(normalize_seed("@Foo"), "@Foo")
        self.assertEqual(normalize_seed("t.me/Foo"), "@Foo")
        self.assertEqual(normalize_seed("https://t.me/Foo"), "@Foo")
        self.assertIsNone(normalize_seed("# comment"))


class SeedsFileTest(unittest.TestCase):
    def test_get_seeds_empty_comments(self):
        # default seeds.txt is comments only -> empty list is OK
        seeds = get_seeds()
        self.assertIsInstance(seeds, list)


if __name__ == "__main__":
    unittest.main()
