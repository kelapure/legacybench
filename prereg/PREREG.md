# Pre-registration: LegacyBench pilot v0

Status: DRAFT. Not yet frozen. Run `bash prereg/hash.sh` to freeze; the hash and git
tag are the registration. After freezing, any change to this file, `tasks/pilot.yaml`,
`legacybench/prices.yaml` or the solver/scorer code must be listed under Deviations
in the final report.

## 1. Purpose

A $200 pilot. It does not rank models. It (a) measures each model's real output
ceiling, (b) validates the harness end to end, (c) measures per-task cost, time and
score variance for the full study's power analysis, (d) gives a descriptive first
look at single-shot versus agentic migration on size-stratified tasks.

## 2. Models and settings

| Model | Inspect name | Effort setting | Max output requested (single-shot: explicit, per the D2 rule) |
|---|---|---|---|
| Claude Opus 5.5 | anthropic/claude-opus-5-5 | high | provider default; probe: 128000 |
| Gemini 4 Argon | google/gemini-4-argon | high | provider default; probe: 1048576 |
| GPT-6.1 Sol | openai/gpt-6.1-sol | high | provider default; probe: 128000 |
| GPT-6 Astra | openai/gpt-6-astra | high | provider default; probe: 128000 |

Effort "high" for all is the registered headline. It is one level above the vendor
default for all four models. All four also expose higher levels (xhigh and max for
Opus, Sol and Astra), which are not used. Prices: `legacybench/prices.yaml` as of [DATE].

Claude Opus 5.5 replaces Claude Fable 5.1, the Anthropic model named in the design
brief. Fable 5.1 requires 30-day data retention on the API organization, and the
account running the pilot does not have it. The substitution is made before the
freeze. The pilot therefore says nothing about Fable 5.1. Opus 5.5 has the same
128K documented output cap, so the output-ceiling claim is still tested on the
Anthropic arm.

## 3. Probe protocol (Claim A)

`legacybench/probe/ceiling.py` with lengths 2000, 8000, 20000, 60000 functions
(about 28K, 115K, 290K, 870K output tokens). One call per length per model; one
retry only if the first call stops below the vendor's documented cap with
stop_reason other than `max_tokens`. Record: valid lines, stop reason, output and
reasoning tokens, decode tokens per second, provider errors. The measured cap is the
largest length completed in full.

## 4. Tasks

`tasks/pilot.yaml` (hash below). Six single-shot tasks in strata S, M, L (two
each) run in both arms; ten breadth tasks (B) run in the agentic arm only, on
Opus, Argon and Sol (Astra omitted from B to fit the budget). k = 1 run per task.
Source: FreshBrew full_dataset.yaml, JDK 8 to 17. Public split only; contamination
is not assessed in the pilot.

## 5. Oracle and primary metric

Primary metric per task: all required gates pass (binary). Gates in order: build on
JDK 17; all original tests pass; src/test byte-for-byte unchanged versus the
reference copy; test-selection settings in the build files (pom test directories,
Surefire includes, excludes and skips, build-helper test sources, test flags in
`.mvn/`) unchanged versus the reference; tests run >= baseline; every test case the
JDK 8 baseline executed executes again; all class files major version >= 61; FreshBrew
coverage guard, (after / before) - 1 > -0.05 relative. Per-gate results are recorded so
failures are attributable.

Grading runs in a clean container from the same image, never in the agent's sandbox:
the submitted repository is copied in, the gate-3 hashes are taken as submitted, and the
reference src/test is overlaid before building. Test counts come from Surefire's XML
reports, and the baselines for the count, test-case and coverage gates are recorded
inside the image on JDK 8 with the same extractor (docs/00 section 12, F5, F8, F12).

## 6. Arms

Single-shot: whole repository emitted in one response, `emit_all_files=True`, no
tools. Agentic: shared minimal scaffold (bash, text editor, submit), same system
prompt for all models. Caps per sample from `default_limits` in the manifest, with
per-model cost caps in the workflow inputs: Opus $4 single-shot / $2 agentic;
others $2 / $1.50.

## 7. Analysis (descriptive only)

Per model x arm: pass count, pass rate with Wilson 95% interval, cost median,
mean, p95 and total, time p50 and p95 with wait time separated. Single-shot:
truncation rate, output and reasoning tokens, files written. Minimum detectable
effect at the pilot's n is printed beside every table. No hypothesis is tested;
H1 to H3 from the design brief are stated for the full study and only looked at
descriptively here.

## 8. Exclusions

Samples that fail for infrastructure reasons (sandbox build error, provider 5xx
after Inspect's retries) are reported separately and not counted as model
failures. Samples stopped by a cost, token, message or time cap count as failures
and are flagged with the cap that fired.

## 9. Hashes

Filled by `prereg/hash.sh`.
