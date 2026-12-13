"""Fast Telegram seed extraction from large HTML zips (t.me focused)."""

from __future__ import annotations

import csv
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

_TME = re.compile(
    r"(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})(?:/\d+)?",
    re.I,
)
_CAT = re.compile(r"([A-Za-z0-9_-]+?)_\d+\.")
_BLOCK = {
    "telegram", "telegrampassport", "gif", "img", "stickers", "botfather",
    "durov", "joinchat", "addstickers", "share", "proxy", "socks", "iv",
    "protonmail", "gmail", "example", "domain", "placeholder", "username",
    "admin", "test", "http", "https", "www", "mailto", "localhost",
    "setlanguage", "contest", "telegramtips",
}


def main() -> int:
    zip_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    min_count = int(sys.argv[3]) if len(sys.argv) > 3 else 2

    counts: dict[str, int] = defaultdict(int)
    cats: dict[str, set] = defaultdict(set)
    sources: dict[str, list] = defaultdict(list)
    scanned = hits = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        members = [
            i for i in zf.infolist()
            if (not i.is_dir()) and i.filename.lower().endswith((".html", ".htm", ".txt"))
        ]
        total = len(members)
        print(f"members={total}", flush=True)
        for info in members:
            scanned += 1
            if info.file_size > 5_000_000:
                continue
            try:
                raw = zf.read(info)
            except Exception:
                continue
            low = raw.lower()
            if b"t.me/" not in low and b"telegram.me/" not in low:
                continue
            text = raw.decode("utf-8", errors="ignore")
            found = {m.group(1) for m in _TME.finditer(text)}
            if not found:
                continue
            hits += 1
            base = Path(info.filename).name
            cm = _CAT.match(base)
            cat = cm.group(1) if cm else "root"
            for name in found:
                n = name.lower()
                if n in _BLOCK or n.endswith("bot"):
                    continue
                seed = f"@{n}"
                counts[seed] += 1
                cats[seed].add(cat)
                if len(sources[seed]) < 5 and info.filename not in sources[seed]:
                    sources[seed].append(info.filename)
            if scanned % 1000 == 0:
                print(f"scanned {scanned}/{total} seeds={len(counts)} hits={hits}", flush=True)

    ranked = sorted(
        ((s, c) for s, c in counts.items() if c >= min_count),
        key=lambda x: (-x[1], x[0]),
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "seeds_from_clean_dataset"
    txt = out_dir / f"{stem}.txt"
    csv_p = out_dir / f"{stem}.csv"
    js_p = out_dir / f"{stem}.json"

    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("# Seeds from clean_dataset.zip\n")
        fh.write(f"# source: {zip_path}\n")
        fh.write(f"# scanned={scanned} hits={hits} min_count={min_count} unique={len(ranked)}\n")
        for s, _ in ranked:
            fh.write(s + "\n")

    with open(csv_p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "count", "categories", "sample_sources"])
        for s, c in ranked:
            w.writerow([s, c, "|".join(sorted(cats[s])), "|".join(sources[s])])

    payload = {
        "meta": {
            "source": str(zip_path),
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
    for s, c in ranked[:30]:
        print(f"  {s:30s} n={c:4d} [{','.join(sorted(cats[s]))}]", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
