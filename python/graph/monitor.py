"""Runtime monitor — CSV snapshots like Multiseeds CrawlerMonitor."""

from __future__ import annotations

import csv
import logging
import os
import threading
import time
from pathlib import Path
from typing import List, Tuple

logger = logging.getLogger("CRATOR-TG")
SCHEDULE_TIME = 60


class GraphMonitor:
    def __init__(self, project_path: str | Path):
        self.project_path = Path(project_path)
        self.stop_flag = False

        monitor_path = self.project_path / "monitor"
        monitor_path.mkdir(parents=True, exist_ok=True)

        self.collected_path = monitor_path / "collected.csv"
        self.scheduled_path = monitor_path / "scheduled.csv"
        self.skipped_path = monitor_path / "skipped.csv"

        self._init_header(self.collected_path, ["timestamp", "seed", "channel", "depth", "messages", "status"])
        self._init_header(self.scheduled_path, ["timestamp", "channel", "depth", "from_channel"])
        self._init_header(self.skipped_path, ["timestamp", "channel", "reason"])

        self.collected: List[Tuple] = []
        self.scheduled: List[Tuple] = []
        self.skipped: List[Tuple] = []

        self._prev_c = self._prev_s = self._prev_k = 0
        self.api_requests = 0

    def _init_header(self, path: Path, headers: list) -> None:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(headers)

    def _save(self, path: Path, rows: list) -> None:
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                # rewrite header + rows
                if path == self.collected_path:
                    writer.writerow(["timestamp", "seed", "channel", "depth", "messages", "status"])
                elif path == self.scheduled_path:
                    writer.writerow(["timestamp", "channel", "depth", "from_channel"])
                else:
                    writer.writerow(["timestamp", "channel", "reason"])
                writer.writerows(rows)
        except OSError as exc:
            logger.error("MONITOR save failed %s: %s", path, exc)

    def add_collected(self, seed: str, channel: str, depth: int, messages: int, status: str) -> None:
        self.collected.append((int(time.time()), seed, channel, depth, messages, status))

    def add_scheduled(self, channel: str, depth: int, from_channel: str) -> None:
        self.scheduled.append((int(time.time()), channel, depth, from_channel))

    def add_skipped(self, channel: str, reason: str) -> None:
        self.skipped.append((int(time.time()), channel, reason))

    def update_api_requests(self, n: int) -> None:
        self.api_requests = n

    def get_info(self) -> dict:
        ok = sum(1 for r in self.collected if r[5] == "OK")
        return {
            "collected_ok": ok,
            "collected_total": len(self.collected),
            "scheduled": len(self.scheduled),
            "skipped": len(self.skipped),
            "api_requests": self.api_requests,
        }

    def save_data(self) -> None:
        if len(self.collected) > self._prev_c:
            self._save(self.collected_path, self.collected)
            self._prev_c = len(self.collected)
        if len(self.scheduled) > self._prev_s:
            self._save(self.scheduled_path, self.scheduled)
            self._prev_s = len(self.scheduled)
        if len(self.skipped) > self._prev_k:
            self._save(self.skipped_path, self.skipped)
            self._prev_k = len(self.skipped)

    def _loop(self) -> None:
        while not self.stop_flag:
            self.save_data()
            time.sleep(SCHEDULE_TIME)

    def start_scheduling(self) -> None:
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self) -> None:
        self.stop_flag = True
        self.save_data()
