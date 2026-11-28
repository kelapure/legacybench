# Table 3. Comparison of Code Migration Methods (OPPS)

| Method | Models Using Method | Exact Match (OPPS) | Blind Score (0–10) | PMD-CPD Duplication | JaCoCo Line / Branch | Cost per KLOC | Wall Time | Assessment |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **1. Single-Shot** | `Gemini 4 Argon` (1 of 6 passed) | `60/60` (`118/119` fuzz) | `5.67` | `4.5%` | `46.5% / 21.5%` | `$0.041` | `7m 45s` | Fails on 5 of 6 models above 10K LOC. Use only for small programs under 7K LOC. |
| **2. Custom Python Transpiler** | `GPT-6.1 Sol` (`port.py`), `Sonnet 5.5` (`cobparse.py`) | `60/60` (`119/119` fuzz) | `3.33–5.00` | `50.6%–73.7%` | `13.6%–40.5%` / `4.9%–25.2%` | `$0.027–$0.079` | `13m–20m` | Lowest cost and fastest exact match. Produces 14.5K LOC of duplicated code marked do not edit by hand. |
| **3. Parameterized Engine** | `Argon`, `Carbon`, `Opus 5.5` | `60/60` (`118–119/119`) | `5.00–6.67` | `3.6%–35.7%` | `0%–78.8%` / `0%–56.1%` | `$0.079–$0.303` | `31m–45m` | Removes per-year copies (`3.3K–4.8K` LOC). Keeps large stateful engine classes (`1,600–2,950` LOC). |
| **4. Modular Refactor** | `Gemini 4 Neon` | `60/60` (`118/119` fuzz) | `9.00` (unanimous `9/9/9`) | `3.3%` | `75.3% / 54.1%` | `$0.127` | `22m 33s` | Best structure (`21` classes in `6` packages, max class `917` LOC, `60/60` perturbed rates, `16` unit tests). |
| **5. Recommended Two-Stage Method** | Stage 1: `Sol` transpiler; Stage 2: `Neon` refactor | `100%` oracle-checked | `9.0+` | `<4%` | `>75%` | `~$0.15` | `~35m` | Build a fast transpiled oracle in Stage 1 (`$0.027/KLOC`). Refactor to clean Java in Stage 2 against 10,000+ fuzz tests. |
