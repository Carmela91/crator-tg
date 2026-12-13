"""
Extract Telegram channel seeds from Multiseeds / offline datasets.

Produces ready-to-use seed files for Pipeline B:
  - seeds_from_dataset.txt   (@username one per line)
  - seeds_from_dataset.csv   (seed, count, categories, sample_sources)
  - seeds_from_dataset.json  (full stats)

Usage (from crator-tg/python):
  python -m extractors.dataset_seed_extractor "C:\\path\\to\\multiseeds-dataset"
  python -m extractors.dataset_seed_extractor PATH -o ..\\resources --min-count 2
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extractors.entity_extractor import EntityExtractor
from utils.seeds import normalize_seed

_TEXT_SUFFIXES = {
    ".txt", ".html", ".htm", ".csv", ".json", ".jsonl", ".log", ".md", ".xml",
}
_SKIP_DIR_NAMES = {
    ".git", "__pycache__", ".venv", "venv", "node_modules",
    ".pytest_cache", "sessions", ".idea", ".vs",
}
_BLOCKLIST = {
    "telegram", "telegrampassport", "gif", "img", "stickers", "botfather",
    "durov", "telegramtips", "contest", "joinchat", "addstickers",
    "share", "proxy", "socks", "iv", "setlanguage",
    # common false positives in web/darkweb page text
    "protonmail", "gmail", "outlook", "hotmail", "yahoo", "example",
    "domain", "dominio", "placeholder", "username", "password", "email",
    "admin", "root", "test", "null", "none", "http", "https", "www",
    "comcast", "exchange", "xmpp", "seusite", "localhost", "mailto",
}
_USER_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")


@dataclass
class SeedStat:
    seed: str
    count: int = 0
    categories: Set[str] = field(default_factory=set)
    sources: List[str] = field(default_factory=list)

    def add(self, category: str, source: str, max_sources: int = 5) -> None:
        self.count += 1
        if category:
            self.categories.add(category)
        if len(self.sources) < max_sources and source not in self.sources:
            self.sources.append(source)


def _should_skip(path: Path) -> bool:
    return any(part in _SKIP_DIR_NAMES for part in path.parts)


def _category_of(path: Path, root: Path) -> str:
    try:
        rel = path.relative_to(root)
        if len(rel.parts) >= 2:
            return rel.parts[0]
        return "root"
    except ValueError:
        return "unknown"


def _is_valid_seed(seed: str) -> bool:
    if not seed or not seed.startswith("@"):
        return False
    name = seed[1:]
    if name.lower() in _BLOCKLIST:
        return False
    if name.lower().endswith("bot"):
        return False
    return bool(_USER_RE.match(name))


def iter_text_files(root: Path, recursive: bool = True) -> Iterable[Path]:
    files = root.rglob("*") if recursive else root.glob("*")
    for fp in files:
        if not fp.is_file() or _should_skip(fp):
            continue
        if fp.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        if fp.name.upper() == "README.TXT":
            continue
        yield fp


def _category_from_name(name: str) -> str:
    """Infer category from clean_dataset style names: droga_123.html / hacking_9.html."""
    base = Path(name).name
    m = re.match(r"([A-Za-z0-9_-]+?)_\d+\.", base)
    if m:
        return m.group(1)
    return "root"


def _ingest_text(
    text: str,
    category: str,
    source_label: str,
    extractor: EntityExtractor,
    stats: Dict[str, SeedStat],
    max_sources_per_seed: int,
) -> bool:
    """Return True if any channel entity was found (pre-filter)."""
    entities = extractor.extract_from_text(text)
    if not entities.channels:
        return False
    for ch in set(entities.channels):
        norm = normalize_seed(ch)
        if not norm or not _is_valid_seed(norm):
            continue
        key = norm.lower()
        if key not in stats:
            stats[key] = SeedStat(seed=norm)
        stats[key].add(category, source_label, max_sources=max_sources_per_seed)
    return True


def _extract_from_zip(
    zip_path: Path,
    extractor: EntityExtractor,
    stats: Dict[str, SeedStat],
    max_sources_per_seed: int,
) -> Tuple[int, int, int]:
    import zipfile

    files_scanned = 0
    files_with_hits = 0
    bytes_read = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if name.endswith("/") or info.is_dir():
                continue
            lower = name.lower()
            if not any(lower.endswith(ext) for ext in _TEXT_SUFFIXES):
                continue
            if info.file_size > 30_000_000:
                continue
            try:
                text = zf.read(info).decode("utf-8", errors="ignore")
            except Exception:
                continue

            files_scanned += 1
            bytes_read += len(text)
            cat = _category_from_name(name)
            if _ingest_text(text, cat, name, extractor, stats, max_sources_per_seed):
                files_with_hits += 1
            if files_scanned % 1000 == 0:
                print(f"  ... scanned {files_scanned} zip members, seeds so far {len(stats)}")

    return files_scanned, files_with_hits, bytes_read


def extract_from_dataset(
    source: str | Path,
    recursive: bool = True,
    min_count: int = 1,
    max_sources_per_seed: int = 5,
) -> Tuple[List[SeedStat], dict]:
    root = Path(source)
    if not root.exists():
        raise FileNotFoundError(f"Path not found: {root}")

    extractor = EntityExtractor()
    stats: Dict[str, SeedStat] = {}
    files_scanned = 0
    files_with_hits = 0
    bytes_read = 0

    # ZIP archive (normalized dumps like clean_dataset.zip)
    if root.is_file() and root.suffix.lower() == ".zip":
        files_scanned, files_with_hits, bytes_read = _extract_from_zip(
            root, extractor, stats, max_sources_per_seed
        )
    else:
        if root.is_file():
            paths: List[Path] = [root]
        else:
            paths = list(iter_text_files(root, recursive=recursive))

        base = root if root.is_dir() else root.parent

        for fp in paths:
            try:
                size = fp.stat().st_size
                if size > 30_000_000:
                    continue
                text = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            files_scanned += 1
            bytes_read += len(text)
            cat = _category_of(fp, base)
            try:
                rel = str(fp.relative_to(base))
            except ValueError:
                rel = str(fp)

            if _ingest_text(text, cat, rel, extractor, stats, max_sources_per_seed):
                files_with_hits += 1

    ranked = sorted(stats.values(), key=lambda s: (-s.count, s.seed.lower()))
    ranked = [s for s in ranked if s.count >= min_count]

    meta = {
        "source": str(root),
        "files_scanned": files_scanned,
        "files_with_hits": files_with_hits,
        "bytes_read": bytes_read,
        "unique_seeds": len(ranked),
        "min_count": min_count,
    }
    return ranked, meta


def write_outputs(
    ranked: List[SeedStat],
    meta: dict,
    out_dir: str | Path,
    basename: str = "seeds_from_dataset",
) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    txt_path = out / f"{basename}.txt"
    csv_path = out / f"{basename}.csv"
    json_path = out / f"{basename}.json"

    with open(txt_path, "w", encoding="utf-8") as fh:
        fh.write("# CRATOR-TG seeds extracted from dataset\n")
        fh.write(f"# source: {meta.get('source')}\n")
        fh.write(
            f"# unique_seeds: {meta.get('unique_seeds')} "
            f"min_count={meta.get('min_count')}\n"
        )
        fh.write("# format: one @username per line — ready for Pipeline B\n")
        for s in ranked:
            fh.write(s.seed + "\n")

    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["seed", "count", "categories", "sample_sources"])
        for s in ranked:
            writer.writerow([
                s.seed,
                s.count,
                "|".join(sorted(s.categories)),
                "|".join(s.sources),
            ])

    payload = {
        "meta": meta,
        "seeds": [
            {
                "seed": s.seed,
                "count": s.count,
                "categories": sorted(s.categories),
                "sample_sources": s.sources,
            }
            for s in ranked
        ],
    }
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    return {"txt": str(txt_path), "csv": str(csv_path), "json": str(json_path)}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract Telegram @channel seeds from offline datasets"
    )
    parser.add_argument("source", help="Dataset file or directory")
    parser.add_argument("-o", "--output-dir", default=None, help="Output directory")
    parser.add_argument("--basename", default="seeds_from_dataset")
    parser.add_argument("--min-count", type=int, default=1)
    parser.add_argument("--top", type=int, default=0, help="Keep top N seeds (0=all)")
    parser.add_argument(
        "--copy-to-seeds",
        action="store_true",
        help="Also write resources/seeds.txt for Pipeline B",
    )
    args = parser.parse_args(argv)

    if args.output_dir:
        out_dir = Path(args.output_dir)
    else:
        out_dir = Path(__file__).resolve().parent.parent.parent / "resources"

    print(f"Scanning: {args.source}")
    ranked, meta = extract_from_dataset(args.source, min_count=args.min_count)
    if args.top and args.top > 0:
        ranked = ranked[: args.top]
        meta["unique_seeds"] = len(ranked)
        meta["top"] = args.top

    paths = write_outputs(ranked, meta, out_dir, basename=args.basename)

    print(f"files_scanned  : {meta['files_scanned']}")
    print(f"files_with_hits: {meta['files_with_hits']}")
    print(f"unique_seeds   : {meta['unique_seeds']}")
    print("Wrote:")
    for k, v in paths.items():
        print(f"  [{k}] {v}")

    print("\nTop 20 seeds:")
    for s in ranked[:20]:
        cats = ",".join(sorted(s.categories)) or "-"
        print(f"  {s.seed:30s}  n={s.count:4d}  [{cats}]")

    if args.copy_to_seeds:
        seeds_txt = out_dir / "seeds.txt"
        with open(seeds_txt, "w", encoding="utf-8") as fh:
            fh.write("# Auto-filled from dataset — public channels for Pipeline B\n")
            fh.write(f"# source: {meta.get('source')}\n")
            for s in ranked:
                fh.write(s.seed + "\n")
        print(f"\nAlso wrote active seeds -> {seeds_txt}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

