from pathlib import Path

import pytest

from legacybench.manifest import Manifest
from legacybench.solvers.agentic import SYSTEM
from legacybench.solvers.single_shot import (
    INSTRUCTIONS_ALL,
    build_prompt,
    list_snapshot_paths,
    render_snapshot,
    single_shot,
)
from legacybench.tasks import _sample, pilot_single_shot

ROOT = Path(__file__).resolve().parents[1]


def test_agentic_system_prompt_fills_every_placeholder_for_every_task():
    # str.format raises on an unknown name, unlike Inspect's system_message, which
    # leaves it in the prompt as written.
    m = Manifest.load(ROOT / "tasks" / "pilot.yaml")
    for t in m.tasks:
        text = SYSTEM.format(**_sample(t).metadata)
        assert "{" not in text and "}" not in text, t.id
        assert f"$JAVA{t.source_java}_HOME" in text
        assert f"({t.baseline.tests_run})" in text


def test_single_shot_refuses_default_max_tokens():
    with pytest.raises(ValueError, match="max_tokens"):
        single_shot()
    with pytest.raises(ValueError, match="max_tokens"):
        single_shot(max_tokens=0)
    single_shot(max_tokens=128_000)


def test_pilot_single_shot_task_refuses_without_max_tokens():
    with pytest.raises(ValueError, match="max_tokens"):
        pilot_single_shot(strata="S")


def test_prompt_helpers_reproduce_the_previous_inline_formatting():
    files = [("pom.xml", "<project/>\n\n"), ("src/main/java/A.java", "class A {}\n")]
    old_parts = [f"=== FILE: {rel} ===\n{content.rstrip()}\n=== END FILE ===\n" for rel, content in files]
    snapshot, chars = render_snapshot(files)
    assert snapshot == "".join(old_parts) and chars == sum(len(c) for _, c in files)

    meta = {"source_java": 8, "target_java": 17, "baseline_tests_run": 13}
    old_instr = INSTRUCTIONS_ALL.format(source=8, target=17, tests_run=13, major=61)
    assert build_prompt(meta, snapshot) == old_instr + "\nHere is the repository:\n\n" + snapshot


def test_render_snapshot_stops_after_the_file_that_crosses_the_limit():
    files = [("a.java", "x" * 6), ("b.java", "y" * 6), ("c.java", "z" * 6)]
    snapshot, chars = render_snapshot(files, max_chars=10)
    assert "b.java" in snapshot and "c.java" not in snapshot and chars == 12


def test_list_snapshot_paths_matches_the_sandbox_find(tmp_path):
    for rel in [
        "pom.xml",
        "src/main/java/B.java",
        "src/main/java/A.java",
        "src/main/resources/app.properties",
        "README.md",
        "target/classes/Gen.java",
        ".git/config.xml",
        "module/target/Nested.java",
    ]:
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    assert list_snapshot_paths(tmp_path) == [
        "module/target/Nested.java",
        "pom.xml",
        "src/main/java/A.java",
        "src/main/java/B.java",
        "src/main/resources/app.properties",
    ]
