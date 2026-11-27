"""CLI entry for local / CI Silver runs (Bronze Excel fixtures).

Databricks: ``notebooks/media/01_run_silver_all_channels.py`` against UC tables.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from common.logging_setup import configure_logging, get_logger  # noqa: E402
from common.paths import data_assets_root  # noqa: E402
from media.adapters.registry import CHANNEL_KEYS  # noqa: E402
from media.jobs.local_runner import run_all_local, run_channel_local  # noqa: E402

configure_logging()
log = get_logger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Sobeys media Silver pipeline (local)")
    parser.add_argument("--channel", choices=[*CHANNEL_KEYS, "all"], default="all")
    parser.add_argument("--output", default=str(ROOT / "output"))
    parser.add_argument(
        "--data-assets",
        default=str(data_assets_root(ROOT)),
        help="Root containing Bronze/ and Reference_Data/",
    )
    parser.add_argument(
        "--log-level",
        default=os.environ.get("SOBEYS_LOG_LEVEL", "INFO"),
        help="DEBUG | INFO | WARNING | ERROR",
    )
    args = parser.parse_args()
    logging.getLogger().setLevel(getattr(logging, args.log_level.upper(), logging.INFO))

    output = Path(args.output)
    data_assets = Path(args.data_assets)
    log.info(
        "CLI start channel=%s data_assets=%s output=%s",
        args.channel,
        data_assets,
        output,
    )

    if args.channel == "all":
        results = run_all_local(data_assets, ROOT, output)
    else:
        results = [
            run_channel_local(
                project_root=data_assets,
                pipeline_root=ROOT,
                channel_key=args.channel,
                output_root=output,
            )
        ]

    print(json.dumps(results, indent=2, default=str))
    if any(r.get("status") != "SUCCEEDED" for r in results):
        log.error("One or more channels failed")
        sys.exit(1)
    log.info("CLI complete — all requested channels SUCCEEDED")


if __name__ == "__main__":
    main()
