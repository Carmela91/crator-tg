"""
CRATOR-TG orchestrator — Pipeline B entry point.

Usage (from crator-tg/python):
  python setup_check.py
  python crator_tg.py --dry-run
  python crator_tg.py --seeds @telegram
  python crator_tg.py --config ../resources/crator_tg.yml
  python crator_tg.py --bridge-scan ..\\..\\crator-multiseed
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path

# Ensure python/ is on path when launched directly
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipelines.pipeline_b_live import run_pipeline_b


def init_logger() -> None:
    root = Path(__file__).resolve().parent.parent
    log_directory = root / "log"
    log_directory.mkdir(parents=True, exist_ok=True)

    today_tms = datetime.now().strftime("%Y%m%dT%H%M%S")
    logfile_path = log_directory / f"crator_tg_{today_tms}.log"

    logger = logging.getLogger("CRATOR-TG")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    file_handler = logging.FileHandler(logfile_path, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter("%(asctime)s:%(levelname)s:%(message)s"))
    logger.addHandler(file_handler)

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter("%(levelname)s | %(message)s"))
    logger.addHandler(console)

    logger.info("CRATOR-TG - START")
    logger.info("Log file: %s", logfile_path)


def parse_args():
    parser = argparse.ArgumentParser(
        description="CRATOR-TG Pipeline B — Live / Dry-run Telegram Discovery"
    )
    parser.add_argument(
        "--seeds",
        nargs="*",
        default=None,
        help="Optional seed list (@channel). Default: resources/seeds.txt",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to crator_tg.yml",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Offline Pipeline B with mock Telegram data (no API keys needed)",
    )
    parser.add_argument(
        "--bridge-scan",
        default=None,
        metavar="PATH",
        help="Legacy simple scan for t.me/@ seeds → resources/seeds_bridged.txt",
    )
    parser.add_argument(
        "--extract-seeds",
        default=None,
        metavar="PATH",
        help="Extract ranked Telegram seeds from dataset → resources/seeds_from_dataset.*",
    )
    parser.add_argument(
        "--min-count",
        type=int,
        default=2,
        help="With --extract-seeds: keep seeds seen in at least N files (default 2)",
    )
    parser.add_argument(
        "--copy-to-seeds",
        action="store_true",
        help="With --extract-seeds: also write resources/seeds.txt for Pipeline B",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Run setup_check and exit",
    )
    return parser.parse_args()


def run_bridge_scan(source: str) -> Path:
    from extractors.seed_bridge import extract_seeds_from_path, write_seeds
    from utils.config import RESOURCE_DIR

    logger = logging.getLogger("CRATOR-TG")
    seeds = extract_seeds_from_path(source)
    out = RESOURCE_DIR / "seeds_bridged.txt"
    write_seeds(seeds, out)
    logger.info("Bridge scan found %s seed(s) → %s", len(seeds), out)
    for s in seeds:
        print(s)
    return out


def run_extract_seeds(source: str, min_count: int, copy_to_seeds: bool) -> Path:
    from extractors.dataset_seed_extractor import extract_from_dataset, write_outputs
    from utils.config import RESOURCE_DIR

    logger = logging.getLogger("CRATOR-TG")
    ranked, meta = extract_from_dataset(source, min_count=min_count)
    paths = write_outputs(ranked, meta, RESOURCE_DIR, basename="seeds_from_dataset")
    logger.info(
        "Extracted %s seeds (min_count=%s) from %s files → %s",
        meta["unique_seeds"],
        min_count,
        meta["files_scanned"],
        paths["txt"],
    )
    if copy_to_seeds:
        seeds_txt = RESOURCE_DIR / "seeds.txt"
        with open(seeds_txt, "w", encoding="utf-8") as fh:
            fh.write("# CRATOR-TG Pipeline B seeds (from dataset extraction)\n")
            fh.write(f"# source: {meta.get('source')}\n")
            fh.write(f"# min_count: {min_count}\n")
            for s in ranked:
                fh.write(s.seed + "\n")
        logger.info("Active seeds.txt updated: %s (%s seeds)", seeds_txt, len(ranked))
        print(f"seeds.txt ready: {seeds_txt}")
    return Path(paths["txt"])


def main():
    args = parse_args()

    if args.check:
        from setup_check import main as check_main

        raise SystemExit(check_main())

    init_logger()
    logger = logging.getLogger("CRATOR-TG")

    try:
        if args.extract_seeds:
            out = run_extract_seeds(
                args.extract_seeds,
                min_count=args.min_count,
                copy_to_seeds=args.copy_to_seeds,
            )
            print(f"\nSeed file ready: {out}")
            return

        if args.bridge_scan:
            out = run_bridge_scan(args.bridge_scan)
            print(f"\nBridge output: {out}")
            return

        config_path = args.config
        if args.dry_run and config_path is None:
            smoke = Path(__file__).resolve().parent.parent / "resources" / "crator_tg_smoke.yml"
            if smoke.is_file():
                config_path = str(smoke)

        seeds = args.seeds
        if args.dry_run and not seeds:
            seeds = ["@seed_alpha"]

        out = asyncio.run(
            run_pipeline_b(
                seeds=seeds,
                config_path=config_path,
                dry_run=args.dry_run,
            )
        )
        logger.info("CRATOR-TG - END | output=%s", out)
        print(f"\nDone. Results in: {out}")
    except Exception as exc:
        logger.exception("CRATOR-TG failed: %s", exc)
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
