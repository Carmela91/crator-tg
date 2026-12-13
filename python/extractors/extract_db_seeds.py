"""Extract Telegram seeds from darkweb_research.db and merge into seeds.txt."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

_TME = re.compile(
    r"(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})(?:/\d+)?",
    re.I,
)
_MENTION = re.compile(r"(?<![A-Za-z0-9._])@([A-Za-z][A-Za-z0-9_]{3,31})\b")
_BLOCK = {
    "telegram", "telegrampassport", "gif", "img", "stickers", "botfather",
    "durov", "joinchat", "addstickers", "share", "proxy", "socks", "iv",
    "protonmail", "gmail", "example", "domain", "placeholder", "username",
    "admin", "test", "http", "https", "www", "mailto", "localhost",
    "setlanguage", "contest", "telegramtips",
}


def valid(name: str) -> bool:
    n = name.lower()
    return not (n in _BLOCK or n.endswith("bot") or len(n) < 4)


def main() -> int:
    db = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\carme\OneDrive\Desktop\darkweb_research.db")
    out_dir = Path(
        sys.argv[2]
        if len(sys.argv) > 2
        else Path(__file__).resolve().parent.parent.parent / "resources"
    )
    min_count = int(sys.argv[3]) if len(sys.argv) > 3 else 1

    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    cur = con.cursor()

    rooms = {r[0]: r[1] for r in cur.execute("SELECT id, name FROM rooms")}
    print("rooms:", rooms)

    cols = [c[1] for c in cur.execute("PRAGMA table_info(products)")]
    print("product_cols:", cols)

    rows = cur.execute(
        "SELECT id, room_id, title, price FROM products"
    ).fetchall()
    print(f"products={len(rows)}")

    counts: dict[str, int] = defaultdict(int)
    cats: dict[str, set] = defaultdict(set)
    sources: dict[str, list] = defaultdict(list)
    hits = 0

    for pid, room_id, title, price in rows:
        text = f"{title or ''}\n{price or ''}"
        low = text.lower()
        if "t.me" not in low and "telegram.me" not in low and "@" not in text:
            continue
        found = {m.group(1) for m in _TME.finditer(text)}
        if "t.me" in low or "telegram" in low:
            found |= {m.group(1) for m in _MENTION.finditer(text)}
        found = {n for n in found if valid(n)}
        if not found:
            continue
        hits += 1
        cat = rooms.get(room_id, f"room_{room_id}")
        src = f"products:{pid}"
        for name in found:
            seed = f"@{name.lower()}"
            counts[seed] += 1
            cats[seed].add(str(cat))
            if len(sources[seed]) < 5 and src not in sources[seed]:
                sources[seed].append(src)

    # also scan room names
    for rid, name in rooms.items():
        found = {m.group(1) for m in _TME.finditer(name or "")}
        found |= {m.group(1) for m in _MENTION.finditer(name or "")}
        for n in found:
            if not valid(n):
                continue
            seed = f"@{n.lower()}"
            counts[seed] += 1
            cats[seed].add("rooms")
            sources[seed].append(f"rooms:{rid}")

    con.close()

    ranked = sorted(
        ((s, c) for s, c in counts.items() if c >= min_count),
        key=lambda x: (-x[1], x[0]),
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "seeds_from_darkweb_db"
    txt = out_dir / f"{stem}.txt"
    csv_p = out_dir / f"{stem}.csv"
    js_p = out_dir / f"{stem}.json"

    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("# Seeds from darkweb_research.db (raw SQLite)\n")
        fh.write(f"# source: {db}\n")
        fh.write(
            f"# products={len(rows)} hits={hits} min_count={min_count} unique={len(ranked)}\n"
        )
        for s, _ in ranked:
            fh.write(s + "\n")

    with open(csv_p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "count", "categories", "sample_sources"])
        for s, c in ranked:
            w.writerow([s, c, "|".join(sorted(map(str, cats[s]))), "|".join(sources[s])])

    payload = {
        "meta": {
            "source": str(db),
            "products": len(rows),
            "rows_with_hits": hits,
            "unique_seeds": len(ranked),
            "min_count": min_count,
            "rooms": rooms,
        },
        "seeds": [
            {
                "seed": s,
                "count": c,
                "categories": sorted(map(str, cats[s])),
                "sample_sources": sources[s],
            }
            for s, c in ranked
        ],
    }
    with open(js_p, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    print(f"DONE unique={len(ranked)} hit_rows={hits} -> {txt}")
    for s, c in ranked[:50]:
        print(f"  {s:30s} n={c:4d} [{','.join(sorted(map(str, cats[s])))}]")

    # merge all seed sources
    files = [
        out_dir / "seeds_from_dataset.txt",
        out_dir / "seeds_from_clean_dataset.txt",
        txt,
    ]
    seen = set()
    ordered = []
    for f in files:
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
        "# CRATOR-TG Pipeline B seeds (merged)\n"
        "# sources: multiseeds-dataset + clean_dataset.zip + darkweb_research.db\n"
        + "\n".join(ordered)
        + "\n",
        encoding="utf-8",
    )
    print(f"MERGED {len(ordered)} -> {merged}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
