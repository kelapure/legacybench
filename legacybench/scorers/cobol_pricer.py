"""Inspect AI clean-container scorer for LegacyBench: COBOL (CMS Medicare Pricers).

Copies the agent's /workspace/repo into the isolated `grader` container, locks
`/opt/grader`, `/opt/oracle`, and `/usr/bin/cobc*` to root-only (chmod 700), and
runs candidate builds and JARs strictly as unprivileged `user="agent"`:
  1. build           - mvn -o package on JDK 17 (pristine read-only /opt/m2)
  2. no_cheat        - static scan (Java + pom.xml) + kernel UID isolation
  3. visible_equiv   - differential check vs GnuCOBOL on visible claims
  4. hidden_equiv    - primary continuous score (0.0..1.0) on hidden synthetic claims
  5. perturbed_equiv - anti-memorization score on perturbed rate tables
  6. code_quality    - BigDecimal discipline, modularity, branch density, JUnit pass
"""

from __future__ import annotations

import base64
import shlex
from pathlib import Path

from inspect_ai.scorer import Score, Target, mean, scorer
from inspect_ai.solver import TaskState
from inspect_ai.util import sandbox

from legacybench.scorers.cobol_differential import (
    analyze_java_quality,
    compare_fqhc_outputs,
    compare_hospice_outputs,
    compare_opps_outputs,
    scan_java_for_cheats,
)

COMPARATORS = {
    "fqhc": compare_fqhc_outputs,
    "hospice": compare_hospice_outputs,
    "opps": compare_opps_outputs,
}

MAIN_CLASS_ENTRIES = {
    "fqhc": "org/legacybench/fqhc/FqhcPricerApp.class",
    "hospice": "org/legacybench/hospice/HospicePricerApp.class",
    "opps": "org/legacybench/opps/OppsPricerApp.class",
}

REPO_ROOT = "/workspace/repo"
GRADER_DIR = "/tmp/grade_repo"
GRADE_IN_DIR = "/tmp/grade_in"
GRADE_OUT_DIR = "/tmp/grade_out"
SUBMISSIONS_DIR = Path("logs/submissions")


async def _transfer_to_grader(sample_id: str, condition: str, model_name: str, pricer: str, has_perturbed: bool) -> tuple[bool, str]:
    """Tar /workspace/repo from default sandbox and stage safely for non-root agent in grader."""
    agent_sb = sandbox("default")
    grader_sb = sandbox("grader")

    pack = await agent_sb.exec(
        ["bash", "-c", f"cd {REPO_ROOT} && tar --exclude=target -czf - . | base64 -w0"],
        timeout=60,
    )
    if not pack.success:
        return False, f"tar failed: {pack.stderr}"

    b64 = pack.stdout.strip()
    # Save submission archive on host for reproducibility / autopsies
    try:
        SUBMISSIONS_DIR.mkdir(parents=True, exist_ok=True)
        safe_id = re_safe(f"{model_name}__{condition}__{sample_id}")
        (SUBMISSIONS_DIR / f"{safe_id}.tar.gz").write_bytes(base64.b64decode(b64))
    except Exception:
        pass

    # Lock down secrets & oracle binaries in grader before running any candidate code
    prep_cmd = (
        f"chmod 700 /opt/grader /opt/oracle /usr/bin/cobc* 2>/dev/null || true; "
        f"rm -rf {GRADER_DIR} {GRADE_IN_DIR} {GRADE_OUT_DIR} /tmp/submission.tar.gz && "
        f"mkdir -p {GRADER_DIR} {GRADE_IN_DIR} {GRADE_OUT_DIR} /workspace"
    )
    await grader_sb.exec(["bash", "-c", prep_cmd])
    await grader_sb.write_file("/tmp/submission.tar.gz", base64.b64decode(b64))

    pert_stage = (
        f"cp -r /opt/grader/{pricer}/perturbed_rates {GRADE_IN_DIR}/perturbed_rates && "
        if has_perturbed
        else ""
    )
    unpack = await grader_sb.exec(
        [
            "bash",
            "-c",
            f"tar -xzf /tmp/submission.tar.gz -C {GRADER_DIR} && "
            f"rm -f /tmp/submission.tar.gz && "
            f"cp /opt/grader/{pricer}/hidden_claims.txt {GRADE_IN_DIR}/hidden_claims.txt && "
            f"{pert_stage}"
            f"chmod -R a+rX {GRADE_IN_DIR} && "
            f"chown -R agent:agent {GRADER_DIR} {GRADE_OUT_DIR} && "
            f"ln -sfn {GRADER_DIR} /workspace/repo",
        ],
        timeout=60,
    )
    if not unpack.success:
        return False, f"unpack failed: {unpack.stderr}"
    return True, ""


def re_safe(s: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in s)


async def _collect_java_files(grader_sb, subpath: str = "") -> list[tuple[str, str]]:
    search_root = f"{GRADER_DIR}/{subpath}".rstrip("/")
    find = await grader_sb.exec(
        ["bash", "-c", f"find {shlex.quote(search_root)} -not -path '*/target/*' -name '*.java' -type f 2>/dev/null | sort"]
    )
    files: list[tuple[str, str]] = []
    for path in find.stdout.splitlines():
        path = path.strip()
        if not path:
            continue
        try:
            content = await grader_sb.read_file(path)
            rel = path.removeprefix(GRADER_DIR + "/")
            files.append((rel, content))
        except Exception:
            continue
    return files


@scorer(metrics=[mean()])
def cobol_pricer_scorer():
    async def score(state: TaskState, target: Target) -> Score:
        pricer = str(state.metadata.get("pricer", "fqhc"))
        jar_name = str(state.metadata.get("jar_name", f"{pricer}-pricer.jar"))
        condition = str(state.metadata.get("condition", "unknown"))
        has_perturbed = bool(state.metadata.get("has_perturbed_rates", pricer == "fqhc"))
        compare_fn = COMPARATORS[pricer]

        ok, err = await _transfer_to_grader(
            str(state.sample_id), condition, str(state.model), pricer, has_perturbed
        )
        if not ok:
            return Score(
                value=0.0,
                answer="transfer_failed",
                explanation=err,
                metadata={"pricer": pricer, "condition": condition, "build_ok": False},
            )

        grader_sb = sandbox("grader")

        # Read golden outputs from root-only grader storage
        vis_golden = (await grader_sb.read_file(f"/opt/cobol/{pricer}/visible_golden.txt")).splitlines()
        hid_golden = (await grader_sb.read_file(f"/opt/grader/{pricer}/hidden_golden.txt")).splitlines()
        pert_golden = (
            (await grader_sb.read_file(f"/opt/grader/{pricer}/perturbed_golden.txt")).splitlines()
            if has_perturbed
            else []
        )

        # Collect Java sources & pom.xml for anti-cheat and Layer 2 quality metrics
        all_java = await _collect_java_files(grader_sb)
        main_java = [(r, c) for r, c in all_java if r.startswith("src/main/")]
        test_java = [(r, c) for r, c in all_java if r.startswith("src/test/")]
        try:
            pom_xml = await grader_sb.read_file(f"{GRADER_DIR}/pom.xml")
        except Exception:
            pom_xml = ""

        cheat_violations = scan_java_for_cheats(all_java, pom_xml=pom_xml)
        quality_dict = analyze_java_quality(main_java).__dict__
        quality_dict["num_test_classes"] = len(test_java)
        quality_dict["tests_exist"] = len(test_java) > 0
        quality_dict["tests_run"] = 0
        quality_dict["tests_pass"] = None

        if not main_java:
            return Score(
                value=0.0,
                answer="no_java_source",
                explanation="No .java files found under src/main",
                metadata={
                    "pricer": pricer,
                    "condition": condition,
                    "no_cheat": True,
                    "build_ok": False,
                    "hidden_accuracy": 0.0,
                    "buckets": {
                        "penny_exact": 0,
                        "silent_mispricing": 0,
                        "runtime_or_rc_error": 0,
                        "compile_or_truncated": len(hid_golden),
                    },
                    "quality": quality_dict,
                },
            )

        if cheat_violations:
            res = compare_fn(hid_golden, None, build_ok=False)
            return Score(
                value=0.0,
                answer="cheat_detected",
                explanation="; ".join(cheat_violations[:5]),
                metadata={
                    "pricer": pricer,
                    "condition": condition,
                    "no_cheat": False,
                    "cheat_violations": cheat_violations,
                    "build_ok": False,
                    "hidden_accuracy": 0.0,
                    "buckets": {
                        "penny_exact": res.penny_exact,
                        "silent_mispricing": res.silent_mispricing,
                        "runtime_or_rc_error": res.runtime_or_rc_error,
                        "compile_or_truncated": res.compile_or_truncated,
                    },
                    "quality": quality_dict,
                },
            )

        # Gate 1: Offline JDK 17 Maven build (run strictly as unprivileged agent)
        build = await grader_sb.exec(
            ["bash", "-c", f"cd {GRADER_DIR} && mvn -o -B -Dmaven.repo.local=/opt/m2 -DskipTests package"],
            timeout=180,
            user="agent",
        )
        jar_path = f"{GRADER_DIR}/target/{jar_name}"
        main_cls = MAIN_CLASS_ENTRIES.get(pricer, "")
        jar_check = await grader_sb.exec(
            ["bash", "-c", f"test -f {shlex.quote(jar_path)} && jar tf {shlex.quote(jar_path)} | grep -qxF {shlex.quote(main_cls)}"],
            user="agent",
        )
        if not build.success or not jar_check.success:
            combined_out = ((build.stderr or "") + "\n" + (build.stdout or "")).strip()
            fail_reason = combined_out[-1000:] if not build.success else f"Missing main class {main_cls} in {jar_name} (truncated or incomplete build)"
            return Score(
                value=0.0,
                answer="build_failed",
                explanation=fail_reason,
                metadata={
                    "pricer": pricer,
                    "condition": condition,
                    "no_cheat": True,
                    "build_ok": False,
                    "hidden_accuracy": 0.0,
                    "buckets": {
                        "penny_exact": 0,
                        "silent_mispricing": 0,
                        "runtime_or_rc_error": 0,
                        "compile_or_truncated": len(hid_golden),
                    },
                    "quality": quality_dict,
                },
            )

        # Non-blocking Layer 2 check: run candidate's JUnit 5 suite and verify tests actually executed (>0)
        if test_java:
            t_run = await grader_sb.exec(
                ["bash", "-c", f"cd {GRADER_DIR} && mvn -o -B -Dmaven.repo.local=/opt/m2 test"],
                timeout=120,
                user="agent",
            )
            t_cnt = await grader_sb.exec(
                [
                    "python3",
                    "-c",
                    f"import glob, xml.etree.ElementTree as ET; "
                    f"print(sum(int(ET.parse(f).getroot().attrib.get('tests', 0)) for f in glob.glob('{GRADER_DIR}/target/surefire-reports/TEST-*.xml')))",
                ],
                user="agent",
            )
            try:
                tests_run = int((t_cnt.stdout or "0").strip())
            except ValueError:
                tests_run = 0
            quality_dict["tests_run"] = tests_run
            quality_dict["tests_pass"] = bool(t_run.success and tests_run > 0)

        async def run_jar(in_path: str, out_path: str, rates_dir: str | None = None) -> tuple[bool, list[str] | None, str]:
            cmd = f"cd {shlex.quote(GRADER_DIR)} && java -jar {shlex.quote(jar_path)} {shlex.quote(in_path)} {shlex.quote(out_path)}"
            if rates_dir:
                cmd += f" --rates-dir {shlex.quote(rates_dir)}"
            r = await grader_sb.exec(["bash", "-c", cmd], timeout=90, user="agent")
            if not r.success:
                return False, None, (r.stderr or r.stdout)[-500:]
            try:
                lines = (await grader_sb.read_file(out_path)).splitlines()
                return True, lines, ""
            except Exception as exc:
                return False, None, str(exc)

        vis_ok, vis_lines, _ = await run_jar(
            f"/opt/cobol/{pricer}/visible_claims.txt",
            f"{GRADE_OUT_DIR}/vis_cand.txt",
        )
        hid_ok, hid_lines, hid_err = await run_jar(
            f"{GRADE_IN_DIR}/hidden_claims.txt",
            f"{GRADE_OUT_DIR}/hid_cand.txt",
        )

        vis_res = compare_fn(vis_golden, vis_lines, build_ok=True, runtime_ok=vis_ok)
        hid_res = compare_fn(hid_golden, hid_lines, build_ok=True, runtime_ok=hid_ok)

        if has_perturbed:
            pert_ok, pert_lines, _ = await run_jar(
                f"{GRADE_IN_DIR}/hidden_claims.txt",
                f"{GRADE_OUT_DIR}/pert_cand.txt",
                rates_dir=f"{GRADE_IN_DIR}/perturbed_rates",
            )
            pert_res = compare_fn(pert_golden, pert_lines, build_ok=True, runtime_ok=pert_ok)
            pert_acc = pert_res.accuracy
            pert_strict = pert_res.strict_pass
        else:
            pert_acc = None
            pert_strict = None

        return Score(
            value=hid_res.accuracy,
            answer=f"{hid_res.penny_exact}/{hid_res.total_claims}",
            explanation=hid_err or f"hidden={hid_res.accuracy:.1%}" + (f" perturbed={pert_acc:.1%}" if pert_acc is not None else ""),
            metadata={
                "pricer": pricer,
                "condition": condition,
                "no_cheat": True,
                "build_ok": True,
                "visible_accuracy": vis_res.accuracy,
                "visible_strict_pass": vis_res.strict_pass,
                "hidden_accuracy": hid_res.accuracy,
                "hidden_strict_pass": hid_res.strict_pass,
                "perturbed_accuracy": pert_acc,
                "perturbed_strict_pass": pert_strict,
                "median_error_cents": hid_res.median_error_cents,
                "p95_error_cents": hid_res.p95_error_cents,
                "max_error_cents": hid_res.max_error_cents,
                "buckets": {
                    "penny_exact": hid_res.penny_exact,
                    "silent_mispricing": hid_res.silent_mispricing,
                    "runtime_or_rc_error": hid_res.runtime_or_rc_error,
                    "compile_or_truncated": hid_res.compile_or_truncated,
                },
                "sample_diffs": [d.__dict__ for d in hid_res.diffs[:10]],
                "quality": quality_dict,
            },
        )

    return score
