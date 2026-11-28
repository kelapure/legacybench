#!/usr/bin/env python3
"""Bound the spend of a launch before it happens (docs/00 section 12, F3 and D2).

Prints expected and strict dollars per budget line and model from prereg/runplan.yaml,
tasks/pilot.yaml and legacybench/prices.yaml, then applies the launch rule: expected
within the line's allocation, strict within allocation plus reserve. Exits 1 when the
rule fails. Run it before every scored command.

    python scripts/preflight_cost.py [--line probe] [--spent-usd 12.40]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from legacybench.analysis.budget import launch_problems, plan_bounds  # noqa: E402
from legacybench.ledger import load_prices  # noqa: E402
from legacybench.manifest import Manifest  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runplan", default=str(ROOT / "prereg" / "runplan.yaml"))
    ap.add_argument("--manifest", default=str(ROOT / "tasks" / "pilot.yaml"))
    ap.add_argument("--line", action="append", help="only these budget lines (repeatable)")
    ap.add_argument("--spent-usd", type=float, default=0.0, help="spend so far, from the ledger")
    args = ap.parse_args()

    runplan = yaml.safe_load(open(args.runplan))
    bounds = plan_bounds(runplan, Manifest.load(args.manifest), load_prices(), args.line)
    alloc = runplan["allocations_usd"]
    print(f"{'line':12} {'model':28} {'samples':>7} {'expected $':>10} {'strict $':>9}")
    for line in dict.fromkeys(b.line for b in bounds):
        rows = [b for b in bounds if b.line == line]
        for b in rows:
            print(f"{line:12} {b.model:28} {b.samples:7d} {b.expected_usd:10.2f} {b.strict_usd:9.2f}")
        print(f"{line:12} {'total':28} {'':7} {sum(b.expected_usd for b in rows):10.2f} {sum(b.strict_usd for b in rows):9.2f}"
              f"   allocation {alloc[line]:.2f}, + reserve {alloc[line] + alloc.get('reserve', 0):.2f}")
    print(f"{'all lines':41} {sum(b.expected_usd for b in bounds):10.2f} {sum(b.strict_usd for b in bounds):9.2f}"
          f"   budget {runplan['budget_usd']:.2f}, spent {args.spent_usd:.2f}")
    problems = launch_problems(bounds, runplan, args.spent_usd)
    for p in problems:
        print("LAUNCH RULE FAILS:", p)
    if not problems:
        print("launch rule: OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
