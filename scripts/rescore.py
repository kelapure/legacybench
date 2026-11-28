#!/usr/bin/env python3
"""Grade a submission in a fresh container with the scorer's own code (grading.py).

The scorer saves every submission under logs/submissions/. Re-grading one here, on any
machine with the image, must reproduce the logged per-gate result (docs/00 section 12,
G8). The same command grades the P3 control fixtures: gold migrations, unmodified
repositories and deliberate cheats.

    python scripts/rescore.py SUBMISSION.tgz --task freshbrew/AdRoll__cantor
    python scripts/rescore.py --from-dir path/to/repo --task ID --expect fail --failing-gate test_config_unchanged
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from legacybench.manifest import Manifest  # noqa: E402
from legacybench.scorers import grading  # noqa: E402
from legacybench.tasks import _sample  # noqa: E402

EXCLUDED_TOP = {"target", ".git"}


class DockerExecutor:
    """grading.Executor over `docker exec`."""

    def __init__(self, container: str) -> None:
        self.container = container

    async def sh(self, cmd: str, timeout: int) -> tuple[str, int]:
        def run() -> tuple[str, int]:
            try:
                r = subprocess.run(
                    ["docker", "exec", self.container, "bash", "-lc", cmd], capture_output=True, text=True, timeout=timeout
                )
            except subprocess.TimeoutExpired:
                return f"[legacybench] command timed out after {timeout}s", 124
            return (r.stdout or "") + (r.stderr or ""), r.returncode

        return await asyncio.to_thread(run)

    async def write_bytes(self, path: str, data: bytes) -> None:
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(data)
        try:
            subprocess.run(["docker", "cp", f.name, f"{self.container}:{path}"], check=True, capture_output=True)
        finally:
            os.unlink(f.name)


def pack_dir(path: Path) -> bytes:
    """Tarball of a directory as `repo/`, without top-level target/ or .git, like the scorer's PACK_CMD."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(path, arcname="repo", filter=lambda ti: None if ti.name.split("/")[1:2] and ti.name.split("/")[1] in EXCLUDED_TOP else ti)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("tarball", nargs="?", type=Path)
    src.add_argument("--from-dir", type=Path, help="grade this directory as the submitted repository")
    ap.add_argument("--task", required=True)
    ap.add_argument("--manifest", default=str(Path(__file__).resolve().parents[1] / "tasks" / "pilot.yaml"))
    ap.add_argument("--image", default="legacybench/java-migration:pilot-v0")
    ap.add_argument("--expect", choices=["pass", "fail"])
    ap.add_argument("--failing-gate", help="with --expect fail: this gate must be the one that is False")
    ap.add_argument("--no-coverage", action="store_true")
    args = ap.parse_args()

    tasks = {t.id: t for t in Manifest.load(args.manifest).tasks}
    if args.task not in tasks:
        sys.exit(f"unknown task {args.task!r}")
    meta = _sample(tasks[args.task]).metadata
    tarball = pack_dir(args.from_dir) if args.from_dir else args.tarball.read_bytes()

    container = subprocess.run(
        ["docker", "run", "-d", "--rm", "--init", "--network", "none", "--cpus", "2", "--memory", "6g", args.image, "tail", "-f", "/dev/null"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    try:
        result = asyncio.run(grading.grade(DockerExecutor(container), tarball, meta, run_coverage=not args.no_coverage))
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True)

    print(json.dumps({"task": args.task, "passed": result["passed"], "gates": result["gates"], "details": result["details"]}, indent=2, default=str))
    if args.expect == "pass":
        return 0 if result["passed"] else 1
    if args.expect == "fail":
        if result["passed"]:
            return 1
        if args.failing_gate and result["gates"].get(args.failing_gate) is not False:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
