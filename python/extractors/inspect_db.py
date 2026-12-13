"""Inspect SQLite schema for darkweb_research.db."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


def main() -> int:
    db = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\carme\OneDrive\Desktop\darkweb_research.db")
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    cur = con.cursor()
    print(f"DB: {db} size={db.stat().st_size}")
    tables = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    print("tables:", [t[0] for t in tables])
    for (name,) in tables:
        cols = cur.execute(f'PRAGMA table_info("{name}")').fetchall()
        n = cur.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        print(f"\n=== {name} rows={n} ===")
        for c in cols:
            print(f"  col: {c[1]} type={c[2]}")
        row = cur.execute(f'SELECT * FROM "{name}" LIMIT 1').fetchone()
        if row:
            for col, val in zip([c[1] for c in cols], row):
                s = str(val)
                if len(s) > 200:
                    s = s[:200] + "..."
                print(f"  sample.{col}={s!r}")
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
