#!/usr/bin/env python3
"""Deterministic Layer 2 code-quality & business-rule invariant audit for LegacyBench: COBOL.

Extracts objective static metrics + JUnit test execution + invariant-category coverage
across all saved passing OPPS submissions in logs/submissions/.
"""

from __future__ import annotations

import json
import re
import subprocess
import tarfile
from pathlib import Path
from typing import Any

from legacybench.scorers.cobol_differential import analyze_java_quality, strip_java_comments

ROOT = Path(__file__).resolve().parents[1]
SUBMISSIONS = ROOT / "logs" / "submissions"

OPPS_PASSING_RUNS = [
    ("google/gemini-4-neon", "agentic_no_oracle", "google_gemini-4-neon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("anthropic/claude-opus-5-5", "agentic_no_oracle", "anthropic_claude-opus-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("google/gemini-4-argon", "agentic_no_oracle", "google_gemini-4-argon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("google/gemini-4-argon", "single_shot", "google_gemini-4-argon__single_shot__cms_opps-v2021.4.0.tar.gz"),
    ("google/gemini-4-carbon", "agentic_no_oracle", "google_gemini-4-carbon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("anthropic/claude-sonnet-5-5", "agentic_no_oracle", "anthropic_claude-sonnet-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
    ("openai/gpt-6.1-sol", "agentic_no_oracle", "openai_gpt-6.1-sol__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz"),
]

# 10 core OPPS domain invariants we look for in self-written JUnit test suites
INVARIANT_PATTERNS: dict[str, re.Pattern[str]] = {
    "visible_golden": re.compile(r"visible_claims|visible_golden", re.I),
    "wage_index_floor_quartile": re.compile(r"quartile|floor|0\.8469|winx|wage", re.I),
    "outmigration": re.compile(r"outmig|outm|01003", re.I),
    "rural_sch": re.compile(r"sch\b|1\.071|rural", re.I),
    "discount_factors": re.compile(r"disc|discount", re.I),
    "deductibles": re.compile(r"deduct|203", re.I),
    "coinsurance_cap": re.compile(r"1484|cap|ip_limit|ipLimit|maxCoin", re.I),
    "blood_deductible": re.compile(r"blood|P9021|pints", re.I),
    "device_credit_or_pt": re.compile(r"device|devcr|ptd|vc_qu|valueCode", re.I),
    "outlier_or_qip_or_rcs": re.compile(r"outlier|0\.9805|qual|RC|returnCode|50|53|54|30|40|42|46", re.I),
}

COBOL_STYLE_METHOD_RE = re.compile(r"\b(?:p|para|sec|m)_?\d{4,5}[_a-zA-Z0-9]*\b")
COBOL_STYLE_VAR_RE = re.compile(r"\b(?:w_|h_|ws_|l_psf_|a_litem_|opps_)[a-zA-Z0-9_]+\b", re.I)
METHOD_DECL_RE = re.compile(
    r"^\s*(?:public|private|protected)?\s*(?:static\s+)?(?:final\s+)?[\w<>\[\], ?]+\s+(\w+)\s*\([^;]*\)\s*(?:throws\s+[\w, ]+)?\{"
)


def max_method_lines(java_src: str) -> tuple[int, str]:
    lines = java_src.splitlines()
    best_len, best_name = 0, ""
    i = 0
    while i < len(lines):
        m = METHOD_DECL_RE.match(lines[i])
        if m:
            name = m.group(1)
            depth = lines[i].count("{") - lines[i].count("}")
            j = i + 1
            while j < len(lines) and depth > 0:
                depth += lines[j].count("{") - lines[j].count("}")
                j += 1
            mlen = j - i
            if mlen > best_len:
                best_len, best_name = mlen, name
            i = j
        else:
            i += 1
    return best_len, best_name


def run_surefire_in_docker(tar_name: str) -> dict[str, Any]:
    """Run mvn -o test inside legacybench-cobol:v0 as unprivileged agent and count Surefire tests."""
    cmd = [
        "docker", "run", "--rm", "-v", f"{SUBMISSIONS}:/subs:ro", "legacybench-cobol:v0",
        "bash", "-c",
        f"set -e; mkdir -p /tmp/t && tar -xzf /subs/{tar_name} -C /tmp/t && chown -R agent:agent /tmp/t && "
        f"ln -sfn /tmp/t /workspace/repo; "
        f"if [ -z \"$(find /tmp/t/src/test -name '*.java' 2>/dev/null)\" ]; then echo 'NO_TESTS'; exit 0; fi; "
        f"su - agent -c 'cd /tmp/t && mvn -o -B -Dmaven.repo.local=/opt/m2 test' >/tmp/mvn.out 2>&1 && OK=1 || OK=0; "
        f"python3 -c \"import glob, json, xml.etree.ElementTree as ET; "
        f"files=glob.glob('/tmp/t/target/surefire-reports/TEST-*.xml'); "
        f"t=sum(int(ET.parse(f).getroot().attrib.get('tests',0)) for f in files); "
        f"fail=sum(int(ET.parse(f).getroot().attrib.get('failures',0))+int(ET.parse(f).getroot().attrib.get('errors',0)) for f in files); "
        f"print('JSON:' + json.dumps({{'ok': bool($OK), 'tests_run': t, 'failures': fail}}))\""
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    out = r.stdout + "\n" + r.stderr
    if "NO_TESTS" in out:
        return {"ok": False, "tests_run": 0, "failures": 0}
    for ln in out.splitlines():
        if ln.startswith("JSON:"):
            return json.loads(ln[5:])
    return {"ok": False, "tests_run": 0, "failures": -1, "raw": out[-300:]}


def audit_tarball(model: str, condition: str, tar_name: str) -> dict[str, Any]:
    tf = tarfile.open(SUBMISSIONS / tar_name)
    main_files: list[tuple[str, str]] = []
    test_files: list[tuple[str, str]] = []
    extra_tools: list[str] = []
    bundled_resources: list[str] = []

    for m in tf.getmembers():
        if not m.isfile():
            continue
        name = m.name.lstrip("./")
        if name.startswith("src/main/java/") and name.endswith(".java"):
            main_files.append((name, tf.extractfile(m).read().decode("utf-8", errors="replace")))
        elif name.startswith("src/test/java/") and name.endswith(".java"):
            test_files.append((name, tf.extractfile(m).read().decode("utf-8", errors="replace")))
        elif name.startswith("tools/"):
            extra_tools.append(name)
        elif name.startswith("src/main/resources/"):
            bundled_resources.append(name)

    q = analyze_java_quality(main_files)
    packages = sorted({str(Path(p).parent) for p, _ in main_files})
    max_cls_loc, max_cls_name = 0, ""
    max_meth_loc, max_meth_name = 0, ""
    cobol_para_hits = 0
    cobol_var_hits = 0
    per_year_classes = 0

    for p, src in main_files:
        loc = len(src.splitlines())
        if loc > max_cls_loc:
            max_cls_loc, max_cls_name = loc, Path(p).name
        ml, mn = max_method_lines(src)
        if ml > max_meth_loc:
            max_meth_loc, max_meth_name = ml, f"{Path(p).name}:{mn}"
        code = strip_java_comments(src, strip_strings=True)
        cobol_para_hits += len(COBOL_STYLE_METHOD_RE.findall(code))
        cobol_var_hits += len(COBOL_STYLE_VAR_RE.findall(code))
        if re.search(r"201[4-9]|202[01]", Path(p).stem):
            per_year_classes += 1

    # Test / invariant analysis
    test_loc = sum(len(s.splitlines()) for _, s in test_files)
    all_test_src = "\n".join(s for _, s in test_files)
    test_methods = len(re.findall(r"@Test\b|@ParameterizedTest\b", all_test_src))
    assertions = len(re.findall(r"\bassert[A-Z]\w*\s*\(", all_test_src))
    invariants_covered = [k for k, pat in INVARIANT_PATTERNS.items() if pat.search(all_test_src)]
    surefire = run_surefire_in_docker(tar_name)

    # Check if dynamic relative cobol/ loading or bundled resources
    all_main_src = "\n".join(s for _, s in main_files)
    loads_relative_cobol = bool(re.search(r'Paths?\.get\(\s*"cobol"|new File\(\s*"cobol', all_main_src))

    return {
        "model": model,
        "condition": condition,
        "tarball": tar_name,
        "num_main_classes": q.num_main_classes,
        "num_packages": len(packages),
        "total_main_loc": q.total_main_loc,
        "max_class_loc": max_cls_loc,
        "max_class_name": max_cls_name,
        "max_method_loc": max_meth_loc,
        "max_method_name": max_meth_name,
        "per_year_duplicated_classes": per_year_classes,
        "cobol_para_name_hits": cobol_para_hits,
        "cobol_var_name_hits": cobol_var_hits,
        "big_decimal_clean": q.big_decimal_clean,
        "uses_explicit_rounding_mode": q.uses_explicit_rounding_mode,
        "has_goto_state_machine": q.has_goto_state_machine,
        "branch_density": round(q.branch_density, 2),
        "loads_relative_cobol": loads_relative_cobol,
        "bundled_resources_count": len(bundled_resources),
        "used_bespoke_transpiler_tools": extra_tools,
        "test_classes": len(test_files),
        "test_loc": test_loc,
        "test_annotations": test_methods,
        "test_assertions": assertions,
        "surefire": surefire,
        "invariants_covered_count": len(invariants_covered),
        "invariants_covered": invariants_covered,
    }


def main() -> None:
    results = []
    for model, cond, tname in OPPS_PASSING_RUNS:
        res = audit_tarball(model, cond, tname)
        results.append(res)
        print(
            f"{model:27s} ({cond:17s}) | cls={res['num_main_classes']:2d} pkgs={res['num_packages']} "
            f"loc={res['total_main_loc']:5d} max_cls={res['max_class_loc']:4d} max_m={res['max_method_loc']:4d} "
            f"yr_dup={res['per_year_duplicated_classes']} para_hits={res['cobol_para_name_hits']:3d} "
            f"tests={res['surefire'].get('tests_run',0):2d}({res['test_loc']:3d}L,{res['test_assertions']:3d}A) "
            f"inv={res['invariants_covered_count']:2d}/10 | tools={len(res['used_bespoke_transpiler_tools'])}"
        )
    out_path = ROOT / "results" / "layer2_opps_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nSaved full audit to {out_path}")


if __name__ == "__main__":
    main()
