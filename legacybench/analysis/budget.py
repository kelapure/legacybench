"""Pre-flight spend bounds (docs/00 section 12, F3 and D2).

Inspect checks --cost-limit before a call is dispatched and after it returns, so the
cap cannot stop a sample that makes one call (the probe and the single-shot arm), and
an agentic sample can pass its cap by one call. These functions bound spend from the
run plan (prereg/runplan.yaml), the manifest and the price sheet before a launch:

- expected: outputs at their estimated length, with no thinking allowance. For the
  probe that is the requested length; for single-shot, the measured prompt, because the
  whole repository comes back; for agentic, the per-sample estimate in the run plan.
- strict: every call reaches max_tokens, every allowed retry happens, and every
  agentic sample spends its cap plus one maximum-size call.

Launch rule (D2): expected <= the line's allocation, and strict <= allocation + reserve.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from legacybench.ledger import cost_usd, is_long_context, price_for
from legacybench.manifest import Manifest, Task, parse_strata


@dataclass(frozen=True)
class Bound:
    line: str
    model: str
    samples: int
    expected_usd: float
    strict_usd: float


def call_cost(entry: dict[str, Any], input_tokens: int, output_tokens: int) -> float:
    usage = {"input_tokens": input_tokens, "output_tokens": output_tokens}
    return cost_usd(usage, entry, long_context=is_long_context(usage, entry))


def prompt_tokens(task: Task, model: str) -> int:
    """The task's measured single-shot prompt in the model's tokenizer, or the closest stand-in.

    OpenAI models use the o200k_base count; a model with no count of its own uses the
    largest count available, which overstates rather than understates its cost.
    """
    counts = task.size.prompt_tokens or {}
    vendor = model.split("/", 1)[0]
    if vendor == "openai" and "tiktoken/o200k_base" in counts:
        return counts["tiktoken/o200k_base"]
    own = [v for k, v in counts.items() if k.startswith(vendor + "/")]
    if own:
        return own[0]
    return max(counts.values()) if counts else task.size.est_output_tokens


def probe_bounds(name: str, cfg: dict[str, Any], prices: dict[str, Any]) -> list[Bound]:
    out = []
    lengths, prompt, retries = cfg["lengths"], cfg.get("prompt_tokens", 200), cfg.get("retries", 0)
    for model, mc in cfg["models"].items():
        e, cap = price_for(prices, model), mc["max_tokens"]
        expected = sum(call_cost(e, prompt, min(n * cfg["tokens_per_function"], cap)) for n in lengths)
        strict = (1 + retries) * len(lengths) * call_cost(e, prompt, cap)
        out.append(Bound(name, model, len(lengths), expected, strict))
    return out


def single_shot_bounds(name: str, cfg: dict[str, Any], prices: dict[str, Any], tasks: list[Task]) -> list[Bound]:
    out = []
    for model, mc in cfg["models"].items():
        e, cap = price_for(prices, model), mc["max_tokens"]
        expected = strict = 0.0
        for t in tasks:
            inp = prompt_tokens(t, model)
            emitted = max(inp - cfg.get("instruction_tokens", 0), 0)
            expected += call_cost(e, inp, min(emitted, cap))
            strict += call_cost(e, inp, cap)
        out.append(Bound(name, model, len(tasks), expected, strict))
    return out


def agentic_bounds(name: str, cfg: dict[str, Any], prices: dict[str, Any], tasks: list[Task]) -> list[Bound]:
    out = []
    n = len(tasks)
    for model, mc in cfg["models"].items():
        e, cap = price_for(prices, model), mc["cost_cap_usd"]
        overshoot = call_cost(e, cfg["call_input_tokens"], mc["call_max_tokens"])
        out.append(Bound(name, model, n, n * min(mc["expected_usd"], cap), n * (cap + overshoot)))
    return out


def line_tasks(manifest: Manifest, cfg: dict[str, Any]) -> list[Task]:
    arm = "single_shot" if cfg["kind"] == "single_shot" else "agentic"
    return manifest.by_strata(parse_strata(",".join(cfg["strata"])), arm=arm)


def plan_bounds(runplan: dict[str, Any], manifest: Manifest, prices: dict[str, Any], lines: Iterable[str] | None = None) -> list[Bound]:
    out: list[Bound] = []
    for name, cfg in runplan["lines"].items():
        if lines and name not in lines:
            continue
        if cfg["kind"] == "probe":
            out += probe_bounds(name, cfg, prices)
        elif cfg["kind"] == "single_shot":
            out += single_shot_bounds(name, cfg, prices, line_tasks(manifest, cfg))
        else:
            out += agentic_bounds(name, cfg, prices, line_tasks(manifest, cfg))
    return out


def launch_problems(bounds: list[Bound], runplan: dict[str, Any], spent_usd: float = 0.0) -> list[str]:
    """Every way the bounds break the D2 launch rule or the total budget; empty means launch."""
    alloc = runplan["allocations_usd"]
    reserve = alloc.get("reserve", 0.0)
    problems = []
    for line in dict.fromkeys(b.line for b in bounds):
        expected = sum(b.expected_usd for b in bounds if b.line == line)
        strict = sum(b.strict_usd for b in bounds if b.line == line)
        if expected > alloc[line]:
            problems.append(f"{line}: expected ${expected:.2f} is over its ${alloc[line]:.2f} allocation")
        if strict > alloc[line] + reserve:
            problems.append(f"{line}: strict ${strict:.2f} is over allocation + reserve ${alloc[line] + reserve:.2f}")
    total_expected = sum(b.expected_usd for b in bounds)
    if total_expected > runplan["budget_usd"] - spent_usd:
        problems.append(f"total expected ${total_expected:.2f} is over the remaining budget ${runplan['budget_usd'] - spent_usd:.2f}")
    return problems
