"""Fast Telegram seed extraction from large HTML directories."""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

_TME = re.compile(
    r"(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})(?:/\d+)?",
    re.I,
)
_BLOCK = {
    "telegram", "telegrampassport", "gif", "img", "stickers", "botfather",
    "durov", "joinchat", "addstickers", "share", "proxy", "socks", "iv",
    "protonmail", "gmail", "example", "domain", "placeholder", "username",
    "admin", "test", "http", "https", "www", "mailto", "localhost",
    "setlanguage", "contest", "telegramtips",
}
_TEXT_EXT = {".html", ".htm", ".txt", ".csv", ".json", ".jsonl", ".log", ".md"}
_SKIP = {".git", "__pycache__", ".venv", "venv", "node_modules", "sessions"}


def main() -> int:
    # Usage: script DIR [DIR...] OUT_DIR MIN_COUNT
    if len(sys.argv) < 4:
        print("Usage: fast_dir_seed_extract.py DIR [DIR...] OUT_DIR MIN_COUNT")
        return 2

    roots = [Path(p) for p in sys.argv[1:-2]]
    out_dir = Path(sys.argv[-2])
    min_count = int(sys.argv[-1])
    basename = "seeds_from_raw_dirs"

    counts: dict[str, int] = defaultdict(int)
    cats: dict[str, set] = defaultdict(set)
    sources: dict[str, list] = defaultdict(list)
    scanned = hits = 0

    files: list[Path] = []
    for root in roots:
        if not root.exists():
            print(f"MISSING {root}", flush=True)
            continue
        print(f"indexing {root} ...", flush=True)
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            if any(part in _SKIP for part in p.parts):
                continue
            if p.suffix.lower() not in _TEXT_EXT:
                continue
            files.append(p)

    total = len(files)
    print(f"files_to_scan={total}", flush=True)

    for fp in files:
        scanned += 1
        try:
            size = fp.stat().st_size
            if size > 8_000_000 or size == 0:
                continue
            raw = fp.read_bytes()
        except OSError:
            continue

        low = raw.lower()
        if b"t.me/" not in low and b"telegram.me/" not in low:
            if scanned % 2000 == 0:
                print(f"scanned {scanned}/{total} seeds={len(counts)} hits={hits}", flush=True)
            continue

        text = raw.decode("utf-8", errors="ignore")
        found = {m.group(1).lower() for m in _TME.finditer(text)}
        found = {
            n for n in found
            if n not in _BLOCK and not n.endswith("bot") and len(n) >= 4
        }
        if not found:
            continue
        hits += 1

        cat = "root"
        rel = str(fp)
        for root in roots:
            try:
                rel_p = fp.relative_to(root)
                cat = rel_p.parts[0] if rel_p.parts else root.name
                rel = str(rel_p)
                break
            except ValueError:
                continue

        for name in found:
            seed = f"@{name}"
            counts[seed] += 1
            cats[seed].add(cat)
            if len(sources[seed]) < 5 and rel not in sources[seed]:
                sources[seed].append(rel)

        if scanned % 2000 == 0:
            print(f"scanned {scanned}/{total} seeds={len(counts)} hits={hits}", flush=True)

    ranked = sorted(
        ((s, c) for s, c in counts.items() if c >= min_count),
        key=lambda x: (-x[1], x[0]),
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    txt = out_dir / f"{basename}.txt"
    csv_p = out_dir / f"{basename}.csv"
    js_p = out_dir / f"{basename}.json"

    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("# Seeds from raw dirs\n")
        for r in roots:
            fh.write(f"# source: {r}\n")
        fh.write(
            f"# scanned={scanned} hits={hits} min_count={min_count} unique={len(ranked)}\n"
        )
        for s, _ in ranked:
            fh.write(s + "\n")

    with open(csv_p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "count", "categories", "sample_sources"])
        for s, c in ranked:
            w.writerow([s, c, "|".join(sorted(cats[s])), "|".join(sources[s])])

    payload = {
        "meta": {
            "sources": [str(r) for r in roots],
            "files_scanned": scanned,
            "files_with_hits": hits,
            "unique_seeds": len(ranked),
            "min_count": min_count,
        },
        "seeds": [
            {
                "seed": s,
                "count": c,
                "categories": sorted(cats[s]),
                "sample_sources": sources[s],
            }
            for s, c in ranked
        ],
    }
    with open(js_p, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    print(f"DONE unique={len(ranked)} -> {txt}", flush=True)
    for s, c in ranked[:40]:
        print(f"  {s:30s} n={c:5d} [{','.join(sorted(cats[s]))}]", flush=True)

    merge_files = [
        out_dir / "seeds_from_dataset.txt",
        out_dir / "seeds_from_clean_dataset.txt",
        out_dir / "seeds_from_darkweb_db.txt",
        txt,
    ]
    seen = set()
    ordered = []
    for f in merge_files:
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if not s.startswith("@"):
                s = "@" + s
            k = s.lower()
            if k not in seen:
                seen.add(k)
                ordered.append(k)
    merged = out_dir / "seeds.txt"
    merged.write_text(
        "# CRATOR-TG Pipeline B seeds (merged all sources)\n"
        + "\n".join(ordered)
        + "\n",
        encoding="utf-8",
    )
    print(f"MERGED {len(ordered)} -> {merged}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
