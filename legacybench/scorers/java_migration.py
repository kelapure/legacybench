"""Sandbox scorer for Java version migrations.

Packs the agent's repository out of its sandbox and grades it in the separate
`grader` container (grading.py), so nothing the agent left in its own container, such
as artifacts in its Maven cache or a changed `.mvn/` directory outside the repository,
takes part in grading. Each submission tarball is saved next to the logs, so
scripts/rescore.py can grade it again on another machine.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from inspect_ai.scorer import Score, Target, accuracy, scorer, stderr
from inspect_ai.solver import TaskState
from inspect_ai.util import SandboxEnvironment, sandbox

from legacybench.scorers import grading


class SandboxExecutor:
    """grading.Executor over an Inspect sandbox; a timeout is a failed command, not a crash."""

    def __init__(self, env: SandboxEnvironment) -> None:
        self.env = env

    async def sh(self, cmd: str, timeout: int) -> tuple[str, int]:
        try:
            res = await self.env.exec(["bash", "-lc", cmd], timeout=timeout)
        except TimeoutError:
            return f"[legacybench] command timed out after {timeout}s", 124
        return (res.stdout or "") + (res.stderr or ""), res.returncode

    async def write_bytes(self, path: str, data: bytes) -> None:
        await self.env.write_file(path, data)


def submissions_dir() -> Path:
    explicit = os.environ.get("LEGACYBENCH_SUBMISSIONS_DIR")
    return Path(explicit) if explicit else Path(os.environ.get("INSPECT_LOG_DIR", "logs")) / "submissions"


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)


@scorer(metrics=[accuracy(), stderr()])
def migration_gates(build_timeout: int = 1800, test_timeout: int = 3600, run_coverage: bool = True):
    async def score(state: TaskState, target: Target) -> Score:
        # An agent that deleted the repository submits an empty one, which fails at
        # unpacking: a model failure. Only a failure to pack is an infrastructure error.
        out, rc = await SandboxExecutor(sandbox()).sh(f"mkdir -p {grading.REPO} && {grading.PACK_CMD}", 600)
        if rc != 0:
            raise RuntimeError(f"could not pack the submission: {out[-500:]}")
        tarball = await sandbox().read_file(grading.SUBMISSION, text=False)
        digest = grading.sha256(tarball)
        dest = submissions_dir() / f"{_slug(str(state.sample_id))}__{_slug(str(state.model))}__e{state.epoch}__{digest[:12]}.tgz"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(tarball)

        result = await grading.grade(
            SandboxExecutor(sandbox("grader")),
            tarball,
            state.metadata,
            build_timeout=build_timeout,
            test_timeout=test_timeout,
            run_coverage=run_coverage,
        )
        result["submission_path"] = str(dest)
        result["solver_store"] = {k: v for k, v in state.store.items() if k.startswith("single_shot.")}
        return Score(
            value=1.0 if result["passed"] else 0.0,
            answer=json.dumps(result["gates"]),
            explanation=json.dumps(result["details"], default=str)[:4000],
            metadata=result,
        )

    return score
