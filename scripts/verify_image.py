#!/usr/bin/env python3
"""Confirm every manifest repo builds and passes its tests on JDK 8 inside the image.

This is protocol step 4 (docs/00 section 12, P2). By default each repo's JDK 8 tests
are re-run in a fresh container with no network: `docker build` has network access, so
a test that downloads at run time passes in the build log but fails in the sandbox.
--repeats N re-runs each repo N times and flags any result that changes between runs.
A repo that fails or flakes must be removed from the manifest before `prereg/hash.sh`,
and the removal logged as a deviation.

    python scripts/verify_image.py tasks/pilot.yaml [--repeats 3] [--image TAG] [--task ID]
    python scripts/verify_image.py tasks/pilot.yaml --from-build-logs   # build-time logs only
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from legacybench.manifest import Manifest  # noqa: E402
from legacybench.scorers.gates import (  # noqa: E402
    build_success,
    counts_from_evidence,
    executed_test_ids,
    parse_surefire,
)

SPLIT = "<<<LEGACYBENCH-EVIDENCE>>>"


def docker_sh(image: str, cmd: str, timeout: int) -> str:
    res = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", image, "bash", "-lc", cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return (res.stdout or "") + (res.stderr or "")


def run_once(image: str, image_dir: str) -> dict:
    cmd = (
        f"cp -r {image_dir} /tmp/r && cd /tmp/r && export JAVA_HOME=$JAVA8_HOME && "
        "mvn -B -o org.jacoco:jacoco-maven-plugin:0.8.12:prepare-agent test 2>&1 | tail -n 3000; "
        f"echo '{SPLIT}'; python3 /opt/legacybench/evidence.py tests /tmp/r"
    )
    out = docker_sh(image, cmd, timeout=3600)
    log, _, evidence = out.partition(SPLIT)
    counts = counts_from_evidence(evidence) or parse_surefire(log)
    return {"build": build_success(log), "counts": counts, "ids": executed_test_ids(evidence)}


def from_build_log(image: str, image_id: str) -> dict:
    log = docker_sh(image, f"cat /opt/baselines/{image_id}.log", timeout=120)
    evidence = docker_sh(image, f"cat /opt/baselines/{image_id}.tests.txt 2>/dev/null", timeout=120)
    counts = counts_from_evidence(evidence) or parse_surefire(log)
    return {"build": build_success(log), "counts": counts, "ids": executed_test_ids(evidence)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--image", default="legacybench/java-migration:pilot-v0")
    ap.add_argument("--repeats", type=int, default=1, help="fresh offline runs per repo; results must agree")
    ap.add_argument("--from-build-logs", action="store_true", help="read build-time logs instead of re-running (network was on)")
    ap.add_argument("--task", action="append", help="only these task ids (repeatable)")
    args = ap.parse_args()

    m = Manifest.load(args.manifest)
    tasks = [t for t in m.tasks if not args.task or t.id in args.task]
    bad = 0
    print(f"{'task':60} {'runs':>4} {'build':>5} {'tests_run':>9} {'baseline':>8} {'stable':>6} {'ok':>3}")
    for t in tasks:
        image_id = t.image_dir.rsplit("/", 1)[-1]
        if args.from_build_logs:
            runs = [from_build_log(args.image, image_id)]
        else:
            runs = [run_once(args.image, t.image_dir) for _ in range(args.repeats)]
        ok_each = [
            r["build"] and r["counts"] is not None and r["counts"].passed_all and r["counts"].tests_run >= t.baseline.tests_run
            for r in runs
        ]
        stable = len({(r["build"], r["counts"], frozenset(r["ids"])) for r in runs}) == 1
        ok = all(ok_each) and stable
        bad += 0 if ok else 1
        first = runs[0]
        run = first["counts"].tests_run if first["counts"] else -1
        print(
            f"{t.id:60} {len(runs):4d} {str(all(r['build'] for r in runs)):>5} {run:9d} "
            f"{t.baseline.tests_run:8d} {'yes' if stable else 'NO':>6} {'yes' if ok else 'NO':>3}"
        )
    if bad:
        print(f"\n{bad} repo(s) failed or changed between runs. Remove them from the manifest and log the deviation.")
        return 1
    print(f"\nAll {len(tasks)} repos reproduce their JDK 8 baseline offline, {args.repeats} of {args.repeats} runs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
