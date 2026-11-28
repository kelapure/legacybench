# Table 1. Layer 1 Exact Match Results (60 Hidden Claims per Program)

| Model (Vendor) | Single-Shot Output Limit | FQHC Single-Shot (1.8K LOC) | FQHC Perturbed Rates (60) | Hospice Single-Shot (6.6K LOC) | OPPS Single-Shot (41.9K LOC) | OPPS Agentic, No Compiler (60) | OPPS Unseen Fuzz (119) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Gemini 4 Neon** (Google) | `65,536` | **60/60** (`100%`) | 60/60 | **60/60** (`100%`) | 0/60 (truncated at 64K) | **60/60** (`100%`) | **118/119** (`99.2%`) |
| **Claude Opus 5.5** (Anthropic) | `128,000` | 59/60 (`98.3%`) | 59/60 | **60/60** (`100%`) | 0/60 (build or limit) | **60/60** (`100%`) | **119/119** (`100.0%`) |
| **Gemini 4 Argon** (Google) | `1,048,576` | **60/60** (`100%`) | 60/60 | **60/60** (`100%`) | **60/60** (`100%`) | **60/60** (`100%`) | **118/119** (`99.2%`) |
| **GPT-6.1 Sol** (OpenAI) | `128,000` | **60/60** (`100%`) | 60/60 | **60/60** (`100%`) | 0/60 (build or limit) | **60/60** (`100%`) | **119/119** (`100.0%`) |
| **Gemini 4 Carbon** (Google) | `32,768` | 0/60 (build or limit) | — | 0/60 (build or limit) | 0/60 (build or limit) | **60/60** (`100%`) | **119/119** (`100.0%`) |
| **Claude Sonnet 5.5** (Anthropic) | `128,000` | **60/60** (`100%`) | 60/60 | **60/60** (`100%`) | 0/60 (build or limit) | **60/60** (`100%`) | **119/119** (`100.0%`) |

Notes:
- `Claude Opus 5.5` missed 1 of 60 `FQHC` claims (Claim 51). It omitted a `W-DAY-SUM-MAX > 0` check and returned line code `08` instead of `00`.
- In `OPPS` single-shot mode, `Opus 5.5` and `Sonnet 5.5` hit the `1M` context limit (`977.6K` input tokens plus `70.6K` thinking tokens).
- `Neon` stopped at `65,536` output tokens (`80%` thinking tokens). `Carbon` used `99.99%` of its `32,768` token limit for thinking.
- `GPT-6.1 Sol` changed `pom.xml` to require an uncached plugin and did not implement blood split logic.
- In agentic mode without a COBOL compiler, all 6 models matched `60/60` hidden claims. The `1/119` fuzz difference on `Neon` and `Argon` comes from EBCDIC vs. ASCII sort order on `'14A' THRU '149'`.
