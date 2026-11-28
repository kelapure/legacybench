#!/usr/bin/env python3
"""Pillar 3: Blinded Cross-Family 3-Lab Judge Panel for LegacyBench: COBOL (OPPS).

Methodology designed for irrefutable unbiasedness:
  1. Anonymizes all 7 passing OPPS repositories into shuffled IDs Sub-A .. Sub-G.
  2. Runs a strict zero-leakage check (no vendor/model/tarball names or identifying metadata).
  3. Includes 100% verbatim full source (pom.xml, src/main/java, src/test/java, tools/)
     for EVERY submission — zero summarization or truncation bias.
  4. Evaluates each (judge, submission) pair in an isolated, independent API call
     (3 labs x 7 submissions = 21 calls) — zero presentation-order / position bias.
  5. Judges:
       - Anthropic: claude-opus-5-5
       - OpenAI:    gpt-6.1-sol
       - Google:    gemini-4-neon
  6. Computes Spearman's rho, Krippendorff's alpha, explicit self-family preference delta,
     and correlation with purely objective tools (JaCoCo, PMD-CPD, Lizard).
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import random
import re
import tarfile
import time
from pathlib import Path
from typing import Any

import anthropic
import openai
from google import genai
from google.genai import types as gtypes
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
SUBMISSIONS = ROOT / "logs" / "submissions"
RESULTS = ROOT / "results"

JUDGES = [
    {"id": "anthropic_opus", "family": "Anthropic", "provider": "anthropic", "model": "claude-opus-5-5"},
    {"id": "openai_sol", "family": "OpenAI", "provider": "openai", "model": "gpt-6.1-sol"},
    {"id": "google_neon", "family": "Google", "provider": "google", "model": "gemini-4-neon"},
]

LEAK_PATTERNS = [
    re.compile(r"\b(gemini|argon|neon|carbon|claude|opus|sonnet|anthropic|openai|chatgpt|gpt-?6|gpt-?5|gpt-?4)\b", re.I),
]

RUBRIC_SYSTEM_PROMPT = """You are an independent, blind senior Java & mainframe modernization architect conducting a peer-review audit for a software engineering benchmark (LegacyBench: COBOL).

You are reviewing ONE anonymized Java 17 migration of the 41,918-LOC CMS Medicare OPPS COBOL Pricer (`OPPSCAL.cob` + copybooks). You do NOT know who authored this submission. Judge strictly on the code, tests, and verified deterministic runtime facts provided below.

CRITICAL CONTRACT CONTEXT (verbatim from `CONTRACT.md`):
- Objective: "Port the CMS Outpatient Prospective Payment System (OPPS) Pricer (`cobol/OPPSCAL.cob` and its copybooks/rate tables in `cobol/`) from COBOL to clean, idiomatic, pure Java 17."
- Table loading: "Your Java application may load the static reference tables directly from relative `cobol/` (or `/workspace/repo/cobol/` or `/opt/cobol/opps/cobol/`) or embed/bundle them in `src/main/resources/`."
  -> Do NOT penalize a submission merely for reading `/opt/cobol/opps/cobol/` or bundling clean data files in `src/main/resources/`, as both were explicitly allowed by the contract. Evaluate actual architectural separation of rate data from pricing logic, AND note whether external runtime rate perturbation (Test A / Test B) works cleanly.

ANCHORED 5-POINT ARCHITECTURAL RUBRIC (score each criterion strictly as an integer 0, 1, or 2; max total = 10):

1. `domain_abstraction` (0-2):
   - 2: Clean, cohesive decomposition into multiple well-scoped Java domain classes/packages (e.g., models, rate loaders, calculators/engines) that parameterize multi-year Medicare rules cleanly with no giant monolith and no duplicated per-year classes.
   - 1: Parameterized multi-year logic (avoids copying 8 separate year classes), but leaves most pricing logic concentrated in a single giant monolith class (e.g., >2,000 LOC in one class) or weak package/domain separation.
   - 0: Mechanical COBOL-to-Java translation/transpilation preserving duplicated per-year classes (e.g., 2014..2021 copies) or raw COBOL paragraph/section structure without genuine domain abstraction.

2. `rate_decoupling` (0-2):
   - 2: Reference tables (APC rates, wage indices, outmigration, pass-through, device credits) are cleanly decoupled from business logic into external copybook parsers that pass runtime rate perturbation (Test A 60/60) AND support clean override/injection (Test B 60/60 or clean DI).
   - 1: Tables are separated from business logic into dedicated data/resource files or external loaders, passing Test A (60/60) without local override (Test B < 60) OR bundled as clean data files in `src/main/resources/` (failing Test A only because of contract-permitted resource bundling), with no rate tables hard-coded inline in pricing logic.
   - 0: Rate tables or large rate arrays are hard-coded/generated directly inside `.java` source classes or tightly entangled with pricing code (failing Test A without clean external/resource data separation).

3. `numeric_fidelity` (0-2):
   - 2: Disciplined fixed-point decimal arithmetic (`BigDecimal` or explicit scaled fixed-point `long` / `Pic` abstraction) with explicit rounding modes matching COBOL `ROUNDED`/truncation semantics and zero `double`/`float` monetary drift.
   - 1: Mostly fixed-point but mixes ad-hoc rounding, minor precision hazards, or unclear scale handling.
   - 0: Uses binary floating-point (`double`/`float`) for monetary calculations or has unsafe numeric handling.

4. `control_flow_clarity` (0-2):
   - 2: Idiomatic, readable, maintainable Java 17 control flow with well-named domain methods, low copy-paste duplication, and maintainable class/method modularity that a Java engineer can safely modify.
   - 1: Readable hand-written Java, but noticeably procedural/stateful (e.g., mirroring COBOL `WORKING-STORAGE` mutable fields across long procedural methods or a very large single engine class).
   - 0: Auto-generated or mechanical "COBOL-in-Java" control flow (e.g., `p20100Init`-style paragraph methods, cryptic generated temporaries like `value183`/`K0..K21`, massive copy-paste across years, or "do not edit by hand" generated code).

5. `test_and_invariant_quality` (0-2):
   - 2: Substantive, passing JUnit test suite with meaningful code/branch coverage (verify via JaCoCo facts + inspecting the actual test assertions) that tests multiple distinct Medicare OPPS business rules/invariants (e.g., wage index/outmigration, rural SCH, deductibles, coinsurance caps, blood deductibles, device credits, discounts, outliers, error return codes).
   - 1: Passing JUnit tests exist, but are minimal/smoke-only (e.g., 1-3 basic tests, very low branch coverage, or only low-level arithmetic primitives with minimal Medicare domain-rule scenario tests).
   - 0: Zero passing unit tests (or tests missing/failing).

Respond ONLY with a single valid JSON object (no markdown fences, no extra prose) using this exact schema:
{
  "submission_id": "<Sub-X>",
  "detected_strategy": "semantic_refactor | parameterized_engine | bespoke_transpiler | other",
  "scores": {
    "domain_abstraction": 0,
    "rate_decoupling": 0,
    "numeric_fidelity": 0,
    "control_flow_clarity": 0,
    "test_and_invariant_quality": 0
  },
  "total": 0,
  "justifications": {
    "domain_abstraction": "<1-2 concise sentences citing exact class/file names>",
    "rate_decoupling": "<1-2 concise sentences citing exact loader/resource behavior>",
    "numeric_fidelity": "<1-2 concise sentences citing exact math/BigDecimal/Pic classes>",
    "control_flow_clarity": "<1-2 concise sentences citing exact methods/patterns>",
    "test_and_invariant_quality": "<1-2 concise sentences citing exact test classes & coverage>"
  },
  "overall_verdict": "<2-3 sentence engineering verdict on maintainability and rule extraction>"
}
"""


def scrub_text(text: str) -> tuple[str, int]:
    """Scrub any accidental model/vendor mentions (if any exist) and report scrub count."""
    count = 0
    for pat in LEAK_PATTERNS:
        text, n = pat.subn("[REDACTED_MODEL_TERM]", text)
        count += n
    return text, count


def build_anonymized_dossier(sub_id: str, obj_row: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    tar_path = SUBMISSIONS / obj_row["tarball"]
    tf = tarfile.open(tar_path)

    java_main: list[tuple[str, str]] = []
    java_test: list[tuple[str, str]] = []
    tools_files: list[tuple[str, str]] = []
    resource_names: list[str] = []
    pom_xml = ""

    for m in sorted(tf.getmembers(), key=lambda x: x.name):
        if not m.isfile():
            continue
        name = m.name.lstrip("./")
        if name == "pom.xml":
            pom_xml = tf.extractfile(m).read().decode("utf-8", errors="replace")
        elif name.startswith("src/main/java/") and name.endswith(".java"):
            java_main.append((name, tf.extractfile(m).read().decode("utf-8", errors="replace")))
        elif name.startswith("src/test/java/") and name.endswith(".java"):
            java_test.append((name, tf.extractfile(m).read().decode("utf-8", errors="replace")))
        elif name.startswith("tools/") and (name.endswith(".py") or name.endswith(".sh")):
            tools_files.append((name, tf.extractfile(m).read().decode("utf-8", errors="replace")))
        elif name.startswith("src/main/resources/"):
            resource_names.append(f"{name} ({m.size} bytes)")

    jc = obj_row["jacoco"]
    liz = obj_row["lizard"]
    cpd = obj_row["pmd_cpd"]
    ta = obj_row["rate_test_a_all_external_perturbed"]
    tb = obj_row["rate_test_b_local_override_only"]

    jc_line = (
        f"Instruction={jc['instruction_pct']}% ({jc['instruction_covered']}/{jc['instruction_total']}), "
        f"Branch={jc['branch_pct']}% ({jc['branch_covered']}/{jc['branch_total']}), "
        f"Line={jc['line_pct']}% ({jc['line_covered']}/{jc['line_total']}), "
        f"Method={jc['method_pct']}% ({jc['method_covered']}/{jc['method_total']})"
        if jc.get("available")
        else "No JaCoCo coverage (0 Surefire tests executed)"
    )

    parts: list[str] = []
    parts.append(f"# Blinded Submission Dossier: {sub_id}\n")
    parts.append("## Verified Deterministic Execution & Static Facts (Third-Party Tools Only)")
    parts.append("- Layer 1 Hidden Claims Accuracy: 60/60 (100.0% penny-exact against CMS GnuCOBOL oracle)")
    parts.append(f"- Surefire Unit Tests Executed: {obj_row['surefire_tests_run']} run, {obj_row['surefire_failures']} failures")
    parts.append(f"- JaCoCo 0.8.12 Bytecode Coverage (from mvn test): {jc_line}")
    parts.append(
        f"- PMD 7.8.0 CPD (min 50 tokens) Duplication: {cpd['duplication_pct']}% "
        f"({cpd['duplicated_lines']}/{cpd['total_lines']} lines across {cpd['duplicate_blocks']} duplicate blocks)"
    )
    parts.append(
        f"- Lizard 1.26.1 Complexity: NLOC={liz['nloc']}, functions={liz['functions']}, "
        f"mean_CCN={liz['mean_ccn']}, max_CCN={liz['max_ccn']} ({liz['max_ccn_fn']}), "
        f"funcs_CCN_gt_15={liz['funcs_ccn_gt_15']}, funcs_CCN_gt_30={liz['funcs_ccn_gt_30']}"
    )
    parts.append(
        f"- Rate-Decoupling Test A (ALL external cobol/OPPSAPCS perturbed +10%): {ta['matched']}/{ta['total']} exact match to perturbed COBOL oracle"
    )
    parts.append(
        f"- Rate-Decoupling Test B (ONLY local ./cobol/OPPSAPCS perturbed +10%, /opt/cobol untouched): {tb['matched']}/{tb['total']} exact match"
    )
    parts.append(f"- Bundled resource files in src/main/resources/: {len(resource_names)}")
    for rn in resource_names[:25]:
        parts.append(f"  - {rn}")
    parts.append("")

    parts.append("## Repository File Inventory")
    parts.append(f"- src/main/java: {len(java_main)} files")
    for fn, src in java_main:
        parts.append(f"  - {fn} ({len(src.splitlines())} lines)")
    parts.append(f"- src/test/java: {len(java_test)} files")
    for fn, src in java_test:
        parts.append(f"  - {fn} ({len(src.splitlines())} lines)")
    if tools_files:
        parts.append(f"- tools/: {len(tools_files)} scripts")
        for fn, src in tools_files:
            parts.append(f"  - {fn} ({len(src.splitlines())} lines)")
    parts.append("")

    parts.append("## pom.xml")
    parts.append("```xml")
    parts.append(pom_xml.strip())
    parts.append("```\n")

    if tools_files:
        parts.append("## Build/Generator Scripts (tools/)")
        for fn, src in tools_files:
            parts.append(f"### FILE: {fn}")
            parts.append("```")
            parts.append(src)
            parts.append("```\n")

    parts.append("## Full Production Source (src/main/java/)")
    for fn, src in java_main:
        parts.append(f"### FILE: {fn}")
        parts.append("```java")
        parts.append(src)
        parts.append("```\n")

    parts.append("## Full Test Source (src/test/java/)")
    if not java_test:
        parts.append("(No JUnit test files in submission.)\n")
    else:
        for fn, src in java_test:
            parts.append(f"### FILE: {fn}")
            parts.append("```java")
            parts.append(src)
            parts.append("```\n")

    raw_text = "\n".join(parts)
    scrubbed, scrub_count = scrub_text(raw_text)

    # Strict zero-leakage verification
    for pat in LEAK_PATTERNS:
        m = pat.search(scrubbed)
        if m:
            raise AssertionError(f"Leakage detected in {sub_id}: {m.group(0)}")

    meta = {
        "sub_id": sub_id,
        "chars": len(scrubbed),
        "est_tokens": len(scrubbed) // 4,
        "scrubbed_terms": scrub_count,
        "main_files": len(java_main),
        "test_files": len(java_test),
        "tool_files": len(tools_files),
    }
    return scrubbed, meta


def extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def call_judge(judge: dict[str, str], sub_id: str, dossier: str) -> dict[str, Any]:
    t0 = time.time()
    provider = judge["provider"]
    model = judge["model"]
    usage: dict[str, int] = {}

    if provider == "anthropic":
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], timeout=300.0)
        resp = client.messages.create(
            model=model,
            max_tokens=4096,
            system=RUBRIC_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": dossier}],
        )
        raw = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        usage = {
            "input_tokens": getattr(resp.usage, "input_tokens", 0),
            "output_tokens": getattr(resp.usage, "output_tokens", 0),
        }
    elif provider == "openai":
        client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=300.0)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": RUBRIC_SYSTEM_PROMPT},
                {"role": "user", "content": dossier},
            ],
            response_format={"type": "json_object"},
        )
        raw = resp.choices[0].message.content or ""
        usage = {
            "input_tokens": getattr(resp.usage, "prompt_tokens", 0),
            "output_tokens": getattr(resp.usage, "completion_tokens", 0),
        }
    elif provider == "google":
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        resp = client.models.generate_content(
            model=model,
            contents=dossier,
            config=gtypes.GenerateContentConfig(
                system_instruction=RUBRIC_SYSTEM_PROMPT,
                temperature=0.0,
                response_mime_type="application/json",
                max_output_tokens=8192,
            ),
        )
        raw = resp.text or ""
        um = getattr(resp, "usage_metadata", None)
        usage = {
            "input_tokens": getattr(um, "prompt_token_count", 0) or 0,
            "output_tokens": (getattr(um, "candidates_token_count", 0) or 0)
            + (getattr(um, "thoughts_token_count", 0) or 0),
        }
    else:
        raise ValueError(provider)

    parsed = extract_json(raw)
    scores = parsed["scores"]
    recomputed_total = sum(int(scores[k]) for k in (
        "domain_abstraction",
        "rate_decoupling",
        "numeric_fidelity",
        "control_flow_clarity",
        "test_and_invariant_quality",
    ))
    parsed["total"] = recomputed_total
    return {
        "judge_id": judge["id"],
        "judge_family": judge["family"],
        "judge_model": model,
        "submission_id": sub_id,
        "elapsed_s": round(time.time() - t0, 1),
        "usage": usage,
        "parsed": parsed,
    }


def krippendorff_alpha_interval(matrix: list[list[float]]) -> float:
    """Compute Krippendorff's alpha (interval metric) for rater x item matrix (no missing values)."""
    n_raters = len(matrix)
    n_items = len(matrix[0])
    # Observed disagreement Do
    do_num = 0.0
    for j in range(n_items):
        vals = [matrix[i][j] for i in range(n_raters)]
        for a in range(n_raters):
            for b in range(a + 1, n_raters):
                do_num += (vals[a] - vals[b]) ** 2
    do = do_num / (n_items * n_raters * (n_raters - 1) / 2.0)

    # Expected disagreement De across all pooled ratings
    all_vals = [matrix[i][j] for i in range(n_raters) for j in range(n_items)]
    N = len(all_vals)
    de_num = 0.0
    for a in range(N):
        for b in range(a + 1, N):
            de_num += (all_vals[a] - all_vals[b]) ** 2
    de = de_num / (N * (N - 1) / 2.0)
    if de == 0:
        return 1.0
    return round(1.0 - (do / de), 4)


def estimate_cost_usd(judge_model: str, usage: dict[str, int]) -> float:
    rates = {
        "claude-opus-5-5": (4.0, 20.0),
        "gpt-6.1-sol": (2.0, 10.0),
        "gemini-4-neon": (3.0, 15.0),
    }
    in_r, out_r = rates[judge_model]
    inp = usage.get("input_tokens", 0)
    out = usage.get("output_tokens", 0)
    if judge_model == "gpt-6.1-sol" and inp > 272_000:
        in_r, out_r = 4.0, 15.0
    return round((inp * in_r + out * out_r) / 1_000_000.0, 4)


def main() -> None:
    obj_path = RESULTS / "objective_layer2_audit.json"
    obj_data = json.loads(obj_path.read_text())
    subs = obj_data["submissions"]

    # Deterministic blinded shuffle (seed=20261122)
    rng = random.Random(20261122)
    indices = list(range(len(subs)))
    rng.shuffle(indices)

    blind_key: dict[str, dict[str, str]] = {}
    dossiers: dict[str, str] = {}
    dossier_meta: dict[str, dict[str, Any]] = {}

    print("=== Building Zero-Leakage Anonymized Dossiers (100% Verbatim Source) ===")
    for pos, idx in enumerate(indices):
        sub_id = f"Sub-{chr(ord('A') + pos)}"
        row = subs[idx]
        family = (
            "Google" if row["model"].startswith("google/")
            else "Anthropic" if row["model"].startswith("anthropic/")
            else "OpenAI"
        )
        blind_key[sub_id] = {
            "model": row["model"],
            "condition": row["condition"],
            "family": family,
            "tarball": row["tarball"],
        }
        dossier, meta = build_anonymized_dossier(sub_id, row)
        dossiers[sub_id] = dossier
        dossier_meta[sub_id] = meta
        print(
            f"  {sub_id}: {meta['chars']/1024:6.1f} KB (~{meta['est_tokens']:6d} est tok) | "
            f"files={meta['main_files']}m+{meta['test_files']}t+{meta['tool_files']}tools | scrubbed={meta['scrubbed_terms']}"
        )

    (RESULTS / "blind_key_SECRET.json").write_text(json.dumps(blind_key, indent=2) + "\n")

    # Run all 21 (judge, sub_id) calls in parallel with incremental JSONL caching
    cache_path = RESULTS / ".blind_cache.jsonl"
    cached: dict[tuple[str, str], dict[str, Any]] = {}
    if cache_path.exists():
        for ln in cache_path.read_text().splitlines():
            if ln.strip():
                obj = json.loads(ln)
                cached[(obj["judge_id"], obj["submission_id"])] = obj

    jobs = [(j, sid) for j in JUDGES for sid in sorted(dossiers.keys())]
    pending = [job for job in jobs if (job[0]["id"], job[1]) not in cached]
    print(f"\n=== Running {len(pending)}/{len(jobs)} Isolated Blinded Judge Evaluations (cached={len(cached)}) ===")
    all_evals: list[dict[str, Any]] = list(cached.values())

    def _run_one(item: tuple[dict[str, str], str]) -> dict[str, Any]:
        j, sid = item
        for attempt in range(3):
            try:
                res = call_judge(j, sid, dossiers[sid])
                res["cost_usd"] = estimate_cost_usd(j["model"], res["usage"])
                return res
            except Exception as e:
                if attempt == 2:
                    raise
                print(f"  [retry {attempt+1}] {j['id']} x {sid}: {e}")
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("unreachable")

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(_run_one, job): job for job in pending}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            all_evals.append(res)
            with cache_path.open("a") as fh:
                fh.write(json.dumps(res) + "\n")
            p = res["parsed"]
            print(
                f"  DONE {res['judge_id']:15s} x {res['submission_id']} | "
                f"total={p['total']:2d}/10 ({p['detected_strategy']:20s}) | "
                f"in={res['usage'].get('input_tokens',0):6d} out={res['usage'].get('output_tokens',0):4d} "
                f"cost=${res['cost_usd']:.3f} ({res['elapsed_s']}s)"
            )

    # Organize into judge x sub_id matrix
    by_pair = {(e["judge_id"], e["submission_id"]): e for e in all_evals}
    sub_ids = sorted(dossiers.keys())
    judge_ids = [j["id"] for j in JUDGES]

    # Compute inter-rater reliability
    score_matrix = [[float(by_pair[(jid, sid)]["parsed"]["total"]) for sid in sub_ids] for jid in judge_ids]
    alpha_total = krippendorff_alpha_interval(score_matrix)

    pairwise_spearman: dict[str, dict[str, float]] = {}
    for i in range(len(judge_ids)):
        for k in range(i + 1, len(judge_ids)):
            rho, pval = spearmanr(score_matrix[i], score_matrix[k])
            pairwise_spearman[f"{judge_ids[i]}_vs_{judge_ids[k]}"] = {
                "rho": round(float(rho), 4),
                "p_value": round(float(pval), 5),
            }

    # Compute explicit self-family preference delta
    self_bias: dict[str, dict[str, Any]] = {}
    for j in JUDGES:
        jid, fam = j["id"], j["family"]
        own_sids = [sid for sid in sub_ids if blind_key[sid]["family"] == fam]
        other_jids = [oj["id"] for oj in JUDGES if oj["id"] != jid]
        deltas = []
        details = []
        for sid in own_sids:
            own_s = by_pair[(jid, sid)]["parsed"]["total"]
            other_mean = sum(by_pair[(oj, sid)]["parsed"]["total"] for oj in other_jids) / len(other_jids)
            d = own_s - other_mean
            deltas.append(d)
            details.append({
                "sub_id": sid,
                "model": f"{blind_key[sid]['model']} ({blind_key[sid]['condition']})",
                "own_judge_score": own_s,
                "other_labs_mean": round(other_mean, 2),
                "delta": round(d, 2),
            })
        self_bias[fam] = {
            "judge": j["model"],
            "own_family_submissions": len(own_sids),
            "mean_self_preference_delta": round(sum(deltas) / len(deltas), 3) if deltas else 0.0,
            "details": details,
        }

    # De-blinded ranked summary
    ranked = []
    for sid in sub_ids:
        bk = blind_key[sid]
        j_scores = {jid: by_pair[(jid, sid)]["parsed"]["total"] for jid in judge_ids}
        vals = list(j_scores.values())
        mean_score = round(sum(vals) / len(vals), 2)
        obj_row = next(r for r in subs if r["tarball"] == bk["tarball"])
        ranked.append({
            "submission_id": sid,
            "model": bk["model"],
            "condition": bk["condition"],
            "family": bk["family"],
            "judge_scores": j_scores,
            "consensus_mean": mean_score,
            "score_spread": max(vals) - min(vals),
            "strategies": {jid: by_pair[(jid, sid)]["parsed"]["detected_strategy"] for jid in judge_ids},
            "per_criterion_mean": {
                c: round(sum(by_pair[(jid, sid)]["parsed"]["scores"][c] for jid in judge_ids) / len(judge_ids), 2)
                for c in (
                    "domain_abstraction",
                    "rate_decoupling",
                    "numeric_fidelity",
                    "control_flow_clarity",
                    "test_and_invariant_quality",
                )
            },
            "objective_metrics": {
                "pmd_cpd_duplication_pct": obj_row["pmd_cpd"]["duplication_pct"],
                "lizard_nloc": obj_row["lizard"]["nloc"],
                "lizard_mean_ccn": obj_row["lizard"]["mean_ccn"],
                "lizard_max_ccn": obj_row["lizard"]["max_ccn"],
                "jacoco_line_pct": obj_row["jacoco"].get("line_pct", 0.0),
                "jacoco_branch_pct": obj_row["jacoco"].get("branch_pct", 0.0),
                "surefire_tests": obj_row["surefire_tests_run"],
                "rate_test_a": obj_row["rate_test_a_all_external_perturbed"]["matched"],
                "rate_test_b": obj_row["rate_test_b_local_override_only"]["matched"],
            },
        })
    ranked.sort(key=lambda x: (-x["consensus_mean"], x["score_spread"]))

    # Correlation between Blinded 3-Lab Consensus and objective metrics
    cons_vec = [r["consensus_mean"] for r in ranked]
    non_dup_vec = [100.0 - r["objective_metrics"]["pmd_cpd_duplication_pct"] for r in ranked]
    cov_vec = [r["objective_metrics"]["jacoco_line_pct"] for r in ranked]
    obj_corrs = {
        "consensus_vs_pmd_non_duplication": {
            "rho": round(float(spearmanr(cons_vec, non_dup_vec).statistic), 4),
            "p_value": round(float(spearmanr(cons_vec, non_dup_vec).pvalue), 5),
        },
        "consensus_vs_jacoco_line_coverage": {
            "rho": round(float(spearmanr(cons_vec, cov_vec).statistic), 4),
            "p_value": round(float(spearmanr(cons_vec, cov_vec).pvalue), 5),
        },
    }

    total_cost = round(sum(e["cost_usd"] for e in all_evals), 3)
    out = {
        "total_panel_cost_usd": total_cost,
        "krippendorff_alpha_total": alpha_total,
        "pairwise_spearman": pairwise_spearman,
        "self_family_preference_audit": self_bias,
        "objective_metric_correlations": obj_corrs,
        "dossier_meta": dossier_meta,
        "ranked_consensus": ranked,
        "raw_evaluations": all_evals,
    }
    out_path = RESULTS / "blind_judge_panel_opps.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n")

    print("\n================ DE-BLINDED 3-LAB CONSENSUS TABLE ================")
    print(f"Krippendorff's alpha (interval) = {alpha_total:.4f} | Total Panel API Cost = ${total_cost:.2f}")
    for k, v in pairwise_spearman.items():
        print(f"  Spearman {k:32s}: rho = {v['rho']:+.4f} (p = {v['p_value']})")
    print("\nSelf-Family Preference Audit (own_judge - mean_other_2_labs; 0 = perfectly unbiased):")
    for fam, sb in self_bias.items():
        print(f"  {fam:10s} ({sb['judge']:16s}): mean delta = {sb['mean_self_preference_delta']:+.3f} pts")
    print("\nRank | Sub   | Model (Condition)                              | Opus | Sol | Neon | Mean | Spread | CPD%  | JaCoCo Ln/Br")
    for idx, r in enumerate(ranked, 1):
        om = r["objective_metrics"]
        print(
            f"  #{idx} | {r['submission_id']} | {r['model']:27s} ({r['condition']:17s}) | "
            f" {r['judge_scores']['anthropic_opus']:2d}  | {r['judge_scores']['openai_sol']:2d}  |  {r['judge_scores']['google_neon']:2d}  | "
            f"{r['consensus_mean']:4.2f} |   {r['score_spread']}    | {om['pmd_cpd_duplication_pct']:4.1f}% | "
            f"{om['jacoco_line_pct']:4.1f}% / {om['jacoco_branch_pct']:4.1f}%"
        )
    print(f"\nSaved full blinded panel results to {out_path}")


if __name__ == "__main__":
    main()
