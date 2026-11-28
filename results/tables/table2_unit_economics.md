# Table 2. Unit Cost for OPPS (41,918 LOC COBOL, Passing Runs)

| Model (Mode) | Total Cost | Cost per KLOC | Prompt Tokens | Cache Hit Rate | Output Tokens (Thinking %) | Wall Time | Tool Calls (Messages) | Blind Score (0–10) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **GPT-6.1 Sol** (Agentic) | **`$1.15`** | **`$0.027`** | `3,683,891` | `96.4%` | `46,615` (`34%`) | `13m 08s` | `48` (`98`) | `5.00` |
| **Gemini 4 Argon** (Single-Shot) | **`$1.71`** | **`$0.041`** | `567,521` | `0.0%` | `57,774` (`0%`) | `7m 45s` | `0` (`2`) | `5.67` |
| **Gemini 4 Argon** (Agentic) | **`$3.29`** | **`$0.079`** | `11,735,881` | `96.6%` | `136,060` (`37%`) | `31m 03s` | `85` (`151`) | `6.33` |
| **Claude Sonnet 5.5** (Agentic) | **`$3.32`** | **`$0.079`** | `12,511,423` | `97.8%` | `141,061` (`57%`) | `19m 56s` | `81` (`162`) | `3.33` |
| **Gemini 4 Carbon** (Agentic) | **`$3.55`** | **`$0.085`** | `9,888,995` | `94.2%` | `147,312` (`38%`) | `45m 05s` | `79` (`149`) | `5.00` |
| **Gemini 4 Neon** (Agentic) | **`$5.33`** | **`$0.127`** | `10,799,849` | `94.8%` | `140,431` (`34%`) | `22m 32s` | `104` (`167`) | `9.00` |
| **Claude Opus 5.5** (Agentic) | **`$12.69`** | **`$0.303`** | `29,512,094` | `98.3%` | `217,759` (`45%`) | `33m 23s` | `120` (`239`) | `6.67` |

## Token Count Comparison on Identical Files

| Vendor (Model) | `OPPSCAL.cob` Tokens (41,918 LOC) | Tokens per LOC | Ratio to OpenAI | `Sub-A` Java Tokens (1.0 MB) | Ratio to OpenAI |
|---|---:|---:|---:|---:|---:|
| **OpenAI** (`GPT-6.1 Sol`) | `525,784` | `12.54` | `1.00×` | `322,496` | `1.00×` |
| **Google** (`Gemini 4`) | `567,521` | `13.54` | `1.08×` | `413,421` | `1.28×` |
| **Anthropic** (`Claude 5.5`) | **`977,599`** | **`23.32`** | **`1.86×`** | **`576,579`** | **`1.79×`** |
