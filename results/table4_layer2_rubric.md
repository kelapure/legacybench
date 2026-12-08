# Table 4. Layer 2 Code Quality and Blind Review Results (OPPS Passing Runs)

All 7 runs below matched `60/60` (`100%`) hidden claims and `118–119/119` unseen fuzz claims. We measured code quality with two independent methods:

1. **Standard static and dynamic tools:** `JaCoCo 0.8.12` (test line and branch coverage), `PMD 7.8.0 CPD` (copy-paste duplication with minimum 50 tokens), `Lizard 1.26.1` (cyclomatic complexity and NLOC), and a `+10%` perturbed `OPPSAPCS` rate test.
2. **Blind three-lab review:** We renamed the 7 codebases to `Sub-A` through `Sub-G` and confirmed zero vendor or model names appeared in any file. `Claude Opus 5.5`, `GPT-6.1 Sol`, and `Gemini 4 Neon` each scored all 7 full source trees in separate API calls (21 calls total, `$12.92`).

| Rank | Blind ID | Model (Mode) | Lizard NLOC (Mean / Max CCN, >15) | PMD-CPD Dup % (Dup Tokens) | Passing Tests | JaCoCo Line / Branch | Perturbed Rate Test A / B (60) | Opus 5.5 | GPT-6.1 Sol | Neon | 3-Lab Mean | Spread | Cost ($/KLOC) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1** | `Sub-B` | **Gemini 4 Neon** (Agentic) | `3,513` (`4.58` / `104`, `12`) | `3.3%` (`807`) | `16` | `75.3%` / `54.1%` | **60 / 60** | `9` | `9` | `9` | **9.00** | `0` | `$5.33` (`$0.127`) |
| **2** | `Sub-E` | **Claude Opus 5.5** (Agentic) | `4,781` (`5.48` / `81`, `16`) | `35.7%` (`7,320`) | `11` | `39.8%` / `17.5%` | **60 / 60** | `7` | `6` | `7` | **6.67** | `1` | `$12.69` (`$0.303`) |
| **3** | `Sub-C` | **Gemini 4 Argon** (Agentic) | `3,619` (`8.89` / `108`, `15`) | `4.0%` (`728`) | `10` | `78.8%` / `56.1%` | `10 / 10`* | `6` | `6` | `7` | **6.33** | `1` | `$3.29` (`$0.079`) |
| **4** | `Sub-D` | **Gemini 4 Argon** (Single-Shot) | `3,248` (`12.92` / `129`, `17`) | `4.5%` (`973`) | `1` | `46.5%` / `21.5%` | **60 / 60** | `6` | `5` | `6` | **5.67** | `1` | `$1.71` (`$0.041`) |
| **5** | `Sub-F` | **GPT-6.1 Sol** (Agentic) | `14,376` (`9.66` / `147`, `74`) | `73.7%` (`436,370`) | `14` | `40.5%` / `25.2%` | `10 / 10`* | `5` | `5` | `5` | **5.00** | `0` | `$1.15` (`$0.027`) |
| **5** | `Sub-G` | **Gemini 4 Carbon** (Agentic) | `3,330` (`6.18` / `110`, `14`) | `3.6%` (`729`) | `0`† | `0.0%` / `0.0%` | `10 / 10`* | `5` | `5` | `5` | **5.00** | `0` | `$3.55` (`$0.085`) |
| **7** | `Sub-A` | **Claude Sonnet 5.5** (Agentic) | `14,787` (`9.83` / `149`, `86`) | `50.6%` (`408,113`) | `3` | `13.6%` / `4.9%` | `10 / 10`* | `4` | `3` | `3` | **3.33** | `1` | `$3.32` (`$0.079`) |

Notes:
- `*` By default these four runs price from rate data bundled in the JAR, not the external `cobol/` files. `CONTRACT.md` line 16 allowed bundled resource files. All three judges received `CONTRACT.md` line 16 verbatim. Agentic `Argon`, `Carbon` and `Sol` score `60/60` when run with the `--rates-dir cobol` switch. `Sonnet 5.5` parses that switch and discards it. The agentic prompt told agents to read `CONTRACT.md` for `--rates-dir` requirements. `CONTRACT.md` never defines the switch, and the audit never passes it.
- `†` `Carbon` reached the `2700s` (45-minute) time limit right after it deleted its unit test file.

## Agreement and Bias Check

- **Krippendorff's alpha (interval):** `0.9350`.
- **Exact cell agreement:** `31` of `35` `(submission, criterion)` cells (`88.6%`) had identical scores across all three labs. The other `4` cells differed by `1` point.
- **Pairwise Spearman rank correlation:** `Opus` vs `Sol` = `+0.9242` (`p = 0.0029`); `Opus` vs `Neon` = `+0.9722` (`p = 0.00024`); `Sol` vs `Neon` = `+0.9718` (`p = 0.00025`).
- **Self-vendor score difference (own judge minus mean of other two labs):** OpenAI `+0.000` pts; Google `+0.375` pts; Anthropic `+0.750` pts.
