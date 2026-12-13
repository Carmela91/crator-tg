"""
CRATOR-TG environment check.

Usage (from crator-tg/python):
  python setup_check.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.config import RESOURCE_DIR, Configuration
from utils.seeds import get_seeds


def main() -> int:
    print("=== CRATOR-TG setup check ===\n")
    ok = True

    # Config
    try:
        cfg = Configuration()
        print(f"[OK] config: {cfg.crator_path}")
        print(f"     depth={cfg.depth()} max_channels={cfg.max_channels()} "
              f"max_msgs={cfg.max_messages_per_channel()} public_only={cfg.public_only()}")
        print(f"     data_dir={cfg.data_dir()}")
    except Exception as exc:
        print(f"[FAIL] config: {exc}")
        ok = False
        cfg = None

    # .env / credentials
    env_path = RESOURCE_DIR / ".env"
    if env_path.is_file():
        print(f"[OK] .env found: {env_path}")
    else:
        print(f"[WARN] .env missing — copy resources/.env.example → resources/.env")
        print("       Live Pipeline B needs TG_API_ID + TG_API_HASH from https://my.telegram.org")
        ok = False if False else ok  # warn only; dry-run still works

    if cfg:
        api_id = cfg.api_id()
        api_hash = cfg.api_hash()
        if api_id and api_hash:
            print(f"[OK] API credentials loaded (api_id={api_id})")
        else:
            print("[WARN] TG_API_ID / TG_API_HASH not set — live mode unavailable, use --dry-run")

    # Seeds
    try:
        seeds = get_seeds()
        if seeds:
            print(f"[OK] seeds ({len(seeds)}): {', '.join(seeds)}")
        else:
            print("[WARN] seeds.txt has no active seeds (only comments)")
            print("       Add @channel lines or run: python crator_tg.py --dry-run")
    except Exception as exc:
        print(f"[FAIL] seeds: {exc}")
        ok = False

    # Dependencies
    for mod in ("telethon", "yaml", "dotenv", "networkx"):
        try:
            __import__(mod if mod != "yaml" else "yaml")
            if mod == "dotenv":
                __import__("dotenv")
            print(f"[OK] python package: {mod}")
        except ImportError:
            print(f"[FAIL] missing package: {mod}  → pip install -r requirements.txt")
            ok = False

    # Sessions dir
    if cfg:
        sdir = cfg.session_dir()
        print(f"[OK] session dir: {sdir}")

    print()
    if cfg and cfg.api_id() and cfg.api_hash() and get_seeds():
        print("Ready for LIVE run:  python crator_tg.py")
    else:
        print("Ready for DRY-RUN:   python crator_tg.py --dry-run")
        print("After .env + seeds:  python crator_tg.py")
    return 0 if ok else 0  # always 0; informational


if __name__ == "__main__":
    raise SystemExit(main())
