from types import SimpleNamespace

import pytest

from legacybench.ledger import billable_calls, ledger_for_sample, load_prices

SOL = "openai/gpt-6.1-sol"


def _call(inp, out, cache=None, model=SOL):
    usage = SimpleNamespace(input_tokens=inp, output_tokens=out, input_tokens_cache_read=0, input_tokens_cache_write=0, reasoning_tokens=0)
    return SimpleNamespace(event="model", model=model, cache=cache, output=SimpleNamespace(usage=usage), working_time=1.0)


def _sample(events, total_in, total_out):
    usage = SimpleNamespace(input_tokens=total_in, output_tokens=total_out, input_tokens_cache_read=0, input_tokens_cache_write=0, reasoning_tokens=0)
    return SimpleNamespace(id="s", metadata={"id": "t", "stratum": "S"}, scores={}, model_usage={SOL: usage},
                           total_time=None, working_time=None, events=events, error=None, limit=None)


def test_calls_under_the_threshold_stay_at_base_rate_even_when_the_sample_total_crosses_it():
    # Two 150K-input calls: 300K in total, but no single request is long-context.
    s = _sample([_call(150_000, 1_000), _call(150_000, 1_000)], 300_000, 2_000)
    row = ledger_for_sample(s, load_prices(), arm="agentic", model=SOL)
    assert row.cost_usd == pytest.approx(2 * (0.15 * 2.0 + 0.001 * 10.0))
    assert row.extra["cost_basis"] == "per_call" and "usage_mismatch_tokens" not in row.extra


def test_a_single_long_request_gets_the_long_context_rate():
    s = _sample([_call(300_000, 1_000)], 300_000, 1_000)
    row = ledger_for_sample(s, load_prices(), arm="single_shot", model=SOL)
    assert row.cost_usd == pytest.approx(0.3 * 4.0 + 0.001 * 15.0)


def test_cache_reads_are_not_billed():
    events = [_call(100_000, 1_000), _call(100_000, 1_000, cache="read")]
    assert len(billable_calls(_sample(events, 100_000, 1_000))) == 1


def test_missing_per_call_usage_falls_back_to_base_rate_and_says_so():
    s = _sample([SimpleNamespace(event="model", working_time=1.0)], 300_000, 1_000)
    row = ledger_for_sample(s, load_prices(), arm="agentic", model=SOL)
    assert row.cost_usd == pytest.approx(0.3 * 2.0 + 0.001 * 10.0)
    assert row.extra["cost_basis"] == "sample_total_base_rate"


def test_token_totals_that_disagree_with_the_calls_are_flagged():
    s = _sample([_call(100_000, 1_000)], 150_000, 1_000)
    row = ledger_for_sample(s, load_prices(), arm="agentic", model=SOL)
    assert row.extra["usage_mismatch_tokens"] == 50_000
