"""Find 'telegram' contexts and nearby @handles in raw market HTML."""

from __future__ import annotations

import re
from pathlib import Path

ROOTS = [
    Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\dataset"),
    Path(r"C:\Users\carme\OneDrive\Desktop\da stampare\Nexus"),
]
_AT = re.compile(r"@([A-Za-z][A-Za-z0-9_]{3,31})")
_TME = re.compile(r"(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{3,31})", re.I)


def main() -> None:
    contexts = []
    handles = {}
    n_tg = 0
    scanned = 0
    for root in ROOTS:
        for p in root.rglob("*.html"):
            scanned += 1
            try:
                raw = p.read_bytes()[:1_500_000]
            except OSError:
                continue
            low = raw.lower()
            if b"telegram" not in low and b"t.me" not in low:
                continue
            n_tg += 1
            text = raw.decode("utf-8", errors="ignore")
            for m in _TME.finditer(text):
                h = m.group(1).lower()
                handles[h] = handles.get(h, 0) + 1
            # contexts around telegram word
            for m in re.finditer(r".{0,60}telegram.{0,80}", text, re.I):
                ctx = " ".join(m.group(0).split())
                if len(contexts) < 30:
                    contexts.append((str(p), ctx))
                for am in _AT.finditer(ctx):
                    h = am.group(1).lower()
                    handles[h] = handles.get(h, 0) + 1
            if scanned % 4000 == 0:
                print(f"scanned={scanned} telegram_files={n_tg} handles={len(handles)}", flush=True)

    print(f"DONE scanned={scanned} telegram_files={n_tg} handles={len(handles)}", flush=True)
    print("--- top handles ---")
    for h, c in sorted(handles.items(), key=lambda x: -x[1])[:40]:
        print(f"  @{h} n={c}")
    print("--- sample contexts ---")
    for path, ctx in contexts[:15]:
        print(path)
        print(" ", ctx[:200])
        print()


if __name__ == "__main__":
    main()
