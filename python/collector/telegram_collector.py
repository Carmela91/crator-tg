"""
Telegram multi-seed BFS collector (Pipeline B core).

Mirrors Multiseeds crawler.Crawler:
  seed -> BFS queue -> extract entities -> enqueue new channels -> graph + limits
"""

from __future__ import annotations

import logging
import time
from collections import deque
from pathlib import Path
from typing import Deque, Optional, Set, Tuple

from exceptions import ChannelAccessError, PrivateChannelError
from extractors.entity_extractor import EntityExtractor
from graph.exporter import GraphExporter
from graph.graph_builder import GraphBuilder
from graph.monitor import GraphMonitor
from storage.message_saver import MessageSaver
from utils.config import Configuration
from utils.seeds import normalize_seed

logger = logging.getLogger("CRATOR-TG")


class TelegramCollector:
    """BFS multi-seed expansion over public Telegram channels."""

    def __init__(
        self,
        seeds: list[str],
        handler,  # TelegramHandler | MockTelegramHandler (duck-typed)
        config: Optional[Configuration] = None,
        project_path: Optional[str | Path] = None,
    ):
        self.config = config or Configuration()
        self.handler = handler
        self.seeds = [normalize_seed(s) or s for s in seeds]
        self.seeds = [s for s in self.seeds if s]

        self.max_depth = self.config.depth()
        self.max_channels = self.config.max_channels()
        self.max_messages = self.config.max_messages_per_channel()
        self.max_time = self.config.max_time()

        if project_path is None:
            from datetime import datetime

            today = datetime.now().strftime("%Y%m%d-%H%M%S")
            project_path = self.config.data_dir() / f"{self.config.project_name()}-{today}"

        self.project_path = Path(project_path)
        counter = 1
        base = self.project_path
        while self.project_path.exists():
            self.project_path = Path(f"{base}-{counter}")
            counter += 1
        self.project_path.mkdir(parents=True, exist_ok=True)

        (self.project_path / "messages").mkdir(exist_ok=True)
        (self.project_path / "graph").mkdir(exist_ok=True)

        self.graph = GraphBuilder()
        self.monitor = GraphMonitor(self.project_path)
        self.monitor.start_scheduling()
        self.saver = MessageSaver(self.project_path / "messages")
        self.extractor = EntityExtractor()

        self.visited: Set[str] = set()
        self.root_seed = self.seeds[0] if self.seeds else "unknown"

    def get_info(self) -> dict:
        info = self.monitor.get_info()
        info.update(self.graph.stats())
        return info

    async def start(self) -> Path:
        """Run BFS collection. Returns project_path."""
        logger.info(
            "Collector START - seeds=%s depth=%s max_channels=%s",
            self.seeds,
            self.max_depth,
            self.max_channels,
        )

        if not self.seeds:
            logger.error("No valid seeds provided.")
            self.monitor.stop()
            return self.project_path

        queue: Deque[Tuple[str, int, str]] = deque()
        for seed in self.seeds:
            queue.append((seed, 0, "SEED"))
            self.monitor.add_scheduled(seed, 0, "SEED")
            self.graph.add_channel_node(seed, depth=0, is_seed=True)

        start_time = time.time()
        channels_done = 0

        while (
            queue
            and channels_done < self.max_channels
            and (time.time() - start_time) < self.max_time
        ):
            channel, depth, parent = queue.popleft()
            key = channel.lower()

            if key in self.visited:
                continue
            self.visited.add(key)

            self.monitor.update_api_requests(self.handler.n_requests)

            try:
                await self._process_channel(channel, depth, parent, queue)
                channels_done += 1
            except PrivateChannelError as exc:
                logger.warning("SKIP private: %s (%s)", channel, exc)
                self.monitor.add_skipped(channel, "PRIVATE")
                self.monitor.add_collected(self.root_seed, channel, depth, 0, "PRIVATE")
            except ChannelAccessError as exc:
                logger.warning("SKIP access: %s (%s)", channel, exc)
                self.monitor.add_skipped(channel, "ACCESS_ERROR")
                self.monitor.add_collected(self.root_seed, channel, depth, 0, "ACCESS_ERROR")
            except Exception as exc:
                logger.exception("Error on %s: %s", channel, exc)
                self.monitor.add_skipped(channel, f"ERROR:{type(exc).__name__}")
                self.monitor.add_collected(self.root_seed, channel, depth, 0, "ERROR")

        if not queue:
            logger.info("Collector END - queue empty.")
        elif channels_done >= self.max_channels:
            logger.info("Collector END - max_channels reached (%s).", self.max_channels)
        else:
            logger.info("Collector END - max_time reached.")

        exporter = GraphExporter(
            self.graph,
            self.project_path / "graph",
            flags=self.config.export_flags(),
        )
        paths = exporter.export_all()
        logger.info("Exported: %s", paths)
        logger.info("Stats: %s", self.graph.stats())

        self.monitor.update_api_requests(self.handler.n_requests)
        self.monitor.stop()
        return self.project_path

    async def _process_channel(
        self,
        channel: str,
        depth: int,
        parent: str,
        queue: Deque[Tuple[str, int, str]],
    ) -> None:
        logger.info("Processing %s (depth=%s, parent=%s)", channel, depth, parent)

        entity = await self.handler.resolve_channel(channel)
        info = await self.handler.get_channel_info(entity)
        src_id = self.graph.add_channel_node(
            channel, depth=depth, is_seed=(depth == 0), info=info
        )

        if parent and parent != "SEED":
            parent_id = parent.lower() if parent.startswith("@") else parent
            if parent_id not in self.graph.nodes:
                self.graph.add_channel_node(parent, depth=max(0, depth - 1))
            if parent_id in self.graph.nodes:
                self.graph.add_edge(parent_id, src_id, "mention")

        msg_count = 0
        async for message in self.handler.iter_messages(entity, limit=self.max_messages):
            msg_count += 1
            self.saver.save_message(channel, message)

            extracted = self.extractor.extract_message_entities(message)
            ts = int(message.date.timestamp()) if getattr(message, "date", None) else None

            for mentioned in extracted.channels:
                dst = self.graph.add_channel_node(mentioned, depth=depth + 1)
                self.graph.add_edge(src_id, dst, "mention", timestamp=ts)

                if depth + 1 <= self.max_depth:
                    mkey = mentioned.lower()
                    if mkey not in self.visited:
                        queue.append((mentioned, depth + 1, channel))
                        self.monitor.add_scheduled(mentioned, depth + 1, channel)

            if extracted.forwarded_from:
                fwd_id = extracted.forwarded_from
                self.graph.add_node(fwd_id, "forward_ref", depth=depth + 1)
                self.graph.add_edge(src_id, fwd_id, "forward", timestamp=ts)

                if fwd_id.startswith("@") and depth + 1 <= self.max_depth:
                    if fwd_id.lower() not in self.visited:
                        queue.append((fwd_id, depth + 1, channel))
                        self.monitor.add_scheduled(fwd_id, depth + 1, channel)

            for url in extracted.urls:
                uid = f"url:{url}"
                self.graph.add_node(uid, "url", depth=depth, url=url)
                self.graph.add_edge(src_id, uid, "shares_url", timestamp=ts)

            for onion in extracted.onions:
                oid = f"onion:{onion}"
                self.graph.add_node(oid, "onion", depth=depth, url=onion)
                self.graph.add_edge(src_id, oid, "posts_onion", timestamp=ts)

            for wallet in extracted.wallets:
                wid = f"wallet:{wallet}"
                self.graph.add_node(wid, "wallet", depth=depth, address=wallet)
                self.graph.add_edge(src_id, wid, "shares_wallet", timestamp=ts)

        self.monitor.add_collected(self.root_seed, channel, depth, msg_count, "OK")
        logger.info("Done %s - messages=%s queue=%s", channel, msg_count, len(queue))

