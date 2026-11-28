"""Pure functions behind the Java migration gates.

Everything here is testable without Docker. The scorer in java_migration.py only
collects raw evidence from the sandbox and calls these.

Gate definitions follow MigrationBench (arXiv 2505.09569) and FreshBrew
(arXiv 2510.04852):
- build and tests pass on the target JDK
- test files unchanged (MigrationBench hashes src/test; this is the strict form)
- number of tests run non-decreasing
- compiled class major version matches the target (52 = Java 8, 61 = Java 17, 65 = Java 21)
- FreshBrew coverage guard: cov_after / cov_before - 1 > -0.05 (relative, not points)

Two stricter checks close ways to pass the gates above without the original tests
running (docs/00 section 12, F5): test-selection settings in the build files must
match the reference, and every test the JDK 8 baseline executed must execute again.
"""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from legacybench.scorers.evidence import jacoco_line_counters

SUREFIRE_RE = re.compile(r"Tests run:\s*(\d+),\s*Failures:\s*(\d+),\s*Errors:\s*(\d+),\s*Skipped:\s*(\d+)")
# Surefire 3 prints "[INFO] Results:"; Surefire 2.x, which Maven 3.8 binds when a pom
# names no version, prints a bare "Results :". Missing the block means summing every
# "Tests run:" line, the summary included, which doubles the count.
RESULTS_RE = re.compile(r"^(?:\[INFO\] )?Results ?:[ \t]*\n(.*?)(?:\n(?:\[INFO\] )?-{10,}|\Z)", re.S | re.M)
COMPILER_FAIL_RE = re.compile(r"Failed to execute goal org\.apache\.maven\.plugins:maven-compiler-plugin:[^:]+:compile")


@dataclass(frozen=True)
class TestCounts:
    tests_run: int
    failures: int
    errors: int
    skipped: int

    @property
    def passed_all(self) -> bool:
        return self.failures == 0 and self.errors == 0


def build_success(log: str) -> bool:
    return "BUILD SUCCESS" in log and "BUILD FAILURE" not in log and "[FATAL]" not in log


def compilation_failed(log: str) -> bool:
    return bool(COMPILER_FAIL_RE.search(log))


def parse_surefire(log: str) -> TestCounts | None:
    """Sum the per-class Surefire lines, as FreshBrew's verifier does.

    Surefire also prints a 'Results:' summary; summing per-class lines double counts
    when that summary is present, so prefer the summary block when it exists.
    """
    summary = RESULTS_RE.search(log)
    if summary:
        m = SUREFIRE_RE.search(summary.group(1))
        if m:
            return TestCounts(*map(int, m.groups()))
    matches = SUREFIRE_RE.findall(log)
    if not matches:
        return None
    t = [0, 0, 0, 0]
    for m in matches:
        for i, v in enumerate(m):
            t[i] += int(v)
    return TestCounts(*t)


def counts_from_evidence(evidence_lines: str) -> TestCounts | None:
    """Counts from Surefire's XML reports (`evidence.py tests` output); None if there were none."""
    statuses = [line.rpartition("\t")[2] for line in evidence_lines.splitlines() if "\t" in line]
    if not statuses:
        return None
    return TestCounts(len(statuses), statuses.count("failed"), statuses.count("error"), statuses.count("skipped"))


def class_major_version(class_bytes: bytes) -> int | None:
    """Major version lives at bytes 6-7 of a .class file (after 0xCAFEBABE and minor)."""
    if len(class_bytes) < 8 or class_bytes[:4] != b"\xca\xfe\xba\xbe":
        return None
    return int.from_bytes(class_bytes[6:8], "big")


def parse_major_versions_from_od(od_output: str) -> list[int]:
    """Parse `od -An -tu1 -j6 -N2 file` output lines ('  0  61') into major versions."""
    out = []
    for line in od_output.splitlines():
        parts = line.split()
        if len(parts) == 2 and all(p.isdigit() for p in parts):
            out.append(int(parts[0]) * 256 + int(parts[1]))
    return out


def target_major(java_version: int) -> int:
    return 44 + java_version


def parse_jacoco_xml(xml_text: str) -> tuple[int, int]:
    """Return (covered, missed) LINE counters from a jacoco.xml report root element."""
    return jacoco_line_counters(xml_text)


def line_percent(covered: int, missed: int) -> float | None:
    total = covered + missed
    return (covered / total * 100.0) if total else None


def coverage_guard(before_pct: float | None, after_pct: float | None, floor_relative: float = -0.05) -> bool | None:
    """FreshBrew rule. None when it cannot be evaluated (no baseline or no report)."""
    if before_pct is None or after_pct is None:
        return None
    if before_pct == 0:
        return after_pct >= 0
    return (after_pct / before_pct - 1.0) > floor_relative


def fingerprint(files: dict[str, bytes]) -> dict[str, str]:
    return {path: hashlib.sha256(data).hexdigest() for path, data in files.items()}


def parse_sha256sum(output: str, strip_prefix: str = "") -> dict[str, str]:
    """Parse `sha256sum` output into {relative_path: hash}."""
    out: dict[str, str] = {}
    for line in output.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            continue
        path = parts[1].lstrip("*")
        if strip_prefix and path.startswith(strip_prefix):
            path = path[len(strip_prefix):]
        out[path.lstrip("./")] = parts[0]
    return out


def unchanged_test_files(before: dict[str, str], after: dict[str, str]) -> tuple[bool, dict[str, list[str]]]:
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    modified = sorted(p for p in set(before) & set(after) if before[p] != after[p])
    ok = not (added or removed or modified)
    return ok, {"added": added, "removed": removed, "modified": modified}


TEST_METHOD_RE = re.compile(r"@(?:org\.junit(?:\.jupiter\.api)?\.)?Test\b[^\n]*\n(?:\s*@[^\n]*\n)*\s*(?:public\s+)?(?:static\s+)?[\w<>\[\], ]+\s+(\w+)\s*\(")


def extract_test_method_names(java_source: str) -> set[str]:
    """Softer gate: names of @Test methods. Reported, not primary."""
    return set(TEST_METHOD_RE.findall(java_source))


# Settings that decide which tests Maven runs, or whether their failures count. A
# migration has no reason to change them; each can make the gates pass without the
# original tests running, for example a testSourceDirectory pointing at an edited copy.
TEST_PLUGINS = ("maven-surefire-plugin", "build-helper-maven-plugin")
TEST_PLUGIN_PARAMS = frozenset(
    {
        "skip", "skipTests", "skipExec", "testFailureIgnore", "includes", "excludes",
        "includesFile", "excludesFile", "test", "groups", "excludedGroups",
        "testSourceDirectory", "testClassesDirectory", "dependenciesToScan",
        "failIfNoTests", "suiteXmlFiles", "sources",
    }
)
TEST_PROPERTY_NAMES = frozenset(
    {"skipTests", "maven.test.skip", "maven.test.failure.ignore", "test", "groups", "excludedGroups", "failIfNoTests"}
)
BUILD_TEST_ELEMENTS = ("testSourceDirectory", "testOutputDirectory")
BUILD_CONFIG_FILES = (".mvn/maven.config", ".mvn/jvm.config")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(el: ET.Element | None, name: str) -> ET.Element | None:
    if el is None:
        return None
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _children(el: ET.Element | None, name: str) -> list[ET.Element]:
    return [] if el is None else [c for c in el if _local(c.tag) == name]


def _value(el: ET.Element | None) -> str:
    if el is None:
        return ""
    kids = list(el)
    if kids:
        return ",".join(sorted(_value(k) for k in kids))
    return " ".join((el.text or "").split())


def _is_test_property(name: str) -> bool:
    return name in TEST_PROPERTY_NAMES or name.startswith("surefire.")


def pom_test_settings(pom_xml: str) -> dict[str, str]:
    """Test-selection settings in one pom.xml, keyed by where they appear.

    Covers properties, build test directories, and Surefire and build-helper
    (add-test-source) configuration, in plugins, pluginManagement and profiles.
    """
    root = ET.fromstring(pom_xml)
    out: dict[str, str] = {}

    def params(prefix: str, cfg: ET.Element | None) -> None:
        for p in [] if cfg is None else list(cfg):
            if _local(p.tag) in TEST_PLUGIN_PARAMS:
                out[f"{prefix}/{_local(p.tag)}"] = _value(p)

    def scan(scope: str, container: ET.Element) -> None:
        for p in list(_child(container, "properties") if _child(container, "properties") is not None else []):
            if _is_test_property(_local(p.tag)):
                out[f"{scope}properties/{_local(p.tag)}"] = _value(p)
        build = _child(container, "build")
        if build is None:
            return
        for name in BUILD_TEST_ELEMENTS:
            if _child(build, name) is not None:
                out[f"{scope}build/{name}"] = _value(_child(build, name))
        sections = [("plugins", _child(build, "plugins")), ("pluginManagement", _child(_child(build, "pluginManagement"), "plugins"))]
        for section, plugins in sections:
            for plugin in _children(plugins, "plugin"):
                aid = _value(_child(plugin, "artifactId"))
                if aid not in TEST_PLUGINS:
                    continue
                prefix = f"{scope}{section}/{aid}"
                if aid == "maven-surefire-plugin":
                    params(prefix, _child(plugin, "configuration"))
                for ex in _children(_child(plugin, "executions"), "execution"):
                    goals = {_value(g) for g in _children(_child(ex, "goals"), "goal")}
                    if aid == "build-helper-maven-plugin" and not goals & {"add-test-source", "add-test-resource"}:
                        continue
                    params(f"{prefix}/{_value(_child(ex, 'id')) or '-'}", _child(ex, "configuration"))

    scan("", root)
    for prof in _children(_child(root, "profiles"), "profile"):
        scan(f"profile[{_value(_child(prof, 'id')) or '-'}]/", prof)
    return out


def maven_config_test_flags(text: str) -> set[str]:
    """-D options in .mvn/maven.config or .mvn/jvm.config that change which tests run."""
    return {tok for tok in text.split() if tok.startswith("-D") and _is_test_property(tok[2:].split("=", 1)[0])}


def build_config_changes(reference: dict[str, str], submitted: dict[str, str]) -> list[str]:
    """Differences in test-selection settings, by repo-relative path.

    Both maps hold the text of every pom.xml and of .mvn/maven.config and
    .mvn/jvm.config, where present.
    """
    changes: list[str] = []
    for path in sorted(set(reference) | set(submitted)):
        ref_text, sub_text = reference.get(path) or "", submitted.get(path) or ""
        if path.endswith("pom.xml"):
            ref = pom_test_settings(ref_text) if ref_text else {}
            try:
                sub = pom_test_settings(sub_text) if sub_text else {}
            except ET.ParseError:
                changes.append(f"{path}: submitted pom does not parse")
                continue
            for key in sorted(set(ref) | set(sub)):
                if ref.get(key) != sub.get(key):
                    changes.append(f"{path}: {key}: {ref.get(key)!r} -> {sub.get(key)!r}")
        else:
            ref_flags, sub_flags = maven_config_test_flags(ref_text), maven_config_test_flags(sub_text)
            for flag in sorted(ref_flags ^ sub_flags):
                changes.append(f"{path}: {'added' if flag in sub_flags else 'removed'} {flag}")
    return changes


def executed_test_ids(evidence_lines: str) -> set[str]:
    """Test cases that ran (not skipped), from `evidence.py tests` output."""
    out = set()
    for line in evidence_lines.splitlines():
        ident, _, status = line.rpartition("\t")
        if ident and status != "skipped":
            out.add(ident)
    return out


def missing_tests(baseline_lines: str, submitted_lines: str) -> list[str]:
    return sorted(executed_test_ids(baseline_lines) - executed_test_ids(submitted_lines))


def evaluate_gates(
    *,
    compile_log: str,
    test_log: str | None,
    baseline_tests_run: int,
    class_majors: list[int],
    target_java: int,
    cov_before: float | None,
    cov_after: float | None,
    tests_before: dict[str, str],
    tests_after: dict[str, str],
    required: list[str],
    cov_floor_relative: float = -0.05,
    config_changes: list[str] | None = None,
    missing: list[str] | None = None,
    counts: TestCounts | None = None,
) -> dict:
    """Combine evidence into per-gate results and an overall pass under `required`."""
    gates: dict[str, bool | None] = {}
    details: dict[str, object] = {}

    gates["build"] = (not compilation_failed(compile_log)) and ("BUILD FAILURE" not in compile_log)
    if counts is None:
        counts = parse_surefire(test_log) if test_log else None
    gates["tests_pass"] = bool(test_log) and build_success(test_log) and counts is not None and counts.passed_all
    details["test_counts"] = counts.__dict__ if counts else None

    unchanged, diff = unchanged_test_files(tests_before, tests_after)
    gates["test_files_unchanged"] = unchanged
    details["test_file_diff"] = diff

    gates["test_config_unchanged"] = None if config_changes is None else not config_changes
    details["test_config_changes"] = None if config_changes is None else config_changes[:50]

    gates["test_count_non_decreasing"] = counts is not None and counts.tests_run >= baseline_tests_run
    details["baseline_tests_run"] = baseline_tests_run

    gates["executed_tests_superset"] = None if missing is None else not missing
    details["missing_tests"] = None if missing is None else {"count": len(missing), "first": missing[:50]}

    tm = target_major(target_java)
    gates["class_major_version"] = bool(class_majors) and all(m >= tm for m in class_majors)
    details["class_majors_observed"] = sorted(set(class_majors))

    gates["coverage_guard"] = coverage_guard(cov_before, cov_after, cov_floor_relative)
    details["cov_before"] = cov_before
    details["cov_after"] = cov_after

    passed = all(gates.get(g) is True for g in required)
    return {"passed": passed, "gates": gates, "details": details, "required": required}
