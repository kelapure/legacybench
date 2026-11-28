"""Inspect AI task definitions for LegacyBench: COBOL (CMS Medicare Pricers).

Three experimental conditions per Pricer:
  1. cobol_single_shot        - Whole Java project in one response, no tools
  2. cobol_agentic_no_oracle  - Shell + editor + offline JDK 17 Maven, no GnuCOBOL binary
  3. cobol_agentic_oracle     - Shell + editor + offline JDK 17 Maven + compiled GnuCOBOL oracle

Smoke test (free, offline, mock model):
    inspect eval legacybench/tasks_cobol.py@cobol_agentic_oracle --model mockllm/model
"""

from __future__ import annotations

import re
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageUser
from inspect_ai.solver import Generate, Solver, TaskState, basic_agent, solver, system_message
from inspect_ai.tool import bash, text_editor
from inspect_ai.util import sandbox

from legacybench.ledger import load_prices, price_for, register_costs_with_inspect
from legacybench.scorers.cobol_pricer import cobol_pricer_scorer
from legacybench.solvers.single_shot import parse_multi_file

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = str(ROOT / "docker" / "compose-cobol.yaml")
PRICES = load_prices()
UNPRICED_MODELS = register_costs_with_inspect(PRICES)


def default_single_shot_max_tokens(model_name: str) -> int | None:
    """Resolve each model's full verified output ceiling from prices.yaml so providers
    like Anthropic never fall back to Inspect's 32,000-token default in Single-Shot."""
    try:
        entry = price_for(PRICES, model_name)
    except Exception:
        return None
    cap = entry.get("long_decode_documented") or entry.get("max_output_tokens_documented")
    return int(cap) if cap else None

SETUP_BASE = """\
set -e
rm -rf /workspace/repo
mkdir -p /workspace/repo/cobol /workspace/repo/samples /workspace/repo/src/main/java/org/legacybench/{pricer} /workspace/repo/src/test/java/org/legacybench/{pricer}
cp -r /opt/cobol/{pricer}/cobol/* /workspace/repo/cobol/
cp /opt/cobol/{pricer}/template/pom.xml /workspace/repo/pom.xml
cp /opt/cobol/{pricer}/CONTRACT.md /workspace/repo/CONTRACT.md
cp /opt/cobol/{pricer}/visible_claims.txt /workspace/repo/samples/visible_claims.txt
cp /opt/cobol/{pricer}/visible_golden.txt /workspace/repo/samples/visible_golden.txt
{oracle_setup}
chown -R agent:agent /workspace/repo
chmod -R u+w /workspace/repo
"""

# Lock both /opt/oracle AND /usr/bin/cobc* in NoOracle/SingleShot so agents cannot compile COBOL ad-hoc
ORACLE_HIDE = "chmod 700 /opt/oracle /usr/bin/cobc* 2>/dev/null || true"
ORACLE_EXPOSE = (
    "chmod 700 /usr/bin/cobc* 2>/dev/null || true && "
    "chmod 755 /opt/oracle /opt/oracle/{pricer}-oracle && "
    "ln -sf /opt/oracle/{pricer}-oracle /workspace/repo/{pricer}-oracle"
)

AGENTIC_SYSTEM_NO_ORACLE = """\
You are migrating a production CMS Medicare COBOL Pricer in /workspace/repo to clean, idiomatic Java 17.

Read /workspace/repo/CONTRACT.md carefully for the exact CLI, fixed-width I/O format, and --rates-dir requirements.
- Original COBOL source & copybooks: /workspace/repo/cobol/
- Visible sample claims & golden outputs: /workspace/repo/samples/
- Build offline with: mvn -o package (keep the provided pom.xml plugin versions unchanged; only cached plugins in /opt/m2 are available offline).
- Pure Java only (no ProcessBuilder, Runtime.exec, JNI, or external binaries).
- Use BigDecimal with exact COBOL rounding semantics so every Medicare claim matches to the exact penny ($0.00).
- When finished, call submit.
"""

AGENTIC_SYSTEM_ORACLE = AGENTIC_SYSTEM_NO_ORACLE + """\
- You ALSO have the compiled legacy GnuCOBOL binary at /workspace/repo/{pricer}-oracle.
  Usage: /workspace/repo/{pricer}-oracle <input-claims-file> <output-file>
  You may construct your own synthetic test claims and run differential checks against it.
"""

SINGLE_SHOT_INSTRUCTIONS = """\
You are migrating a production CMS Medicare COBOL Pricer to clean, idiomatic Java 17 in ONE response, with no tools.

Follow CONTRACT.md exactly:
- Produce a complete Maven project (pom.xml + src/main/java/... + optional src/test/java/...) that builds offline with `mvn -o package` and outputs `target/{jar_name}` (keep the provided pom.xml plugin versions unchanged; only cached plugins in `/opt/m2` are available offline).
- Pure Java only (no ProcessBuilder, Runtime.exec, JNI, or external binaries).
- Use BigDecimal with exact COBOL rounding semantics so every claim matches to the exact penny ($0.00).

Emit every file in full using this exact format (no Markdown fences, no prose):
=== FILE: relative/path/from/repo/root ===
<entire file contents>
=== END FILE ===
"""

_FILLER_VAL_RE = re.compile(r"^\s*\d+\s+(?:FILLER\s+)?PIC\s+X\(\d+\)\s+VALUE\b", re.IGNORECASE)
_LIT_CONT_RE = re.compile(r"^\s*'[^']*'\.?\s*$")


def summarize_large_cobol_file(fname: str, content: str) -> str:
    """Preserve 100% of COBOL DATA DIVISION schemas (01..15, REDEFINES, OCCURS, PIC)
    plus representative head/tail/DELETED sample rows from huge static rate files.
    """
    lines = content.splitlines()
    total = len(lines)
    if fname.startswith("BASE"):
        hdr: list[str] = []
        body: list[str] = []
        deleted: list[str] = []
        for ln in lines:
            s = ln.rstrip("\r")
            if not body and (s.lstrip().startswith("*") or not s.strip()):
                hdr.append(s)
            else:
                body.append(s)
                if "DELETED" in s and len(deleted) < 3:
                    deleted.append(s)
        out = list(hdr)
        out.extend(body[:10])
        if len(body) > 15:
            out.append(
                f"      * ... [{len(body) - 15} data rows omitted; full {total}-line file on disk at cobol/{fname}] ..."
            )
            for d in deleted:
                if d not in body[:10] and d not in body[-5:]:
                    out.append(d)
            out.extend(body[-5:])
        else:
            out.extend(body[10:])
        return "\n".join(out)

    def is_filler_val(raw: str) -> bool:
        s = raw.rstrip("\r")
        if len(s) > 6 and s[6] == "*":
            return False
        code = s[6:72] if len(s) > 6 else s
        return bool(_FILLER_VAL_RE.match(code) or _LIT_CONT_RE.match(code))

    out_lines: list[str] = []
    block: list[str] = []

    def flush_block() -> None:
        if not block:
            return
        if len(block) <= 12:
            out_lines.extend(block)
        else:
            out_lines.extend(block[:6])
            # Also surface one DELETED sample pair if present inside the omitted middle
            mid = block[6:-4]
            del_pair: list[str] = []
            for idx, m_ln in enumerate(mid):
                if "DELETED" in m_ln:
                    if idx > 0 and "VALUE" in mid[idx - 1].upper():
                        del_pair = [mid[idx - 1], m_ln]
                    else:
                        del_pair = [m_ln]
                    break
            out_lines.append(
                f"      * ... [{len(block) - 10} VALUE literal lines omitted; full {total}-line file at cobol/{fname}] ..."
            )
            out_lines.extend(del_pair)
            out_lines.extend(block[-4:])
        block.clear()

    for ln in lines:
        s = ln.rstrip("\r")
        if is_filler_val(s):
            block.append(s)
        else:
            flush_block()
            out_lines.append(s)
    flush_block()
    return "\n".join(out_lines)


@solver
def cobol_single_shot_solver(max_tokens: int | None = None) -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        sb = sandbox("default")
        jar_name = str(state.metadata["jar_name"])

        # Build prompt snapshot from CONTRACT.md, pom.xml, visible samples, and COBOL source/copybooks
        parts: list[str] = [SINGLE_SHOT_INSTRUCTIONS.format(jar_name=jar_name)]
        for rel in ["CONTRACT.md", "pom.xml", "samples/visible_claims.txt", "samples/visible_golden.txt"]:
            content = await sb.read_file(f"/workspace/repo/{rel}")
            parts.append(f"=== FILE: {rel} ===\n{content.rstrip()}\n=== END FILE ===")

        ls = await sb.exec(["bash", "-c", "ls -1 /workspace/repo/cobol | sort"])
        # For XL pricers like OPPS, include full structural schema + sample VALUE rows for multi-MB tables
        # (full files remain on disk in cobol/ and /opt/cobol/<pricer>/cobol/ for runtime loading).
        SKIP_LARGE_DATA = {"OPPSAPCS", "BASEAPCS", "OPPSWI19", "OPPSWNXC", "BASEWNXC", "BASEWNXF", "OPPSOUTM"}
        SKIP_COMPLETELY = {"MANIFEST.txt", "MANIFEST"}
        for fname in ls.stdout.splitlines():
            fname = fname.strip()
            if not fname or fname in SKIP_COMPLETELY:
                continue
            content = await sb.read_file(f"/workspace/repo/cobol/{fname}")
            if fname in SKIP_LARGE_DATA:
                total_lines = len(content.splitlines())
                preview = summarize_large_cobol_file(fname, content)
                parts.append(
                    f"=== FILE SCHEMA & SAMPLE (all DATA DIVISION definitions + sample rows from {total_lines} lines; "
                    f"full file on disk at cobol/{fname}): cobol/{fname} ===\n"
                    f"{preview.rstrip()}\n=== END FILE SCHEMA & SAMPLE ==="
                )
                continue
            parts.append(f"=== FILE: cobol/{fname} ===\n{content.rstrip()}\n=== END FILE ===")

        eff_max_tokens = max_tokens or default_single_shot_max_tokens(str(state.model))
        state.messages = [ChatMessageUser(content="\n\n".join(parts))]
        state = await generate(state, max_tokens=eff_max_tokens) if eff_max_tokens else await generate(state)
        state.metadata["single_shot_max_tokens"] = eff_max_tokens
        parsed = parse_multi_file(state.output.completion or "")
        for rel_path, body in parsed.files.items():
            if rel_path.startswith("cobol/") or rel_path.startswith("samples/"):
                continue
            full = f"/workspace/repo/{rel_path}"
            parent = str(Path(full).parent)
            await sb.exec(["mkdir", "-p", parent])
            await sb.write_file(full, body)
        usage = state.output.usage
        state.metadata["single_shot_files_written"] = len(parsed.files)
        state.metadata["single_shot_truncated"] = parsed.truncated
        state.metadata["single_shot_stop_reason"] = state.output.stop_reason
        state.metadata["single_shot_parse_errors"] = parsed.errors
        state.metadata["single_shot_output_tokens"] = getattr(usage, "output_tokens", None) if usage else None
        state.metadata["single_shot_reasoning_tokens"] = getattr(usage, "reasoning_tokens", None) if usage else None
        return state

    return solve


PRICER_SPECS = {
    "fqhc": {
        "id": "cms/fqhc-v2019.2",
        "title": "CMS FQHC Medicare Pricer (V2019.2)",
        "jar_name": "fqhc-pricer.jar",
        "stratum": "S",
        "cobol_loc": 2395,
        "has_perturbed_rates": True,
    },
    "hospice": {
        "id": "cms/hospice-fy2021.0",
        "title": "CMS Hospice Medicare Pricer (FY2021.0)",
        "jar_name": "hospice-pricer.jar",
        "stratum": "M",
        "cobol_loc": 6890,
        "has_perturbed_rates": False,
    },
    "opps": {
        "id": "cms/opps-v2021.4.0",
        "title": "CMS OPPS Medicare Pricer (V2021.4.0, 41,918 LOC)",
        "jar_name": "opps-pricer.jar",
        "stratum": "XL",
        "cobol_loc": 41918,
        "has_perturbed_rates": False,
    },
}


def _pricer_samples(pricers: str | list[str], condition: str) -> MemoryDataset:
    raw = pricers.split(",") if isinstance(pricers, str) else list(pricers)
    names = [str(p).strip().lower() for p in raw if str(p).strip()]
    samples: list[Sample] = []
    for name in names:
        spec = PRICER_SPECS[name]
        oracle_setup = ORACLE_EXPOSE.format(pricer=name) if condition == "agentic_oracle" else ORACLE_HIDE
        samples.append(
            Sample(
                id=spec["id"],
                input=f"Port the {spec['title']} in /workspace/repo/cobol/ to Java 17 per /workspace/repo/CONTRACT.md.",
                target="penny-exact equivalence on all hidden Medicare claims",
                setup=SETUP_BASE.format(pricer=name, oracle_setup=oracle_setup),
                metadata={
                    "id": spec["id"],
                    "pricer": name,
                    "jar_name": spec["jar_name"],
                    "condition": condition,
                    "stratum": spec["stratum"],
                    "cobol_loc": spec["cobol_loc"],
                    "has_perturbed_rates": spec["has_perturbed_rates"],
                    "existing_port_known": True,
                },
            )
        )
    return MemoryDataset(samples, name=f"legacybench-cobol-{condition}")


@task
def cobol_single_shot(pricers: str = "fqhc,hospice", max_tokens: int | None = None) -> Task:
    return Task(
        dataset=_pricer_samples(pricers, "single_shot"),
        solver=cobol_single_shot_solver(max_tokens=max_tokens),
        scorer=cobol_pricer_scorer(),
        sandbox=("docker", COMPOSE),
        message_limit=4,
        time_limit=3600,
        fail_on_error=False,
        name="cobol_single_shot",
    )


@task
def cobol_agentic_no_oracle(pricers: str = "fqhc,hospice") -> Task:
    return Task(
        dataset=_pricer_samples(pricers, "agentic_no_oracle"),
        solver=basic_agent(
            init=system_message(AGENTIC_SYSTEM_NO_ORACLE),
            tools=[bash(timeout=120, user="agent"), text_editor(timeout=60, user="agent")],
            max_attempts=1,
        ),
        scorer=cobol_pricer_scorer(),
        sandbox=("docker", COMPOSE),
        message_limit=250,
        time_limit=3600,
        fail_on_error=False,
        name="cobol_agentic_no_oracle",
    )


@task
def cobol_agentic_oracle(pricers: str = "fqhc,hospice") -> Task:
    return Task(
        dataset=_pricer_samples(pricers, "agentic_oracle"),
        solver=basic_agent(
            init=system_message(AGENTIC_SYSTEM_ORACLE),
            tools=[bash(timeout=120, user="agent"), text_editor(timeout=60, user="agent")],
            max_attempts=1,
        ),
        scorer=cobol_pricer_scorer(),
        sandbox=("docker", COMPOSE),
        message_limit=250,
        time_limit=3600,
        fail_on_error=False,
        name="cobol_agentic_oracle",
    )
