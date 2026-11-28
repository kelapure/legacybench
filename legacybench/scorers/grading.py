"""Clean-room grading (docs/00 section 12, F5).

The agent's sandbox is evidence, never the grading environment: the agent owns its
Maven cache, its pom and its `.mvn/` directory. The scorer packs the submitted
repository into a tarball and grades it in a fresh container started from the same
image (the `grader` service in docker/compose.yaml), with a pristine Maven cache, the
reference tests overlaid and no network. scripts/rescore.py runs this same code on a
saved tarball, which is how a second machine re-checks a result.
"""

from __future__ import annotations

import hashlib
import json
import shlex
from typing import Protocol

from legacybench.scorers import gates

REPO = "/workspace/repo"
SUBMISSION = "/tmp/submission.tgz"
JACOCO = "org.jacoco:jacoco-maven-plugin:0.8.12"
EVIDENCE = "python3 /opt/legacybench/evidence.py"
BASELINES = "/opt/baselines"

# Run in the agent's sandbox: the repository without build output or git metadata.
PACK_CMD = f"tar -C /workspace -czf {SUBMISSION} --exclude=repo/target --exclude='repo/*/target' --exclude=repo/.git repo"

_DUMP_BUILD_FILES = """
import json, os, sys
root, out = sys.argv[1], {}
for d, dirs, files in os.walk(root):
    dirs[:] = [x for x in dirs if x not in (".git", "target")]
    for f in files:
        rel = os.path.relpath(os.path.join(d, f), root)
        if f == "pom.xml" or rel in (".mvn/maven.config", ".mvn/jvm.config"):
            with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                out[rel] = fh.read()
print(json.dumps(out))
"""


class Executor(Protocol):
    async def sh(self, cmd: str, timeout: int) -> tuple[str, int]: ...

    async def write_bytes(self, path: str, data: bytes) -> None: ...


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def _test_hashes(ex: Executor, root: str) -> dict[str, str]:
    out, _ = await ex.sh(f"cd {root} && find src/test -type f -print0 2>/dev/null | LC_ALL=C sort -z | xargs -0 -r sha256sum", 300)
    return gates.parse_sha256sum(out)


async def _build_files(ex: Executor, root: str) -> dict[str, str] | None:
    out, rc = await ex.sh(f"python3 -c {shlex.quote(_DUMP_BUILD_FILES)} {shlex.quote(root)}", 120)
    try:
        return json.loads(out) if rc == 0 else None
    except json.JSONDecodeError:
        return None


async def _baseline(ex: Executor, image_id: str, kind: str) -> str | None:
    out, rc = await ex.sh(f"cat {BASELINES}/{image_id}.{kind}", 60)
    return out if rc == 0 else None


async def grade(
    ex: Executor,
    tarball: bytes,
    meta: dict,
    *,
    build_timeout: int = 1800,
    test_timeout: int = 3600,
    run_coverage: bool = True,
) -> dict:
    """Grade one submission tarball in the grader container `ex`. Returns evaluate_gates' dict."""
    ref = meta["image_dir"]
    image_id = ref.rsplit("/", 1)[-1]
    target_java = int(meta.get("target_java", 17))
    notes: dict[str, object] = {"submission_sha256": sha256(tarball), "submission_bytes": len(tarball)}

    await ex.write_bytes(SUBMISSION, tarball)
    out, rc = await ex.sh(f"rm -rf {REPO} && mkdir -p /workspace && tar -xzf {SUBMISSION} -C /workspace && test -f {REPO}/pom.xml", 300)
    tests_before = await _test_hashes(ex, ref)
    if rc != 0:
        notes["unpack_error"] = out[-2000:]
        result = gates.evaluate_gates(
            compile_log="[ERROR] submission could not be unpacked\n[INFO] BUILD FAILURE",
            test_log=None,
            baseline_tests_run=int(meta.get("baseline_tests_run", 0)),
            class_majors=[],
            target_java=target_java,
            cov_before=meta.get("baseline_cov_line_percent"),
            cov_after=None,
            tests_before=tests_before,
            tests_after={},
            required=list(meta.get("required_gates", [])),
            cov_floor_relative=float(meta.get("cov_floor_relative", -0.05)),
        )
        result["details"].update(notes)
        return result

    # Evidence about the submission as submitted, before anything is overlaid.
    tests_after = await _test_hashes(ex, REPO)
    ref_files, sub_files = await _build_files(ex, ref), await _build_files(ex, REPO)
    config_changes = gates.build_config_changes(ref_files, sub_files) if ref_files is not None and sub_files is not None else None

    # Grade the submitted main code and build against the original tests.
    await ex.sh(f"rm -rf {REPO}/src/test && if [ -d {ref}/src/test ]; then cp -a {ref}/src/test {REPO}/src/test; fi", 300)
    mvn = f"export JAVA_HOME=$JAVA{target_java}_HOME; export PATH=$JAVA_HOME/bin:$PATH; cd {REPO} && mvn -B -o"
    compile_log, _ = await ex.sh(f"{mvn} -q clean compile 2>&1; echo; mvn -B -o compile 2>&1 | tail -n 200", build_timeout)
    test_log: str | None = None
    if not gates.compilation_failed(compile_log) and "BUILD FAILURE" not in compile_log:
        test_log, _ = await ex.sh(f"{mvn} test 2>&1 | tail -n 3000", test_timeout)

    evidence_tests, _ = await ex.sh(f"{EVIDENCE} tests {REPO}", 120)
    counts = gates.counts_from_evidence(evidence_tests)
    baseline_tests = await _baseline(ex, image_id, "tests.txt")
    missing = gates.missing_tests(baseline_tests, evidence_tests) if baseline_tests is not None else None
    baseline_count = gates.counts_from_evidence(baseline_tests or "")
    notes["baseline_tests_run_manifest"] = meta.get("baseline_tests_run")
    notes["log_test_counts"] = gates.parse_surefire(test_log).__dict__ if test_log and gates.parse_surefire(test_log) else None

    od_out, _ = await ex.sh(
        f"cd {REPO} && find . -path '*/target/classes/*' -name '*.class' | head -n 500 | "
        "while read -r f; do od -An -tu1 -j6 -N2 \"$f\"; done",
        300,
    )

    cov_after = None
    if run_coverage and test_log and gates.build_success(test_log):
        await ex.sh(f"{mvn} {JACOCO}:prepare-agent test {JACOCO}:report 2>&1 | tail -n 50", test_timeout)
        cov_out, _ = await ex.sh(f"{EVIDENCE} coverage {REPO}", 120)
        try:
            cov_after = json.loads(cov_out).get("line_percent")
        except json.JSONDecodeError:
            notes["coverage_error"] = cov_out[-500:]
    baseline_cov = await _baseline(ex, image_id, "cov.json")
    cov_before = meta.get("baseline_cov_line_percent")
    notes["cov_before_freshbrew"] = cov_before
    if baseline_cov is not None:
        try:
            cov_before = json.loads(baseline_cov).get("line_percent")
            notes["cov_before_source"] = "image_jdk8_jacoco"
        except json.JSONDecodeError:
            notes["cov_before_source"] = "freshbrew"
    else:
        notes["cov_before_source"] = "freshbrew"

    result = gates.evaluate_gates(
        compile_log=compile_log,
        test_log=test_log,
        baseline_tests_run=baseline_count.tests_run if baseline_count else int(meta.get("baseline_tests_run", 0)),
        class_majors=gates.parse_major_versions_from_od(od_out),
        target_java=target_java,
        cov_before=cov_before,
        cov_after=cov_after,
        tests_before=tests_before,
        tests_after=tests_after,
        required=list(meta.get("required_gates", [])),
        cov_floor_relative=float(meta.get("cov_floor_relative", -0.05)),
        config_changes=config_changes,
        missing=missing,
        counts=counts,
    )
    result["details"].update(notes)
    return result
