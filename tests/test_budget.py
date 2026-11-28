import pytest
import yaml

from legacybench.analysis.budget import Bound, agentic_bounds, launch_problems, probe_bounds, prompt_tokens, single_shot_bounds
from legacybench.ledger import load_prices
from legacybench.manifest import Task

ASTRA, SOL = "openai/gpt-6-astra", "openai/gpt-6.1-sol"


def _task(counts=None, est=10_000):
    return Task.model_validate(dict(
        id="freshbrew/x__y", capability="upgrade_in_place", benchmark_of_origin="FreshBrew", repo="x/y", commit="a" * 40,
        license="MIT", commit_date="2020-01-01", size={"loc": 1000, "java_files": 2, "est_output_tokens": est, "prompt_tokens": counts},
        stratum="S", baseline={"tests_run": 3}, arms=["single_shot", "agentic"]))


def test_one_capped_astra_probe_call_costs_six_forty():
    cfg = {"lengths": [60000], "tokens_per_function": 14, "prompt_tokens": 0, "retries": 1, "models": {ASTRA: {"max_tokens": 128000}}}
    (b,) = probe_bounds("probe", cfg, load_prices())
    assert b.expected_usd == pytest.approx(6.40) and b.strict_usd == pytest.approx(12.80)


def test_single_shot_expected_caps_the_emission_and_strict_assumes_the_cap():
    t = _task({"anthropic/claude-opus-5-5": 300_000, "tiktoken/o200k_base": 100_000})
    cfg = {"instruction_tokens": 0, "models": {SOL: {"max_tokens": 128000}}}
    (b,) = single_shot_bounds("single_shot", cfg, load_prices(), [t])
    assert b.expected_usd == pytest.approx(0.1 * 2.0 + 0.1 * 10.0)    # o200k count for OpenAI, emits 100K
    assert b.strict_usd == pytest.approx(0.1 * 2.0 + 0.128 * 10.0)


def test_prompt_tokens_falls_back_to_the_largest_count():
    t = _task({"anthropic/claude-opus-5-5": 300_000, "tiktoken/o200k_base": 100_000})
    assert prompt_tokens(t, "google/gemini-4-argon") == 300_000
    assert prompt_tokens(_task(None, est=12_345), "google/gemini-4-argon") == 12_345


def test_agentic_strict_adds_one_maximum_call_per_sample():
    cfg = {"call_input_tokens": 200_000, "models": {SOL: {"cost_cap_usd": 1.5, "expected_usd": 1.0, "call_max_tokens": 128000}}}
    (b,) = agentic_bounds("agentic", cfg, load_prices(), [_task(), _task()])
    assert b.expected_usd == pytest.approx(2.0)
    assert b.strict_usd == pytest.approx(2 * (1.5 + 0.2 * 2.0 + 0.128 * 10.0))


def test_launch_rule():
    plan = {"budget_usd": 200, "allocations_usd": {"probe": 25, "reserve": 30}}
    assert launch_problems([Bound("probe", ASTRA, 4, 20.0, 50.0)], plan) == []
    assert "expected" in launch_problems([Bound("probe", ASTRA, 4, 26.0, 50.0)], plan)[0]
    assert "strict" in launch_problems([Bound("probe", ASTRA, 4, 20.0, 56.0)], plan)[0]
    assert "remaining budget" in launch_problems([Bound("probe", ASTRA, 4, 20.0, 50.0)], plan, spent_usd=190)[0]


def test_runplan_lines_have_allocations():
    plan = yaml.safe_load(open("prereg/runplan.yaml"))
    assert set(plan["lines"]) <= set(plan["allocations_usd"])
    assert sum(plan["allocations_usd"].values()) <= plan["budget_usd"]
