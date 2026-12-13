"""Configuration loader for CRATOR-TG (singleton, YAML + env overrides)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # optional at import time
    load_dotenv = None

# crator-tg/ root
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RESOURCE_DIR = ROOT_DIR / "resources"
DEFAULT_YML = RESOURCE_DIR / "crator_tg.yml"


class Configuration:
    """Singleton configuration, mirrors Multiseeds utils.config.Configuration."""

    _instance: Optional["Configuration"] = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, yml_path: Optional[str] = None):
        # Allow re-init when an explicit yml path is provided (e.g. smoke config).
        if getattr(self, "_initialized", False) and yml_path is None:
            return

        self.crator_path = Path(yml_path) if yml_path else DEFAULT_YML
        if not self.crator_path.is_file():
            raise FileNotFoundError(f"Invalid path: '{self.crator_path}' does not exist.")

        env_path = RESOURCE_DIR / ".env"
        if load_dotenv and env_path.is_file():
            load_dotenv(env_path)

        self.last_checked_time: Optional[float] = None
        self.config: dict[str, Any] = {}
        self.load_yaml()
        self._initialized = True

    def is_updated(self) -> bool:
        file_modified_time = os.path.getmtime(self.crator_path)
        if not self.last_checked_time:
            self.last_checked_time = file_modified_time
            return True
        if file_modified_time > self.last_checked_time:
            self.last_checked_time = file_modified_time
            return True
        return False

    def load_yaml(self) -> None:
        if self.is_updated():
            with open(self.crator_path, "r", encoding="utf-8") as fh:
                self.config = yaml.safe_load(fh) or {}

    def project_name(self) -> str:
        return self.config.get("project_name", "crator-tg-run")

    def data_dir(self) -> Path:
        raw = self.config.get("data_directory", "data")
        path = Path(raw)
        if not path.is_absolute():
            path = ROOT_DIR / path
        return path

    def _collector(self) -> dict:
        return self.config.get("collector", {}) or {}

    def depth(self) -> int:
        return int(self._collector().get("depth", 2))

    def max_channels(self) -> int:
        return int(self._collector().get("max_channels", 50))

    def max_messages_per_channel(self) -> int:
        return int(self._collector().get("max_messages_per_channel", 100))

    def max_time(self) -> int:
        return int(self._collector().get("max_time", 3600))

    def wait_request(self) -> float:
        return float(self._collector().get("wait_request", 1.0))

    def public_only(self) -> bool:
        return bool(self._collector().get("public_only", True))

    def _telegram(self) -> dict:
        return self.config.get("telegram", {}) or {}

    def api_id(self) -> Optional[int]:
        env = os.getenv("TG_API_ID")
        if env:
            return int(env)
        val = self._telegram().get("api_id")
        return int(val) if val is not None else None

    def api_hash(self) -> Optional[str]:
        env = os.getenv("TG_API_HASH")
        if env:
            return env
        return self._telegram().get("api_hash")

    def session_name(self) -> str:
        return os.getenv("TG_SESSION") or self._telegram().get("session_name", "crator_tg_session")

    def session_dir(self) -> Path:
        raw = self._telegram().get("session_dir", "resources/sessions")
        path = Path(raw)
        if not path.is_absolute():
            path = ROOT_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    def session_path(self) -> str:
        return str(self.session_dir() / self.session_name())

    def proxy(self) -> Optional[str]:
        return os.getenv("TG_PROXY") or self._telegram().get("proxy")

    def export_flags(self) -> dict:
        return self.config.get("export", {"csv": True, "json": True, "gexf": True, "graphml": True})
