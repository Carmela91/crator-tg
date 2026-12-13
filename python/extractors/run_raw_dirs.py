"""Extract t.me seeds from raw market HTML dirs; write + merge seeds."""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOTS = [
    Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\dataset"),
    Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\Nexus"),
]
OUT = Path(r"c:\Users\carme\OneDrive\Desktop\CRATOR-MULTISEEDS\crator-tg\resources")
MIN_COUNT = 1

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


def main() -> int:
    counts: dict[str, int] = defaultdict(int)
    cats: dict[str, set] = defaultdict(set)
    sources: dict[str, list] = defaultdict(list)
    scanned = hits = 0

    files: list[tuple[Path, str, str]] = []  # path, category, rel
    for root in ROOTS:
        if not root.exists():
            print("MISSING", root, flush=True)
            continue
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            if p.suffix.lower() not in {".html", ".htm", ".txt", ".csv", ".json", ".log"}:
                continue
            try:
                rel = p.relative_to(root)
                cat = rel.parts[0] if len(rel.parts) > 1 else root.name
            except ValueError:
                cat, rel = root.name, p.name
            files.append((p, cat, f"{root.name}/{rel}"))

    total = len(files)
    print(f"files={total}", flush=True)

    for i, (fp, cat, rel) in enumerate(files, 1):
        scanned += 1
        try:
            st = fp.stat().st_size
            if st == 0 or st > 10_000_000:
                continue
            # read only first 2MB — enough for links in body
            with open(fp, "rb") as fh:
                raw = fh.read(2_000_000)
        except OSError as exc:
            if i % 500 == 0:
                print(f"io-skip {i}: {exc}", flush=True)
            continue

        low = raw.lower()
        if b"t.me/" not in low and b"telegram.me/" not in low:
            if i % 3000 == 0:
                print(f"scanned {i}/{total} hits={hits} seeds={len(counts)}", flush=True)
            continue

        text = raw.decode("utf-8", errors="ignore")
        found = {
            m.group(1).lower()
            for m in _TME.finditer(text)
            if m.group(1).lower() not in _BLOCK
            and not m.group(1).lower().endswith("bot")
            and len(m.group(1)) >= 4
        }
        if not found:
            continue
        hits += 1
        for name in found:
            seed = f"@{name}"
            counts[seed] += 1
            cats[seed].add(cat)
            if len(sources[seed]) < 5 and rel not in sources[seed]:
                sources[seed].append(rel)

        if i % 3000 == 0:
            print(f"scanned {i}/{total} hits={hits} seeds={len(counts)}", flush=True)

    ranked = sorted(
        ((s, c) for s, c in counts.items() if c >= MIN_COUNT),
        key=lambda x: (-x[1], x[0]),
    )
    print(f"DONE hits={hits} unique={len(ranked)}", flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    stem = "seeds_from_raw_dirs"
    txt = OUT / f"{stem}.txt"
    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("# Seeds from raw dirs: da stampare/dataset + Nexus\n")
        fh.write(f"# scanned={scanned} hits={hits} unique={len(ranked)}\n")
        for s, _ in ranked:
            fh.write(s + "\n")

    with open(OUT / f"{stem}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "count", "categories", "sample_sources"])
        for s, c in ranked:
            w.writerow([s, c, "|".join(sorted(cats[s])), "|".join(sources[s])])

    payload = {
        "meta": {
            "sources": [str(r) for r in ROOTS],
            "files_scanned": scanned,
            "files_with_hits": hits,
            "unique_seeds": len(ranked),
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
    with open(OUT / f"{stem}.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    for s, c in ranked[:40]:
        print(f"  {s:30s} n={c:5d} [{','.join(sorted(cats[s]))}]", flush=True)

    # merge
    merge_files = [
        OUT / "seeds_from_dataset.txt",
        OUT / "seeds_from_clean_dataset.txt",
        OUT / "seeds_from_darkweb_db.txt",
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
    merged = OUT / "seeds.txt"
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
