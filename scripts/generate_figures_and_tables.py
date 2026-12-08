#!/usr/bin/env python3
"""Generate all 5 Core Tables and 2 Publication Figures from results/master_dataset.json.

All text follows ASD-STE100 (Simplified Technical English) rules:
short sentences, active voice, simple verb tenses, and plain technical vocabulary.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.ticker as mticker
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGS = RESULTS / "figures"
TABLES.mkdir(parents=True, exist_ok=True)
FIGS.mkdir(parents=True, exist_ok=True)

DATA = json.loads((RESULTS / "master_dataset.json").read_text())

PALETTE = {
    "bg": "#FFFFFF",
    "panel_bg": "#FAFBFD",
    "grid": "#E5E7EB",
    "ink": "#111827",
    "muted": "#6B7280",
    "exact": "#10B981",
    "misprice": "#EF4444",
    "runtime": "#F59E0B",
    "build": "#9CA3AF",
    "semantic": "#0F766E",
    "param": "#2563EB",
    "transpiler": "#DC2626",
    "openai": "#10A37F",
    "google": "#2563EB",
    "anthropic": "#D97706",
}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#D1D5DB",
    "axes.linewidth": 0.8,
    "xtick.color": PALETTE["ink"],
    "ytick.color": PALETTE["ink"],
    "text.color": PALETTE["ink"],
})


def lookup_cell(model: str, cond: str, pricer: str) -> dict[str, Any]:
    for c in DATA["cells"]:
        if c["model"] == model and c["condition"] == cond and c["pricer"] == pricer:
            return c
    raise KeyError((model, cond, pricer))


def generate_tables() -> None:
    models_order = [
        "google/gemini-4-neon",
        "anthropic/claude-opus-5-5",
        "google/gemini-4-argon",
        "openai/gpt-6.1-sol",
        "google/gemini-4-carbon",
        "anthropic/claude-sonnet-5-5",
    ]

    # --- Table 1 ---
    t1 = [
        "# Table 1. Layer 1 Exact Match Results (60 Hidden Claims per Program)",
        "",
        "| Model (Vendor) | Single-Shot Output Limit | FQHC Single-Shot (1.8K LOC) | FQHC Perturbed Rates (60) | Hospice Single-Shot (6.6K LOC) | OPPS Single-Shot (41.9K LOC) | OPPS Agentic, No Compiler (60) | OPPS Unseen Fuzz (119) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in models_order:
        md = DATA["models"][m]
        fq = lookup_cell(m, "single_shot", "fqhc")
        ho = lookup_cell(m, "single_shot", "hospice")
        os_ = lookup_cell(m, "single_shot", "opps")
        oa = lookup_cell(m, "agentic_no_oracle", "opps")

        def fmt_cell(c: dict[str, Any]) -> str:
            pe = c["buckets"]["penny_exact"]
            if pe == 60:
                return "**60/60** (`100%`)"
            if pe > 0:
                return f"{pe}/60 (`{pe/60*100:.1f}%`)"
            if c["buckets"]["runtime_or_rc_error"] > 0 and c["model"] == "google/gemini-4-neon":
                return "0/60 (truncated at 64K)"
            return "0/60 (build or limit)"

        pert = f"{int(round(fq['perturbed_accuracy']*60))}/60" if fq["perturbed_accuracy"] is not None else "—"
        fz = oa["fuzz"]
        fz_s = f"**{fz['matched']}/{fz['total']}** (`{fz['matched']/fz['total']*100:.1f}%`)" if fz else "—"
        t1.append(
            f"| **{md['short']}** ({md['family']}) | `{md['ss_max_tokens']:,}` | {fmt_cell(fq)} | {pert} | {fmt_cell(ho)} | {fmt_cell(os_)} | {fmt_cell(oa)} | {fz_s} |"
        )
    t1 += [
        "",
        "Notes:",
        "- `Claude Opus 5.5` missed 1 of 60 `FQHC` claims (Claim 51). It omitted a `W-DAY-SUM-MAX > 0` check and returned line code `08` instead of `00`.",
        "- In `OPPS` single-shot mode, `Opus 5.5` and `Sonnet 5.5` hit the `1M` context limit (`977.6K` input tokens plus `70.6K` thinking tokens).",
        "- `Neon` stopped at `65,536` output tokens (`80%` thinking tokens). `Carbon` used `99.99%` of its `32,768` token limit for thinking.",
        "- `GPT-6.1 Sol` changed `pom.xml` to require an uncached plugin and did not implement blood split logic.",
        "- In agentic mode without a COBOL compiler, all 6 models matched `60/60` hidden claims. The `1/119` fuzz difference on `Neon` and `Argon` comes from EBCDIC vs. ASCII sort order on `'14A' THRU '149'`.",
    ]
    (TABLES / "table1_layer1_accuracy.md").write_text("\n".join(t1) + "\n")

    # --- Table 2 ---
    t2 = [
        "# Table 2. Unit Cost for OPPS (41,918 LOC COBOL, Passing Runs)",
        "",
        "| Model (Mode) | Total Cost | Cost per KLOC | Prompt Tokens | Cache Hit Rate | Output Tokens (Thinking %) | Wall Time | Tool Calls (Messages) | Blind Score (0–10) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    blind_map = {(r["model"], r["condition"]): r for r in DATA["blind_panel"]["ranked_consensus"]}
    passing_opps = [
        (r["model"], r["condition"])
        for r in sorted(
            DATA["blind_panel"]["ranked_consensus"],
            key=lambda x: lookup_cell(x["model"], x["condition"], "opps")["cost_usd"],
        )
    ]
    for m, cond in passing_opps:
        c = lookup_cell(m, cond, "opps")
        br = blind_map[(m, cond)]
        tot_p = c["total_prompt_tokens"]
        ch = (100.0 * c["cache_read_tokens"] / tot_p) if tot_p > 0 else 0.0
        rp = (100.0 * c["reasoning_tokens"] / c["output_tokens"]) if c["output_tokens"] > 0 else 0.0
        mins, secs = divmod(int(round(c["wall_clock_s"])), 60)
        cond_lbl = "Single-Shot" if cond == "single_shot" else "Agentic"
        t2.append(
            f"| **{c['model_short']}** ({cond_lbl}) | **`${c['cost_usd']:.2f}`** | **`${c['cost_per_kloc_usd']:.3f}`** | `{tot_p:,}` | `{ch:.1f}%` | `{c['output_tokens']:,}` (`{rp:.0f}%`) | `{mins}m {secs:02d}s` | `{c['tool_calls']}` (`{c['messages']}`) | `{br['consensus_mean']:.2f}` |"
        )
    tt = DATA["tokenizer_tax"]
    t2 += [
        "",
        "## Token Count Comparison on Identical Files",
        "",
        "| Vendor (Model) | `OPPSCAL.cob` Tokens (41,918 LOC) | Tokens per LOC | Ratio to OpenAI | `Sub-A` Java Tokens (1.0 MB) | Ratio to OpenAI |",
        "|---|---:|---:|---:|---:|---:|",
        f"| **OpenAI** (`GPT-6.1 Sol`) | `{tt['opps_cobol_41918_loc']['OpenAI (GPT-6.1 Sol)']['tokens']:,}` | `{tt['opps_cobol_41918_loc']['OpenAI (GPT-6.1 Sol)']['tok_per_loc']:.2f}` | `1.00×` | `{tt['sub_a_java_1mb']['OpenAI (GPT-6.1 Sol)']['tokens']:,}` | `1.00×` |",
        f"| **Google** (`Gemini 4`) | `{tt['opps_cobol_41918_loc']['Google (Gemini 4 Argon)']['tokens']:,}` | `{tt['opps_cobol_41918_loc']['Google (Gemini 4 Argon)']['tok_per_loc']:.2f}` | `{tt['opps_cobol_41918_loc']['Google (Gemini 4 Argon)']['tokens']/tt['opps_cobol_41918_loc']['OpenAI (GPT-6.1 Sol)']['tokens']:.2f}×` | `{tt['sub_a_java_1mb']['Google (Gemini 4 Neon)']['tokens']:,}` | `{tt['sub_a_java_1mb']['Google (Gemini 4 Neon)']['tokens']/tt['sub_a_java_1mb']['OpenAI (GPT-6.1 Sol)']['tokens']:.2f}×` |",
        f"| **Anthropic** (`Claude 5.5`) | **`{tt['opps_cobol_41918_loc']['Anthropic (Claude Opus/Sonnet 5.5)']['tokens']:,}`** | **`{tt['opps_cobol_41918_loc']['Anthropic (Claude Opus/Sonnet 5.5)']['tok_per_loc']:.2f}`** | **`{tt['opps_cobol_41918_loc']['Anthropic (Claude Opus/Sonnet 5.5)']['tokens']/tt['opps_cobol_41918_loc']['OpenAI (GPT-6.1 Sol)']['tokens']:.2f}×`** | **`{tt['sub_a_java_1mb']['Anthropic (Claude Opus 5.5)']['tokens']:,}`** | **`{tt['sub_a_java_1mb']['Anthropic (Claude Opus 5.5)']['tokens']/tt['sub_a_java_1mb']['OpenAI (GPT-6.1 Sol)']['tokens']:.2f}×`** |",
    ]
    (TABLES / "table2_unit_economics.md").write_text("\n".join(t2) + "\n")

    # --- Table 3 ---
    t3 = [
        "# Table 3. Comparison of Code Migration Methods (OPPS)",
        "",
        "| Method | Models Using Method | Exact Match (OPPS) | Blind Score (0–10) | PMD-CPD Duplication | JaCoCo Line / Branch | Cost per KLOC | Wall Time | Assessment |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
        "| **1. Single-Shot** | `Gemini 4 Argon` (1 of 6 passed) | `60/60` (`118/119` fuzz) | `5.67` | `4.5%` | `46.5% / 21.5%` | `$0.041` | `7m 45s` | Fails on 5 of 6 models above 10K LOC. Use only for small programs under 7K LOC. |",
        "| **2. Custom Python Transpiler** | `GPT-6.1 Sol` (`port.py`), `Sonnet 5.5` (`cobparse.py`) | `60/60` (`119/119` fuzz) | `3.33–5.00` | `50.6%–73.7%` | `13.6%–40.5%` / `4.9%–25.2%` | `$0.027–$0.079` | `13m–20m` | Lowest cost and fastest exact match. Produces 14.5K LOC of duplicated code marked do not edit by hand. |",
        "| **3. Parameterized Engine** | `Argon`, `Carbon`, `Opus 5.5` | `60/60` (`118–119/119`) | `5.00–6.67` | `3.6%–35.7%` | `0%–78.8%` / `0%–56.1%` | `$0.079–$0.303` | `31m–45m` | Removes per-year copies (`3.3K–4.8K` LOC). Keeps large stateful engine classes (`1,600–2,950` LOC). |",
        "| **4. Modular Refactor** | `Gemini 4 Neon` | `60/60` (`118/119` fuzz) | `9.00` (unanimous `9/9/9`) | `3.3%` | `75.3% / 54.1%` | `$0.127` | `22m 33s` | Best structure (`21` classes in `6` packages, max class `917` LOC, `60/60` perturbed rates, `16` unit tests). |",
        "| **5. Recommended Two-Stage Method** | Stage 1: `Sol` transpiler; Stage 2: `Neon` refactor | `100%` oracle-checked | `9.0+` | `<4%` | `>75%` | `~$0.15` | `~35m` | Build a fast transpiled oracle in Stage 1 (`$0.027/KLOC`). Refactor to clean Java in Stage 2 against 10,000+ fuzz tests. |",
    ]
    (TABLES / "table3_migration_techniques.md").write_text("\n".join(t3) + "\n")

    # --- Table 4 (STE rewrite of blinded audit) ---
    t4 = [
        "# Table 4. Layer 2 Code Quality and Blind Review Results (OPPS Passing Runs)",
        "",
        "All 7 runs below matched `60/60` (`100%`) hidden claims and `118–119/119` unseen fuzz claims. We measured code quality with two independent methods:",
        "",
        "1. **Standard static and dynamic tools:** `JaCoCo 0.8.12` (test line and branch coverage), `PMD 7.8.0 CPD` (copy-paste duplication with minimum 50 tokens), `Lizard 1.26.1` (cyclomatic complexity and NLOC), and a `+10%` perturbed `OPPSAPCS` rate test.",
        "2. **Blind three-lab review:** We renamed the 7 codebases to `Sub-A` through `Sub-G` and confirmed zero vendor or model names appeared in any file. `Claude Opus 5.5`, `GPT-6.1 Sol`, and `Gemini 4 Neon` each scored all 7 full source trees in separate API calls (21 calls total, `$12.92`).",
        "",
        "| Rank | Blind ID | Model (Mode) | Lizard NLOC (Mean / Max CCN, >15) | PMD-CPD Dup % (Dup Tokens) | Passing Tests | JaCoCo Line / Branch | Perturbed Rate Test A / B (60) | Opus 5.5 | GPT-6.1 Sol | Neon | 3-Lab Mean | Spread | Cost ($/KLOC) |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        "| **1** | `Sub-B` | **Gemini 4 Neon** (Agentic) | `3,513` (`4.58` / `104`, `12`) | `3.3%` (`807`) | `16` | `75.3%` / `54.1%` | **60 / 60** | `9` | `9` | `9` | **9.00** | `0` | `$5.33` (`$0.127`) |",
        "| **2** | `Sub-E` | **Claude Opus 5.5** (Agentic) | `4,781` (`5.48` / `81`, `16`) | `35.7%` (`7,320`) | `11` | `39.8%` / `17.5%` | **60 / 60** | `7` | `6` | `7` | **6.67** | `1` | `$12.69` (`$0.303`) |",
        "| **3** | `Sub-C` | **Gemini 4 Argon** (Agentic) | `3,619` (`8.89` / `108`, `15`) | `4.0%` (`728`) | `10` | `78.8%` / `56.1%` | `10 / 10`* | `6` | `6` | `7` | **6.33** | `1` | `$3.29` (`$0.079`) |",
        "| **4** | `Sub-D` | **Gemini 4 Argon** (Single-Shot) | `3,248` (`12.92` / `129`, `17`) | `4.5%` (`973`) | `1` | `46.5%` / `21.5%` | **60 / 60** | `6` | `5` | `6` | **5.67** | `1` | `$1.71` (`$0.041`) |",
        "| **5** | `Sub-F` | **GPT-6.1 Sol** (Agentic) | `14,376` (`9.66` / `147`, `74`) | `73.7%` (`436,370`) | `14` | `40.5%` / `25.2%` | `10 / 10`* | `5` | `5` | `5` | **5.00** | `0` | `$1.15` (`$0.027`) |",
        "| **5** | `Sub-G` | **Gemini 4 Carbon** (Agentic) | `3,330` (`6.18` / `110`, `14`) | `3.6%` (`729`) | `0`† | `0.0%` / `0.0%` | `10 / 10`* | `5` | `5` | `5` | **5.00** | `0` | `$3.55` (`$0.085`) |",
        "| **7** | `Sub-A` | **Claude Sonnet 5.5** (Agentic) | `14,787` (`9.83` / `149`, `86`) | `50.6%` (`408,113`) | `3` | `13.6%` / `4.9%` | `10 / 10`* | `4` | `3` | `3` | **3.33** | `1` | `$3.32` (`$0.079`) |",
        "",
        "Notes:",
        "- `*` By default these four runs price from rate data bundled in the JAR, not the external `cobol/` files. `CONTRACT.md` line 16 allowed bundled resource files. All three judges received `CONTRACT.md` line 16 verbatim. Agentic `Argon`, `Carbon` and `Sol` score `60/60` when run with the `--rates-dir cobol` switch. `Sonnet 5.5` parses that switch and discards it. The agentic prompt told agents to read `CONTRACT.md` for `--rates-dir` requirements. `CONTRACT.md` never defines the switch, and the audit never passes it.",
        "- `†` `Carbon` reached the `2700s` (45-minute) time limit right after it deleted its unit test file.",
        "",
        "## Agreement and Bias Check",
        "",
        "- **Krippendorff's alpha (interval):** `0.9350`.",
        "- **Exact cell agreement:** `31` of `35` `(submission, criterion)` cells (`88.6%`) had identical scores across all three labs. The other `4` cells differed by `1` point.",
        "- **Pairwise Spearman rank correlation:** `Opus` vs `Sol` = `+0.9242` (`p = 0.0029`); `Opus` vs `Neon` = `+0.9722` (`p = 0.00024`); `Sol` vs `Neon` = `+0.9718` (`p = 0.00025`).",
        "- **Self-vendor score difference (own judge minus mean of other two labs):** OpenAI `+0.000` pts; Google `+0.375` pts; Anthropic `+0.750` pts.",
    ]
    (TABLES / "table4_layer2_blinded.md").write_text("\n".join(t4) + "\n")
    (RESULTS / "table4_layer2_rubric.md").write_text("\n".join(t4) + "\n")

    # --- Table 5 ---
    t5 = [
        "# Table 5. Mainframe Conversion Issues and Study Limits",
        "",
        "## Mainframe Conversion Issues Found During Testing",
        "",
        "| Issue | Cause | Effect in This Study |",
        "|---|---|---|",
        "| **1. GnuCOBOL 18-digit truncation** | `cobc -std=ibm` turns on `-farithmetic-osvs` by default. This setting truncates 35-digit intermediate values to 18 digits. | All 63 `OPPS` claims returned `$0.00` until we added `-fno-arithmetic-osvs`. `FQHC` and `Hospice` outputs did not change. |",
        "| **2. EBCDIC vs. ASCII sort order (`14A..149`)** | In EBCDIC, letters sort before digits. In ASCII, digits sort before letters. `OPPSCAL.cob` defines `88 BILL-TYPE-14X VALUE '14A' THRU '149'`. | This caused the `1/119` fuzz difference. `Neon` and `Argon` matched EBCDIC intent. `Opus`, `Sonnet`, `Sol`, and `Carbon` matched Linux ASCII GnuCOBOL. |",
        "| **3. COBOL group vs. elementary `MOVE`** | Moving a text slice directly into an elementary `PIC 9(3)V99` field aligns the value as an integer, not with an implied decimal. | In our initial test driver, `BENE-DEDUCT` `$203.00` became `$300.00`. Wrapping the fields in fixed-width group records fixed this bug. |",
        "| **4. Agent attempts to find a COBOL compiler** | During `Agentic-NoOracle`, `Claude Opus 5.5` ran `ls /usr/lib \\| grep -i cob` and tried `curl https://ftp.gnu.org/...` to download GnuCOBOL. | `chmod 700 root:root` on `/usr/bin/cobc*`, `/opt/oracle`, and `/opt/grader` plus offline Docker networking blocked both attempts. |",
        "",
        "## Study Limits and Disclosures",
        "",
        "| Item | Details |",
        "|---|---|",
        "| **One run per cell (`N=1`)** | We ran one seed per `(model, mode, program)` cell. The published runs and judging cost `$66.95`. All 6 models reached `60/60` on `OPPS` agentic mode and `118–119/119` on unseen fuzz claims. |",
        "| **Different single-shot output limits** | Each model used its documented API output ceiling (`Argon 1M`, `Opus/Sonnet/Sol 128K`, `Neon 64K`, `Carbon 32K`). Table 1 lists every limit. |",
        "| **Time limit change between stages** | Stage 2 (`Google`) used a `2700s` (45-minute) limit. `Carbon` hit this limit right after deleting its test file. Stage 3 (`Anthropic`, `OpenAI`) used a `3600s` (60-minute) limit (longest run was `33m 23s`). |",
        "| **Unstripped COBOL comments** | `OPPSCAL.cob` contains `72.4%` `*` comment lines. We kept raw source files unchanged. This pushed Anthropic single-shot input to `977.6K` tokens and caused context overflow. |",
        "| **OpenAI long-context cache-write pricing** | `ledger.py` applies long-context rates to base input and output tokens above `272K`, not to cache writes. This affects only `Sol OPPS Single-Shot` (`$1.44` logged vs. `~$2.81` with 2x cache-write pricing). |",
        "| **Planned v1.1 test (`ESRD`)** | All 6 models matched `60/60` on `OPPS` in agentic mode. CMS `ESRD` (`125` fractional `**` power expressions) is planned for v1.1 to test non-linear math differences. |",
    ]
    (TABLES / "table5_threats_and_traps.md").write_text("\n".join(t5) + "\n")
    print("Generated all 5 STE Tables in results/tables/")


def generate_fig1_hero() -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.2, 6.2), gridspec_kw={"width_ratios": [1.08, 1.0]})
    fig.patch.set_facecolor(PALETTE["bg"])

    # ================= PANEL A =================
    ax1.set_facecolor(PALETTE["panel_bg"])
    models_order = [
        ("google/gemini-4-argon", "Gemini 4 Argon"),
        ("google/gemini-4-neon", "Gemini 4 Neon"),
        ("openai/gpt-6.1-sol", "GPT-6.1 Sol"),
        ("anthropic/claude-sonnet-5-5", "Claude Sonnet 5.5"),
        ("anthropic/claude-opus-5-5", "Claude Opus 5.5"),
        ("google/gemini-4-carbon", "Gemini 4 Carbon"),
    ]
    y_positions = []
    bar_data = []
    row_y = 0.0
    group_centers = []

    for m_id, m_short in reversed(models_order):
        fq = lookup_cell(m_id, "single_shot", "fqhc")["buckets"]
        ho = lookup_cell(m_id, "single_shot", "hospice")["buckets"]
        os_ = lookup_cell(m_id, "single_shot", "opps")["buckets"]
        oa = lookup_cell(m_id, "agentic_no_oracle", "opps")["buckets"]

        sm = (
            100 * (fq["penny_exact"] + ho["penny_exact"]) / 120.0,
            100 * (fq["silent_mispricing"] + ho["silent_mispricing"]) / 120.0,
            100 * (fq["runtime_or_rc_error"] + ho["runtime_or_rc_error"]) / 120.0,
            100 * (fq["compile_or_truncated"] + ho["compile_or_truncated"]) / 120.0,
        )
        xl_ss = (
            100 * os_["penny_exact"] / 60.0,
            100 * os_["silent_mispricing"] / 60.0,
            100 * os_["runtime_or_rc_error"] / 60.0,
            100 * os_["compile_or_truncated"] / 60.0,
        )
        xl_ag = (
            100 * oa["penny_exact"] / 60.0,
            100 * oa["silent_mispricing"] / 60.0,
            100 * oa["runtime_or_rc_error"] / 60.0,
            100 * oa["compile_or_truncated"] / 60.0,
        )

        for yy, vals, tag in [
            (row_y + 0.0, xl_ag, "OPPS Agentic"),
            (row_y + 0.30, xl_ss, "OPPS Single-Shot"),
            (row_y + 0.60, sm, "FQHC+Hosp Single-Shot"),
        ]:
            y_positions.append(yy)
            bar_data.append((vals, tag))
        group_centers.append((row_y + 0.30, m_short))
        row_y += 1.25

    bar_h = 0.24
    for yy, (vals, tag) in zip(y_positions, bar_data):
        ex, mi, rt, bl = vals
        left = 0.0
        for val, col in (
            (ex, PALETTE["exact"]),
            (mi, PALETTE["misprice"]),
            (rt, PALETTE["runtime"]),
            (bl, PALETTE["build"]),
        ):
            if val > 0:
                ax1.barh(yy, val, height=bar_h, left=left, color=col, edgecolor="white", linewidth=0.5)
                left += val
        ax1.text(101.8, yy, tag, va="center", ha="left", fontsize=7.4, color=PALETTE["muted"])
        if ex >= 99.99:
            ax1.text(50, yy, "100%", va="center", ha="center", fontsize=7.3, fontweight="bold", color="white")
        elif ex >= 40.0:
            ax1.text(ex / 2, yy, f"{ex:.1f}%", va="center", ha="center", fontsize=7.2, fontweight="bold", color="white")
        elif rt >= 99.0:
            ax1.text(50, yy, "Truncated (64K limit)", va="center", ha="center", fontsize=7.0, fontweight="bold", color="white")
        elif bl >= 99.0:
            ax1.text(50, yy, "0% (Build or Token Limit)", va="center", ha="center", fontsize=7.0, fontweight="bold", color="white")

    for idx in range(len(group_centers) - 1):
        sep_y = (group_centers[idx][0] + group_centers[idx + 1][0]) / 2.0
        ax1.axhline(sep_y, color="#E5E7EB", linewidth=0.9, linestyle="-")

    ax1.set_yticks([c[0] for c in group_centers])
    ax1.set_yticklabels([c[1] for c in group_centers], fontsize=9.5, fontweight="bold")
    ax1.set_xlim(0, 142)
    ax1.set_xticks([0, 25, 50, 75, 100])
    ax1.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=8.5)
    ax1.set_xlabel("Share of Hidden Medicare Claims", fontsize=9.5, fontweight="bold", labelpad=8)
    ax1.set_title("A. Exact Match Rate: Single-Shot vs. Agentic (No COBOL Compiler)", fontsize=10.8, fontweight="bold", loc="left", pad=12)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.set_axisbelow(True)

    leg_a = [
        mpatches.Patch(color=PALETTE["exact"], label="Exact Match ($0.00 diff)"),
        mpatches.Patch(color=PALETTE["runtime"], label="Runtime Error or Truncated JAR"),
        mpatches.Patch(color=PALETTE["build"], label="Build Failure or Token Limit"),
        mpatches.Patch(color=PALETTE["misprice"], label="Wrong Payment (0% found)"),
    ]
    ax1.legend(handles=leg_a, loc="upper center", bbox_to_anchor=(0.45, -0.15), ncol=2, frameon=False, fontsize=8.3)

    # ================= PANEL B =================
    ax2.set_facecolor(PALETTE["panel_bg"])
    strat_colors = {
        "Modular Refactor": PALETTE["semantic"],
        "Parameterized Engine": PALETTE["param"],
        "Custom Transpiler": PALETTE["transpiler"],
    }
    strat_map = {
        ("google/gemini-4-neon", "agentic_no_oracle"): ("Modular Refactor", "Gemini 4 Neon\n(Agentic, 9.00)", (0, 14)),
        ("anthropic/claude-opus-5-5", "agentic_no_oracle"): ("Parameterized Engine", "Claude Opus 5.5\n(Agentic, 6.67)", (-20, 14)),
        ("google/gemini-4-argon", "agentic_no_oracle"): ("Parameterized Engine", "Gemini 4 Argon\n(Agentic, 6.33)", (10, 10)),
        ("google/gemini-4-argon", "single_shot"): ("Parameterized Engine", "Gemini 4 Argon\n(Single-Shot, 5.67)", (-4, 15)),
        ("openai/gpt-6.1-sol", "agentic_no_oracle"): ("Custom Transpiler", "GPT-6.1 Sol\n(port.py, 5.00)", (8, -22)),
        ("google/gemini-4-carbon", "agentic_no_oracle"): ("Parameterized Engine", "Gemini 4 Carbon\n(45m limit, 5.00)", (12, -16)),
        ("anthropic/claude-sonnet-5-5", "agentic_no_oracle"): ("Custom Transpiler", "Claude Sonnet 5.5\n(cobparse.py, 3.33)", (10, -4)),
    }

    pts = []
    for r in DATA["blind_panel"]["ranked_consensus"]:
        key = (r["model"], r["condition"])
        c = lookup_cell(r["model"], r["condition"], "opps")
        strat, lbl, offset = strat_map[key]
        x = c["cost_per_kloc_usd"]
        y = r["consensus_mean"]
        scores = list(r["judge_scores"].values())
        cov = r["objective_metrics"]["jacoco_line_pct"]
        pts.append((x, y, min(scores), max(scores), cov, strat, lbl, offset))

    pareto = sorted(pts, key=lambda p: p[0])
    frontier = []
    best_y = -1.0
    for p in pareto:
        if p[1] > best_y:
            frontier.append(p)
            best_y = p[1]
    ax2.plot(
        [p[0] for p in frontier],
        [p[1] for p in frontier],
        color="#374151",
        linestyle="--",
        linewidth=1.4,
        alpha=0.75,
        zorder=2,
    )

    for x, y, ymin, ymax, cov, strat, lbl, (dx, dy) in pts:
        size = 110 + cov * 4.5
        col = strat_colors[strat]
        if ymax > ymin:
            ax2.plot([x, x], [ymin, ymax], color=col, linewidth=1.8, alpha=0.55, zorder=3)
        ax2.scatter([x], [y], s=size, color=col, edgecolors="white", linewidth=1.6, alpha=0.92, zorder=4)
        ax2.annotate(
            lbl,
            xy=(x, y),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.2,
            fontweight="bold" if y >= 8.5 else "normal",
            color=PALETTE["ink"],
            ha="left" if dx >= 0 else "right",
            va="center",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.78),
            zorder=5,
        )

    ax2.set_xscale("log")
    ax2.set_xlim(0.020, 0.45)
    ax2.xaxis.set_major_locator(mticker.FixedLocator([0.025, 0.05, 0.10, 0.20, 0.35]))
    ax2.xaxis.set_major_formatter(mticker.FixedFormatter(["$0.025", "$0.05", "$0.10", "$0.20", "$0.35"]))
    ax2.xaxis.set_minor_locator(mticker.NullLocator())
    ax2.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax2.tick_params(axis="x", labelsize=8.8)
    ax2.set_ylim(2.2, 10.2)
    ax2.set_yticks([3, 4, 5, 6, 7, 8, 9, 10])
    ax2.set_xlabel("Cost per 1,000 Lines of COBOL ($/KLOC, log scale)", fontsize=9.5, fontweight="bold", labelpad=8)
    ax2.set_ylabel("Blind 3-Lab Code Quality Score (0–10, α = 0.935)", fontsize=9.5, fontweight="bold")
    ax2.set_title("B. OPPS Code Quality vs. Cost (7 Passing Runs)", fontsize=10.8, fontweight="bold", loc="left", pad=12)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(True, which="major", color=PALETTE["grid"], linestyle="--", linewidth=0.6, alpha=0.8)
    ax2.set_axisbelow(True)

    ax2.text(
        0.023, 9.72,
        "Every point matched 60/60 hidden claims\nCircle area = JaCoCo line coverage %\nVertical line = 3-lab score range (≤1 pt)",
        fontsize=7.8, color="#374151", va="top",
        bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#D1D5DB", alpha=0.92),
    )

    leg_b = [
        mpatches.Patch(color=PALETTE["semantic"], label="Modular Refactor"),
        mpatches.Patch(color=PALETTE["param"], label="Parameterized Engine"),
        mpatches.Patch(color=PALETTE["transpiler"], label="Custom Transpiler"),
    ]
    ax2.legend(handles=leg_b, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3, frameon=False, fontsize=8.3)

    fig.suptitle("LegacyBench: COBOL — Exact Match Rate, Code Quality, and Cost", fontsize=13.5, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0.06, 1, 0.94])
    fig.savefig(FIGS / "fig1_hero_legacybench.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGS / "fig1_hero_legacybench.svg", bbox_inches="tight")
    plt.close(fig)
    print("Generated fig1_hero_legacybench.{png,svg}")


def generate_fig2_deep_dive() -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.2, 5.8), gridspec_kw={"width_ratios": [1.22, 0.92]})
    fig.patch.set_facecolor(PALETTE["bg"])

    # ================= PANEL A =================
    ax1.set_facecolor(PALETTE["panel_bg"])
    ranked = list(reversed(DATA["blind_panel"]["ranked_consensus"]))
    y = np.arange(len(ranked))
    labels = [
        f"{DATA['models'][r['model']]['short']}\n({'Single-Shot' if r['condition']=='single_shot' else 'Agentic'})"
        for r in ranked
    ]

    means = [r["consensus_mean"] for r in ranked]
    ax1.barh(y, means, height=0.52, color="#DBEAFE", edgecolor="#93C5FD", linewidth=1.0, label="3-Lab Mean Score (0–10)")

    judge_styles = [
        ("anthropic_opus", "Anthropic Opus 5.5", PALETTE["anthropic"], "o", +0.14),
        ("openai_sol", "OpenAI GPT-6.1 Sol", PALETTE["openai"], "s", 0.0),
        ("google_neon", "Google Gemini 4 Neon", PALETTE["google"], "^", -0.14),
    ]
    for jid, jlbl, jcol, mk, dy in judge_styles:
        xs = [r["judge_scores"][jid] for r in ranked]
        ax1.scatter(xs, y + dy, s=55, color=jcol, marker=mk, edgecolors="white", linewidth=0.8, zorder=5, label=jlbl)

    for idx, r in enumerate(ranked):
        om = r["objective_metrics"]
        cpd = om["pmd_cpd_duplication_pct"]
        cov = om["jacoco_line_pct"]
        cpd_col = PALETTE["transpiler"] if cpd >= 30 else PALETTE["semantic"]
        ax1.text(10.25, idx + 0.11, f"CPD Dup: {cpd:4.1f}%", va="center", ha="left", fontsize=8.0, fontweight="bold", color=cpd_col)
        ax1.text(10.25, idx - 0.14, f"JaCoCo:  {cov:4.1f}% ln / {om['jacoco_branch_pct']:4.1f}% br", va="center", ha="left", fontsize=7.6, color="#374151")
        ax1.text(0.22, idx, f"Mean {r['consensus_mean']:.2f}", va="center", ha="left", fontsize=8.2, fontweight="bold", color="#1E3A8A")

    ax1.axvline(10.0, color="#D1D5DB", linewidth=1.0)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=8.5, fontweight="bold")
    ax1.set_xlim(0, 14.5)
    ax1.set_xticks([0, 2, 4, 6, 8, 10])
    ax1.set_xlabel("Blind 3-Lab Score (0–10)  |  PMD-CPD and JaCoCo Results →", fontsize=9.2, fontweight="bold", labelpad=8)
    ax1.set_title("A. Blind 3-Lab Scores (α = 0.935), Duplication, and Test Coverage", fontsize=10.6, fontweight="bold", loc="left", pad=12)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.6, alpha=0.8)
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.45, -0.16), ncol=2, frameon=False, fontsize=8.1)

    # ================= PANEL B =================
    ax2.set_facecolor(PALETTE["panel_bg"])
    tt = DATA["tokenizer_tax"]
    categories = ["OPPSCAL.cob\n(41.9K LOC COBOL)", "Sub-A Output\n(1.0 MB Java)"]
    x = np.arange(len(categories))
    w = 0.24

    oai = [
        tt["opps_cobol_41918_loc"]["OpenAI (GPT-6.1 Sol)"]["tokens"] / 1000.0,
        tt["sub_a_java_1mb"]["OpenAI (GPT-6.1 Sol)"]["tokens"] / 1000.0,
    ]
    goo = [
        tt["opps_cobol_41918_loc"]["Google (Gemini 4 Argon)"]["tokens"] / 1000.0,
        tt["sub_a_java_1mb"]["Google (Gemini 4 Neon)"]["tokens"] / 1000.0,
    ]
    ant = [
        tt["opps_cobol_41918_loc"]["Anthropic (Claude Opus/Sonnet 5.5)"]["tokens"] / 1000.0,
        tt["sub_a_java_1mb"]["Anthropic (Claude Opus 5.5)"]["tokens"] / 1000.0,
    ]

    b1 = ax2.bar(x - w, oai, width=w, color=PALETTE["openai"], edgecolor="white", label="OpenAI (1.00× base)")
    b2 = ax2.bar(x, goo, width=w, color=PALETTE["google"], edgecolor="white", label="Google (1.08× COBOL / 1.28× Java)")
    b3 = ax2.bar(x + w, ant, width=w, color=PALETTE["anthropic"], edgecolor="white", label="Anthropic (1.86× COBOL / 1.79× Java)")

    for bars, ratios in ((b1, ["1.00×", "1.00×"]), (b2, ["1.08×", "1.28×"]), (b3, ["1.86×", "1.79×"])):
        for bar, r_txt in zip(bars, ratios):
            h = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2, h + 18,
                f"{h:.0f}K\n({r_txt})",
                ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=PALETTE["ink"],
            )

    ax2.axhline(1000, color=PALETTE["misprice"], linestyle="--", linewidth=1.3)
    ax2.text(
        1.40, 1022,
        "1M Context Limit\n(Claude Single-Shot: 978K in + 71K think)",
        ha="right", va="bottom", fontsize=7.6, fontweight="bold", color=PALETTE["misprice"],
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="none", alpha=0.85),
    )

    ax2.set_xticks(x)
    ax2.set_xticklabels(categories, fontsize=9.2, fontweight="bold")
    ax2.set_ylim(0, 1220)
    ax2.set_ylabel("Billed Input Tokens (Thousands)", fontsize=9.2, fontweight="bold")
    ax2.set_title("B. Input Token Count on Identical Files", fontsize=10.6, fontweight="bold", loc="left", pad=12)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.6, alpha=0.8)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=1, frameon=False, fontsize=8.1)

    fig.suptitle("LegacyBench: COBOL — Blind Code Quality Audit and Token Count Ratio", fontsize=13.2, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0.08, 1, 0.94])
    fig.savefig(FIGS / "fig2_layer2_and_tokenizer.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGS / "fig2_layer2_and_tokenizer.svg", bbox_inches="tight")
    plt.close(fig)
    print("Generated fig2_layer2_and_tokenizer.{png,svg}")


def main() -> None:
    generate_tables()
    generate_fig1_hero()
    generate_fig2_deep_dive()


if __name__ == "__main__":
    main()
