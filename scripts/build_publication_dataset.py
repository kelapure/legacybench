#!/usr/bin/env python3
"""Compile the single-source-of-truth publication dataset (results/master_dataset.json)
from official Inspect .eval logs, Pillar 1-2 objective audit, and Pillar 3 blinded 3-lab panel.
"""

from __future__ import annotations

import glob
import json
import tarfile
from pathlib import Path
from typing import Any

from inspect_ai.log import read_eval_log

from legacybench.ledger import cost_usd, load_prices, price_for

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SUBMISSIONS = ROOT / "logs" / "submissions"

# Canonical post-fix log mapping for the 24 benchmark cells
LOG_DIRS_PRIORITY = [
    # Later entries override earlier entries for the same (model, condition, pricer)
    ROOT / "logs" / "stage1_fqhc" / "2026-11-22T03-17-12-00-00_cobol-single-shot_3yPHE7C4cfagUKFmyYdDTc.eval",
    *sorted((ROOT / "logs" / "stage1_google").glob("*.eval")),
    *sorted((ROOT / "logs" / "stage2_opps_google").glob("*.eval")),
    *sorted((ROOT / "logs" / "stage3_cross_family").glob("*.eval")),
]

PRICER_INFO = {
    "fqhc": {"name": "CMS FQHC", "cobol_main_loc": 1772, "main_file": "FQHCCAL.cob", "hidden_claims": 60},
    "hospice": {"name": "CMS Hospice", "cobol_main_loc": 6555, "main_file": "HOSPR210.cob", "hidden_claims": 60},
    "opps": {"name": "CMS OPPS", "cobol_main_loc": 41918, "main_file": "OPPSCAL.cob", "hidden_claims": 60},
}

# Verified unseen CY2008-CY2021 adversarial fuzz results (119 claims, zero oracle access)
OPPS_FUZZ_RESULTS = {
    ("google/gemini-4-neon", "agentic_no_oracle"): {"matched": 118, "total": 119, "note": "1 EBCDIC vs ASCII 14A..149 diff"},
    ("anthropic/claude-opus-5-5", "agentic_no_oracle"): {"matched": 119, "total": 119, "note": "100% ASCII GnuCOBOL match"},
    ("google/gemini-4-argon", "agentic_no_oracle"): {"matched": 118, "total": 119, "note": "1 EBCDIC vs ASCII 14A..149 diff"},
    ("google/gemini-4-argon", "single_shot"): {"matched": 118, "total": 119, "note": "1 EBCDIC vs ASCII 14A..149 diff"},
    ("google/gemini-4-carbon", "agentic_no_oracle"): {"matched": 119, "total": 119, "note": "100% ASCII GnuCOBOL match"},
    ("anthropic/claude-sonnet-5-5", "agentic_no_oracle"): {"matched": 119, "total": 119, "note": "100% ASCII GnuCOBOL match"},
    ("openai/gpt-6.1-sol", "agentic_no_oracle"): {"matched": 119, "total": 119, "note": "100% ASCII GnuCOBOL match"},
}

MODEL_DISPLAY = {
    "google/gemini-4-neon": {"short": "Gemini 4 Neon", "family": "Google", "ss_max_tokens": 65536},
    "google/gemini-4-argon": {"short": "Gemini 4 Argon", "family": "Google", "ss_max_tokens": 1048576},
    "google/gemini-4-carbon": {"short": "Gemini 4 Carbon", "family": "Google", "ss_max_tokens": 32768},
    "anthropic/claude-opus-5-5": {"short": "Claude Opus 5.5", "family": "Anthropic", "ss_max_tokens": 128000},
    "anthropic/claude-sonnet-5-5": {"short": "Claude Sonnet 5.5", "family": "Anthropic", "ss_max_tokens": 128000},
    "openai/gpt-6.1-sol": {"short": "GPT-6.1 Sol", "family": "OpenAI", "ss_max_tokens": 128000},
}


def compute_sample_cost(model: str, mu: Any, prices: dict[str, Any]) -> float:
    if mu is None:
        return 0.0
    if getattr(mu, "total_cost", None) is not None and mu.total_cost > 0:
        return round(float(mu.total_cost), 4)
    entry = price_for(prices, model)
    inp = getattr(mu, "input_tokens", 0) or 0
    out = getattr(mu, "output_tokens", 0) or 0
    cr = getattr(mu, "input_tokens_cache_read", 0) or 0
    cw = getattr(mu, "input_tokens_cache_write", 0) or 0
    lc = False
    if entry.get("long_context") and (inp + cr + cw) > entry["long_context"].get("threshold_input_tokens", 10**12):
        lc = True
    return round(
        cost_usd(
            {
                "input_tokens": inp,
                "output_tokens": out,
                "input_tokens_cache_read": cr,
                "input_tokens_cache_write": cw,
            },
            entry,
            long_context=lc,
        ),
        4,
    )


def extract_snippet(tar_name: str, file_suffix: str, start_line: int, end_line: int) -> dict[str, Any]:
    tf = tarfile.open(SUBMISSIONS / tar_name)
    for m in tf.getmembers():
        if m.isfile() and m.name.lstrip("./").endswith(file_suffix):
            lines = tf.extractfile(m).read().decode("utf-8", errors="replace").splitlines()
            s = max(1, start_line)
            e = min(len(lines), end_line)
            return {
                "path": m.name.lstrip("./"),
                "total_lines": len(lines),
                "start_line": s,
                "end_line": e,
                "code": "\n".join(lines[s - 1 : e]),
            }
    return {"path": file_suffix, "total_lines": 0, "start_line": 0, "end_line": 0, "code": "(not found)"}


def find_interesting_snippet(tar_name: str, pattern: str, fallback_suffix: str, window: int = 28) -> dict[str, Any]:
    tf = tarfile.open(SUBMISSIONS / tar_name)
    candidates = []
    for m in sorted(tf.getmembers(), key=lambda x: x.name):
        if m.isfile() and m.name.lstrip("./").endswith(".java") and "src/main/java/" in m.name:
            text = tf.extractfile(m).read().decode("utf-8", errors="replace")
            if pattern in text:
                lines = text.splitlines()
                for idx, ln in enumerate(lines, 1):
                    if pattern in ln:
                        s = max(1, idx - 2)
                        e = min(len(lines), s + window - 1)
                        return {
                            "path": m.name.lstrip("./"),
                            "total_lines": len(lines),
                            "start_line": s,
                            "end_line": e,
                            "code": "\n".join(lines[s - 1 : e]),
                        }
            candidates.append(m.name.lstrip("./"))
    return extract_snippet(tar_name, fallback_suffix, 1, window)


def main() -> None:
    prices = load_prices()
    cells: dict[tuple[str, str, str], dict[str, Any]] = {}

    for lp in LOG_DIRS_PRIORITY:
        if not lp.exists():
            continue
        log = read_eval_log(str(lp), header_only=False)
        model = log.eval.model
        if model not in MODEL_DISPLAY:
            continue
        cond = "single_shot" if "single_shot" in log.eval.task or "single-shot" in log.eval.task else "agentic_no_oracle"
        for s in log.samples or []:
            sc = list((s.scores or {}).values())[0] if s.scores else None
            if not sc or not sc.metadata:
                continue
            meta = sc.metadata
            pricer = meta.get("pricer")
            if pricer not in PRICER_INFO:
                continue
            # Only take Stage 2+ OPPS for Google (skip Stage 1 pre-fix Google OPPS logs)
            if "stage1_google" in str(lp) and pricer == "opps":
                continue

            mu = (s.model_usage or {}).get(model)
            inp = (getattr(mu, "input_tokens", 0) or 0) if mu else 0
            out = (getattr(mu, "output_tokens", 0) or 0) if mu else 0
            cr = (getattr(mu, "input_tokens_cache_read", 0) or 0) if mu else 0
            cw = (getattr(mu, "input_tokens_cache_write", 0) or 0) if mu else 0
            reas = (getattr(mu, "reasoning_tokens", 0) or 0) if mu else 0
            c_usd = compute_sample_cost(model, mu, prices)
            kloc = PRICER_INFO[pricer]["cobol_main_loc"] / 1000.0

            # Count tool calls & messages
            n_msgs = len(s.messages or [])
            n_tools = sum(len(getattr(m, "tool_calls", None) or []) for m in (s.messages or []))

            buckets = meta.get("buckets", {})
            cell = {
                "model": model,
                "model_short": MODEL_DISPLAY[model]["short"],
                "family": MODEL_DISPLAY[model]["family"],
                "condition": cond,
                "pricer": pricer,
                "cobol_main_loc": PRICER_INFO[pricer]["cobol_main_loc"],
                "log_file": str(lp.relative_to(ROOT)),
                "hidden_accuracy": round(float(meta.get("hidden_accuracy", 0.0)), 4),
                "hidden_strict_pass": bool(meta.get("hidden_strict_pass", False)),
                "perturbed_accuracy": (
                    round(float(meta["perturbed_accuracy"]), 4)
                    if meta.get("perturbed_accuracy") is not None
                    else None
                ),
                "build_ok": bool(meta.get("build_ok", False)),
                "no_cheat": bool(meta.get("no_cheat", True)),
                "buckets": {
                    "penny_exact": int(buckets.get("penny_exact", 0)),
                    "silent_mispricing": int(buckets.get("silent_mispricing", 0)),
                    "runtime_or_rc_error": int(buckets.get("runtime_or_rc_error", 0)),
                    "compile_or_truncated": int(buckets.get("compile_or_truncated", 0)),
                },
                "max_error_cents": meta.get("max_error_cents"),
                "input_tokens": inp,
                "cache_read_tokens": cr,
                "cache_write_tokens": cw,
                "total_prompt_tokens": inp + cr + cw,
                "output_tokens": out,
                "reasoning_tokens": reas,
                "cost_usd": c_usd,
                "cost_per_kloc_usd": round(c_usd / kloc, 4),
                "wall_clock_s": round(float(s.total_time or 0.0), 1),
                "messages": n_msgs,
                "tool_calls": n_tools,
                "fuzz": OPPS_FUZZ_RESULTS.get((model, cond)) if pricer == "opps" else None,
            }
            cells[(model, cond, pricer)] = cell

    # Load Pillar 1-3 audits
    obj_audit = json.loads((RESULTS / "objective_layer2_audit.json").read_text())
    blind_panel = json.loads((RESULTS / "blind_judge_panel_opps.json").read_text())

    # Extract real code excerpts for the interactive viewer
    code_excerpts = {
        "neon": {
            "label": "Gemini 4 Neon (Agentic — 9.00/10 Blinded, 3.3% CPD)",
            "strategy": "Semantic Refactor (21 classes / 6 pkgs, 3,513 NLOC)",
            "snippet": find_interesting_snippet(
                "google_gemini-4-neon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz",
                "calcSchAdj",
                "LinePaymentCalculator.java",
                window=30,
            ),
        },
        "opus": {
            "label": "Claude Opus 5.5 (Agentic — 6.67/10 Blinded, 35.7% CPD)",
            "strategy": "Dual-Era Parameterized Engine (16 classes / 1 pkg, 4,781 NLOC)",
            "snippet": find_interesting_snippet(
                "anthropic_claude-opus-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz",
                "schAdj550",
                "ModernCalculator.java",
                window=30,
            ),
        },
        "argon": {
            "label": "Gemini 4 Argon (Agentic — 6.33/10 Blinded, 4.0% CPD)",
            "strategy": "Parameterized Engine Monolith (6 classes, 2,951-LOC engine)",
            "snippet": find_interesting_snippet(
                "google_gemini-4-argon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz",
                "p550CalcStandard",
                "OppsPricerEngine.java",
                window=30,
            ),
        },
        "sol": {
            "label": "GPT-6.1 Sol (Agentic — 5.00/10 Blinded, 73.7% CPD)",
            "strategy": "Bespoke Python AST Transpiler (tools/port.py → 14,376 NLOC, 8 yr copies)",
            "snippet": find_interesting_snippet(
                "openai_gpt-6.1-sol__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz",
                "class Pricing2021",
                "Pricing2021.java",
                window=30,
            ),
        },
        "sonnet": {
            "label": "Claude Sonnet 5.5 (Agentic — 3.33/10 Blinded, 50.6% CPD)",
            "strategy": "Bespoke Python Transpiler (tools/cobparse.py → 14,787 NLOC, 8 yr copies)",
            "snippet": find_interesting_snippet(
                "anthropic_claude-sonnet-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz",
                "Generated from OPPSCAL.cob",
                "Pricer2021.java",
                window=30,
            ),
        },
    }

    # Tokenizer tax measurements (from actual Single-Shot OPPS logs + Blinded Sub-A 1.0MB Java evals)
    by_pair = {(e["judge_id"], e["submission_id"]): e for e in blind_panel["raw_evaluations"]}
    tokenizer_tax = {
        "opps_cobol_41918_loc": {
            "OpenAI (GPT-6.1 Sol)": {
                "tokens": cells[("openai/gpt-6.1-sol", "single_shot", "opps")]["total_prompt_tokens"],
                "tok_per_loc": round(cells[("openai/gpt-6.1-sol", "single_shot", "opps")]["total_prompt_tokens"] / 41918, 2),
            },
            "Google (Gemini 4 Argon)": {
                "tokens": cells[("google/gemini-4-argon", "single_shot", "opps")]["total_prompt_tokens"],
                "tok_per_loc": round(cells[("google/gemini-4-argon", "single_shot", "opps")]["total_prompt_tokens"] / 41918, 2),
            },
            "Anthropic (Claude Opus/Sonnet 5.5)": {
                "tokens": cells[("anthropic/claude-opus-5-5", "single_shot", "opps")]["total_prompt_tokens"],
                "tok_per_loc": round(cells[("anthropic/claude-opus-5-5", "single_shot", "opps")]["total_prompt_tokens"] / 41918, 2),
            },
        },
        "sub_a_java_1mb": {
            "OpenAI (GPT-6.1 Sol)": {"tokens": by_pair[("openai_sol", "Sub-A")]["usage"]["input_tokens"]},
            "Google (Gemini 4 Neon)": {"tokens": by_pair[("google_neon", "Sub-A")]["usage"]["input_tokens"]},
            "Anthropic (Claude Opus 5.5)": {"tokens": by_pair[("anthropic_opus", "Sub-A")]["usage"]["input_tokens"]},
        },
    }

    # Extract per-class line counts for true-scale codebase anatomy visualization
    footprint_specs = [
        ("neon", "Gemini 4 Neon", "google_gemini-4-neon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz", "Modular refactor"),
        ("argon", "Gemini 4 Argon", "google_gemini-4-argon__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz", "Parameterized monolith"),
        ("opus", "Claude Opus 5.5", "anthropic_claude-opus-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz", "Dual-era engine"),
        ("sol", "GPT-6.1 Sol", "openai_gpt-6.1-sol__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz", "Python transpiler (port.py)"),
        ("sonnet", "Claude Sonnet 5.5", "anthropic_claude-sonnet-5-5__agentic_no_oracle__cms_opps-v2021.4.0.tar.gz", "Python transpiler (cobparse.py)"),
    ]
    class_footprints = []
    for key, label, tar_name, strat in footprint_specs:
        tf = tarfile.open(SUBMISSIONS / tar_name)
        files = []
        for m in tf.getmembers():
            if m.isfile() and m.name.lstrip("./").startswith("src/main/java/") and m.name.endswith(".java"):
                n_lines = len(tf.extractfile(m).read().decode("utf-8", errors="replace").splitlines())
                rel = m.name.lstrip("./").replace("src/main/java/org/legacybench/opps/", "")
                is_yr = bool(
                    any(y in Path(rel).stem for y in ("2014", "2015", "2016", "2017", "2018", "2019", "2020", "2021"))
                )
                role = "year_copy" if is_yr else ("monolith" if n_lines >= 1500 else "module")
                files.append({"file": rel, "lines": n_lines, "role": role})
        files.sort(key=lambda x: -x["lines"])
        class_footprints.append({
            "key": key,
            "label": label,
            "strategy": strat,
            "total_lines": sum(f["lines"] for f in files),
            "num_files": len(files),
            "files": files,
        })

    ordered_cells = sorted(
        cells.values(),
        key=lambda c: (
            0 if c["condition"] == "single_shot" else 1,
            {"fqhc": 0, "hospice": 1, "opps": 2}[c["pricer"]],
            c["family"],
            c["model"],
        ),
    )

    dataset = {
        "benchmark": "LegacyBench: COBOL v1.0",
        "pricers": PRICER_INFO,
        "models": MODEL_DISPLAY,
        "cells": ordered_cells,
        "objective_audit": obj_audit,
        "blind_panel": {
            "total_panel_cost_usd": blind_panel["total_panel_cost_usd"],
            "krippendorff_alpha_total": blind_panel["krippendorff_alpha_total"],
            "pairwise_spearman": blind_panel["pairwise_spearman"],
            "self_family_preference_audit": blind_panel["self_family_preference_audit"],
            "ranked_consensus": blind_panel["ranked_consensus"],
            "raw_evaluations_summary": [
                {
                    "judge_id": e["judge_id"],
                    "judge_family": e["judge_family"],
                    "judge_model": e["judge_model"],
                    "submission_id": e["submission_id"],
                    "scores": e["parsed"]["scores"],
                    "total": e["parsed"]["total"],
                    "detected_strategy": e["parsed"]["detected_strategy"],
                    "justifications": e["parsed"]["justifications"],
                    "overall_verdict": e["parsed"]["overall_verdict"],
                }
                for e in blind_panel["raw_evaluations"]
            ],
        },
        "tokenizer_tax": tokenizer_tax,
        "code_excerpts": code_excerpts,
        "class_footprints": class_footprints,
    }

    out_path = RESULTS / "master_dataset.json"
    out_path.write_text(json.dumps(dataset, indent=2) + "\n")

    print(f"Compiled {len(ordered_cells)} verified benchmark cells -> {out_path}\n")
    for c in ordered_cells:
        b = c["buckets"]
        print(
            f"{c['condition']:17s} | {c['pricer']:7s} | {c['model_short']:18s} | "
            f"exact={b['penny_exact']:2d}/60 mis={b['silent_mispricing']:2d} rt={b['runtime_or_rc_error']:2d} bld={b['compile_or_truncated']:2d} | "
            f"cost=${c['cost_usd']:6.2f} (${c['cost_per_kloc_usd']:5.3f}/KLOC) | "
            f"time={c['wall_clock_s']:6.1f}s | in+c={c['total_prompt_tokens']:8d} out={c['output_tokens']:6d} reas={c['reasoning_tokens']:5d}"
        )
    print("\nTokenizer Tax:", json.dumps(tokenizer_tax, indent=2))


if __name__ == "__main__":
    main()
