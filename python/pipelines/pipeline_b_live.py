"""
PIPELINE B — Live Telegram Discovery

Entry for multi-seed expansion via Telethon on public channels.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import List, Optional

from collector.telegram_collector import TelegramCollector
from collector.telegram_handler import TelegramHandler
from utils.config import Configuration
from utils.seeds import get_seeds

logger = logging.getLogger("CRATOR-TG")


async def run_pipeline_b(
    seeds: Optional[List[str]] = None,
    config_path: Optional[str] = None,
    project_path: Optional[str | Path] = None,
    dry_run: bool = False,
) -> Path:
    """
    Execute Pipeline B end-to-end.

    :param seeds: optional override of resources/seeds.txt
    :param config_path: optional path to crator_tg.yml
    :param project_path: optional output directory
    :param dry_run: use MockTelegramHandler (no network / no API keys)
    :return: path to the run project folder
    """
    config = Configuration(config_path)
    seed_list = seeds if seeds is not None else get_seeds()

    if not seed_list:
        raise ValueError(
            "No seeds found. Add public @channels to resources/seeds.txt "
            "or pass seeds=[...] / use --dry-run."
        )

    mode = "DRY-RUN" if dry_run else "LIVE"
    logger.info("PIPELINE B [%s] — %s seed(s): %s", mode, len(seed_list), ", ".join(seed_list))

    if dry_run:
        from collector.mock_handler import MockTelegramHandler

        handler = MockTelegramHandler(config)
    else:
        handler = TelegramHandler(config)

    await handler.connect()

    try:
        collector = TelegramCollector(
            seeds=seed_list,
            handler=handler,
            config=config,
            project_path=project_path,
        )
        out = await collector.start()
        info = collector.get_info()
        logger.info("PIPELINE B complete — %s", info)
        print(f"\n=== PIPELINE B RESULT [{mode}] ===")
        for k, v in info.items():
            print(f"  {k}: {v}")
        print(f"  output: {out}")
        return out
    finally:
        await handler.disconnect()


def main(
    seeds: Optional[List[str]] = None,
    config_path: Optional[str] = None,
    dry_run: bool = False,
) -> Path:
    return asyncio.run(run_pipeline_b(seeds=seeds, config_path=config_path, dry_run=dry_run))


if __name__ == "__main__":
    main()
