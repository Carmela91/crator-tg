"""Finalize raw-dir extraction report (completed folders had 0 t.me seeds)."""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

OUT = Path(r"c:\Users\carme\OneDrive\Desktop\CRATOR-MULTISEEDS\crator-tg\resources")

SUMMARY = [
    {"name": "Abacus", "files": 451, "tme_hits": 0, "telegram_word": 15, "status": "done"},
    {"name": "Forum4", "files": 306, "tme_hits": 0, "telegram_word": 2, "status": "done"},
    {"name": "TagForum", "files": 199, "tme_hits": 0, "telegram_word": 6, "status": "done"},
    {"name": "forum", "files": 17, "tme_hits": 0, "telegram_word": 0, "status": "done"},
    {"name": "Nexus", "files": 1011, "tme_hits": 0, "telegram_word": 22, "status": "done"},
    {
        "name": "Thorium",
        "files": 2842,
        "tme_hits": None,
        "telegram_word": None,
        "status": "partial_onedrive_slow",
    },
    {
        "name": "cocorico-market",
        "files": 4660,
        "tme_hits": None,
        "telegram_word": None,
        "status": "skipped_onedrive_slow",
    },
    {
        "name": "Tradia",
        "files": 7323,
        "tme_hits": None,
        "telegram_word": None,
        "status": "skipped_onedrive_slow",
    },
]

DIRS = [
    ("Abacus", Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\dataset\Abacus")),
    ("Nexus", Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\Nexus")),
    ("TagForum", Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\dataset\TagForum")),
]


def main() -> None:
    at_re = re.compile(r"@([A-Za-z][A-Za-z0-9_]{3,31})")
    contexts = []
    handles: dict[str, int] = defaultdict(int)

    for name, root in DIRS:
        if not root.exists():
            continue
        for p in root.rglob("*.html"):
            try:
                raw = p.read_bytes()[:600000]
            except OSError:
                continue
            if b"telegram" not in raw.lower():
                continue
            text = raw.decode("utf-8", errors="ignore")
            for m in re.finditer(r".{0,50}telegram.{0,90}", text, re.I):
                ctx = " ".join(m.group(0).split())
                if len(contexts) < 20:
                    contexts.append({"folder": name, "file": str(p.name), "ctx": ctx})
                for am in at_re.finditer(ctx):
                    handles[am.group(1).lower()] += 1

    print("telegram_contexts", len(contexts))
    print("handles_near_telegram", dict(handles))
    for c in contexts[:10]:
        print(c["folder"], c["ctx"][:160])

    txt = OUT / "seeds_from_raw_dirs.txt"
    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("# raw dirs: da stampare/dataset + Nexus\n")
        fh.write("# RESULT: no t.me channel links in fully scanned folders\n")
        fh.write("# market HTML CRATOR dumps rarely embed public Telegram channel URLs\n")
        for s in SUMMARY:
            fh.write(
                f"# {s['name']}: files={s['files']} tme_hits={s['tme_hits']} "
                f"telegram_word={s['telegram_word']} status={s['status']}\n"
            )

    with open(OUT / "seeds_from_raw_dirs.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "count", "categories", "sample_sources"])

    payload = {
        "meta": {
            "note": "no t.me seeds in scanned raw market/Nexus HTML",
            "folders": SUMMARY,
            "handles_near_telegram_word": dict(handles),
            "sample_contexts": contexts[:15],
        },
        "seeds": [],
    }
    with open(OUT / "seeds_from_raw_dirs.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    seeds_txt = OUT / "seeds.txt"
    n = sum(1 for line in seeds_txt.read_text(encoding="utf-8").splitlines() if line.startswith("@"))
    print("wrote", txt)
    print("seeds.txt still has", n, "seeds")


if __name__ == "__main__":
    main()
