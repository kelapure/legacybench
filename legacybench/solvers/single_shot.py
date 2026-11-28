"""Single-response arm.

The model sees the whole repository and must return the migrated repository in one
response using a fenced multi-file format. No tools, no feedback. This is the arm
that tests the one-shot thesis: it is deliberately handicapped by output caps, and
that handicap is the measurement.
"""

from __future__ import annotations

import fnmatch
import os
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from inspect_ai.model import ChatMessageUser
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.util import sandbox

FILE_START = re.compile(r"^=== FILE: (.+?) ===\s*$")
FILE_END = re.compile(r"^=== END FILE ===\s*$")
DELETE_RE = re.compile(r"^=== DELETE: (.+?) ===\s*$")

REPO_ROOT = "/workspace/repo"

INCLUDE_PATTERNS = ("*.java", "pom.xml", "*.properties", "*.xml", "*.yml", "*.yaml", "*.gradle", "*.kt")
MAX_SNAPSHOT_CHARS = 2_500_000  # ~600K tokens; above this the task is out of range for any model


@dataclass
class ParsedResponse:
    files: dict[str, str] = field(default_factory=dict)
    deletes: list[str] = field(default_factory=list)
    truncated: bool = False
    errors: list[str] = field(default_factory=list)


def _safe_rel_path(p: str) -> str | None:
    p = p.strip().strip("`").strip()
    if not p or p.startswith("/") or p.startswith("\\"):
        return None
    norm = posixpath.normpath(p)
    if norm.startswith("..") or "/../" in norm or norm == ".":
        return None
    return norm


def parse_multi_file(text: str) -> ParsedResponse:
    """Parse the fenced multi-file format. Pure function, unit-tested."""
    out = ParsedResponse()
    cur: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        if cur is None:
            m = FILE_START.match(line)
            if m:
                path = _safe_rel_path(m.group(1))
                if path is None:
                    out.errors.append(f"unsafe path rejected: {m.group(1)!r}")
                    cur = "\0reject"
                else:
                    cur = path
                buf = []
                continue
            d = DELETE_RE.match(line)
            if d:
                path = _safe_rel_path(d.group(1))
                if path is None:
                    out.errors.append(f"unsafe delete rejected: {d.group(1)!r}")
                else:
                    out.deletes.append(path)
            continue
        if FILE_END.match(line):
            if cur != "\0reject":
                if (
                    len(buf) >= 2
                    and re.match(r"^```[a-zA-Z0-9_-]*\s*$", buf[0])
                    and re.match(r"^```\s*$", buf[-1])
                ):
                    buf = buf[1:-1]
                out.files[cur] = "\n".join(buf) + ("\n" if buf else "")
            cur = None
            buf = []
            continue
        buf.append(line)
    if cur is not None:
        out.truncated = True
        out.errors.append(f"unterminated file block: {cur!r}")
    return out


INSTRUCTIONS_ALL = """\
You are migrating a Java {source} Maven project to Java {target} in ONE response, with no tools and no follow-up.

Success is judged mechanically, in this order:
1. `mvn compile` succeeds on JDK {target}.
2. `mvn test` succeeds on JDK {target}: all existing tests pass.
3. Files under src/test are byte-for-byte unchanged (you may not edit, delete, or add tests).
4. The number of tests run is not lower than before ({tests_run}).
5. Compiled classes target JDK {target} (class-file major version {major}).
6. Line coverage does not fall more than 5% relative to the original.

Emit the COMPLETE migrated repository: every source and build file, in full, even files you did not change. \
Use exactly this format for each file, with nothing between blocks:

=== FILE: relative/path/from/repo/root ===
<entire file contents>
=== END FILE ===

To delete a file write a single line: === DELETE: relative/path ===
Do not use Markdown code fences. Do not write explanations. Start with the first file block immediately.
"""

INSTRUCTIONS_CHANGED = INSTRUCTIONS_ALL.replace(
    "Emit the COMPLETE migrated repository: every source and build file, in full, even files you did not change.",
    "Emit every file you change, in full. Files you do not emit are kept as they are.",
)


def render_snapshot(files: Iterable[tuple[str, str]], max_chars: int = MAX_SNAPSHOT_CHARS) -> tuple[str, int]:
    """Concatenate (path, content) pairs in the multi-file format, stopping after the
    file that takes the total past max_chars. Returns (snapshot, chars).

    Pure function shared with scripts/count_prompt_tokens.py, so the measured prompt
    sizes are the sizes the models see.
    """
    parts: list[str] = []
    total = 0
    for rel, content in files:
        parts.append(f"=== FILE: {rel} ===\n{content.rstrip()}\n=== END FILE ===\n")
        total += len(content)
        if total > max_chars:
            break
    return "".join(parts), total


def render_instructions(meta: dict, emit_all_files: bool = True) -> str:
    return (INSTRUCTIONS_ALL if emit_all_files else INSTRUCTIONS_CHANGED).format(
        source=meta.get("source_java", 8),
        target=meta.get("target_java", 17),
        tests_run=meta.get("baseline_tests_run", "unknown"),
        major=44 + int(meta.get("target_java", 17)),
    )


def build_prompt(meta: dict, snapshot: str, emit_all_files: bool = True) -> str:
    return render_instructions(meta, emit_all_files) + "\nHere is the repository:\n\n" + snapshot


def list_snapshot_paths(root: str | Path) -> list[str]:
    """Host-side twin of the sandbox `find` in _snapshot_repo: same patterns, same
    top-level exclusions, byte-order sort."""
    root = Path(root)
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root).as_posix()
        if rel_dir == "." and (".git" in dirnames or "target" in dirnames):
            dirnames[:] = [d for d in dirnames if d not in (".git", "target")]
        for name in filenames:
            full = Path(dirpath) / name
            if full.is_symlink() or not full.is_file():
                continue
            if any(fnmatch.fnmatchcase(name, pat) for pat in INCLUDE_PATTERNS):
                out.append(name if rel_dir == "." else f"{rel_dir}/{name}")
    return sorted(out)


async def _snapshot_repo() -> tuple[str, int, int]:
    """Return a concatenated snapshot of the repository from the sandbox."""
    find = " -o ".join(f"-name '{p}'" for p in INCLUDE_PATTERNS)
    cmd = f"cd {REPO_ROOT} && find . -type f \\( {find} \\) -not -path './target/*' -not -path './.git/*' | sort"
    res = await sandbox().exec(["bash", "-lc", cmd], timeout=120)
    paths = [p.strip()[2:] for p in res.stdout.splitlines() if p.strip()]
    files = [(rel, await sandbox().read_file(f"{REPO_ROOT}/{rel}")) for rel in paths]
    snapshot, total = render_snapshot(files)
    return snapshot, len(paths), total


@solver
def single_shot(emit_all_files: bool = True, max_tokens: int | None = None) -> Solver:
    # The output cap is the arm's independent variable, so it is never left to a
    # default: Inspect's Claude default at high effort is 48,000 tokens including
    # thinking, and Google's is the vendor's (docs/00 section 12, F2 and D2).
    if not max_tokens or max_tokens <= 0:
        raise ValueError(
            "single_shot needs an explicit max_tokens (pass -T max_tokens=N with the "
            "registered per-model value); refusing to run at a provider or Inspect default"
        )

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        meta = state.metadata
        snapshot, n_files, n_chars = await _snapshot_repo()
        state.store.set("single_shot.snapshot_files", n_files)
        state.store.set("single_shot.snapshot_chars", n_chars)
        state.messages = [ChatMessageUser(content=build_prompt(meta, snapshot, emit_all_files))]
        state = await generate(state, max_tokens=max_tokens)

        parsed = parse_multi_file(state.output.completion or "")
        written = 0
        for rel, content in parsed.files.items():
            await sandbox().write_file(f"{REPO_ROOT}/{rel}", content)
            written += 1
        for rel in parsed.deletes:
            await sandbox().exec(["rm", "-f", f"{REPO_ROOT}/{rel}"], timeout=30)
        usage = state.output.usage
        state.store.set("single_shot.files_written", written)
        state.store.set("single_shot.files_deleted", len(parsed.deletes))
        state.store.set("single_shot.truncated", parsed.truncated)
        state.store.set("single_shot.stop_reason", state.output.stop_reason)
        state.store.set("single_shot.parse_errors", parsed.errors)
        state.store.set("single_shot.output_tokens", getattr(usage, "output_tokens", None) if usage else None)
        state.store.set("single_shot.reasoning_tokens", getattr(usage, "reasoning_tokens", None) if usage else None)
        state.store.set("single_shot.emit_all_files", emit_all_files)
        state.store.set("single_shot.max_tokens", max_tokens)
        return state

    return solve
