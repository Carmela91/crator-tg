"""
PIPELINE A — Dataset-based analysis (stub for v1.1)

Will ingest offline Telegram page dumps / datasets into the same GraphBuilder
used by Pipeline B. Not implemented in v1 (Pipeline B only).
"""

from __future__ import annotations

import logging

logger = logging.getLogger("CRATOR-TG")


def run_pipeline_a(*args, **kwargs):
    raise NotImplementedError(
        "Pipeline A (dataset-based) is planned for v1.1. "
        "Use Pipeline B for live discovery, or seed_bridge to extract seeds "
        "from Multiseeds dumps."
    )


if __name__ == "__main__":
    run_pipeline_a()
