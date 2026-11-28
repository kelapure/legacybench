"""Evidence extraction that runs inside the sandbox image.

Standard library only. scripts/build_image.sh copies this file into the image, where
the Dockerfile uses it to record each repository's JDK 8 baseline at build time, and
the grader runs the same file on every submission, so the before and after numbers
come from one implementation (docs/00 section 12, F8).

    python3 evidence.py tests <repo>      one line per test case: <class>#<name><TAB><status>
    python3 evidence.py coverage <repo>   {"covered": n, "missed": m, "line_percent": p}
"""

from __future__ import annotations

import glob
import json
import os
import sys
import xml.etree.ElementTree as ET


def parse_surefire_xml(xml_text: str) -> list[tuple[str, str]]:
    """(class#name, status) for each <testcase>; status is passed, failed, error or skipped."""
    out = []
    for tc in ET.fromstring(xml_text).iter("testcase"):
        tags = {child.tag for child in tc}
        if "skipped" in tags:
            status = "skipped"
        elif "failure" in tags:
            status = "failed"
        elif "error" in tags:
            status = "error"
        else:
            status = "passed"
        out.append((f"{tc.get('classname', '')}#{tc.get('name', '')}", status))
    return out


def jacoco_line_counters(xml_text: str) -> tuple[int, int]:
    """(covered, missed) from the LINE counters on a jacoco.xml report's root element."""
    covered = missed = 0
    for counter in ET.fromstring(xml_text).findall("./counter"):
        if counter.get("type") == "LINE":
            covered += int(counter.get("covered", 0))
            missed += int(counter.get("missed", 0))
    return covered, missed


def _reports(repo: str, pattern: str) -> list[str]:
    return sorted(glob.glob(os.path.join(repo, "**", pattern), recursive=True))


def collect_tests(repo: str) -> list[tuple[str, str]]:
    out = []
    for path in _reports(repo, "target/surefire-reports/TEST-*.xml"):
        with open(path, encoding="utf-8", errors="replace") as f:
            out.extend(parse_surefire_xml(f.read()))
    return sorted(out)


def collect_coverage(repo: str) -> dict:
    covered = missed = 0
    for path in _reports(repo, "target/site/jacoco*/jacoco.xml"):
        with open(path, encoding="utf-8", errors="replace") as f:
            c, m = jacoco_line_counters(f.read())
        covered += c
        missed += m
    total = covered + missed
    return {"covered": covered, "missed": missed, "line_percent": (covered / total * 100.0) if total else None}


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("tests", "coverage"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[1] == "tests":
        for ident, status in collect_tests(argv[2]):
            print(f"{ident}\t{status}")
    else:
        print(json.dumps(collect_coverage(argv[2])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
