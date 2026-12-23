"""CLI entry point for the offline State & Simulation Digital Twin."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .twin import (
    DEFAULT_MEMORY_HEADROOM_RATIO,
    simulate_host_drain,
    simulate_tp01_logon_storm,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run offline AVD Digital Twin simulations ($0).")
    parser.add_argument("--c11", required=True, type=Path, help="Path to redacted C11 JSON")
    parser.add_argument("--c25", required=True, type=Path, help="Path to redacted C25 JSON")
    parser.add_argument("--c27", required=True, type=Path, help="Path to redacted C27 JSON")
    parser.add_argument("--pool", required=True, help="Redacted hostPool pseudonym (e.g. hp-89ab12cd)")
    parser.add_argument("--drain", type=int, default=1, help="Number of hosts to drain")
    parser.add_argument("--iops-ceiling", type=float, default=None, help="Storage IOPS ceiling")
    parser.add_argument(
        "--memory-headroom",
        type=float,
        default=DEFAULT_MEMORY_HEADROOM_RATIO,
        help="Host memory headroom ratio (default 0.60 per Advisor user-facing target; 0.85 opt-in)",
    )
    parser.add_argument(
        "--max-logon-p95",
        type=float,
        default=None,
        help="Optional operator/baseline logon p95 ceiling in seconds (no universal published threshold)",
    )
    parser.add_argument("--now", default=None, help="Fixed UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)")
    args = parser.parse_args(argv)

    c11 = json.loads(args.c11.read_text(encoding="utf-8"))
    c25 = json.loads(args.c25.read_text(encoding="utf-8"))
    c27 = json.loads(args.c27.read_text(encoding="utf-8"))
    now_utc = (
        datetime.fromisoformat(args.now.replace("Z", "+00:00")).astimezone(timezone.utc)
        if args.now
        else None
    )

    result = {
        "hostDrain": simulate_host_drain(
            c11,
            c25,
            c27,
            host_pool_id=args.pool,
            drain_count=args.drain,
            memory_headroom_ratio=args.memory_headroom,
            now_utc=now_utc,
        ),
        "tp01LogonStorm": simulate_tp01_logon_storm(
            c11,
            c25,
            c27,
            host_pool_id=args.pool,
            storage_iops_ceiling=args.iops_ceiling,
            max_logon_p95_seconds=args.max_logon_p95,
            now_utc=now_utc,
        ),
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
