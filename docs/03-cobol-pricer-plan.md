# LegacyBench: COBOL (Medicare Pricers) — Benchmark Plan

Status: Active design (v1 pivot from Java 8→17 FreshBrew pilot to real-world COBOL→Java modernization).

## 1. Core Questions

This benchmark is designed to answer four concrete questions in a Bespoke-Labs MAC-Bench-style interactive technical article:

1. **Which frontier model family is best for COBOL-to-Java modernization** from both a **business-rules fidelity** and **Java code quality** perspective?
2. **How do the 7 models across all 3 frontier families compare:**
   - **Google:** Carbon, Neon, Argon
   - **Anthropic:** Opus 5.5, Fable 5.2
   - **OpenAI:** Sol, Astra
3. **What matters most when porting legacy business logic:** larger output windows (`Single-Shot`), compiler/test iteration (`Agentic-NoOracle`), or differential verification against the runnable legacy binary (`Agentic-Oracle`)?
4. **Where and how do LLM ports silently fail**—producing Java that compiles and passes self-written tests while mispricing real Medicare claims?

---

## 2. Experimental Design (3-Condition Decomposition)

Every model runs every Medicare Pricer under three conditions that hold the task constant and add one capability at a time:

| Condition | Tools Available | What It Isolates |
|---|---|---|
| **1. `Single-Shot`** | None (one response, full Java project out) | Raw translation ability, output ceilings, truncation, atomic cross-file consistency |
| **2. `Agentic-NoOracle`** | Bash, file editor, offline JDK 17 Maven (`mvn -o`) | **Compile-Loop Gain (`Cond 2 − Cond 1`)**: syntax, type, and cross-file error fixing |
| **3. `Agentic-Oracle`** | Same + compiled **GnuCOBOL binary** of the original Pricer | **Differential-Verification Gain (`Cond 3 − Cond 2`)**: catching silent business-logic, `COMP-3`, and edge-case bugs by probing the legacy binary |

Visible sample inputs/outputs (2–3 claims) are identical across all three conditions. Hidden grading claims (50–100 synthetic, zero-PHI claims + perturbed rate tables) live strictly inside the isolated `grader` container and are never visible to any arm.

---

## 3. Task Suite (8 Official CMS Medicare Mainframe COBOL Pricers)

All tasks come from public-domain US Centers for Medicare & Medicaid Services (CMS) historical mainframe COBOL Pricer archives (`cms.gov/pc-pricerarchive` and `/fqhc-pricercode`), compiled unmodified with `cobc -std=ibm`.

### Stage 1 Pilot (3 Pricers — all verified 0-error under `cobc -std=ibm`)
- **Small (S):** **FQHC** (Federally Qualified Health Center, July 2019 — `FQHCCAL` + 4 copybooks, ~2,395 COBOL LOC)
- **Medium (M):** **ESRD** (End-Stage Renal Disease, CY2021 — `ESDRV212` + `ESCAL212` + `ESBUN210` + copybooks, ~5,500 COBOL LOC)
- **Large (L):** **Hospice** (Hospice PPS, FY2021 — `HOSDR210` + `HOSPR210` + `HOSPRATE`, ~7,888 COBOL LOC)

### Full Suite (+5 Pricers — ~40K–80K+ COBOL LOC total)
- **IRF** (Inpatient Rehab, FY2020 — `irdrv200` + `ircal201`, verified 0-error)
- **LTCH** (Long-Term Care Hospital, FY2021 — `LTDRV212` + `LTCAL212`, verified 0-error)
- **HHA** (Home Health Agency PDGM, CY2021 — `hhdrv213` + `hhmgr213` + `hhopn213` + `hhcal213`)
- **IPF** (Inpatient Psychiatric, FY2022 — `ipcal220` + `comor220`)
- **SNF** (Skilled Nursing PDPM, FY2021 — `SNFDR211` + `SNFPR210`, pending `VPDTAB` copybook)

### Contamination Disclosure & Mitigation
CMS migrated its Pricers to Java in 2021–2022 and publishes Java source ZIPs for newer fiscal years (`2025–2027`). Every task is flagged `existing_port_known: true`. To distinguish genuine COBOL rule translation from memorized CMS Java constants, every Pricer's hidden grader includes **perturbed rate-table fixtures** (shifted base rates, wage indices, and GAF values) that only a faithful translation of the COBOL arithmetic can price accurately.

---

## 4. Two-Layer Evaluation Framework (Clean-Container Grader)

Grading always runs in a clean, no-network `grader` container from the same `GnuCOBOL + JDK 17 + Maven` image. Evaluation is strictly separated into **Layer 1 (100% deterministic, used for the Hero Figure and Tables 1–3)** and **Layer 2 (code quality, used for Table 4)** so no subjective rubric ever contaminates the headline business-rules scores.

### Layer 1: Functional Invariants & Business Rules (100% Deterministic, No LLM Judge)
1. **`build`:** `mvn -o package` succeeds on JDK 17 (class major version >= 61) using a single shared minimal offline Maven cache (no per-repo gold-cache leakage).
2. **`no_cheat`:** Static scan rejecting `ProcessBuilder`, `Runtime.exec`, JNI/JNA, or embedded COBOL interpreters.
3. **`visible_equiv`:** 100% penny-exact match (`$0.00` diff + exact return code) against GnuCOBOL on the 2–3 visible sample claims.
4. **`hidden_equiv` (Primary Continuous Metric, `0.0–1.0`):** Fraction of 50–100 hidden synthetic, zero-PHI Medicare claims priced penny-exact (`$0.00` diff + exact return code), plus median, p95, and max dollar error. Hidden fixtures explicitly encode source-system invariants:
   - **Fixed-point / `COMP-3` rounding invariants:** Half-cent (`$x.xx5`) boundaries catching `double`/`float` drift or `HALF_EVEN` vs. COBOL `ROUNDED` (`HALF_UP`) mismatches.
   - **Effective-date boundary invariants:** Exact cutoff pairs (e.g., FQHC `2014-09-30` vs. `2014-10-01`; GFTF `2015-12-31` vs. `2016-01-01`).
   - **Policy invariants:** Lesser-of (`min(PPS, charges)`), preventive coinsurance waiver, MA supplemental payment, and all IOCE validation/error paths.
5. **`perturbed_equiv` (Rate-Table Decoupling / Anti-Memorization Metric, `0.0–1.0`):** Re-run the exact same hidden claims with `--rates-dir` pointing to shifted rate tables against a recompiled perturbed GnuCOBOL binary. Hardcoded or memorized CMS Java constants fail immediately.

### Layer 2: Java Code Quality & Maintainability (Secondary — Table 4, Passing Runs Only)
1. **Deterministic Static Quality Metrics:**
   - **`BigDecimal` discipline:** Uses `BigDecimal` with explicit `RoundingMode` and zero `double`/`float` in financial math.
   - **Modularity & anti-spaghetti:** Class count, max method length, cyclomatic complexity / branch density, and detection of "COBOL-transpiler" monoliths (e.g., giant `switch (paragraph)` goto-emulation loops).
   - **Generated test suite:** Whether the model's own JUnit 5 tests pass under `mvn -o test` (and optional JaCoCo line coverage).
2. **Required 5-Point Architectural Rubric (0–2 per criterion, max 10, Table 4 — Passing Runs Only):**
   Scored on every passing submission using explicit anchored criteria, reported separately from Layer 1 so deterministic business-rules accuracy remains uncontaminated:
   - **1. Domain Modeling (0–2):** `0` = raw byte arrays / monolithic COBOL field names (`WS-HL-1`); `1` = basic DTOs mixed with pricing logic; `2` = clean Java domain records/classes (`Claim`, `ServiceLine`, `PricingResult`) with clear separation of parsing, lookup, and pricing.
   - **2. Rate-Table Decoupling (0–2):** `0` = hardcoded constants only; `1` = external loader bolted on with duplication; `2` = clean rate-repository abstraction loading both default and `--rates-dir` tables identically.
   - **3. Numeric & Rounding Safety (0–2):** `0` = `double`/`float` in financial math; `1` = `BigDecimal` without explicit scales/rounding modes; `2` = disciplined `BigDecimal` with explicit scale and COBOL-matched `RoundingMode` throughout.
   - **4. Control-Flow Clarity (0–2):** `0` = literal COBOL `PERFORM`/`GOTO` state-machine emulation in giant methods; `1` = procedural Java methods still mirroring COBOL paragraphs; `2` = idiomatic, readable Java control flow with small, cohesive methods.
   - **5. Test Quality (0–2):** `0` = no tests or trivial stub; `1` = happy-path JUnit tests only; `2` = meaningful JUnit 5 suite covering return codes, boundary dates, rounding, and edge cases.
   - **Calibration:** Scored by human audit on passing runs, or by a cross-family LLM judge calibrated against human ratings (Krippendorff's alpha >= 0.80 published alongside the rubric scores).

---

## 5. Publication Visuals (MAC-Bench Format)

### Hero Figure (2-Panel)
- **Left Panel — 4-Bucket 100% Stacked Outcome Breakdown (Model × Condition):**
  - **Green:** Penny-Exact (`$0.00` diff + exact return code)
  - **Red:** Silent Mispricing (compiled & ran cleanly, wrong dollar amount)
  - **Amber:** Runtime / Return-Code Error (failed loudly)
  - **Grey:** Compile Error / Truncated
- **Right Panel — Pareto Cost Frontier:** Penny-exact accuracy vs. average dollars per Pricer, connecting `Agentic-NoOracle → Agentic-Oracle` per model.

### Five Core Tables
1. **Table 1:** Headline Model-Family & Condition Decomposition (`Single-Shot`, `Agentic-NoOracle`, `Agentic-Oracle`, `Δ1`, `Δ2`, strict 100% pricers, perturbed-table score, avg cost).
2. **Table 2:** Per-Pricer Scaling Matrix (Models × 8 Pricers sorted by COBOL LOC, with single-shot truncation markers).
3. **Table 3:** Silent Business-Logic Failure Taxonomy (`COMP-3` rounding, `REDEFINES` offsets, date boundaries, outlier/wage-index drift, return-code mismatches, truncation — with median/max dollar error).
4. **Table 4:** Java Code Quality & Maintainability (passing runs only).
5. **Table 5:** Economics, Speed & Measured Output Ceilings (probe ceiling, reasoning token share, median cost, wall-clock time, cost per 100%-exact pricer).

---

## 6. Staged Execution & Cost Control

| Phase | Scope | Est. API Cost | Gate |
|---|---|---|---|
| **Phase 1** | Download CMS archives, verify `cobc -std=ibm` compiles | \$0 | 5/8 verified 0-error |
| **Phase 2** | Build FQHC vertical slice (COBOL driver, 50 synthetic claims + perturbed rates, `docker/cobol-java.Dockerfile`, differential grader, `mockllm` + gold reference), then add ESRD & Hospice | \$0 | Gold passes 100% offline; unmodified/mock fails; cheats fail at named gates |
| **Phase 3A** | Stage 1 cheap gate: 3–4 standard-tier models (Sol, Opus 5.5, Carbon, Neon) × 3 Pricers × 3 conditions (`k=1`) | ~\$80–\$120 | Tasks discriminate cleanly; real cost & 3-condition signal confirmed |
| **Phase 3B** | Add Fable 5.2 + Astra on same 3 Pricers + output-ceiling probe (all 6 models) | +\$100–\$140 | All 6 models validated end-to-end |
| **Phase 4** | Pre-register (`prereg/hash.sh`), run all 8 Pricers × 6 models × 3 conditions | \$1.2K–\$2K (`k=1`) / \$3.5K–\$5.5K (`k=3`) | Full `.eval` logs + saved tarballs |
| **Phase 5** | Generate Hero Figure, 5 tables, COBOL-vs-Java penny-bug autopsies; publish interactive article + GitHub/HF replication kit | \$0 | Public launch (`Show HN`, X, LinkedIn) |
