# LegacyBench: COBOL v1.0

LegacyBench measures how well LLMs convert production US CMS Medicare COBOL programs (`FQHC` `1.8K` lines, `Hospice` `6.6K` lines, `OPPS` `41.9K` lines) to Java 17. Every Java output must match compiled GnuCOBOL to the exact cent (`$0.00` difference).

- **Figures:** [fig1_hero_legacybench.png](results/figures/fig1_hero_legacybench.png) · [fig2_layer2_and_tokenizer.png](results/figures/fig2_layer2_and_tokenizer.png)
- **Tables:** [results/tables/](results/tables/)
- **Data:** [results/master_dataset.json](results/master_dataset.json) · [results/objective_layer2_audit.json](results/objective_layer2_audit.json) · [results/blind_judge_panel_opps.json](results/blind_judge_panel_opps.json)

## Full report

The published benchmark report and appendix live at [rohitkelapure.com/legacybench](https://www.rohitkelapure.com/legacybench/index.html). The [appendix](https://www.rohitkelapure.com/legacybench/appendix.html) contains run logs, blind reviews, and Docker scripts. The site is the single source for the report. `build_site.py` builds a local copy at `site/index.html`.

![LegacyBench: COBOL Hero Figure](results/figures/fig1_hero_legacybench.png)

## Key findings (6 models, 3 labs, `$66.95` for published runs and judging)

1. **Best models:** All 6 models matched `60/60` hidden `OPPS` claims in agentic mode without a COBOL compiler. Gemini 4 Argon is the only model that passed `OPPS` in single-shot mode (`$1.71`). GPT-6.1 Sol had the lowest agentic cost (`$1.15`, `13m 09s`). Gemini 4 Neon scored highest in blind code quality (`9.00/10`, `$5.33`).
2. **Code quality:** Blind 3-lab quality scores (`Krippendorff's α = 0.935`) ranged from `3.33` (Claude Sonnet 5.5) to `9.00` (Neon). `PMD-CPD` duplication ranged from `3.3%` (Neon) to `73.7%` (Sol). `JaCoCo` line coverage ranged from `0.0%` (Gemini 4 Carbon) to `78.8%` (agentic Argon); an earlier 45-minute timeout stopped Carbon right after it deleted its test file. Only Neon and agentic Argon tested all 10 Medicare policy areas.
3. **Cost of extraction:** Exact-match `OPPS` conversion cost `$0.027` to `$0.303` per thousand lines of COBOL (KLOC). Anthropic billed `1.86x` more tokens than OpenAI on identical COBOL (`23.32` vs `12.54` tokens/LOC) and `1.79x` more on Java.
4. **Best migration method:** Combine two stages. In Stage 1, use Sol (`$0.027/KLOC`) to build a custom transpiler for exact parity. In Stage 2, use Neon (`$0.127/KLOC`) to refactor into modular Java checked against Stage 1 outputs.

## Repository structure

| Path | Description |
|---|---|
| `tasks/cobol/{fqhc,hospice,opps}/` | CMS COBOL source files, drivers, Maven templates, `CONTRACT.md`, visible and hidden claims. |
| `docker/cobol-java.Dockerfile` | Offline Java 17 + GnuCOBOL Docker image (`legacybench-cobol:v0`). The compiled COBOL reference binaries (the oracle) are `chmod 700 root:root`, so the agent cannot run them. |
| `legacybench/tasks_cobol.py` | Inspect AI task definitions (`cobol_single_shot`, `cobol_agentic_no_oracle`, `cobol_agentic_oracle`). |
| `legacybench/scorers/cobol_*.py` | Unprivileged grader, anti-cheat scanner, and exact-cent claim comparators. |
| `scripts/run_objective_audit.py` | Runs `JaCoCo 0.8.12`, `PMD 7.8.0 CPD`, `Lizard 1.26.1`, and `+10%` perturbed `OPPSAPCS` tests. |
| `scripts/run_blind_judge_panel.py` | Runs the 21-call blind 3-lab review (Claude Opus 5.5, Sol, Neon). |
| `scripts/build_publication_dataset.py` | Compiles all 24 `.eval` logs and audits into `results/master_dataset.json`. |
| `scripts/generate_figures_and_tables.py` | Builds all 5 Markdown tables (`results/tables/`) and 2 figures (`results/figures/`). |
| `scripts/build_site.py` | Builds the self-contained HTML report at `site/index.html`. |

## Reproduce

```bash
# 1. Install dependencies and run 82 unit tests
pip install -e ".[dev]"
pytest -q

# 2. Build the offline Docker image
docker build -f docker/cobol-java.Dockerfile -t legacybench-cobol:v0 .

# 3. Run OPPS in agentic mode without a COBOL compiler
inspect eval legacybench/tasks_cobol.py@cobol_agentic_no_oracle \
  --model google/gemini-4-neon -T pricers=opps --log-dir logs/repro

# 4. Run static, coverage, and blind review audits (reads logs/submissions/)
python scripts/run_objective_audit.py
python scripts/run_blind_judge_panel.py

# 5. Rebuild dataset, tables, figures, and HTML report (reads committed logs/)
python scripts/build_publication_dataset.py
python scripts/generate_figures_and_tables.py
python scripts/build_site.py
```

## License

Apache-2.0 for repository code. CMS COBOL pricers are U.S. government public-domain works.
