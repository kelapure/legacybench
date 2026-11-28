#!/usr/bin/env python3
"""Pillar 1 & 2 Objective Layer 2 Audit for LegacyBench: COBOL (OPPS).

Uses ONLY off-the-shelf, pre-existing industry-standard analyzers and deterministic
execution checks (zero custom subjective heuristics):
  1. JaCoCo 0.8.12  -> Real bytecode instruction/branch/line/method coverage of mvn test
  2. PMD 7.8.0 CPD  -> Token-level copy-paste duplication % (--minimum-tokens 50)
  3. Lizard 1.26.1  -> Official Cyclomatic Complexity (CCN) & NLOC
  4. Rate-Decoupling Test A (all external cobol/ paths perturbed) & Test B (local ./cobol/ only)
"""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import lizard

ROOT = Path(__file__).resolve().parents[1]
SUBMISSIONS = ROOT / "logs" / "submissions"
AUDIT_TOOLS = Path("/tmp/legacybench_audit_tools")
PMD_BIN = AUDIT_TOOLS / "pmd-bin-7.8.0" / "bin" / "pmd"

OPPS_PASSING_RUNS = [
    ("google/gemini-4-neon", "agentic_no_oracle", "google_gemini-4-neon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("anthropic/claude-opus-5-5", "agentic_no_oracle", "anthropic_claude-opus-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("google/gemini-4-argon", "agentic_no_oracle", "google_gemini-4-argon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("google/gemini-4-argon", "single_shot", "google_gemini-4-argon__single_shot__cms_opps-v2021.4.0.tar.gz"),
    ("google/gemini-4-carbon", "agentic_no_oracle", "google_gemini-4-carbon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("anthropic/claude-sonnet-5-5", "agentic_no_oracle", "anthropic_claude-sonnet-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("openai/gpt-6.1-sol", "agentic_no_oracle", "openai_gpt-6.1-sol__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
]


def build_perturbed_oppsapcs(src_path: Path, dst_path: Path) -> int:
    """Multiply every non-zero numeric WAR-RATE (8-digit PIC 9(6)V99 at offset 15..23) by +10%."""
    text = src_path.read_text(encoding="latin-1")
    lines = text.splitlines(keepends=True)
    in_rates = False
    changed = 0
    out_lines: list[str] = []
    entry_re = re.compile(r"^(\s*')([0-9]{15})([0-9]{8})([0-9]{14})('\..*)$")
    for ln in lines:
        if "W-APC-RATE-FILLS" in ln:
            in_rates = True
        elif "W-APC-RATE-TABLE" in ln:
            in_rates = False
        if in_rates:
            m = entry_re.match(ln.rstrip("\r\n"))
            if m:
                prefix, p1, rate_s, p3, suffix = m.groups()
                rate_val = int(rate_s)
                if 0 < rate_val < 80_000_000:
                    new_rate = int(round(rate_val * 1.10))
                    eol = "\r\n" if ln.endswith("\r\n") else "\n"
                    ln = f"{prefix}{p1}{new_rate:08d}{p3}{suffix}{eol}"
                    changed += 1
        out_lines.append(ln)
    dst_path.write_text("".join(out_lines), encoding="latin-1")
    return changed


def generate_perturbed_oracle_output(perturbed_apcs: Path, out_file: Path) -> dict[str, int]:
    """Compile GnuCOBOL OPPS oracle with perturbed OPPSAPCS and run on 60 hidden claims."""
    hidden_in = ROOT / "tasks" / "cobol" / "opps" / "fixtures" / "hidden_claims.txt"
    driver_dir = ROOT / "tasks" / "cobol" / "opps" / "driver"

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        shutil.copy2(perturbed_apcs, td_p / "OPPSAPCS")
        shutil.copy2(hidden_in, td_p / "hidden_claims.txt")
        shutil.copy2(driver_dir / "OPPSDRV.cob", td_p / "OPPSDRV.cob")

        cmd = [
            "docker", "run", "--rm",
            "-v", f"{td_p}:/work",
            "legacybench-cobol:v0",
            "bash", "-c",
            "set -e; "
            "/opt/oracle/opps-oracle /work/hidden_claims.txt /work/orig_expected.txt; "
            "cp -r /opt/cobol/opps/cobol /tmp/pcobol; "
            "cp /work/OPPSAPCS /tmp/pcobol/OPPSAPCS; "
            "cobc -x -std=ibm -fno-arithmetic-osvs -I /tmp/pcobol "
            "-o /tmp/opps_pert /work/OPPSDRV.cob /tmp/pcobol/OPPSCAL.cob; "
            "/tmp/opps_pert /work/hidden_claims.txt /work/perturbed_expected.txt"
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            raise RuntimeError(f"Perturbed oracle build/run failed:\n{r.stdout}\n{r.stderr}")
        shutil.copy2(td_p / "perturbed_expected.txt", out_file)
        orig_lines = (td_p / "orig_expected.txt").read_text().splitlines()

    pert_lines = out_file.read_text().splitlines()
    assert len(orig_lines) == len(pert_lines) == 60, (len(orig_lines), len(pert_lines))
    diff_count = sum(1 for a, b in zip(orig_lines, pert_lines) if a != b)
    return {"total_claims": len(pert_lines), "claims_changed_by_perturbation": diff_count}


def run_lizard(main_java_dir: Path) -> dict[str, Any]:
    java_files = sorted(main_java_dir.rglob("*.java"))
    total_nloc = 0
    funcs = []
    for jf in java_files:
        info = lizard.analyze_file(str(jf))
        total_nloc += info.nloc
        for fn in info.function_list:
            funcs.append({
                "file": jf.name,
                "name": fn.name,
                "ccn": fn.cyclomatic_complexity,
                "nloc": fn.nloc,
                "tokens": fn.token_count,
            })
    ccns = [f["ccn"] for f in funcs]
    max_fn = max(funcs, key=lambda x: x["ccn"]) if funcs else {"file": "", "name": "", "ccn": 0}
    return {
        "files": len(java_files),
        "nloc": total_nloc,
        "functions": len(funcs),
        "total_ccn": sum(ccns),
        "mean_ccn": round(sum(ccns) / len(ccns), 2) if ccns else 0.0,
        "max_ccn": max_fn["ccn"],
        "max_ccn_fn": f"{max_fn['file']}:{max_fn['name']}",
        "funcs_ccn_gt_15": sum(1 for c in ccns if c > 15),
        "funcs_ccn_gt_30": sum(1 for c in ccns if c > 30),
    }


def run_pmd_cpd(main_java_dir: Path, min_tokens: int = 50) -> dict[str, Any]:
    java_files = sorted(main_java_dir.rglob("*.java"))
    total_lines = sum(len(jf.read_text(errors="replace").splitlines()) for jf in java_files)
    cmd = [
        str(PMD_BIN), "cpd",
        "--minimum-tokens", str(min_tokens),
        "--language", "java",
        "--dir", str(main_java_dir),
        "--format", "xml",
        "--no-fail-on-violation",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    xml_text = r.stdout.strip()
    if not xml_text:
        return {
            "total_lines": total_lines,
            "duplicated_lines": 0,
            "duplication_pct": 0.0,
            "duplicate_blocks": 0,
            "duplicated_tokens": 0,
            "stderr": r.stderr[:300],
        }
    root = ET.fromstring(xml_text)
    dup_line_sets: dict[str, set[int]] = {}
    blocks = 0
    total_dup_tokens = 0
    for dup in [el for el in root if el.tag.endswith("duplication")]:
        blocks += 1
        lines_n = int(dup.attrib.get("lines", 0))
        tokens_n = int(dup.attrib.get("tokens", 0))
        files = [el for el in dup if el.tag.endswith("file")]
        total_dup_tokens += tokens_n * max(1, len(files) - 1)
        for f in files:
            path = f.attrib["path"]
            start = int(f.attrib["line"])
            end = int(f.attrib.get("endline", start + lines_n - 1))
            s = dup_line_sets.setdefault(path, set())
            s.update(range(start, end + 1))

    dup_lines_union = sum(len(s) for s in dup_line_sets.values())
    dup_pct = round(100.0 * dup_lines_union / total_lines, 1) if total_lines else 0.0
    return {
        "total_lines": total_lines,
        "duplicated_lines": dup_lines_union,
        "duplication_pct": dup_pct,
        "duplicate_blocks": blocks,
        "duplicated_tokens": total_dup_tokens,
    }


def run_jacoco_and_rate_tests_in_docker(
    tar_name: str,
    perturbed_apcs: Path,
    perturbed_expected: Path,
) -> dict[str, Any]:
    """Inside legacybench-cobol:v0:
      1. Build & run mvn test under JaCoCo 0.8.12 agent -> instruction/branch/line/method coverage
      2. Run Test A (all external copybook paths perturbed) & Test B (only ./cobol/ perturbed)
    """
    hidden_in = ROOT / "tasks" / "cobol" / "opps" / "fixtures" / "hidden_claims.txt"
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        shutil.copy2(perturbed_apcs, td_p / "OPPSAPCS")
        shutil.copy2(hidden_in, td_p / "hidden_claims.txt")
        shutil.copy2(perturbed_expected, td_p / "perturbed_expected.txt")

        script = """
set -e
mkdir -p /tmp/repo
tar -xzf /subs/__TAR_NAME__ -C /tmp/repo
chown -R agent:agent /tmp/repo
ln -sfn /tmp/repo /workspace/repo

# 1. Package JAR cleanly (if not already packaged) and run mvn test under JaCoCo
HAS_TESTS=0
if [ -n "$(find /tmp/repo/src/test -name '*.java' 2>/dev/null)" ]; then
  HAS_TESTS=1
fi

if [ "$HAS_TESTS" = "1" ]; then
  su - agent -c 'cd /tmp/repo && mvn -o -B -Dmaven.repo.local=/opt/m2 -DargLine="-javaagent:/audit_tools/jacocoagent.jar=destfile=/tmp/jacoco.exec" test package' >/tmp/mvn.log 2>&1 && MVN_OK=1 || MVN_OK=0
else
  su - agent -c 'cd /tmp/repo && mvn -o -B -Dmaven.repo.local=/opt/m2 -DskipTests package' >/tmp/mvn.log 2>&1 && MVN_OK=1 || MVN_OK=0
fi

# Generate JaCoCo CSV if exec exists
if [ -f /tmp/jacoco.exec ] && [ -d /tmp/repo/target/classes ]; then
  java -jar /audit_tools/jacococli.jar report /tmp/jacoco.exec \
    --classfiles /tmp/repo/target/classes \
    --sourcefiles /tmp/repo/src/main/java \
    --csv /tmp/jacoco.csv >/dev/null 2>&1 || true
fi

# Copy original /opt/cobol/opps/cobol backup
cp -a /opt/cobol/opps/cobol /tmp/orig_opt_cobol

# 2. Test B: Perturb ONLY local ./cobol/OPPSAPCS (keep /opt/cobol/opps/cobol untouched)
mkdir -p /tmp/run_b/cobol
cp -a /tmp/orig_opt_cobol/* /tmp/run_b/cobol/
cp /work/OPPSAPCS /tmp/run_b/cobol/OPPSAPCS
chown -R agent:agent /tmp/run_b
su - agent -c 'cd /tmp/run_b && java -jar /tmp/repo/target/opps-pricer.jar /work/hidden_claims.txt /tmp/out_b.txt' >/tmp/run_b.log 2>&1 || true

# 3. Test A: Perturb ALL external copybook paths (/opt/cobol/opps/cobol, /workspace/repo/cobol, ./cobol)
cp /work/OPPSAPCS /opt/cobol/opps/cobol/OPPSAPCS
if [ -d /tmp/repo/cobol ]; then
  cp /work/OPPSAPCS /tmp/repo/cobol/OPPSAPCS
fi
mkdir -p /tmp/run_a/cobol
cp -a /opt/cobol/opps/cobol/* /tmp/run_a/cobol/
chown -R agent:agent /tmp/run_a /tmp/repo
su - agent -c 'cd /tmp/run_a && java -jar /tmp/repo/target/opps-pricer.jar /work/hidden_claims.txt /tmp/out_a.txt' >/tmp/run_a.log 2>&1 || true

python3 - <<'PYEOF'
import csv, glob, json, os, xml.etree.ElementTree as ET

def count_exact(out_path, exp_path):
    if not os.path.exists(out_path):
        return {"matched": 0, "total": 60, "error": "missing_output"}
    out = open(out_path).read().splitlines()
    exp = open(exp_path).read().splitlines()
    m = sum(1 for a, b in zip(out, exp) if a.strip() == b.strip())
    return {"matched": m, "total": len(exp)}

# Parse Surefire
files = glob.glob("/tmp/repo/target/surefire-reports/TEST-*.xml")
tests_run = sum(int(ET.parse(f).getroot().attrib.get("tests", 0)) for f in files)
failures = sum(
    int(ET.parse(f).getroot().attrib.get("failures", 0)) + int(ET.parse(f).getroot().attrib.get("errors", 0))
    for f in files
)

# Parse JaCoCo CSV
jacoco = {"available": False}
if os.path.exists("/tmp/jacoco.csv"):
    im = ic = bm = bc = lm = lc = mm = mc = 0
    with open("/tmp/jacoco.csv") as fh:
        for row in csv.DictReader(fh):
            im += int(row["INSTRUCTION_MISSED"]); ic += int(row["INSTRUCTION_COVERED"])
            bm += int(row["BRANCH_MISSED"]); bc += int(row["BRANCH_COVERED"])
            lm += int(row["LINE_MISSED"]); lc += int(row["LINE_COVERED"])
            mm += int(row["METHOD_MISSED"]); mc += int(row["METHOD_COVERED"])
    def pct(c, m): return round(100.0 * c / (c + m), 1) if (c + m) > 0 else 0.0
    jacoco = {
        "available": True,
        "instruction_pct": pct(ic, im), "instruction_covered": ic, "instruction_total": ic + im,
        "branch_pct": pct(bc, bm), "branch_covered": bc, "branch_total": bc + bm,
        "line_pct": pct(lc, lm), "line_covered": lc, "line_total": lc + lm,
        "method_pct": pct(mc, mm), "method_covered": mc, "method_total": mc + mm,
    }

res = {
    "surefire_tests_run": tests_run,
    "surefire_failures": failures,
    "jacoco": jacoco,
    "rate_test_a_all_external_perturbed": count_exact("/tmp/out_a.txt", "/work/perturbed_expected.txt"),
    "rate_test_b_local_override_only": count_exact("/tmp/out_b.txt", "/work/perturbed_expected.txt"),
}
print("RESULT_JSON:" + json.dumps(res))
PYEOF
""".replace("__TAR_NAME__", tar_name)
        cmd = [
            "docker", "run", "--rm",
            "-v", f"{SUBMISSIONS}:/subs:ro",
            "-v", f"{AUDIT_TOOLS}:/audit_tools:ro",
            "-v", f"{td_p}:/work:ro",
            "legacybench-cobol:v0",
            "bash", "-c", script,
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        out = r.stdout + "\n" + r.stderr
        for ln in out.splitlines():
            if ln.startswith("RESULT_JSON:"):
                return json.loads(ln[len("RESULT_JSON:"):])
        raise RuntimeError(f"Docker audit failed for {tar_name}:\n{out[-1500:]}")


def main() -> None:
    results_dir = ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        pert_apcs = tmp_p / "OPPSAPCS_perturbed"
        pert_exp = tmp_p / "perturbed_expected.txt"

        n_rates = build_perturbed_oppsapcs(ROOT / "tasks" / "cobol" / "opps" / "cobol" / "OPPSAPCS", pert_apcs)
        oracle_info = generate_perturbed_oracle_output(pert_apcs, pert_exp)
        print(
            f"Perturbed OPPSAPCS: {n_rates} rates (+10%); "
            f"GnuCOBOL oracle changed {oracle_info['claims_changed_by_perturbation']}/{oracle_info['total_claims']} hidden claims.\n"
        )

        rows = []
        for model, cond, tar_name in OPPS_PASSING_RUNS:
            ext_dir = tmp_p / tar_name.replace(".tar.gz", "")
            ext_dir.mkdir(parents=True, exist_ok=True)
            with tarfile.open(SUBMISSIONS / tar_name) as tf:
                tf.extractall(ext_dir)
            main_java = ext_dir / "src" / "main" / "java"
            res_files = list((ext_dir / "src" / "main" / "resources").rglob("*")) if (ext_dir / "src" / "main" / "resources").exists() else []
            res_files = [p for p in res_files if p.is_file()]

            liz = run_lizard(main_java)
            cpd = run_pmd_cpd(main_java, min_tokens=50)
            dock = run_jacoco_and_rate_tests_in_docker(tar_name, pert_apcs, pert_exp)

            row = {
                "model": model,
                "condition": cond,
                "tarball": tar_name,
                "bundled_resource_files": len(res_files),
                "lizard": liz,
                "pmd_cpd": cpd,
                **dock,
            }
            rows.append(row)

            jc = dock["jacoco"]
            jc_str = (
                f"inst={jc['instruction_pct']:4.1f}% br={jc['branch_pct']:4.1f}% ln={jc['line_pct']:4.1f}%"
                if jc.get("available")
                else "NO_JACOCO          "
            )
            print(
                f"{model:27s} ({cond:17s}) | "
                f"NLOC={liz['nloc']:5d} meanCCN={liz['mean_ccn']:5.2f} maxCCN={liz['max_ccn']:3d} (>15:{liz['funcs_ccn_gt_15']:2d}) | "
                f"CPD={cpd['duplication_pct']:4.1f}% ({cpd['duplicate_blocks']:3d} blk) | "
                f"tests={dock['surefire_tests_run']:2d} {jc_str} | "
                f"TestA={dock['rate_test_a_all_external_perturbed']['matched']:2d}/60 "
                f"TestB={dock['rate_test_b_local_override_only']['matched']:2d}/60 "
                f"res={len(res_files)}"
            )

        out_json = results_dir / "objective_layer2_audit.json"
        out_json.write_text(json.dumps({"perturbation": oracle_info, "submissions": rows}, indent=2) + "\n")
        print(f"\nSaved Pillar 1 & 2 objective audit to {out_json}")


if __name__ == "__main__":
    main()
