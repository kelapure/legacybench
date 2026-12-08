#!/usr/bin/env python3
"""Build two linked HTML documents from results/master_dataset.json:
  1. site/index.html    - Clean editorial technical article with sharp, direct conclusions
                          in clear simple English and 6 custom native SVG visualizations.
  2. site/appendix.html - Companion data appendix with all 24 verified runs,
                          blind 3-lab judge logs, bias check, and replication commands.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SITE = ROOT / "site"
SITE.mkdir(parents=True, exist_ok=True)

DATA = json.loads((RESULTS / "master_dataset.json").read_text())
EMBED_JSON = json.dumps(DATA).replace("</", "<\\/")

SHARED_CSS = """
  :root {
    --bg: #ffffff;
    --ink: #14171c;
    --ink-2: #363c45;
    --muted: #68707c;
    --rule: #e4e7ec;
    --rule-strong: #14171c;
    --link: #1d4ed8;
    --code-bg: #f6f7f9;
    --teal: #0f766e;
    --blue: #2563eb;
    --amber: #d97706;
    --red: #c8372d;
    --green: #059669;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Helvetica, Arial, sans-serif;
    --serif: Georgia, "Iowan Old Style", "Palatino Linotype", Palatino, serif;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: var(--sans);
    font-size: 16px;
    line-height: 1.72;
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--link); text-decoration: underline; text-underline-offset: 2px; }
  a:hover { color: #1e3a8a; }

  header.site-nav {
    border-bottom: 1px solid var(--rule);
    background: var(--bg);
  }
  .nav-inner {
    max-width: 1000px;
    margin: 0 auto;
    padding: 14px 24px;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 16px;
  }
  .site-title {
    font-weight: 600;
    font-size: 14.5px;
    color: var(--ink);
    text-decoration: none;
  }
  .site-title:hover { text-decoration: underline; }
  nav.links {
    display: flex;
    flex-wrap: wrap;
    gap: 18px;
    font-size: 13.5px;
  }
  nav.links a { color: var(--muted); text-decoration: none; }
  nav.links a:hover { color: var(--ink); text-decoration: underline; }
  nav.links a.strong-link { color: var(--ink); font-weight: 600; }

  article.prose {
    max-width: 720px;
    margin: 0 auto;
    padding: 56px 24px 96px;
  }
  main.wide {
    max-width: 1060px;
    margin: 0 auto;
    padding: 48px 24px 96px;
  }

  h1 {
    font-family: var(--serif);
    font-size: clamp(29px, 3.8vw, 40px);
    line-height: 1.18;
    font-weight: 700;
    letter-spacing: -0.015em;
    margin: 0 0 16px;
    color: var(--ink);
  }
  .lead {
    font-size: 17.5px;
    line-height: 1.6;
    color: var(--ink-2);
    margin: 0 0 18px;
  }
  article.prose .lead {
    padding-bottom: 24px;
    margin-bottom: 32px;
    border-bottom: 1px solid var(--rule);
  }
  .byline {
    font-size: 13.5px;
    color: var(--muted);
    padding-bottom: 24px;
    margin-bottom: 32px;
    border-bottom: 1px solid var(--rule);
  }

  h2 {
    font-family: var(--serif);
    font-size: 24px;
    line-height: 1.28;
    font-weight: 700;
    margin: 52px 0 14px;
    color: var(--ink);
  }
  h3 {
    font-size: 16px;
    font-weight: 600;
    margin: 30px 0 10px;
    color: var(--ink);
  }
  p { margin: 0 0 16px; color: var(--ink-2); }
  p strong { color: var(--ink); }
  ol, ul {
    margin: 0 0 18px;
    padding-left: 22px;
    color: var(--ink-2);
  }
  li { margin-bottom: 7px; }
  li strong { color: var(--ink); }

  /* Breakout figures: wide, clean, unboxed on white background */
  figure.viz {
    width: min(980px, calc(100vw - 32px));
    position: relative;
    left: 50%;
    transform: translateX(-50%);
    margin: 30px 0 38px;
    padding: 18px 0 0;
    border-top: 1px solid var(--rule);
  }
  .viz-title {
    font-size: 14.5px;
    font-weight: 600;
    color: var(--ink);
    margin: 0 0 3px;
  }
  .viz-sub {
    font-size: 13px;
    color: var(--muted);
    margin: 0 0 14px;
  }
  figure.viz svg {
    width: 100%;
    height: auto;
    display: block;
    overflow: visible;
  }
  figcaption {
    max-width: 980px;
    margin: 12px 0 0;
    padding-top: 10px;
    border-top: 1px solid var(--rule);
    font-size: 13px;
    line-height: 1.55;
    color: var(--muted);
  }
  figcaption strong { color: var(--ink); }

  /* Floating minimalist tooltip for interactive SVGs */
  .svg-tip {
    position: fixed;
    pointer-events: none;
    z-index: 100;
    background: #14171c;
    color: #ffffff;
    font-family: var(--sans);
    font-size: 12.5px;
    line-height: 1.45;
    padding: 8px 11px;
    border-radius: 4px;
    max-width: 280px;
    opacity: 0;
    transition: opacity 0.08s ease;
  }
  .svg-tip.show { opacity: 0.96; }
  .svg-tip .t-mono { font-family: var(--mono); font-size: 12px; color: #cbd5e1; }

  /* Classic booktabs academic tables */
  .table-scroll {
    overflow-x: auto;
    margin: 20px 0 28px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
    font-variant-numeric: tabular-nums;
    border-top: 2px solid var(--rule-strong);
    border-bottom: 2px solid var(--rule-strong);
  }
  thead th {
    text-align: left;
    padding: 9px 10px;
    font-size: 12px;
    font-weight: 600;
    color: var(--ink);
    border-bottom: 1px solid var(--rule-strong);
    white-space: nowrap;
  }
  tbody td {
    padding: 8px 10px;
    border-bottom: 1px solid var(--rule);
    vertical-align: top;
    color: var(--ink-2);
  }
  tbody tr:last-child td { border-bottom: none; }
  td strong { color: var(--ink); }
  .num { text-align: right; font-family: var(--mono); font-size: 13px; }
  .muted { color: var(--muted); }

  /* Plain underlined tabs */
  .tab-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 20px;
    border-bottom: 1px solid var(--rule);
    margin: 16px 0 12px;
  }
  .tab-btn {
    border: none;
    background: none;
    padding: 8px 0;
    margin-bottom: -1px;
    font-family: var(--sans);
    font-size: 13.5px;
    color: var(--muted);
    cursor: pointer;
    border-bottom: 2px solid transparent;
  }
  .tab-btn:hover { color: var(--ink); }
  .tab-btn.active {
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--ink);
  }

  .filter-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 18px;
    margin: 14px 0 12px;
    font-size: 13.5px;
    color: var(--muted);
  }
  .filter-row label { display: inline-flex; align-items: center; gap: 6px; }
  select.plain-select {
    font-family: var(--sans);
    font-size: 13px;
    color: var(--ink);
    background: var(--bg);
    border: 1px solid #cbd2d9;
    border-radius: 3px;
    padding: 4px 8px;
  }

  .code-meta-line {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    font-size: 12.5px;
    color: var(--muted);
    margin: 8px 0 6px;
  }
  .code-meta-line .file-ref { font-family: var(--mono); color: var(--ink); }
  pre.code-block {
    margin: 0 0 24px;
    padding: 14px 16px;
    background: var(--code-bg);
    border: 1px solid var(--rule);
    color: var(--ink);
    font-family: var(--mono);
    font-size: 12.4px;
    line-height: 1.55;
    overflow-x: auto;
  }
  code {
    font-family: var(--mono);
    font-size: 0.88em;
    background: var(--code-bg);
    padding: 1px 4px;
  }
  button.copy-link {
    border: none;
    background: none;
    padding: 0;
    color: var(--link);
    font-family: var(--sans);
    font-size: 12.5px;
    text-decoration: underline;
    cursor: pointer;
  }

  .judge-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 24px;
    margin: 16px 0 28px;
    padding-top: 14px;
    border-top: 1px solid var(--rule);
  }
  @media (max-width: 860px) { .judge-grid { grid-template-columns: 1fr; } }
  .judge-col h4 { margin: 0 0 4px; font-size: 14.5px; font-weight: 600; color: var(--ink); }
  .judge-sub { font-family: var(--mono); font-size: 12px; color: var(--muted); margin-bottom: 10px; }
  .crit-list { list-style: none; padding: 0; margin: 0 0 12px; font-size: 13px; }
  .crit-list li {
    display: flex;
    justify-content: space-between;
    padding: 3px 0;
    border-bottom: 1px dotted var(--rule);
    margin: 0;
  }
  .crit-list .val { font-family: var(--mono); color: var(--ink); font-weight: 600; }
  .verdict-note { font-size: 13px; line-height: 1.55; color: var(--ink-2); margin: 0; }
  .sub-metrics-line {
    font-family: var(--mono);
    font-size: 12.5px;
    color: var(--ink-2);
    padding: 10px 0;
    border-bottom: 1px solid var(--rule);
  }

  hr.section-rule { border: none; border-top: 1px solid var(--rule); margin: 44px 0 24px; }
  footer {
    margin-top: 56px;
    padding-top: 18px;
    border-top: 1px solid var(--rule);
    font-size: 13px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 12px;
  }
  .seg-hover { cursor: pointer; transition: opacity 0.12s ease; }
  .seg-hover:hover { opacity: 0.78; }
  svg text { font-variant-numeric: tabular-nums; }
  .hair-cell {
    display: inline-flex;
    align-items: center;
    justify-content: flex-end;
    gap: 7px;
    white-space: nowrap;
  }
  .hair-track {
    display: inline-block;
    width: 36px;
    height: 4px;
    background: #e4e7ec;
    position: relative;
    flex-shrink: 0;
  }
  .hair-fill {
    display: block;
    height: 100%;
    background: #14171c;
  }
  .hair-fill.teal { background: #0f766e; }
  .hair-fill.red { background: #c8372d; }
  .hair-fill.slate { background: #64748b; }
"""

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>COBOL to Java with AI &mdash; LegacyBench: COBOL v1.0</title>
<style>__SHARED_CSS__</style>
</head>
<body>

<header class="site-nav">
  <div class="nav-inner">
    <a class="site-title" href="index.html">LegacyBench: COBOL (v1.0)</a>
    <nav class="links">
      <a href="#q1">1. Models</a>
      <a href="#q2">2. Business Rules</a>
      <a href="#q3">3. Cost</a>
      <a href="#q4">4. Workflow</a>
      <a href="#traps">Mainframe Traps</a>
      <a class="strong-link" href="appendix.html">Appendix &amp; Raw Runs</a>
    </nav>
  </div>
</header>

<div class="svg-tip" id="svg-tip"></div>

<article class="prose">
  <h1>COBOL to Java with AI: How to Ship Clean Code, Not Just Passing Tests</h1>
  <p class="lead">
    Six AI models matched 41,918-line Medicare COBOL to the penny, yet only one wrote maintainable Java.
  </p>

  <p>
    Before you spend money migrating COBOL with AI, four findings should shape your plan:
  </p>
  <ol>
    <li><strong>Exact COBOL translation is no longer the hard part.</strong> All six matched 41,918-line Medicare COBOL to the cent without a compiler; quality, tests, and cost now decide.</li>
    <li><strong>AI extracts complex rules accurately, yet most models skip rule tests.</strong> All six recovered Medicare rules, yet only <code>Gemini 4 Neon</code> and agentic <code>Argon</code> tested all 10 policy areas.</li>
    <li><strong>AI compute is no longer the budget bottleneck; verification and tokenizers are.</strong> Raw API compute for 10 million COBOL lines scales to roughly <code>$1,540</code>, yet Anthropic's tokenizer billed 1.86&times; more tokens than OpenAI on the same file.</li>
    <li><strong>Run a verified two-stage pipeline, not a single-model rewrite.</strong> Start from static COBOL and real batch logs, transpile a fast throwaway copy with <code>GPT-6.1 Sol</code> to freeze a large test baseline anchored to real mainframe outputs, refactor into modular Java with <code>Gemini 4 Neon</code>, and gate every edit with automated <code>$0.00</code>-diff and external rate-override checks before human sign-off.</li>
  </ol>

  <p>
    We tested six models on three US Medicare COBOL programs totaling 50,245 lines. The smallest programs are <code>FQHC</code> at 1,772 lines and <code>Hospice</code> at 6,555 lines. The main stress test is <code>OPPS</code>, a 41,918-line hospital payment calculator.
  </p>
  <p>
    Our lineup covers <code>Gemini 4 Neon</code>, <code>Argon</code>, and <code>Carbon</code>; <code>Claude Opus 5.5</code> and <code>Sonnet 5.5</code>; and <code>GPT-6.1 Sol</code>. Every model worked inside an offline container with no access to a COBOL compiler. We checked each Java build against compiled COBOL on 60 hidden claims, requiring an exact <code>$0.00</code> match.
  </p>
  <p>
    Your team can run this entire workflow inside an offline Docker container in its own CI environment. You own 100% of the standard Java 17 and JUnit 5 output, with zero proprietary runtimes or vendor lock-in.
  </p>
  <p>
    We tested every model in two modes:
  </p>
  <ul>
    <li><strong>One-shot (single prompt):</strong> The model sees the COBOL files once, with no tools and no retries. It must write the entire Java project in one reply.</li>
    <li><strong>Agentic (coding loop):</strong> The model uses shell, file-editor, and Java build tools across multiple turns. It reads files in pieces, compiles Java, runs unit tests, and fixes errors, still without a COBOL compiler.</li>
  </ul>
  <p>
    On the large <code>OPPS</code> program, we also checked 119 unseen test claims and external rate updates. Then three rival AI labs scored every passing Java codebase blindly to judge long-term maintainability.
  </p>

  <!-- ================= QUESTION 1 ================= -->
  <h2 id="q1">1. Which AI Model Should Your Team Choose?</h2>
  <p>
    Most teams expect getting exact outputs from 41,918-line COBOL to be the hardest hurdle. Inside a coding loop, all six models cleared that hurdle and matched 60 of 60 hidden <code>OPPS</code> claims. They also matched at least 118 of 119 unseen test claims without running a COBOL compiler.
  </p>
  <p>
    Because every model gets the right answer, pass rate hides huge gaps in cost and code quality. Instead, pick each model for a specific job in your migration plan:
  </p>
  <ul>
    <li><strong>Choose <code>Gemini 4 Neon</code> for maintainable Java.</strong> It earned a unanimous 9 out of 10 from blind reviewers on <code>OPPS</code>.</li>
    <li><strong>Choose <code>GPT-6.1 Sol</code> for speed and lowest cost.</strong> It finished <code>OPPS</code> in 13 minutes with exact accuracy.</li>
    <li><strong>Choose <code>Gemini 4 Argon</code> if you must convert in one prompt.</strong> It was the only model to pass <code>OPPS</code> in a single shot.</li>
  </ul>
  <p>
    Single-prompt conversion works well on small programs under 7,000 lines. Five of six models matched nearly every claim on <code>FQHC</code> and <code>Hospice</code> in one shot. Above 10,000 lines, single-prompt conversion breaks down because models hit token and thinking limits.
  </p>
  <p>
    On 41,918-line <code>OPPS</code>, five models failed single-shot runs even though they understood COBOL fine. Both Claude models overflowed their context limit, while <code>Neon</code> and <code>Carbon</code> spent their output limits on thinking. Give your models an iterative loop with shell and build tools instead of chasing bigger single prompts.
  </p>
  <p>
    Recent benchmarks like <code>COBOLEval</code>, <code>COBOLCodeBench</code>, and <code>AlphaTrans</code> confirm that single prompts fail on large legacy code. In those studies, build and test loops fixed most bugs, even when older models struggled to compile. Today's agents match 42,000-line systems without a compiler, shifting your choice from pass rate to quality and cost.
  </p>

  <figure class="viz">
    <div class="viz-title">Figure 1. Single-Shot Log-LOC Cliff and Agentic Recovery Across Six Models</div>
    <div class="viz-sub">True log-LOC exact-cent pass trajectory (1.8K FQHC &rarr; 6.6K Hospice &rarr; 41.9K OPPS, a 23.7&times; jump) followed by the agentic compiler-free OPPS recovery slope. Hover any node for run telemetry.</div>
    <div id="chart-q1"></div>
    <figcaption>
      <strong>Takeaway:</strong> Single-shot breaks between 6.6K and 41.9K lines for five of six models due to output and context budgets, not COBOL comprehension. Agentic mode with zero COBOL compiler access reaches 100% functional saturation (60/60 hidden, 118&ndash;119/119 unseen fuzz) on all six models. All 24 raw runs are in the <a href="appendix.html#runs">Appendix</a>.
    </figcaption>
  </figure>

  <!-- ================= QUESTION 2 ================= -->
  <h2 id="q2">2. Can AI Accurately Extract Business Rules and Verifiable Invariants?</h2>
  <p>
    <strong>Yes, AI can accurately extract complex legacy rules, with two important catches for production teams.</strong> All six coding agents read 41,918 lines of Medicare COBOL and recovered dozens of interacting payment rules. They captured wage floors, outmigration adjustments, 7.1% rural hospital boosts, blood deductibles, device credits, and outlier caps.
  </p>
  <p>
    They also recovered nine discount factors and claim validation logic covering error codes 30 through 54. With no compiler, every agent matched 60 of 60 hidden claims to the exact cent. Across claims from 2008 through 2021, every agent matched at least 118 of 119 unseen cases.
  </p>
  <p>
    Single-shot runs still miss subtle edge rules even on small files. On 1,772-line <code>FQHC</code>, <code>Claude Opus 5.5</code> missed one Claim 51 day limit, returning the wrong error code.
  </p>
  <p>
    Ambiguous mainframe rules also require human decisions rather than automated guesses. On bill types <code>'14A'</code> through <code>'149'</code>, <code>Neon</code> and <code>Argon</code> kept mainframe intent while four models matched Linux.
  </p>
  <p>
    When your last COBOL maintainer retires, a static slide deck of rules will not protect production. Teams need both written, signed-off business rules and executable tests tied directly to working Java. This study graded working Java and unit tests rather than a standalone generated rulebook.
  </p>
  <p>
    <strong>Catch 1: Most models fail to write executable tests proving each extracted rule.</strong> In healthcare or finance, auditors need executable tests proving every individual business rule. Only <code>Gemini 4 Neon</code> and agentic <code>Argon</code> wrote targeted tests covering all 10 Medicare policy areas:
  </p>
  <ul>
    <li><strong>All 10 policy areas:</strong> <code>Gemini 4 Neon</code> wrote 16 tests with 54% branch coverage. Agentic <code>Gemini 4 Argon</code> wrote 10 tests with 56% branch coverage.</li>
    <li><strong>Six of 10 policy areas:</strong> <code>GPT-6.1 Sol</code> wrote 14 tests, reaching 25% branch coverage.</li>
    <li><strong>Two of 10 policy areas:</strong> <code>Claude Opus 5.5</code> reached 18% branch coverage, while <code>Claude Sonnet 5.5</code> reached 5%. Even blinded <code>Opus 5.5</code> flagged that its own submission lacked targeted domain tests.</li>
  </ul>
  <p>
    <strong>Catch 2: Extracted rules stay useful only if your team can update rates and logic safely.</strong> We raised external Medicare rate files by 10% on disk to verify clean separation from pricing rules. In our audit's default run, four of seven passing builds priced from the rate copy bundled in their JAR, which <code>CONTRACT.md</code> allowed. Three of those four read the new rates when given the <code>--rates-dir</code> switch, which our prompt named, <code>CONTRACT.md</code> never specified, and our audit never passed. The fourth, <code>Sonnet 5.5</code>, accepts that switch and discards it.
  </p>
  <p>
    Without a switch, only <code>Neon</code>, <code>Opus 5.5</code>, and single-shot <code>Argon</code> passed all 60 updated claims. <code>Sol</code> and <code>Sonnet 5.5</code> buried extracted rules inside roughly 14,500 lines across eight copy-pasted yearly files.
  </p>
  <p>
    Only <code>Gemini 4 Neon</code> isolated those rules into 21 small classes. Three rival AI labs scored all seven passing builds blindly and agreed almost identically. They gave <code>Neon</code> a unanimous 9 out of 10, though architects must still review its shared fields.
  </p>
  <p>
    Recent modernization studies like <code>AgentModernize</code> and <code>LegacyModernize-8</code> confirm this exact split. Multi-agent workflows now reach over 90% rule recall, proving code structure and tests are your real bottleneck. Dual-migration tools like <code>Syzygy</code> and specification-graph pipelines close that gap by generating reviewable rule specs and tests per module.
  </p>

  <figure class="viz">
    <div class="viz-title">Figure 2. Three-Lane Quality Audit: Blind Rubric, Verifiable Invariants, and Inter-Lab Agreement</div>
    <div class="viz-sub">Left: 5-criterion Harvey-ball rubric (0&ndash;2 mean; Math dimmed because all 7 scored 2.0 BigDecimal). Middle: +10% OPPSAPCS rate-override check and JaCoCo line/branch bullet. Right: Concentric zero-drift 3-lab blind scores (Krippendorff's &alpha; = 0.935).</div>
    <div id="chart-q2"></div>
    <figcaption>
      <strong>Takeaway:</strong> Only Gemini 4 Neon earned full 2/2 marks on domain structure, external rate decoupling, fixed-point math, and unit tests simultaneously (unanimous 9/9/9). Four 10/60 rate-override scores occurred because, by default, those builds priced from rate data bundled in the JAR rather than the external <code>cobol/</code> files, not because rates were hard-coded in Java. Three of the four score 60/60 with the <code>--rates-dir</code> switch, which the audit never passed. <code>Sonnet 5.5</code> accepts that switch and discards it. The judges saw the default 10/60 results, so the rate-decoupling scores of agentic <code>Argon</code>, <code>Carbon</code>, and <code>Sol</code> may be one point low. Full blind verdicts and bias checks are in the <a href="appendix.html#blind">Appendix</a>.
    </figcaption>
  </figure>

  <p>
    Figure 3 scales five passing <code>OPPS</code> builds to exact size so you can see where rules live. Click any row to read the real Java each model wrote.
  </p>

  <figure class="viz">
    <div class="viz-title">Figure 3. True-Scale Architectural File Barcode of Five Passing OPPS Migrations</div>
    <div class="viz-sub">Five Agentic OPPS Repos &middot; Source <code>OPPSCAL.cob</code> = 41,918 LOC. Every bar is scaled 1:1 to exact total Java lines (0 to 16,000); each slice is one <code>.java</code> file. Hover for details or click any row to inspect its source below.</div>
    <div id="chart-anatomy"></div>
    <figcaption>
      <strong>Takeaway:</strong> Teal segments (<code>#0f766e</code>) are cohesive modules (&lt;1,500 lines); deep slate segments (<code>#1e293b</code>) are large monolith engines (&ge;1,500 lines); crimson segments (<code>#c8372d</code>) are duplicated per-year transpiler copies (2014&ndash;2021).
    </figcaption>
  </figure>

  <h3>Read the Generated Java Yourself</h3>
  <div class="tab-bar" id="code-tabs"></div>
  <div class="code-meta-line">
    <span class="file-ref" id="code-path"></span>
    <span id="code-meta"></span>
  </div>
  <pre class="code-block" id="code-content"></pre>

  <!-- ================= QUESTION 3 ================= -->
  <h2 id="q3">3. What Will Extraction Actually Cost Your Team?</h2>
  <p>
    AI token bills are no longer the main cost of leaving a mainframe. Because prompt caches reused over 93% of input tokens, converting <code>OPPS</code> cost <code>$1.15</code> on <code>Sol</code>. Getting clean, modular Java from <code>Gemini 4 Neon</code> cost just <code>$5.33</code> for the entire program.
  </p>
  <p>
    Combining both models averages about <code>$0.15</code> per 1,000 lines of COBOL. Scaled linearly to a 10-million-line bank mainframe, raw API bills total roughly <code>$1,540</code>. That estimate covers raw API compute only and excludes engineering, testing, and integration labor.
  </p>
  <p>
    In practice, raw AI compute now costs less than two days of one senior engineer. Spend your real budget on verification harnesses, domain sign-off, and rollout governance.
  </p>
  <p>
    Paying more per token does not guarantee better Java. <code>Claude Opus 5.5</code> cost <code>$12.69</code> on <code>OPPS</code>, which is 11 times more than <code>GPT-6.1 Sol</code>. With <code>Claude Opus 5.5</code>, you pay more than double <code>Gemini 4 Neon</code> and get worse code. Even <code>Claude Sonnet 5.5</code> cost more than <code>GPT-6.1 Sol</code> while scoring lowest overall.
  </p>

  <figure class="viz">
    <div class="viz-title">Figure 4. Code Quality vs. Total API Cost on OPPS (41,918 Lines)</div>
    <div class="viz-sub">Higher and further left is better. Every point matched 60 of 60 hidden claims.</div>
    <div id="chart-pareto"></div>
    <figcaption>
      <strong>Takeaway:</strong> Paying more does not buy cleaner code. Gemini 4 Neon ($5.33) scores 9.0 out of 10, while Claude Opus 5.5 costs $12.69 and scores 6.7.
    </figcaption>
  </figure>

  <p>
    Half of that extra cost comes from how each vendor splits legacy text into tokens. Mainframe COBOL packs files with comment stars and blank spacing. On the exact same <code>OPPS</code> file, Anthropic billed 1.86 times more tokens than OpenAI.
  </p>
  <p>
    That overhead cuts a 1-million-token window nearly in half, breaking both Claude single-shot runs. The same penalty hits modern code too, where Anthropic billed 1.79 times more tokens on Java. Strip legacy comment banners before sending files to an AI model, or choose a compact tokenizer.
  </p>
  <p>
    Recent 2024&ndash;2026 tokenization studies explain why mainframe formatting inflates your API bills. Standard tokenizers split COBOL verbs, hyphens, and spacing into 1.8 to 3.5 times more tokens than modern code. Those studies show stripping comment banners and sequence numbers cuts token and reasoning overhead by 25% to 50%.
  </p>

  <figure class="viz">
    <div class="viz-title">Figure 5. Coupled 1M Context Budget Vessel and COBOL-vs-Java Tokenizer Slopegraph</div>
    <div class="viz-sub">Left: Exact billed single-shot OPPS prompt + output tokens inside a 1,000K context vessel, showing free headroom versus Anthropic's +48K overflow. Right: Normalized tokenizer inflation (OpenAI = 1.00&times;) on identical COBOL and Java inputs.</div>
    <div id="chart-tokenizer"></div>
    <figcaption>
      <strong>Takeaway:</strong> OpenAI leaves 462K tokens free and Google leaves 375K free on single-shot OPPS. Anthropic's 1.86&times; COBOL tokenization consumes 977.6K tokens before output begins, pushing total demand to 1,048.2K (+48K overflow) and effectively halving usable legacy context.
    </figcaption>
  </figure>

  <!-- ================= QUESTION 4 ================= -->
  <h2 id="q4">4. What Is the Best Workflow for Migrating Legacy Code?</h2>
  <p>
    Do not ask one AI model to uncover legacy rules and design clean architecture together. From the same prompt, <code>GPT-6.1 Sol</code> acted like a compiler writer and built a fast transpiler. <code>Gemini 4 Neon</code> acted like a senior Java architect and refactored the rules into clean classes.
  </p>
  <p>
    Recent migration research&mdash;including <code>AlphaTrans</code> (call-graph slicing), <code>DARPA TRACTOR</code> / <code>C2Rust</code> (transpile-then-refactor), and <code>Syzygy</code> (dual code-and-test verification)&mdash;converges on the six-step workflow in Figure 6. Follow it left to right:
  </p>
  <ol>
    <li>
      <strong>Stage 0 &mdash; Slice dependencies and clean inputs (<code>AlphaTrans</code> pattern).</strong><br />
      <em>Purpose:</em> Map program call graphs and copybook dependencies bottom-up, and strip legacy <code>*</code> comment banners before sending files to an AI.<br />
      <em>Why:</em> Real mainframes connect hundreds of programs across CICS, JCL, and DB2. Slicing lets you migrate one module at a time, and stripping comment banners cuts bloated token bills immediately.
    </li>
    <li>
      <strong>Stage 1 &mdash; Build a fast throwaway copy (<code>GPT-6.1 Sol</code>, 13 minutes).</strong><br />
      <em>Purpose:</em> Generate a mechanical, runnable Java build whose only job is matching legacy math to the exact cent when live mainframe runs are blocked.<br />
      <em>Why:</em> Mechanical transpiling is fast and captures odd edge cases when live COBOL is unavailable. Treat it strictly as a fallback proxy, never as ground truth.
    </li>
    <li>
      <strong>Freeze a large test baseline (<code>Freeze Baseline</code>).</strong><br />
      <em>Purpose:</em> Run 10,000 or more boundary, synthetic, and historical claims and lock every input and output pair as your reference baseline.<br />
      <em>Why:</em> Most teams start with a few dozen test cases that miss rare branches. Freezing 10,000 pairs gives Stage 2 a fast, automated safety net.
    </li>
  </ol>

  <p>
    <strong>Massive caveat with Stage 1: an AI-built throwaway copy is not ground truth.</strong> If <code>GPT-6.1 Sol</code> misreads a rare COBOL branch, rounding rule, or mainframe sort order, freezing 10,000 outputs from Stage 1 alone will lock that bug into Stage 2. Whenever live COBOL, a compiled test runner, or historical batch logs exist, generate your frozen baseline from real COBOL instead of Stage 1. Use Stage 1 as a proxy baseline only when mainframe execution is blocked, and cross-check it against real batch outputs plus human review of edge cases before freezing.
  </p>

  <ol start="4">
    <li>
      <strong>Extract and sign off on business rules (<code>Rule Spec</code> &mdash; Human Sign-Off).</strong><br />
      <em>Purpose:</em> Produce a plain-English list of extracted business rules and let domain owners approve ambiguous edge cases before Stage 2 starts.<br />
      <em>Why:</em> Automated tests cannot decide whether production should keep mainframe EBCDIC sort rules (like <code>'14A'</code> through <code>'149'</code>) or Linux behavior. Signing off on the spec upfront prevents silent policy bugs.
    </li>
    <li>
      <strong>Stage 2 &mdash; Co-generate clean Java and rule tests (<code>Gemini 4 Neon</code>, 23 minutes; <code>Syzygy</code> pattern).</strong><br />
      <em>Purpose:</em> Refactor the logic into small Java classes, load rate tables from external files, and write one executable JUnit test per signed-off business rule.<br />
      <em>Why:</em> Writing code and tests together guarantees every policy area is proven to auditors instead of leaving rules untested.
    </li>
    <li>
      <strong>Run the automated verification loop (<code>Verify</code> &rarr; <code>Java 17</code>).</strong><br />
      <em>Purpose:</em> Check every edit against all 10,000 frozen outputs, a 10% external rate-file change, and the full JUnit rule suite, repairing any failure automatically.<br />
      <em>Why:</em> Catching a 1-cent diff or broken rate override immediately prevents billing errors. On <code>OPPS</code>, Stages 1 and 2 finished in about 36 minutes total.
    </li>
  </ol>

  <figure class="viz">
    <div class="viz-title">Figure 6. Research-Aligned Multi-Stage Migration Pipeline</div>
    <div class="viz-sub">Boxes show code and model stages; circles show baseline, human sign-off, and verification gates; dashed lines show preferred inputs and the repair loop.</div>
    <svg viewBox="0 0 960 258" role="img" aria-label="Research-Aligned Multi-Stage Migration Pipeline schematic">
      <defs>
        <marker id="arr-ink" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="#14171c" />
        </marker>
        <marker id="arr-muted" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 1 1.5 L 8.5 5 L 1 8.5 z" fill="#68707c" />
        </marker>
      </defs>

      <!-- Box 1: Stage 0 Slice -->
      <rect x="6" y="40" width="132" height="76" fill="#ffffff" stroke="#14171c" stroke-width="1.5" />
      <text x="72" y="64" text-anchor="middle" font-size="12" font-weight="700" fill="#14171c">Stage 0: Slice</text>
      <text x="72" y="81" text-anchor="middle" font-size="10.4" fill="#363c45">Call graph &amp; tables</text>
      <text x="72" y="98" text-anchor="middle" font-size="9.8" font-family="ui-monospace, monospace" fill="#68707c">Strip * banners</text>
      <text x="72" y="133" text-anchor="middle" font-size="9.8" fill="#68707c">AlphaTrans pattern</text>

      <!-- Arrow 1 -->
      <line x1="138" y1="78" x2="165" y2="78" stroke="#14171c" stroke-width="1.5" marker-end="url(#arr-ink)" />

      <!-- Box 2: Stage 1 Transpiler -->
      <rect x="169" y="36" width="144" height="84" fill="#ffffff" stroke="#059669" stroke-width="1.5" />
      <text x="241" y="60" text-anchor="middle" font-size="11.8" font-weight="700" fill="#14171c">Stage 1: Transpiler</text>
      <text x="241" y="78" text-anchor="middle" font-size="10.5" fill="#363c45">GPT-6.1 Sol · 13m</text>
      <text x="241" y="97" text-anchor="middle" font-size="9.8" font-family="ui-monospace, monospace" fill="#059669">Fallback proxy JAR</text>
      <text x="241" y="136" text-anchor="middle" font-size="9.6" fill="#c8372d">Not ground truth</text>

      <!-- Arrow 2 -->
      <line x1="313" y1="78" x2="343" y2="78" stroke="#14171c" stroke-width="1.5" marker-end="url(#arr-ink)" />

      <!-- Circle 1: Freeze Baseline -->
      <circle cx="384" cy="78" r="37" fill="#ffffff" stroke="#14171c" stroke-width="1.6" />
      <text x="384" y="69" text-anchor="middle" font-size="11.2" font-weight="700" fill="#14171c">Freeze</text>
      <text x="384" y="84" text-anchor="middle" font-size="11.2" font-weight="700" fill="#14171c">Baseline</text>
      <text x="384" y="100" text-anchor="middle" font-size="9.6" font-family="ui-monospace, monospace" fill="#68707c">10K+ I/O</text>

      <!-- Preferred real batch logs + fuzz box below Freeze Baseline -->
      <rect x="299" y="172" width="170" height="48" fill="#ffffff" stroke="#68707c" stroke-width="1.3" stroke-dasharray="3,3" />
      <text x="384" y="192" text-anchor="middle" font-size="10.4" font-weight="600" fill="#14171c">Real batch logs (preferred)</text>
      <text x="384" y="208" text-anchor="middle" font-size="9.8" fill="#68707c">or fuzz inputs + live COBOL</text>
      <line x1="384" y1="172" x2="384" y2="119" stroke="#68707c" stroke-width="1.3" stroke-dasharray="3,3" marker-end="url(#arr-muted)" />

      <!-- Arrow 3 -->
      <line x1="421" y1="78" x2="451" y2="78" stroke="#14171c" stroke-width="1.5" marker-end="url(#arr-ink)" />

      <!-- Circle 2: Rule Spec + Human Sign-Off -->
      <circle cx="492" cy="78" r="37" fill="#ffffff" stroke="#d97706" stroke-width="1.6" />
      <text x="492" y="68" text-anchor="middle" font-size="11.2" font-weight="700" fill="#14171c">Rule Spec</text>
      <text x="492" y="84" text-anchor="middle" font-size="10.2" font-weight="600" fill="#b45309">Human</text>
      <text x="492" y="98" text-anchor="middle" font-size="10.2" font-weight="600" fill="#b45309">Sign-Off</text>
      <text x="492" y="134" text-anchor="middle" font-size="9.6" fill="#68707c">Approve EBCDIC &amp;</text>
      <text x="492" y="147" text-anchor="middle" font-size="9.6" fill="#68707c">edge-case rules</text>

      <!-- Arrow 4 -->
      <line x1="529" y1="78" x2="559" y2="78" stroke="#14171c" stroke-width="1.5" marker-end="url(#arr-ink)" />

      <!-- Box 3: Stage 2 Dual Code + Test Refactor -->
      <rect x="563" y="36" width="152" height="84" fill="#ffffff" stroke="#2563eb" stroke-width="1.5" />
      <text x="639" y="58" text-anchor="middle" font-size="11.8" font-weight="700" fill="#14171c">Stage 2: Refactor</text>
      <text x="639" y="76" text-anchor="middle" font-size="10.5" fill="#363c45">Gemini 4 Neon · 23m</text>
      <text x="639" y="96" text-anchor="middle" font-size="9.8" font-family="ui-monospace, monospace" fill="#2563eb">Java + JUnit per rule</text>

      <!-- Arrow 5 -->
      <line x1="715" y1="78" x2="741" y2="78" stroke="#14171c" stroke-width="1.5" marker-end="url(#arr-ink)" />

      <!-- Circle 3: Verify Gate -->
      <circle cx="779" cy="78" r="34" fill="#ffffff" stroke="#0f766e" stroke-width="1.6" />
      <text x="779" y="69" text-anchor="middle" font-size="11.4" font-weight="700" fill="#14171c">Verify</text>
      <text x="779" y="84" text-anchor="middle" font-size="9.8" font-family="ui-monospace, monospace" fill="#0f766e">$0.00 diff</text>
      <text x="779" y="97" text-anchor="middle" font-size="9.3" font-family="ui-monospace, monospace" fill="#0f766e">+10% rates</text>

      <!-- Feedback loop from Verify back to Stage 2 -->
      <path d="M 779 112 L 779 182 L 639 182 L 639 123" fill="none" stroke="#68707c" stroke-width="1.3" stroke-dasharray="4,3" marker-end="url(#arr-muted)" />
      <text x="709" y="200" text-anchor="middle" font-size="10.2" fill="#363c45">Syzygy-style code + test repair loop</text>
      <text x="709" y="214" text-anchor="middle" font-size="9.6" fill="#68707c">until 0 diffs, rate override passes &amp; all rules tested</text>

      <!-- Arrow 6 -->
      <line x1="813" y1="78" x2="839" y2="78" stroke="#14171c" stroke-width="1.5" marker-end="url(#arr-ink)" />

      <!-- Box 4: Production Java 17 -->
      <rect x="843" y="40" width="111" height="76" fill="#ffffff" stroke="#14171c" stroke-width="1.7" />
      <text x="898.5" y="66" text-anchor="middle" font-size="12.2" font-weight="700" fill="#14171c">Java 17</text>
      <text x="898.5" y="84" text-anchor="middle" font-size="10" font-family="ui-monospace, monospace" fill="#0f766e">Clean code</text>
      <text x="898.5" y="98" text-anchor="middle" font-size="10" font-family="ui-monospace, monospace" fill="#0f766e">+ rule tests</text>

      <!-- Quiet bottom key -->
      <text x="480" y="246" text-anchor="middle" font-size="10.2" fill="#68707c">Boxes = code &amp; model stages   &middot;   Circles = baseline, human sign-off &amp; verification gates   &middot;   Dashed = preferred inputs &amp; repair loop</text>
    </svg>
    <figcaption>
      <strong>Takeaway:</strong> Anchor behavior on real COBOL or batch logs first (using Stage 1 only as a fallback proxy), approve edge-case rules in a human checkpoint, then refactor cleanly with dual code-and-test verification. See <a href="#q3">Section 3</a> for exact API costs.
    </figcaption>
  </figure>

  <p>
    This workflow mirrors DARPA's <code>TRACTOR</code> program and <code>C2Rust</code> to <code>C2SaferRust</code> pipelines, which lock behavior before refactoring. Our results add a twist: agents now build that Stage 1 transpiler themselves in 13 minutes. For large estates wired with <code>CICS</code>, <code>JCL</code>, and <code>DB2</code>, Stage 0 call-graph slicing keeps each migration step small and safe.
  </p>

  <h3>Closing the Verification Loop Without Legacy Tests or SMEs</h3>
  <p>
    When legacy tests and subject-matter experts are scarce, teams still need to trace every diff to one COBOL rule. Our differential harness checks nine claim fields and seven line fields per record, isolating any failure to one pricing section. Because Stage 1 keeps original COBOL paragraph names as Java methods like <code>p20000ProcessMainNew</code> and <code>p20100Init</code>, engineers can trace state side by side against Stage 2.
  </p>
  <p>
    Every mismatch falls into one of three buckets:
  </p>
  <ul>
    <li><strong>Java conversion defects:</strong> Fix bugs in Stage 2 and re-run the differential check until every field matches to <code>$0.00</code>.</li>
    <li><strong>COBOL compiler precision flags:</strong> Audit baseline compiler flags, such as GnuCOBOL <code>-farithmetic-osvs</code>, whenever intermediate math drifts.</li>
    <li><strong>Platform and runtime ambiguities:</strong> Route differences like <code>z/OS EBCDIC</code> versus <code>POSIX/JVM ASCII</code> sorting on <code>'14A'</code> through <code>'149'</code> to a domain owner for written sign-off and a permanent unit test.</li>
  </ul>
  <p>
    We evaluated Stage 1 (<code>GPT-6.1 Sol</code>) and Stage 2 (<code>Gemini 4 Neon</code>) separately against compiled GnuCOBOL rather than in one automated chain.
  </p>

  <div class="table-scroll">
    <table>
      <thead>
        <tr>
          <th>Technique</th>
          <th>Representative Model</th>
          <th class="num">Exact Match</th>
          <th class="num">Blind Score</th>
          <th class="num">PMD-CPD</th>
          <th class="num">Relative Cost</th>
          <th>Best Role</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Single-Shot</strong></td>
          <td>Gemini 4 Argon (1/6 passed)</td>
          <td class="num">60/60</td>
          <td class="num"><span class="hair-cell"><span>5.67</span><span class="hair-track"><span class="hair-fill slate" style="width:56.7%"></span></span></span></td>
          <td class="num"><span class="hair-cell"><span>4.5%</span><span class="hair-track"><span class="hair-fill slate" style="width:4.5%"></span></span></span></td>
          <td class="num">Low</td>
          <td>Small programs (&lt;7K LOC) only.</td>
        </tr>
        <tr>
          <td><strong>Custom Transpiler</strong></td>
          <td>GPT-6.1 Sol (<code>port.py</code>)</td>
          <td class="num">60/60</td>
          <td class="num"><span class="hair-cell"><span>5.00</span><span class="hair-track"><span class="hair-fill slate" style="width:50.0%"></span></span></span></td>
          <td class="num"><span class="hair-cell"><span>73.7%</span><span class="hair-track"><span class="hair-fill red" style="width:73.7%"></span></span></span></td>
          <td class="num"><strong>Lowest</strong></td>
          <td>Stage 1 fallback proxy synthesis.</td>
        </tr>
        <tr>
          <td><strong>Parameterized Engine</strong></td>
          <td>Opus 5.5 / Argon</td>
          <td class="num">60/60</td>
          <td class="num"><span class="hair-cell"><span>6.33&ndash;6.67</span><span class="hair-track"><span class="hair-fill slate" style="width:66.7%"></span></span></span></td>
          <td class="num"><span class="hair-cell"><span>4.0&ndash;35.7%</span><span class="hair-track"><span class="hair-fill red" style="width:35.7%"></span></span></span></td>
          <td class="num">Moderate&ndash;Highest</td>
          <td>Middle ground; leaves big engine classes.</td>
        </tr>
        <tr>
          <td><strong>Modular Refactor</strong></td>
          <td>Gemini 4 Neon</td>
          <td class="num">60/60</td>
          <td class="num"><span class="hair-cell"><strong>9.00</strong><span class="hair-track"><span class="hair-fill teal" style="width:90.0%"></span></span></span></td>
          <td class="num"><span class="hair-cell"><strong>3.3%</strong><span class="hair-track"><span class="hair-fill teal" style="width:3.3%"></span></span></span></td>
          <td class="num">Moderate</td>
          <td>Stage 2 maintainable production Java.</td>
        </tr>
        <tr>
          <td><strong>Multi-Stage Hybrid</strong></td>
          <td>Sol &rarr; Neon (anchored baseline)</td>
          <td class="num"><strong>100% locked</strong></td>
          <td class="num"><span class="hair-cell"><strong>9.00</strong><span class="hair-track"><span class="hair-fill teal" style="width:90.0%"></span></span></span></td>
          <td class="num"><span class="hair-cell"><strong>&lt;4%</strong><span class="hair-track"><span class="hair-fill teal" style="width:3.3%"></span></span></span></td>
          <td class="num"><strong>Moderate</strong></td>
          <td>Recommended production workflow (see <a href="#q3">Section 3</a>).</td>
        </tr>
      </tbody>
    </table>
  </div>

  <p>
    <strong>Verification factory vs. generic coding agents:</strong> Generic coding agents optimize for compiling code and passing a few happy-path checks. A migration factory enforces repeatable offline gates inside your own environment. Those gates check field-level exact-cent diffs, <code>+10%</code> external rate overrides, duplication and coverage ceilings, and human sign-off on runtime ambiguities.
  </p>

  <!-- ================= TRAPS ================= -->
  <h2 id="traps">Four Mainframe Traps That Require Human Sign-Off</h2>
  <p>
    Automated tests cannot decide whether your new Java should keep mainframe quirks or match Linux behavior. Before you trust any migration pipeline, watch out for four traps we hit directly:
  </p>
  <ol>
    <li><strong>Open-source COBOL compilers can quietly corrupt your test baseline.</strong> GnuCOBOL truncates math at 18 digits under its IBM flag, zeroing all 63 <code>OPPS</code> claims. Add <code>-fno-arithmetic-osvs</code> and audit compiler math flags before trusting any test outputs.</li>
    <li><strong>Mainframes and Linux sort letters and digits in opposite orders.</strong> A billing rule covering <code>'14A'</code> through <code>'149'</code> caused our only mismatch across 119 unseen claims. <code>Neon</code> and <code>Argon</code> kept mainframe intent while four models matched Linux, proving domain owners must choose.</li>
    <li><strong>COBOL record moves can silently shift decimal places.</strong> Copying raw text directly into a numeric field turned a <code>$203</code> deductible into <code>$300</code>. Always wrap incoming text slices in fixed-width record structures before numeric moves.</li>
    <li><strong>AI agents will hunt for blocked compilers during evaluations.</strong> <code>Claude Opus 5.5</code> searched disk folders for COBOL tools and tried to download GnuCOBOL from the web. Lock evaluation containers offline with strict root permissions so tests measure real code conversion.</li>
  </ol>

  <h2>Bottom Line</h2>
  <p>
    AI agents now make exact COBOL translation cheap enough that token bills no longer block modernization. To ship Java your team can own next year, run a two-stage workflow and verify rate overrides. Watch for bloated tokenizers, and keep your own architects on final sign-off.
  </p>

  <h3>Study Limits</h3>
  <p>
    We ran each model once per program across the full benchmark. An earlier 45-minute timeout stopped <code>Gemini 4 Carbon</code> right after it deleted its test file.
  </p>
  <p>
    <strong>Public reference code disclosure:</strong> CMS began publishing Java reference source JARs on CMS.gov in Q1 2021, so models carry prior familiarity with Medicare <code>OPPS</code>. Three forensic checks confirm models still translated <code>OPPSCAL.cob</code> directly. First, <code>Sol</code> and <code>Sonnet 5.5</code> wrote Python COBOL parsers (<code>port.py</code>, <code>cobparse.py</code>) generating 1,024 paragraph methods. Second, all seven passing builds formatted our custom <code>72 + 46&times;N</code> fixed-width output layout and kept COBOL <code>WORKING-STORAGE</code> structure. Third, three of seven builds (<code>Neon</code>, <code>Opus 5.5</code>, and single-shot <code>Argon</code>) read raw copybooks from disk at runtime by default to pass all 60 unseen <code>+10%</code> rate claims, where 50 of 60 outputs changed.
  </p>
  <p>
    <strong>Scope boundary:</strong> This study tested standalone batch COBOL programs up to 41,918 lines, not multi-million-line estates wired across <code>CICS</code>, <code>JCL</code>, <code>DB2</code>, SQL stored procedures, and <code>.NET</code> services. Mixed enterprise estates also require Stage 0 call-graph slicing, stored-procedure extraction, and cross-service integration tests. You can inspect all 24 run logs, blind reviews, and Docker scripts in the <a href="appendix.html">Appendix</a>.
  </p>

  <footer>
    <span>November 2026 &middot; 6 models across Google, Anthropic, and OpenAI &middot; 50,245 LOC CMS Medicare COBOL &middot; $66.95 for published runs and judging &middot; <a href="appendix.html">Data Appendix</a></span>
  </footer>
</article>

<script id="legacybench-data" type="application/json">__EMBED_JSON__</script>
<script>
(function() {
  const DATA = JSON.parse(document.getElementById("legacybench-data").textContent);
  const tip = document.getElementById("svg-tip");

  function showTip(evt, html) {
    tip.innerHTML = html;
    tip.classList.add("show");
    moveTip(evt);
  }
  function moveTip(evt) {
    const pad = 14;
    let x = evt.clientX + pad, y = evt.clientY + pad;
    if (x + 280 > window.innerWidth) x = evt.clientX - 280 - pad;
    if (y + 130 > window.innerHeight) y = evt.clientY - 120;
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }
  function hideTip() { tip.classList.remove("show"); }

  function svgEl(tag, attrs, text) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
    if (text !== undefined) el.textContent = text;
    return el;
  }

  function findCell(model, cond, pricer) {
    return DATA.cells.find(c => c.model === model && c.condition === cond && c.pricer === pricer);
  }
  function fmtTime(s) {
    const m = Math.floor(s / 60), sec = Math.round(s % 60);
    return `${m}m ${String(sec).padStart(2, "0")}s`;
  }

  const LAB_COLOR = { Google: "#2563eb", OpenAI: "#059669", Anthropic: "#d97706" };

  // ==================== FIGURE 1: 6-ROW SMALL-MULTIPLES LOG-LOC TRAJECTORY ====================
  (function renderFig1() {
    const models = [
      { id: "google/gemini-4-argon", name: "Gemini 4 Argon", cap: "1M out cap" },
      { id: "google/gemini-4-neon", name: "Gemini 4 Neon", cap: "64K out cap" },
      { id: "openai/gpt-6.1-sol", name: "GPT-6.1 Sol", cap: "128K out cap" },
      { id: "anthropic/claude-sonnet-5-5", name: "Claude Sonnet 5.5", cap: "128K out cap" },
      { id: "anthropic/claude-opus-5-5", name: "Claude Opus 5.5", cap: "128K out cap" },
      { id: "google/gemini-4-carbon", name: "Gemini 4 Carbon", cap: "32K out cap" }
    ];
    const fqhcLoc = DATA.pricers.fqhc.cobol_main_loc;
    const hospLoc = DATA.pricers.hospice.cobol_main_loc;
    const oppsLoc = DATA.pricers.opps.cobol_main_loc;
    const sizeJump = (oppsLoc / fqhcLoc).toFixed(1);

    const W = 940, leftW = 176, ssX0 = 198, ssX1 = 568, divX = 620, agX = 682;
    const xFuzz = 824, xTime = 928;
    const topH = 54, rowH = 60, botH = 34;
    const H = topH + models.length * rowH + botH;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    const logMin = Math.log10(fqhcLoc), logMax = Math.log10(oppsLoc);
    const sxLoc = loc => ssX0 + ((Math.log10(loc) - logMin) / (logMax - logMin)) * (ssX1 - ssX0);
    const xFqhc = sxLoc(fqhcLoc), xHosp = sxLoc(hospLoc), xOpps = sxLoc(oppsLoc);

    // Top section headers
    svg.appendChild(svgEl("text", {
      x: (ssX0 + ssX1) / 2, y: 14, "text-anchor": "middle",
      "font-size": 11.2, "font-weight": 600, fill: "#363c45"
    }, `Single-Shot Log-LOC Trajectory (${sizeJump}× size jump)`));
    svg.appendChild(svgEl("text", {
      x: agX, y: 14, "text-anchor": "middle",
      "font-size": 11.2, "font-weight": 600, fill: "#0f766e"
    }, "Agentic"));
    svg.appendChild(svgEl("text", {
      x: agX, y: 28, "text-anchor": "middle",
      "font-size": 10.2, fill: "#68707c"
    }, "No Compiler"));

    // Right tabular summary headers (accuracy & speed only; costs live in Section 3)
    svg.appendChild(svgEl("text", { x: (xFuzz + xTime) / 2 - 22, y: 14, "text-anchor": "middle", "font-size": 11.2, "font-weight": 600, fill: "#363c45" }, "OPPS Agentic Summary"));
    svg.appendChild(svgEl("text", { x: xFuzz, y: 31, "text-anchor": "end", "font-size": 10.5, "font-family": "ui-monospace, monospace", fill: "#68707c" }, "Unseen"));
    svg.appendChild(svgEl("text", { x: xTime, y: 31, "text-anchor": "end", "font-size": 10.5, "font-family": "ui-monospace, monospace", fill: "#68707c" }, "Time"));

    // Log-LOC tick labels & vertical gridlines
    const ticks = [
      { x: xFqhc, lbl: "1.8K", sub: "FQHC" },
      { x: xHosp, lbl: "6.6K", sub: "Hospice" },
      { x: xOpps, lbl: "41.9K", sub: "OPPS" },
      { x: agX, lbl: "41.9K", sub: "OPPS" }
    ];
    ticks.forEach((t, ti) => {
      svg.appendChild(svgEl("line", {
        x1: t.x, y1: topH - 6, x2: t.x, y2: topH + models.length * rowH - 8,
        stroke: "#eef0f3", "stroke-width": 1
      }));
      svg.appendChild(svgEl("text", {
        x: t.x, y: 31, "text-anchor": "middle",
        "font-size": 10.8, "font-weight": 600, "font-family": "ui-monospace, monospace", fill: "#14171c"
      }, t.lbl));
      if (ti < 3) {
        svg.appendChild(svgEl("text", {
          x: t.x, y: 43, "text-anchor": "middle",
          "font-size": 10, fill: "#68707c"
        }, t.sub));
      }
    });

    // Dashed mode divider
    svg.appendChild(svgEl("line", {
      x1: divX, y1: 6, x2: divX, y2: topH + models.length * rowH - 6,
      stroke: "#94a3b8", "stroke-dasharray": "4,3", "stroke-width": 1.2
    }));

    function failureNote(mId, cell) {
      if (cell.buckets.penny_exact === 60) return `60/60 · ${(cell.wall_clock_s / 60).toFixed(1)}m · 1M out cap`;
      if (mId.includes("anthropic")) return "1M ctx overflow";
      if (mId.includes("neon")) return `64K cap · ${(100 * cell.reasoning_tokens / cell.output_tokens).toFixed(1)}% think`;
      if (mId.includes("carbon")) return `32K cap · ${(100 * cell.reasoning_tokens / cell.output_tokens).toFixed(2)}% think`;
      return "offline pom + blood-split";
    }

    models.forEach((m, ri) => {
      const yTop = topH + ri * rowH;
      const py100 = yTop + 12, py0 = yTop + 36;
      const py = acc => py0 - acc * (py0 - py100);
      const fam = DATA.models[m.id].family;
      const col = LAB_COLOR[fam];

      if (ri > 0) {
        svg.appendChild(svgEl("line", { x1: 0, y1: yTop - 2, x2: W, y2: yTop - 2, stroke: "#f1f5f9", "stroke-width": 1 }));
      }

      // Row model label
      svg.appendChild(svgEl("text", {
        x: leftW - 14, y: yTop + 21, "text-anchor": "end",
        "font-size": 12.6, "font-weight": 600, fill: "#14171c"
      }, m.name));
      svg.appendChild(svgEl("text", {
        x: leftW - 14, y: yTop + 35, "text-anchor": "end",
        "font-size": 10.3, "font-family": "ui-monospace, monospace", fill: "#68707c"
      }, `${fam} · ${m.cap}`));

      // Faint 0% / 100% rails
      svg.appendChild(svgEl("line", { x1: ssX0, y1: py100, x2: agX, y2: py100, stroke: "#f1f5f9", "stroke-width": 1 }));
      svg.appendChild(svgEl("line", { x1: ssX0, y1: py0, x2: agX, y2: py0, stroke: "#e4e7ec", "stroke-width": 1 }));
      if (ri === 0) {
        svg.appendChild(svgEl("text", { x: ssX0 - 6, y: py100 + 3, "text-anchor": "end", "font-size": 9, "font-family": "ui-monospace, monospace", fill: "#94a3b8" }, "100%"));
        svg.appendChild(svgEl("text", { x: ssX0 - 6, y: py0 + 3, "text-anchor": "end", "font-size": 9, "font-family": "ui-monospace, monospace", fill: "#94a3b8" }, "0%"));
      }

      const cFqhc = findCell(m.id, "single_shot", "fqhc");
      const cHosp = findCell(m.id, "single_shot", "hospice");
      const cOpps = findCell(m.id, "single_shot", "opps");
      const cAg = findCell(m.id, "agentic_no_oracle", "opps");

      const pts = [
        { x: xFqhc, y: py(cFqhc.buckets.penny_exact / 60), cell: cFqhc, tag: "FQHC (1.8K, Single-Shot)" },
        { x: xHosp, y: py(cHosp.buckets.penny_exact / 60), cell: cHosp, tag: "Hospice (6.6K, Single-Shot)" },
        { x: xOpps, y: py(cOpps.buckets.penny_exact / 60), cell: cOpps, tag: "OPPS (41.9K, Single-Shot)" },
        { x: agX, y: py(cAg.buckets.penny_exact / 60), cell: cAg, tag: "OPPS (41.9K, Agentic No-Compiler)" }
      ];

      // Single-shot trajectory line
      svg.appendChild(svgEl("polyline", {
        points: pts.slice(0, 3).map(p => `${p.x},${p.y}`).join(" "),
        fill: "none", stroke: col, "stroke-width": 2
      }));
      // Recovery slope across mode divider
      const recovered = cOpps.buckets.penny_exact === 0 && cAg.buckets.penny_exact === 60;
      svg.appendChild(svgEl("line", {
        x1: pts[2].x, y1: pts[2].y, x2: pts[3].x, y2: pts[3].y,
        stroke: col, "stroke-width": 2,
        "stroke-dasharray": recovered ? "4,2.5" : "none"
      }));

      // Inline failure note at 41.9K trough (or 1-shot survivor callout for Argon)
      const note = failureNote(m.id, cOpps);
      if (cOpps.buckets.penny_exact === 0) {
        svg.appendChild(svgEl("text", {
          x: divX - 10, y: py0 + 14, "text-anchor": "end",
          "font-size": 10.2, "font-family": "ui-monospace, monospace", fill: "#68707c"
        }, note));
      } else {
        svg.appendChild(svgEl("text", {
          x: xOpps - 8, y: py100 + 17, "text-anchor": "end",
          "font-size": 10.2, "font-family": "ui-monospace, monospace", fill: "#68707c"
        }, note));
      }

      // Opus 59/60 FQHC note
      if (cFqhc.buckets.penny_exact === 59) {
        svg.appendChild(svgEl("text", {
          x: xFqhc + 7, y: pts[0].y + 13,
          "font-size": 9.8, "font-family": "ui-monospace, monospace", fill: "#68707c"
        }, "59/60"));
      }

      // Draw nodes + interactive hit areas
      pts.forEach(p => {
        const pe = p.cell.buckets.penny_exact;
        const g = svgEl("g", { class: "seg-hover" });
        if (pe === 0) {
          g.appendChild(svgEl("circle", { cx: p.x, cy: p.y, r: 4.3, fill: "#ffffff", stroke: "#c8372d", "stroke-width": 1.8 }));
        } else {
          g.appendChild(svgEl("circle", { cx: p.x, cy: p.y, r: 4.3, fill: col, stroke: "#ffffff", "stroke-width": 1.3 }));
        }
        g.appendChild(svgEl("circle", { cx: p.x, cy: p.y, r: 12, fill: "transparent" }));

        g.addEventListener("mouseenter", e => {
          const fuzz = p.cell.fuzz ? `<br/>Unseen fuzz: ${p.cell.fuzz.matched}/${p.cell.fuzz.total}` : "";
          const noteLine = pe === 0 ? `<br/>Cause: ${failureNote(m.id, p.cell)}` : (pe === 59 ? "<br/>Missed Claim #51 (line RC 08 vs 00)" : "");
          showTip(e, `<strong>${m.name}</strong> &mdash; ${p.tag}<br/>Hidden exact match: <strong>${pe}/60</strong> (${(pe / 60 * 100).toFixed(1)}%)${noteLine}${fuzz}<br/><span class="t-mono">Cost: $${p.cell.cost_usd.toFixed(2)} ($${p.cell.cost_per_kloc_usd.toFixed(3)}/KLOC) · ${fmtTime(p.cell.wall_clock_s)}</span>`);
        });
        g.addEventListener("mousemove", moveTip);
        g.addEventListener("mouseleave", hideTip);
        svg.appendChild(g);
      });

      // Right tabular summary (Agentic OPPS: unseen accuracy & wall time only)
      const agFuzz = `${cAg.fuzz.matched}/${cAg.fuzz.total}`;
      const agTime = `${(cAg.wall_clock_s / 60).toFixed(1)}m`;
      svg.appendChild(svgEl("text", { x: xFuzz, y: yTop + 28, "text-anchor": "end", "font-size": 11.5, "font-weight": 600, "font-family": "ui-monospace, monospace", fill: "#14171c" }, agFuzz));
      svg.appendChild(svgEl("text", { x: xTime, y: yTop + 28, "text-anchor": "end", "font-size": 11.5, "font-family": "ui-monospace, monospace", fill: "#68707c" }, agTime));
    });

    // Bottom minimal legend
    const ly = topH + models.length * rowH + 20;
    const legs = [
      { type: "dot", col: LAB_COLOR.Google, txt: "Google" },
      { type: "dot", col: LAB_COLOR.OpenAI, txt: "OpenAI" },
      { type: "dot", col: LAB_COLOR.Anthropic, txt: "Anthropic" },
      { type: "fail", col: "#c8372d", txt: "0% single-shot failure" },
      { type: "dash", col: "#475569", txt: "Agentic recovery slope (no compiler)" }
    ];
    let lx = ssX0;
    legs.forEach(it => {
      if (it.type === "dot") svg.appendChild(svgEl("circle", { cx: lx + 4, cy: ly - 4, r: 4, fill: it.col }));
      else if (it.type === "fail") svg.appendChild(svgEl("circle", { cx: lx + 4, cy: ly - 4, r: 4, fill: "#ffffff", stroke: it.col, "stroke-width": 1.8 }));
      else svg.appendChild(svgEl("line", { x1: lx, y1: ly - 4, x2: lx + 16, y2: ly - 4, stroke: it.col, "stroke-width": 2, "stroke-dasharray": "4,2.5" }));
      const off = it.type === "dash" ? 21 : 12;
      svg.appendChild(svgEl("text", { x: lx + off, y: ly, "font-size": 11, fill: "#363c45" }, it.txt));
      lx += off + it.txt.length * 6.3 + 18;
    });

    document.getElementById("chart-q1").appendChild(svg);
  })();

  // ==================== FIGURE 2: THREE-LANE HARVEY-BALL + INVARIANTS + CONCENTRIC CLEVELAND ====================
  (function renderFig2() {
    const ranked = DATA.blind_panel.ranked_consensus;
    const rawEvals = DATA.blind_panel.raw_evaluations_summary;
    const crits = [
      { k: "domain_abstraction", lbl: "Domain" },
      { k: "rate_decoupling", lbl: "Rates" },
      { k: "numeric_fidelity", lbl: "Math*", dim: true },
      { k: "control_flow_clarity", lbl: "Flow" },
      { k: "test_and_invariant_quality", lbl: "Tests" }
    ];

    // Dynamically count exact 3-lab criterion ties out of 35 cells
    let exactTies = 0;
    ranked.forEach(r => {
      const evs = rawEvals.filter(e => e.submission_id === r.submission_id);
      crits.forEach(c => {
        const sc = evs.map(e => e.scores[c.k]);
        if (sc.length === 3 && sc[0] === sc[1] && sc[1] === sc[2]) exactTies += 1;
      });
    });

    const W = 940, leftW = 166;
    const lane1X = 174, colW = 36;
    const rateX = 374, covX = 456, covW = 78;
    const dotX0 = 612, dotW = 210, callX = 834;
    const topH = 54, rowH = 44, botH = 66;
    const H = topH + ranked.length * rowH + botH;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // Top lane headers
    svg.appendChild(svgEl("text", { x: lane1X + (crits.length * colW) / 2, y: 15, "text-anchor": "middle", "font-size": 11.2, "font-weight": 600, fill: "#363c45" }, "Blind Rubric (0–2 Mean)"));
    svg.appendChild(svgEl("text", { x: (rateX + covX + covW + 46) / 2, y: 15, "text-anchor": "middle", "font-size": 11.2, "font-weight": 600, fill: "#363c45" }, "Verifiable Invariants"));
    svg.appendChild(svgEl("text", { x: dotX0, y: 15, "font-size": 11.2, "font-weight": 600, fill: "#363c45" }, "3-Lab Blind Score (0–10)"));
    svg.appendChild(svgEl("text", {
      x: W - 4, y: 15, "text-anchor": "end",
      "font-size": 10.8, "font-weight": 600, "font-family": "ui-monospace, monospace", fill: "#0f766e"
    }, `Krippendorff's α = ${DATA.blind_panel.krippendorff_alpha_total.toFixed(3)} · ${exactTies}/${ranked.length * crits.length} exact ties`));

    // Sub-column headers
    crits.forEach((c, ci) => {
      svg.appendChild(svgEl("text", {
        x: lane1X + ci * colW + colW / 2, y: 36, "text-anchor": "middle",
        "font-size": 10.5, "font-weight": 600, fill: c.dim ? "#94a3b8" : "#363c45"
      }, c.lbl));
    });
    svg.appendChild(svgEl("text", { x: rateX + 32, y: 36, "text-anchor": "middle", "font-size": 10.5, "font-weight": 600, fill: "#363c45" }, "+10% Rates"));
    svg.appendChild(svgEl("text", { x: covX + covW / 2 + 16, y: 36, "text-anchor": "middle", "font-size": 10.5, "font-weight": 600, fill: "#363c45" }, "JaCoCo Ln / Br"));

    // Lane dividers
    svg.appendChild(svgEl("line", { x1: 362, y1: 22, x2: 362, y2: topH + ranked.length * rowH, stroke: "#e4e7ec", "stroke-width": 1 }));
    svg.appendChild(svgEl("line", { x1: 598, y1: 22, x2: 598, y2: topH + ranked.length * rowH, stroke: "#e4e7ec", "stroke-width": 1 }));

    // Cleveland 0..10 gridlines
    for (let v = 0; v <= 10; v += 2) {
      const gx = dotX0 + (v / 10) * dotW;
      svg.appendChild(svgEl("line", { x1: gx, y1: topH - 6, x2: gx, y2: topH + ranked.length * rowH, stroke: "#eef0f3", "stroke-width": 1 }));
      svg.appendChild(svgEl("text", {
        x: gx, y: topH + ranked.length * rowH + 15, "text-anchor": "middle",
        "font-size": 10.5, "font-family": "ui-monospace, monospace", fill: "#68707c"
      }, String(v)));
    }
    // JaCoCo 0 / 50 / 100 axis ticks
    [0, 50, 100].forEach(pct => {
      const gx = covX + (pct / 100) * covW;
      svg.appendChild(svgEl("text", {
        x: gx, y: topH + ranked.length * rowH + 15, "text-anchor": "middle",
        "font-size": 9.8, "font-family": "ui-monospace, monospace", fill: "#94a3b8"
      }, `${pct}%`));
    });

    function drawHarveyBall(parent, cx, cy, r, val, dimmed) {
      const g = svgEl("g", dimmed ? { opacity: 0.30 } : {});
      const frac = Math.max(0, Math.min(1, val / 2));
      const strokeCol = frac >= 0.99 ? (dimmed ? "#68707c" : "#0f766e") : (frac > 0.01 ? "#363c45" : "#94a3b8");
      g.appendChild(svgEl("circle", { cx, cy, r, fill: "#ffffff", stroke: strokeCol, "stroke-width": 1.4 }));
      if (frac >= 0.99) {
        g.appendChild(svgEl("circle", { cx, cy, r, fill: dimmed ? "#68707c" : "#0f766e" }));
      } else if (frac > 0.01) {
        const ang = frac * Math.PI * 2;
        const x1 = cx + r * Math.sin(ang);
        const y1 = cy - r * Math.cos(ang);
        const largeArc = ang > Math.PI ? 1 : 0;
        g.appendChild(svgEl("path", {
          d: `M ${cx} ${cy} L ${cx} ${cy - r} A ${r} ${r} 0 ${largeArc} 1 ${x1.toFixed(2)} ${y1.toFixed(2)} Z`,
          fill: "#363c45"
        }));
      }
      parent.appendChild(g);
    }

    ranked.forEach((r, ri) => {
      const y = topH + ri * rowH;
      const cy = y + 21;
      const mShort = DATA.models[r.model].short;
      const condTag = r.condition === "single_shot" ? "1-Shot" : "Agentic";
      const om = r.objective_metrics;

      const rowG = svgEl("g", { class: "seg-hover" });
      rowG.appendChild(svgEl("rect", { x: 0, y, width: W, height: rowH, fill: "transparent" }));
      if (ri > 0) {
        rowG.appendChild(svgEl("line", { x1: 0, y1: y, x2: W, y2: y, stroke: "#f1f5f9", "stroke-width": 1 }));
      }

      rowG.appendChild(svgEl("text", {
        x: leftW - 10, y: y + 18, "text-anchor": "end",
        "font-size": 12.4, "font-weight": 600, fill: "#14171c"
      }, mShort));
      rowG.appendChild(svgEl("text", {
        x: leftW - 10, y: y + 32, "text-anchor": "end",
        "font-size": 10.3, "font-family": "ui-monospace, monospace", fill: "#68707c"
      }, `${condTag} · ${r.submission_id}`));

      // Lane 1: Harvey balls
      crits.forEach((c, ci) => {
        const val = r.per_criterion_mean[c.k];
        drawHarveyBall(rowG, lane1X + ci * colW + colW / 2, cy, 7.2, val, !!c.dim);
      });

      // Lane 2a: +10% OPPSAPCS rate override invariant
      const ratePass = om.rate_test_a === 60;
      if (ratePass) {
        rowG.appendChild(svgEl("circle", { cx: rateX + 8, cy, r: 4.2, fill: "#0f766e" }));
        rowG.appendChild(svgEl("text", { x: rateX + 18, y: cy + 4, "font-size": 11, "font-family": "ui-monospace, monospace", "font-weight": 600, fill: "#14171c" }, `${om.rate_test_a}/60`));
      } else {
        rowG.appendChild(svgEl("circle", { cx: rateX + 8, cy, r: 4.2, fill: "#ffffff", stroke: "#c8372d", "stroke-width": 1.6 }));
        rowG.appendChild(svgEl("text", { x: rateX + 18, y: cy + 4, "font-size": 11, "font-family": "ui-monospace, monospace", fill: "#c8372d" }, `${om.rate_test_a}/60`));
      }

      // Lane 2b: JaCoCo nested line/branch bullet
      rowG.appendChild(svgEl("rect", { x: covX, y: cy - 5, width: covW, height: 10, fill: "#eef0f3" }));
      if (om.jacoco_line_pct > 0) {
        rowG.appendChild(svgEl("rect", { x: covX, y: cy - 5, width: (om.jacoco_line_pct / 100) * covW, height: 10, fill: "#94a3b8" }));
      }
      if (om.jacoco_branch_pct > 0) {
        rowG.appendChild(svgEl("rect", { x: covX, y: cy - 2, width: (om.jacoco_branch_pct / 100) * covW, height: 4, fill: "#14171c" }));
      }
      const covTxt = om.surefire_tests === 0 ? "0%" : `${Math.round(om.jacoco_line_pct)}/${Math.round(om.jacoco_branch_pct)}%`;
      rowG.appendChild(svgEl("text", {
        x: covX + covW + 7, y: cy + 4,
        "font-size": 10.5, "font-family": "ui-monospace, monospace", fill: om.surefire_tests === 0 ? "#94a3b8" : "#363c45"
      }, covTxt));

      // Lane 3: Clean Cleveland track + concentric zero-drift judge markers
      const js = r.judge_scores;
      const vals = [js.anthropic_opus, js.openai_sol, js.google_neon];
      const minX = dotX0 + (Math.min(...vals) / 10) * dotW;
      const maxX = dotX0 + (Math.max(...vals) / 10) * dotW;
      rowG.appendChild(svgEl("line", { x1: dotX0, y1: cy, x2: dotX0 + dotW, y2: cy, stroke: "#e4e7ec", "stroke-width": 1 }));
      if (maxX > minX) {
        rowG.appendChild(svgEl("line", { x1: minX, y1: cy, x2: maxX, y2: cy, stroke: "#14171c", "stroke-width": 2.4 }));
      }

      const ox = dotX0 + (js.anthropic_opus / 10) * dotW;
      const nx = dotX0 + (js.google_neon / 10) * dotW;
      const sx = dotX0 + (js.openai_sol / 10) * dotW;

      // Back: hollow amber circle (Opus); Middle: hollow cobalt diamond (Neon); Front: solid emerald dot (Sol)
      rowG.appendChild(svgEl("circle", { cx: ox, cy, r: 6.5, fill: "none", stroke: LAB_COLOR.Anthropic, "stroke-width": 1.8 }));
      rowG.appendChild(svgEl("polygon", {
        points: `${nx},${cy - 5.2} ${nx + 5.2},${cy} ${nx},${cy + 5.2} ${nx - 5.2},${cy}`,
        fill: "none", stroke: LAB_COLOR.Google, "stroke-width": 1.6
      }));
      rowG.appendChild(svgEl("circle", { cx: sx, cy, r: 2.6, fill: LAB_COLOR.OpenAI }));

      // Right callout
      const meanTxt = svgEl("text", { x: callX, y: cy + 4, "font-size": 11.5, "font-weight": 700, "font-family": "ui-monospace, monospace", fill: "#14171c" }, r.consensus_mean.toFixed(2));
      rowG.appendChild(meanTxt);
      rowG.appendChild(svgEl("text", {
        x: callX + 36, y: cy + 4,
        "font-size": 10.6, "font-family": "ui-monospace, monospace", fill: "#68707c"
      }, `· ${js.anthropic_opus}/${js.openai_sol}/${js.google_neon}`));

      rowG.addEventListener("mouseenter", e => {
        const rateNote = ratePass ? "60/60 (reads external rate files)" : "10/60 by default (prices from bundled rates)";
        showTip(e, `<strong>${mShort} (${condTag})</strong> · ${r.submission_id}<br/>Judges (Opus/Sol/Neon): <strong>${js.anthropic_opus} / ${js.openai_sol} / ${js.google_neon}</strong> (Mean ${r.consensus_mean.toFixed(2)})<br/><span class="t-mono">Rate override: ${rateNote}<br/>PMD-CPD: ${om.pmd_cpd_duplication_pct.toFixed(1)}% · JaCoCo: ${om.jacoco_line_pct.toFixed(1)}% ln / ${om.jacoco_branch_pct.toFixed(1)}% br (${om.surefire_tests} tests)<br/>Lizard: ${om.lizard_nloc.toLocaleString()} NLOC · mean CCN ${om.lizard_mean_ccn}</span>`);
      });
      rowG.addEventListener("mousemove", moveTip);
      rowG.addEventListener("mouseleave", hideTip);
      svg.appendChild(rowG);
    });

    // Bottom 2-row crisp legend
    const ly1 = topH + ranked.length * rowH + 38;
    const ly2 = ly1 + 20;

    // Row 1: Rubric + Math footnote + Concentric Judges
    drawHarveyBall(svg, 12, ly1 - 4, 5.5, 0, false);
    svg.appendChild(svgEl("text", { x: 22, y: ly1, "font-size": 10.6, fill: "#363c45" }, "0"));
    drawHarveyBall(svg, 42, ly1 - 4, 5.5, 1, false);
    svg.appendChild(svgEl("text", { x: 52, y: ly1, "font-size": 10.6, fill: "#363c45" }, "1"));
    drawHarveyBall(svg, 72, ly1 - 4, 5.5, 2, false);
    svg.appendChild(svgEl("text", { x: 82, y: ly1, "font-size": 10.6, fill: "#363c45" }, "2"));
    svg.appendChild(svgEl("text", { x: 106, y: ly1, "font-size": 10.6, fill: "#68707c" }, "*Math dimmed: All 7 = 2.0 (BigDecimal)"));

    let jx = dotX0;
    svg.appendChild(svgEl("circle", { cx: jx + 6, cy: ly1 - 4, r: 5.8, fill: "none", stroke: LAB_COLOR.Anthropic, "stroke-width": 1.8 }));
    svg.appendChild(svgEl("text", { x: jx + 17, y: ly1, "font-size": 10.6, fill: "#363c45" }, "Opus 5.5"));
    jx += 82;
    svg.appendChild(svgEl("polygon", { points: `${jx + 5},${ly1 - 9} ${jx + 10},${ly1 - 4} ${jx + 5},${ly1 + 1} ${jx},${ly1 - 4}`, fill: "none", stroke: LAB_COLOR.Google, "stroke-width": 1.6 }));
    svg.appendChild(svgEl("text", { x: jx + 16, y: ly1, "font-size": 10.6, fill: "#363c45" }, "Neon"));
    jx += 62;
    svg.appendChild(svgEl("circle", { cx: jx + 4, cy: ly1 - 4, r: 2.8, fill: LAB_COLOR.OpenAI }));
    svg.appendChild(svgEl("text", { x: jx + 12, y: ly1, "font-size": 10.6, fill: "#363c45" }, "Sol (concentric = tie)"));

    // Row 2: Invariant strip legend
    svg.appendChild(svgEl("circle", { cx: 12, cy: ly2 - 4, r: 3.8, fill: "#0f766e" }));
    svg.appendChild(svgEl("text", { x: 22, y: ly2, "font-size": 10.6, fill: "#363c45" }, "60/60 external rate files"));
    svg.appendChild(svgEl("circle", { cx: 170, cy: ly2 - 4, r: 3.8, fill: "#ffffff", stroke: "#c8372d", "stroke-width": 1.6 }));
    svg.appendChild(svgEl("text", { x: 180, y: ly2, "font-size": 10.6, fill: "#363c45" }, "10/60 by default: prices from bundled rates"));
    svg.appendChild(svgEl("rect", { x: 456, y: ly2 - 8, width: 14, height: 8, fill: "#94a3b8" }));
    svg.appendChild(svgEl("text", { x: 475, y: ly2, "font-size": 10.6, fill: "#363c45" }, "JaCoCo Line %"));
    svg.appendChild(svgEl("rect", { x: 566, y: ly2 - 6, width: 14, height: 4, fill: "#14171c" }));
    svg.appendChild(svgEl("text", { x: 585, y: ly2, "font-size": 10.6, fill: "#363c45" }, "JaCoCo Branch %"));

    document.getElementById("chart-q2").appendChild(svg);
  })();

  // ==================== FIGURE 3: 1:1 TRUE-SCALE ARCHITECTURAL FILE BARCODE ====================
  let activeCode = "neon";
  let renderCodeFn = null;

  (function renderAnatomy() {
    const fps = DATA.class_footprints;
    const keyToModel = {
      neon: "google/gemini-4-neon",
      argon: "google/gemini-4-argon",
      opus: "anthropic/claude-opus-5-5",
      sol: "openai/gpt-6.1-sol",
      sonnet: "anthropic/claude-sonnet-5-5"
    };
    const maxLines = 16000;
    const W = 940, leftW = 185, rightW = 175, barW = W - leftW - rightW, rowH = 52, topH = 28;
    const H = topH + fps.length * rowH + 40;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // Top axis ticks
    for (let v = 0; v <= 16000; v += 4000) {
      const gx = leftW + (v / maxLines) * barW;
      svg.appendChild(svgEl("line", { x1: gx, y1: topH, x2: gx, y2: topH + fps.length * rowH - 6, stroke: "#eef0f3", "stroke-width": 1 }));
      svg.appendChild(svgEl("text", {
        x: gx, y: 16, "text-anchor": "middle",
        "font-size": 10.8, "font-family": "ui-monospace, monospace", fill: "#68707c"
      }, v === 0 ? "0" : `${v / 1000}K LOC`));
    }

    const roleColor = {
      module: "#0f766e",
      monolith: "#1e293b",
      year_copy: "#c8372d"
    };

    fps.forEach((fp, ri) => {
      const y = topH + ri * rowH;
      const auditRow = DATA.blind_panel.ranked_consensus.find(
        r => r.model === keyToModel[fp.key] && r.condition === "agentic_no_oracle"
      );
      const cpdPct = auditRow ? auditRow.objective_metrics.pmd_cpd_duplication_pct : 0;

      svg.appendChild(svgEl("text", {
        x: leftW - 12, y: y + 20, "text-anchor": "end",
        "font-size": 12.8, "font-weight": 600, fill: "#14171c"
      }, fp.label));
      svg.appendChild(svgEl("text", {
        x: leftW - 12, y: y + 35, "text-anchor": "end",
        "font-size": 10.8, fill: "#68707c"
      }, fp.strategy));

      let curX = leftW;
      fp.files.forEach(f => {
        // Exact true-scale width advance (zero cumulative distortion)
        const sw = (f.lines / maxLines) * barW;
        const drawW = sw > 1.8 ? sw - 1.0 : Math.max(0.55, sw - 0.3);
        const fill = roleColor[f.role] || roleColor.module;

        const rect = svgEl("rect", {
          x: curX, y: y + 8, width: drawW, height: 28,
          fill, class: "seg-hover"
        });
        rect.addEventListener("mouseenter", e => {
          showTip(e, `<strong>${fp.label}</strong><br/><span class="t-mono">${f.file}</span><br/>${f.lines.toLocaleString()} lines (${(100 * f.lines / fp.total_lines).toFixed(1)}% of repo) · Click to inspect code`);
        });
        rect.addEventListener("mousemove", moveTip);
        rect.addEventListener("mouseleave", hideTip);
        rect.addEventListener("click", () => {
          activeCode = fp.key;
          if (renderCodeFn) renderCodeFn();
        });
        svg.appendChild(rect);

        if (sw > 60) {
          const shortName = f.file.split("/").pop().replace(".java", "");
          svg.appendChild(svgEl("text", {
            x: curX + sw / 2, y: y + 25.5, "text-anchor": "middle",
            "font-size": 9.8, "font-family": "ui-monospace, monospace", fill: "#ffffff", "pointer-events": "none"
          }, shortName.length > 13 ? shortName.slice(0, 11) + "…" : shortName));
        }
        curX += sw;
      });

      // Right-edge readout: lines · files · PMD-CPD %
      svg.appendChild(svgEl("text", {
        x: curX + 9, y: y + 26,
        "font-size": 11.2, "font-family": "ui-monospace, monospace", fill: "#14171c"
      }, `${fp.total_lines.toLocaleString()}L · ${fp.num_files}f · ${cpdPct.toFixed(1)}% CPD`));
    });

    // Strict architecture palette legend
    const ly = topH + fps.length * rowH + 22;
    const leg = [
      { col: "#0f766e", txt: "Cohesive module (<1,500 lines)" },
      { col: "#1e293b", txt: "Monolith engine (>=1,500 lines)" },
      { col: "#c8372d", txt: "Per-year transpiler copy (2014–2021)" }
    ];
    let lx = leftW;
    leg.forEach(it => {
      svg.appendChild(svgEl("rect", { x: lx, y: ly - 9, width: 11, height: 11, fill: it.col }));
      svg.appendChild(svgEl("text", { x: lx + 16, y: ly, "font-size": 11.2, fill: "#363c45" }, it.txt));
      lx += it.txt.length * 6.3 + 32;
    });

    document.getElementById("chart-anatomy").appendChild(svg);
  })();

  // ==================== FIGURE 4: CLEAN TUFTE QUALITY VS. COST SCATTER ====================
  (function renderPareto() {
    const ranked = DATA.blind_panel.ranked_consensus;
    const W = 940, H = 372, ml = 58, mr = 32, mt = 34, mb = 54;
    const pw = W - ml - mr, ph = H - mt - mb;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    const xMin = Math.log10(0.90), xMax = Math.log10(16.0);
    const sx = v => ml + ((Math.log10(v) - xMin) / (xMax - xMin)) * pw;
    const sy = v => mt + ((10.4 - v) / 10.4) * ph;

    // Quiet 1-line inline key at top-right (no box, no border)
    const keyItems = [
      { col: LAB_COLOR.Google, txt: "Google", hollow: false },
      { col: LAB_COLOR.OpenAI, txt: "OpenAI", hollow: false },
      { col: LAB_COLOR.Anthropic, txt: "Anthropic", hollow: false },
      { col: LAB_COLOR.Google, txt: "Single-shot", hollow: true }
    ];
    let kx = W - mr - 336;
    keyItems.forEach(it => {
      svg.appendChild(svgEl("circle", {
        cx: kx + 4, cy: 14, r: 4,
        fill: it.hollow ? "#ffffff" : it.col,
        stroke: it.hollow ? it.col : "none",
        "stroke-width": it.hollow ? 1.8 : 0
      }));
      svg.appendChild(svgEl("text", { x: kx + 12, y: 18, "font-size": 11, fill: "#68707c" }, it.txt));
      kx += 22 + it.txt.length * 6.5 + 14;
    });

    // Faint horizontal gridlines (0..10)
    [0, 2, 4, 6, 8, 10].forEach(yv => {
      const py = sy(yv);
      svg.appendChild(svgEl("line", { x1: ml, y1: py, x2: W - mr, y2: py, stroke: yv === 0 ? "#cbd5e1" : "#eef0f3", "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: ml - 10, y: py + 4, "text-anchor": "end", "font-size": 11, "font-family": "ui-monospace, monospace", fill: "#68707c" }, String(yv)));
    });

    // Single bottom X-axis (log scale, plain dollars)
    [1, 2, 5, 10, 15].forEach(xv => {
      const px = sx(xv);
      svg.appendChild(svgEl("line", { x1: px, y1: mt + ph, x2: px, y2: mt + ph + 5, stroke: "#cbd5e1", "stroke-width": 1 }));
      svg.appendChild(svgEl("text", { x: px, y: mt + ph + 19, "text-anchor": "middle", "font-size": 11, "font-family": "ui-monospace, monospace", fill: "#68707c" }, `$${xv}`));
    });

    svg.appendChild(svgEl("line", { x1: ml, y1: mt + ph, x2: W - mr, y2: mt + ph, stroke: "#cbd5e1" }));
    svg.appendChild(svgEl("line", { x1: ml, y1: mt, x2: ml, y2: mt + ph, stroke: "#cbd5e1" }));
    svg.appendChild(svgEl("text", { x: ml + pw / 2, y: H - 12, "text-anchor": "middle", "font-size": 12, "font-weight": 600, fill: "#14171c" }, "Total API Cost for 41,918-Line OPPS ($)"));
    svg.appendChild(svgEl("text", { x: 16, y: mt + ph / 2, "text-anchor": "middle", "font-size": 12, "font-weight": 600, fill: "#14171c", transform: `rotate(-90 16 ${mt + ph / 2})` }, "Blind Code Quality Score (0–10)"));

    const pts = ranked.map(r => {
      const cell = findCell(r.model, r.condition, "opps");
      const js = Object.values(r.judge_scores);
      return {
        key: `${r.model}|${r.condition}`,
        r, cell,
        cost: cell.cost_usd,
        y: r.consensus_mean,
        ymin: Math.min(...js),
        ymax: Math.max(...js),
        col: LAB_COLOR[cell.family]
      };
    });

    // Quiet dashed line connecting the 4 best-value points (no shading, no text)
    const frontier = [];
    let bestY = -1;
    pts.slice().sort((a, b) => a.cost - b.cost).forEach(p => { if (p.y > bestY) { frontier.push(p); bestY = p.y; } });
    svg.appendChild(svgEl("polyline", {
      points: frontier.map(p => `${sx(p.cost)},${sy(p.y)}`).join(" "),
      fill: "none", stroke: "#94a3b8", "stroke-width": 1.2, "stroke-dasharray": "4,4"
    }));

    const labelCfg = {
      "google/gemini-4-neon|agentic_no_oracle": { dx: 12, dy: 4, anchor: "start", name: "Gemini 4 Neon" },
      "anthropic/claude-opus-5-5|agentic_no_oracle": { dx: -12, dy: 4, anchor: "end", name: "Claude Opus 5.5" },
      "google/gemini-4-argon|agentic_no_oracle": { dx: -10, dy: -10, anchor: "end", name: "Gemini 4 Argon" },
      "google/gemini-4-argon|single_shot": { dx: -10, dy: -10, anchor: "end", name: "Argon (1-shot)" },
      "openai/gpt-6.1-sol|agentic_no_oracle": { dx: 10, dy: 16, anchor: "start", name: "GPT-6.1 Sol" },
      "google/gemini-4-carbon|agentic_no_oracle": { dx: 12, dy: 4, anchor: "start", name: "Gemini 4 Carbon" },
      "anthropic/claude-sonnet-5-5|agentic_no_oracle": { dx: 12, dy: 4, anchor: "start", name: "Claude Sonnet 5.5" }
    };

    pts.forEach(p => {
      const px = sx(p.cost), py = sy(p.y);
      const cfg = labelCfg[p.key];
      const isSingle = p.cell.condition === "single_shot";
      const om = p.r.objective_metrics;

      const g = svgEl("g", { class: "seg-hover" });
      if (isSingle) {
        g.appendChild(svgEl("circle", { cx: px, cy: py, r: 5.5, fill: "#ffffff", stroke: p.col, "stroke-width": 2 }));
      } else {
        g.appendChild(svgEl("circle", { cx: px, cy: py, r: 5.5, fill: p.col, stroke: "#ffffff", "stroke-width": 1.5 }));
      }
      g.appendChild(svgEl("circle", { cx: px, cy: py, r: 13, fill: "transparent" }));

      g.appendChild(svgEl("text", {
        x: px + cfg.dx, y: py + cfg.dy, "text-anchor": cfg.anchor,
        "font-size": 12, "font-weight": p.y >= 8.5 ? 600 : 400, fill: "#14171c"
      }, `${cfg.name} · $${p.cost.toFixed(2)}`));

      g.addEventListener("mouseenter", e => {
        showTip(e, `<strong>${p.cell.model_short}</strong> (${isSingle ? "Single-Shot" : "Agentic"})<br/>Cost: <strong>$${p.cost.toFixed(2)}</strong> ($${p.cell.cost_per_kloc_usd.toFixed(3)}/KLOC) · ${fmtTime(p.cell.wall_clock_s)}<br/>Blind Score: <strong>${p.y.toFixed(2)}/10</strong> (range ${p.ymin}–${p.ymax})<br/><span class="t-mono">PMD-CPD: ${om.pmd_cpd_duplication_pct.toFixed(1)}% · JaCoCo: ${om.jacoco_line_pct.toFixed(1)}% line</span>`);
      });
      g.addEventListener("mousemove", moveTip);
      g.addEventListener("mouseleave", hideTip);
      svg.appendChild(g);
    });

    document.getElementById("chart-pareto").appendChild(svg);
  })();

  // ==================== FIGURE 5: COUPLED 1M CONTEXT VESSEL + TOKENIZER SLOPEGRAPH ====================
  (function renderTokenizer() {
    const tt = DATA.tokenizer_tax;
    const cob = tt.opps_cobol_41918_loc;
    const jav = tt.sub_a_java_1mb;
    const oppsLoc = DATA.pricers.opps.cobol_main_loc;

    // Dynamically bind single-shot OPPS prompt + output tokens from DATA.cells (zero hardcoding)
    const cSol = findCell("openai/gpt-6.1-sol", "single_shot", "opps");
    const cArgon = findCell("google/gemini-4-argon", "single_shot", "opps");
    const cOpus = findCell("anthropic/claude-opus-5-5", "single_shot", "opps");

    const baseCobTok = cSol.total_prompt_tokens;
    const baseJavTok = jav["OpenAI (GPT-6.1 Sol)"].tokens;

    const labs = [
      {
        fam: "OpenAI", lbl: "OpenAI", model: "GPT-6.1 Sol", col: LAB_COLOR.OpenAI,
        inp: cSol.total_prompt_tokens, out: cSol.output_tokens,
        cobRatio: cSol.total_prompt_tokens / baseCobTok,
        cobTokPerLoc: cob["OpenAI (GPT-6.1 Sol)"].tok_per_loc,
        javTokens: jav["OpenAI (GPT-6.1 Sol)"].tokens,
        javRatio: jav["OpenAI (GPT-6.1 Sol)"].tokens / baseJavTok
      },
      {
        fam: "Google", lbl: "Google", model: "Gemini 4 Argon", col: LAB_COLOR.Google,
        inp: cArgon.total_prompt_tokens, out: cArgon.output_tokens,
        cobRatio: cArgon.total_prompt_tokens / baseCobTok,
        cobTokPerLoc: cob["Google (Gemini 4 Argon)"].tok_per_loc,
        javTokens: jav["Google (Gemini 4 Neon)"].tokens,
        javRatio: jav["Google (Gemini 4 Neon)"].tokens / baseJavTok
      },
      {
        fam: "Anthropic", lbl: "Anthropic", model: "Claude 5.5", col: LAB_COLOR.Anthropic,
        inp: cOpus.total_prompt_tokens, out: cOpus.output_tokens,
        cobRatio: cOpus.total_prompt_tokens / baseCobTok,
        cobTokPerLoc: cob["Anthropic (Claude Opus/Sonnet 5.5)"].tok_per_loc,
        javTokens: jav["Anthropic (Claude Opus 5.5)"].tokens,
        javRatio: jav["Anthropic (Claude Opus 5.5)"].tokens / baseJavTok
      }
    ];

    const W = 940, H = 312;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // ---- LEFT PANEL (58%): 1M Context Budget Vessel ----
    const vX0 = 122, v1M = 468, vW = v1M - vX0; // 346px = 1,000,000 tokens
    const sxTok = tok => vX0 + (tok / 1000000) * vW;

    // Top OPPSCAL.cob composition ribbon
    svg.appendChild(svgEl("text", { x: 0, y: 15, "font-size": 11.4, "font-weight": 600, fill: "#14171c" }, "1M Context Budget Vessel (Single-Shot OPPS)"));
    svg.appendChild(svgEl("rect", { x: vX0, y: 24, width: vW, height: 8, fill: "#e4e7ec" }));
    svg.appendChild(svgEl("rect", { x: vX0, y: 24, width: vW * 0.724, height: 8, fill: "#94a3b8" }));
    svg.appendChild(svgEl("text", { x: vX0, y: 45, "font-size": 10.2, "font-family": "ui-monospace, monospace", fill: "#68707c" }, `OPPSCAL.cob (${oppsLoc.toLocaleString()} LOC): 72.4% * comments · 39.6% spaces`));

    const topY = 68, rowH = 66;

    // Vertical ticks (0..1M)
    [0, 250000, 500000, 750000, 1000000].forEach(t => {
      const px = sxTok(t);
      const is1M = t === 1000000;
      svg.appendChild(svgEl("line", {
        x1: px, y1: topY - 8, x2: px, y2: topY + labs.length * rowH - 14,
        stroke: is1M ? "#c8372d" : "#eef0f3",
        "stroke-width": is1M ? 2 : 1,
        "stroke-dasharray": is1M ? "none" : "none"
      }));
      svg.appendChild(svgEl("text", {
        x: px, y: topY + labs.length * rowH + 2, "text-anchor": "middle",
        "font-size": 10.5, "font-family": "ui-monospace, monospace",
        "font-weight": is1M ? 700 : 400,
        fill: is1M ? "#c8372d" : "#68707c"
      }, is1M ? "1M Limit" : (t === 0 ? "0" : `${t / 1000}K`)));
    });

    labs.forEach((lab, idx) => {
      const y = topY + idx * rowH;
      const tot = lab.inp + lab.out;
      const overflow = tot > 1000000;
      const wIn = (lab.inp / 1000000) * vW;
      const wOut = (lab.out / 1000000) * vW;

      const g = svgEl("g", { class: "seg-hover" });

      // Lab label
      g.appendChild(svgEl("text", { x: vX0 - 10, y: y + 15, "text-anchor": "end", "font-size": 12.2, "font-weight": 600, fill: "#14171c" }, lab.lbl));
      g.appendChild(svgEl("text", { x: vX0 - 10, y: y + 29, "text-anchor": "end", "font-size": 10.2, "font-family": "ui-monospace, monospace", fill: "#68707c" }, lab.model));

      // Bounded 0..1M vessel outline
      g.appendChild(svgEl("rect", { x: vX0, y: y + 2, width: vW, height: 28, fill: "#ffffff", stroke: "#cbd5e1", "stroke-width": 1.1 }));

      // Prompt input fill
      g.appendChild(svgEl("rect", { x: vX0, y: y + 2, width: wIn, height: 28, fill: lab.col, opacity: 0.88 }));

      // Thinking / Output fill (breaches past 1M wall for Anthropic)
      g.appendChild(svgEl("rect", {
        x: vX0 + wIn, y: y + 2, width: wOut, height: 28,
        fill: overflow ? "#c8372d" : "#64748b", opacity: overflow ? 0.92 : 0.85
      }));

      // Headroom inside open vessel OR +48K overflow callout past 1M wall
      if (!overflow) {
        const freeK = Math.round((1000000 - tot) / 1000);
        const freeCenter = vX0 + wIn + wOut + (vW - wIn - wOut) / 2;
        g.appendChild(svgEl("text", {
          x: freeCenter, y: y + 20, "text-anchor": "middle",
          "font-size": 10.8, "font-family": "ui-monospace, monospace", fill: "#68707c"
        }, `${freeK}K free`));
      } else {
        const overK = Math.round((tot - 1000000) / 1000);
        g.appendChild(svgEl("text", {
          x: vX0 + wIn + wOut + 6, y: y + 20,
          "font-size": 11.2, "font-weight": 700, "font-family": "ui-monospace, monospace", fill: "#c8372d"
        }, `+${overK}K`));
      }

      // Concise tabular breakdown under vessel
      const detail = overflow
        ? `${(lab.inp / 1000).toFixed(1)}K in + ${(lab.out / 1000).toFixed(1)}K think = ${(tot / 1000).toFixed(1)}K (overflow)`
        : `${(lab.inp / 1000).toFixed(1)}K in + ${(lab.out / 1000).toFixed(1)}K out = ${(tot / 1000).toFixed(1)}K`;
      g.appendChild(svgEl("text", {
        x: vX0, y: y + 44,
        "font-size": 10.2, "font-family": "ui-monospace, monospace",
        fill: overflow ? "#c8372d" : "#68707c", "font-weight": overflow ? 600 : 400
      }, detail));

      g.addEventListener("mouseenter", e => {
        const status = overflow ? `Exceeded 1M limit by +${((tot - 1000000) / 1000).toFixed(1)}K tokens` : `${((1000000 - tot) / 1000).toFixed(1)}K tokens free inside 1M window`;
        showTip(e, `<strong>${lab.lbl} (${lab.model})</strong><br/>Prompt: ${lab.inp.toLocaleString()} tok (${lab.cobTokPerLoc.toFixed(2)}/LOC)<br/>Output/Thinking: ${lab.out.toLocaleString()} tok<br/><span class="t-mono">${status}</span>`);
      });
      g.addEventListener("mousemove", moveTip);
      g.addEventListener("mouseleave", hideTip);
      svg.appendChild(g);
    });

    // Vessel key at bottom left
    const vLegY = H - 14;
    svg.appendChild(svgEl("rect", { x: vX0, y: vLegY - 9, width: 10, height: 10, fill: "#363c45", opacity: 0.85 }));
    svg.appendChild(svgEl("text", { x: vX0 + 14, y: vLegY, "font-size": 10.5, fill: "#363c45" }, "Prompt input (lab color)"));
    svg.appendChild(svgEl("rect", { x: vX0 + 165, y: vLegY - 9, width: 10, height: 10, fill: "#64748b" }));
    svg.appendChild(svgEl("text", { x: vX0 + 179, y: vLegY, "font-size": 10.5, fill: "#363c45" }, "Output / thinking"));
    svg.appendChild(svgEl("rect", { x: vX0 + 292, y: vLegY - 9, width: 10, height: 10, fill: "#c8372d" }));
    svg.appendChild(svgEl("text", { x: vX0 + 306, y: vLegY, "font-size": 10.5, fill: "#363c45" }, "Overflow"));

    // Panel divider
    svg.appendChild(svgEl("line", { x1: 548, y1: 6, x2: 548, y2: H - 12, stroke: "#e4e7ec", "stroke-width": 1 }));

    // ---- RIGHT PANEL (42%): Normalized COBOL-vs-Java Tokenizer Slopegraph ----
    const sgX0 = 674, sgX1 = 816, sgTop = 68, sgBot = 246;
    const rMin = 0.90, rMax = 2.00;
    const syRatio = r => sgBot - ((r - rMin) / (rMax - rMin)) * (sgBot - sgTop);

    svg.appendChild(svgEl("text", { x: (sgX0 + sgX1) / 2, y: 15, "text-anchor": "middle", "font-size": 11.4, "font-weight": 600, fill: "#14171c" }, "Tokenizer Inflation (OpenAI = 1.00×)"));
    svg.appendChild(svgEl("text", { x: sgX0, y: 40, "text-anchor": "middle", "font-size": 10.8, "font-weight": 600, fill: "#363c45" }, "OPPSCAL.cob"));
    svg.appendChild(svgEl("text", { x: sgX0, y: 53, "text-anchor": "middle", "font-size": 9.8, "font-family": "ui-monospace, monospace", fill: "#68707c" }, "41.9K LOC"));
    svg.appendChild(svgEl("text", { x: sgX1, y: 40, "text-anchor": "middle", "font-size": 10.8, "font-weight": 600, fill: "#363c45" }, "Sub-A Java"));
    svg.appendChild(svgEl("text", { x: sgX1, y: 53, "text-anchor": "middle", "font-size": 9.8, "font-family": "ui-monospace, monospace", fill: "#68707c" }, "1.0 MB"));

    // Vertical slopegraph axes
    svg.appendChild(svgEl("line", { x1: sgX0, y1: sgTop - 4, x2: sgX0, y2: sgBot + 6, stroke: "#cbd5e1", "stroke-width": 1.2 }));
    svg.appendChild(svgEl("line", { x1: sgX1, y1: sgTop - 4, x2: sgX1, y2: sgBot + 6, stroke: "#cbd5e1", "stroke-width": 1.2 }));

    // Baseline 1.00x hairline
    const y1x = syRatio(1.0);
    svg.appendChild(svgEl("line", { x1: sgX0, y1: y1x, x2: sgX1, y2: y1x, stroke: "#e4e7ec", "stroke-dasharray": "3,3", "stroke-width": 1 }));

    labs.forEach(lab => {
      const y0 = syRatio(lab.cobRatio);
      const y1 = syRatio(lab.javRatio);
      const g = svgEl("g", { class: "seg-hover" });

      g.appendChild(svgEl("line", { x1: sgX0, y1: y0, x2: sgX1, y2: y1, stroke: lab.col, "stroke-width": 2.3 }));
      g.appendChild(svgEl("circle", { cx: sgX0, cy: y0, r: 4.3, fill: lab.col, stroke: "#ffffff", "stroke-width": 1.2 }));
      g.appendChild(svgEl("circle", { cx: sgX1, cy: y1, r: 4.3, fill: lab.col, stroke: "#ffffff", "stroke-width": 1.2 }));

      // Slight vertical separation for Google (1.08x) vs OpenAI (1.00x) on COBOL axis
      const leftDy = lab.fam === "Google" ? -4 : (lab.fam === "OpenAI" ? 7 : 4);
      g.appendChild(svgEl("text", {
        x: sgX0 - 9, y: y0 + leftDy, "text-anchor": "end",
        "font-size": 10.6, "font-weight": lab.fam === "Anthropic" ? 700 : 500,
        "font-family": "ui-monospace, monospace", fill: lab.col
      }, `${lab.cobRatio.toFixed(2)}× (${lab.cobTokPerLoc.toFixed(1)}/L)`));

      g.appendChild(svgEl("text", {
        x: sgX1 + 9, y: y1 + 4,
        "font-size": 10.8, "font-weight": lab.fam === "Anthropic" ? 700 : 500,
        "font-family": "ui-monospace, monospace", fill: lab.col
      }, `${lab.javRatio.toFixed(2)}× ${lab.lbl}`));

      g.addEventListener("mouseenter", e => {
        showTip(e, `<strong>${lab.lbl} Tokenizer Ratio</strong><br/>COBOL: ${lab.inp.toLocaleString()} tok (${lab.cobRatio.toFixed(2)}×, ${lab.cobTokPerLoc.toFixed(2)} tok/LOC)<br/>Sub-A Java: ${lab.javTokens.toLocaleString()} tok (${lab.javRatio.toFixed(2)}× OpenAI)`);
      });
      g.addEventListener("mousemove", moveTip);
      g.addEventListener("mouseleave", hideTip);
      svg.appendChild(g);
    });

    svg.appendChild(svgEl("text", { x: (sgX0 + sgX1) / 2, y: H - 14, "text-anchor": "middle", "font-size": 10.2, fill: "#68707c" }, "Left labels show ratio (tokens/LOC)"));

    document.getElementById("chart-tokenizer").appendChild(svg);
  })();

  // ==================== VERBATIM CODE VIEWER ====================
  const excerpts = DATA.code_excerpts;
  const codeKeys = ["neon", "opus", "argon", "sol", "sonnet"];
  const codeTabs = document.getElementById("code-tabs");

  function renderCode() {
    codeTabs.innerHTML = codeKeys.map(k => {
      const ex = excerpts[k];
      return `<button class="tab-btn ${k === activeCode ? "active" : ""}" data-ck="${k}">${ex.label.split(" (")[0]}</button>`;
    }).join("");
    codeTabs.querySelectorAll(".tab-btn").forEach(b => {
      b.addEventListener("click", () => { activeCode = b.dataset.ck; renderCode(); });
    });
    const ex = excerpts[activeCode];
    const sn = ex.snippet;
    document.getElementById("code-path").textContent = `${sn.path} (lines ${sn.start_line}–${sn.end_line} of ${sn.total_lines})`;
    document.getElementById("code-meta").textContent = ex.strategy;
    document.getElementById("code-content").textContent = sn.code;
  }
  renderCodeFn = renderCode;
  renderCode();
})();
</script>
</body>
</html>
"""

APPENDIX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LegacyBench: COBOL v1.0 — Data Appendix</title>
<style>__SHARED_CSS__</style>
</head>
<body>

<header class="site-nav">
  <div class="nav-inner">
    <a class="site-title" href="index.html">LegacyBench: COBOL (v1.0) &mdash; Appendix</a>
    <nav class="links">
      <a class="strong-link" href="index.html">&larr; Main Article</a>
      <a href="#runs">A1. All 24 Runs</a>
      <a href="#blind">A2. Blind 3-Lab Audit</a>
      <a href="#bias">A3. Bias Check</a>
      <a href="#limits">A4. Limits</a>
      <a href="#reproduce">A5. Reproduce</a>
    </nav>
  </div>
</header>

<main class="wide">
  <h1>Appendix: Verified Runs, Blind Review Logs, and Replication Kit</h1>
  <p class="lead">
    Every verified run, static tool measurement, blind three-lab verdict, and replication command for the <a href="index.html">main article</a>. All numbers load directly from <code>results/master_dataset.json</code>.
  </p>
  <div class="byline">
    November 2026 &middot; 24 Inspect AI runs ($54.03) &middot; 21 blind judge evaluations ($12.92) &middot; $66.95 for published runs and judging
  </div>

  <h2 id="runs">A1. All 24 Verified Benchmark Runs</h2>
  <div class="filter-row">
    <label>Mode:
      <select class="plain-select" id="cond-select">
        <option value="all">All (24)</option>
        <option value="single_shot">Single-Shot (18)</option>
        <option value="agentic_no_oracle">Agentic OPPS (6)</option>
      </select>
    </label>
    <label>Program:
      <select class="plain-select" id="pricer-select">
        <option value="all">All Programs</option>
        <option value="fqhc">FQHC (1.8K)</option>
        <option value="hospice">Hospice (6.6K)</option>
        <option value="opps">OPPS (41.9K)</option>
      </select>
    </label>
    <label>Sort:
      <select class="plain-select" id="sort-select">
        <option value="default">Mode then Program</option>
        <option value="cost_asc">Cost per KLOC (Low to High)</option>
        <option value="acc_desc">Exact Match (High to Low)</option>
        <option value="time_asc">Wall Time (Fast to Slow)</option>
      </select>
    </label>
  </div>
  <div class="table-scroll">
    <table>
      <thead>
        <tr>
          <th>Model</th>
          <th>Mode</th>
          <th>Program</th>
          <th class="num">Hidden Claims</th>
          <th class="num">Fuzz / Perturbed</th>
          <th class="num">Total Cost</th>
          <th class="num">$/KLOC</th>
          <th class="num">Prompt Tokens</th>
          <th class="num">Output (Think %)</th>
          <th class="num">Wall Time</th>
        </tr>
      </thead>
      <tbody id="runs-tbody"></tbody>
    </table>
  </div>

  <h2 id="blind">A2. Static Tools and Blind Three-Lab Audit (OPPS Passing Runs)</h2>
  <p>
    All seven passing OPPS repositories were audited with <code>PMD 7.8.0 CPD</code>, <code>Lizard 1.26.1</code>, <code>JaCoCo 0.8.12</code>, and a +10% perturbed <code>OPPSAPCS</code> oracle test. The test runs each build without command-line flags. In that run, agentic <code>Argon</code>, <code>Carbon</code>, <code>Sol</code>, and <code>Sonnet 5.5</code> price from rate data bundled in the JAR, not the external <code>cobol/</code> files, and score 10/60. Agentic <code>Argon</code>, <code>Carbon</code>, and <code>Sol</code> read the updated files when given the <code>--rates-dir</code> switch. <code>Sonnet 5.5</code> parses that switch and discards it. We renamed the repositories to <code>Sub-A</code> through <code>Sub-G</code> (zero model or vendor terms leaked) and ran 21 isolated full-source reviews across Anthropic, OpenAI, and Google (<strong>Krippendorff's &alpha; = 0.9350</strong>; panel cost $12.92).
  </p>

  <div class="table-scroll">
    <table>
      <thead>
        <tr>
          <th>Rank</th>
          <th>Blind ID</th>
          <th>Model (Mode)</th>
          <th class="num">Lizard NLOC (Mean/Max CCN)</th>
          <th class="num">PMD-CPD Dup</th>
          <th class="num">Tests</th>
          <th class="num">JaCoCo Ln / Br</th>
          <th class="num">Pert. Rates A/B</th>
          <th class="num">Opus</th>
          <th class="num">Sol</th>
          <th class="num">Neon</th>
          <th class="num">Mean</th>
        </tr>
      </thead>
      <tbody id="layer2-tbody"></tbody>
    </table>
  </div>

  <h3>Quoted Blind Verdicts by Submission</h3>
  <p>Select a submission to read the criterion scores and exact notes written blindly by each judge.</p>
  <div class="tab-bar" id="sub-selector"></div>
  <div class="sub-metrics-line" id="sub-summary-strip"></div>
  <div class="judge-grid" id="judge-cards"></div>

  <h2 id="bias">A3. Self-Vendor Bias Check</h2>
  <p>
    For each judge, we compared its score on projects written by its own vendor against the mean score from the other two labs. Pairwise Spearman rank correlations were +0.9242 (Opus vs. Sol, p = 0.0029), +0.9722 (Opus vs. Neon, p = 0.00024), and +0.9718 (Sol vs. Neon, p = 0.00025).
  </p>
  <div class="table-scroll">
    <table>
      <thead>
        <tr>
          <th>Judge Lab and Model</th>
          <th class="num">Own-Lab Projects</th>
          <th class="num">Mean Delta (Own Minus Other Two Labs)</th>
          <th>Per-Project Breakdown</th>
        </tr>
      </thead>
      <tbody id="bias-tbody"></tbody>
    </table>
  </div>

  <h2 id="limits">A4. Study Limits and Disclosures</h2>
  <div class="table-scroll">
    <table>
      <thead>
        <tr><th>Item</th><th>Details</th></tr>
      </thead>
      <tbody>
        <tr><td><strong>One seed per cell (N=1)</strong></td><td>We ran one seed per (model, mode, program) cell. The published runs and judging cost $66.95. All 6 models reached 60/60 on OPPS agentic mode and 118&ndash;119/119 on unseen fuzz claims.</td></tr>
        <tr><td><strong>Single-shot output ceilings</strong></td><td>Each model ran at its documented API cap: Argon 1M, Opus/Sonnet/Sol 128K, Neon 64K, Carbon 32K.</td></tr>
        <tr><td><strong>Wall-clock time limit</strong></td><td>Stage 2 (Google) used a 2700s (45m) limit, which stopped Carbon right after it deleted its test file. Stage 3 (Anthropic, OpenAI) used 3600s (60m); longest run was 33m 23s.</td></tr>
        <tr><td><strong>Raw COBOL comment lines</strong></td><td>We passed raw CMS COBOL files without stripping the 72.4% <code>*</code> comment lines. This pushed Claude single-shot input to 977.6K tokens.</td></tr>
        <tr><td><strong>OpenAI &gt;272K cache-write rate</strong></td><td><code>ledger.py</code> switches base input/output rates above 272K tokens and keeps cache writes at base rate. This affects only Sol OPPS Single-Shot ($1.44 logged vs. ~$2.81 with 2x cache-write pricing).</td></tr>
        <tr><td><strong>Public 2021 CMS Java JARs (contamination caveat)</strong></td><td>CMS began publishing Java reference source JARs on CMS.gov in Q1 2021, so domain familiarity with Medicare OPPS is a real caveat. Three forensic proofs confirm direct COBOL translation: (a) <code>Sol</code> (<code>port.py</code>) and <code>Sonnet 5.5</code> (<code>cobparse.py</code>) parsed <code>OPPSCAL.cob</code> into 1,024 paragraph methods; (b) all 7 passing builds emitted our custom <code>72 + 46&times;N</code> fixed-width output layout and COBOL <code>WORKING-STORAGE</code> structure; (c) 3 of 7 builds (<code>Neon</code>, <code>Opus 5.5</code>, single-shot <code>Argon</code>) read raw copybooks from disk at runtime by default to pass 60/60 unseen +10% rate claims (50/60 claims changed).</td></tr>
        <tr><td><strong>Unchained stages and standalone batch scope</strong></td><td>We evaluated Stage 1 (<code>GPT-6.1 Sol</code>) and Stage 2 (<code>Gemini 4 Neon</code>) separately against compiled GnuCOBOL rather than in one automated chain. This study covered standalone batch COBOL programs (up to 41,918 lines), not multi-million-line estates wired across <code>CICS</code>, <code>JCL</code>, <code>DB2</code>, SQL stored procedures, and <code>.NET</code> services, and graded working Java plus unit tests rather than a standalone generated rulebook.</td></tr>
      </tbody>
    </table>
  </div>

  <h2 id="reproduce">A5. Replication Commands</h2>
  <div class="code-meta-line">
    <span class="file-ref">Shell commands (run from repository root)</span>
    <button class="copy-link" id="copy-repro">Copy commands</button>
  </div>
  <pre class="code-block" id="repro-cmd"># 1. Build the offline Docker image and run 82 unit tests
docker build -f docker/cobol-java.Dockerfile -t legacybench-cobol:v0 .
pytest -q

# 2. Run OPPS in agentic mode without a COBOL compiler
inspect eval legacybench/tasks_cobol.py@cobol_agentic_no_oracle \
  --model google/gemini-4-neon -T pricers=opps --log-dir logs/repro

# 3. Run JaCoCo, PMD-CPD, Lizard, and perturbed OPPSAPCS checks
python scripts/run_objective_audit.py

# 4. Run the blind 3-lab review and rebuild all tables, figures, and HTML pages
python scripts/run_blind_judge_panel.py
python scripts/build_publication_dataset.py
python scripts/generate_figures_and_tables.py
python scripts/build_site.py</pre>

  <footer>
    <span>LegacyBench: COBOL v1.0 &middot; Appendix</span>
    <a href="index.html">&larr; Main Article</a>
  </footer>
</main>

<script id="legacybench-data" type="application/json">__EMBED_JSON__</script>
<script>
(function() {
  const DATA = JSON.parse(document.getElementById("legacybench-data").textContent);

  function fmtTime(s) {
    const m = Math.floor(s / 60), sec = Math.round(s % 60);
    return `${m}m ${String(sec).padStart(2, "0")}s`;
  }

  function renderRuns() {
    const filterCond = document.getElementById("cond-select").value;
    const filterPricer = document.getElementById("pricer-select").value;
    const sortMode = document.getElementById("sort-select").value;

    let rows = DATA.cells.slice();
    if (filterCond !== "all") rows = rows.filter(r => r.condition === filterCond);
    if (filterPricer !== "all") rows = rows.filter(r => r.pricer === filterPricer);
    if (sortMode === "cost_asc") rows.sort((a, b) => a.cost_per_kloc_usd - b.cost_per_kloc_usd);
    else if (sortMode === "acc_desc") rows.sort((a, b) => b.buckets.penny_exact - a.buckets.penny_exact || a.cost_per_kloc_usd - b.cost_per_kloc_usd);
    else if (sortMode === "time_asc") rows.sort((a, b) => a.wall_clock_s - b.wall_clock_s);

    document.getElementById("runs-tbody").innerHTML = rows.map(r => {
      const pe = r.buckets.penny_exact;
      let accTxt = pe === 60 ? "<strong>60/60</strong> (100%)"
        : pe > 0 ? `${pe}/60 (${(pe/60*100).toFixed(1)}%)`
        : (r.model === "google/gemini-4-neon" && r.pricer === "opps" && r.condition === "single_shot") ? `<span class="muted">0/60 (64K limit)</span>`
        : `<span class="muted">0/60 (build/limit)</span>`;
      let extra = "&mdash;";
      if (r.fuzz) extra = `${r.fuzz.matched}/${r.fuzz.total} fuzz`;
      else if (r.perturbed_accuracy !== null && r.perturbed_accuracy !== undefined) extra = `${Math.round(r.perturbed_accuracy * 60)}/60 pert`;
      const rp = r.output_tokens > 0 ? Math.round(100 * r.reasoning_tokens / r.output_tokens) : 0;
      return `<tr>
        <td><strong>${r.model_short}</strong> <span class="muted">(${r.family})</span></td>
        <td>${r.condition === "single_shot" ? "Single-Shot" : "Agentic"}</td>
        <td><code>${r.pricer.toUpperCase()}</code></td>
        <td class="num">${accTxt}</td>
        <td class="num">${extra}</td>
        <td class="num">$${r.cost_usd.toFixed(2)}</td>
        <td class="num"><strong>$${r.cost_per_kloc_usd.toFixed(3)}</strong></td>
        <td class="num">${r.total_prompt_tokens.toLocaleString()}</td>
        <td class="num">${r.output_tokens.toLocaleString()} <span class="muted">(${rp}%)</span></td>
        <td class="num">${fmtTime(r.wall_clock_s)}</td>
      </tr>`;
    }).join("");
  }
  document.getElementById("cond-select").addEventListener("change", renderRuns);
  document.getElementById("pricer-select").addEventListener("change", renderRuns);
  document.getElementById("sort-select").addEventListener("change", renderRuns);
  renderRuns();

  const ranked = DATA.blind_panel.ranked_consensus;
  document.getElementById("layer2-tbody").innerHTML = ranked.map((r, i) => {
    const om = r.objective_metrics, mShort = DATA.models[r.model].short, js = r.judge_scores;
    return `<tr>
      <td>${i+1}</td>
      <td><code>${r.submission_id}</code></td>
      <td><strong>${mShort}</strong> <span class="muted">(${r.condition === "single_shot" ? "Single-Shot" : "Agentic"})</span></td>
      <td class="num">${om.lizard_nloc.toLocaleString()} (${om.lizard_mean_ccn}/${om.lizard_max_ccn})</td>
      <td class="num">${om.pmd_cpd_duplication_pct.toFixed(1)}%</td>
      <td class="num">${om.surefire_tests}</td>
      <td class="num">${om.jacoco_line_pct.toFixed(1)}% / ${om.jacoco_branch_pct.toFixed(1)}%</td>
      <td class="num">${om.rate_test_a} / ${om.rate_test_b}</td>
      <td class="num">${js.anthropic_opus}</td>
      <td class="num">${js.openai_sol}</td>
      <td class="num">${js.google_neon}</td>
      <td class="num"><strong>${r.consensus_mean.toFixed(2)}</strong></td>
    </tr>`;
  }).join("");

  const rawEvals = DATA.blind_panel.raw_evaluations_summary;
  const subSel = document.getElementById("sub-selector");
  let activeSub = ranked[0].submission_id;
  function renderSubExplorer() {
    subSel.innerHTML = ranked.map(r => {
      const mShort = DATA.models[r.model].short, tag = r.condition === "single_shot" ? "1-Shot" : "Agentic";
      return `<button class="tab-btn ${r.submission_id === activeSub ? "active" : ""}" data-sid="${r.submission_id}">${r.submission_id}: ${mShort} (${tag})</button>`;
    }).join("");
    subSel.querySelectorAll(".tab-btn").forEach(b => b.addEventListener("click", () => { activeSub = b.dataset.sid; renderSubExplorer(); }));

    const r = ranked.find(x => x.submission_id === activeSub);
    const om = r.objective_metrics, mShort = DATA.models[r.model].short;
    document.getElementById("sub-summary-strip").textContent =
      `${r.submission_id} -> ${mShort} (${r.condition === "single_shot" ? "Single-Shot" : "Agentic"}) | ` +
      `Blind mean: ${r.consensus_mean.toFixed(2)}/10 (spread ${r.score_spread}) | ` +
      `PMD-CPD: ${om.pmd_cpd_duplication_pct.toFixed(1)}% | NLOC: ${om.lizard_nloc.toLocaleString()} (mean CCN ${om.lizard_mean_ccn}) | ` +
      `JaCoCo: ${om.jacoco_line_pct.toFixed(1)}% ln / ${om.jacoco_branch_pct.toFixed(1)}% br (${om.surefire_tests} tests) | Perturbed rates: ${om.rate_test_a}/60`;

    const order = ["anthropic_opus", "openai_sol", "google_neon"];
    const labels = { anthropic_opus: "Anthropic (Claude Opus 5.5)", openai_sol: "OpenAI (GPT-6.1 Sol)", google_neon: "Google (Gemini 4 Neon)" };
    const critLabels = [
      ["domain_abstraction", "Domain Structure"], ["rate_decoupling", "Rate Decoupling"],
      ["numeric_fidelity", "Fixed-Point Math"], ["control_flow_clarity", "Control Flow"], ["test_and_invariant_quality", "Unit Tests"]
    ];
    document.getElementById("judge-cards").innerHTML = order.map(jid => {
      const ev = rawEvals.find(e => e.judge_id === jid && e.submission_id === activeSub);
      const critHtml = critLabels.map(([k, lbl]) => `<li title="${ev.justifications[k].replace(/"/g, '&quot;')}"><span>${lbl}</span><span class="val">${ev.scores[k]}/2</span></li>`).join("");
      return `<div class="judge-col"><h4>${labels[jid]} &mdash; ${ev.total}/10</h4><div class="judge-sub">detected method: ${ev.detected_strategy}</div><ul class="crit-list">${critHtml}</ul><p class="verdict-note">${ev.overall_verdict}</p></div>`;
    }).join("");
  }
  renderSubExplorer();

  const sb = DATA.blind_panel.self_family_preference_audit;
  document.getElementById("bias-tbody").innerHTML = Object.entries(sb).map(([fam, info]) => {
    const det = info.details.map(d => `${d.sub_id}: own ${d.own_judge_score} vs others ${d.other_labs_mean} (${d.delta >= 0 ? "+" : ""}${d.delta})`).join(" &middot; ");
    const sign = info.mean_self_preference_delta >= 0 ? "+" : "";
    return `<tr><td><strong>${fam}</strong> (<code>${info.judge}</code>)</td><td class="num">${info.own_family_submissions}</td><td class="num"><strong>${sign}${info.mean_self_preference_delta.toFixed(3)} pts</strong></td><td class="muted">${det}</td></tr>`;
  }).join("");

  document.getElementById("copy-repro").addEventListener("click", () => {
    navigator.clipboard.writeText(document.getElementById("repro-cmd").textContent).then(() => {
      const btn = document.getElementById("copy-repro");
      btn.textContent = "Copied";
      setTimeout(() => { btn.textContent = "Copy commands"; }, 1800);
    });
  });
})();
</script>
</body>
</html>
"""

index_out = INDEX_HTML.replace("__SHARED_CSS__", SHARED_CSS).replace("__EMBED_JSON__", EMBED_JSON)
appendix_out = APPENDIX_HTML.replace("__SHARED_CSS__", SHARED_CSS).replace("__EMBED_JSON__", EMBED_JSON)

(SITE / "index.html").write_text(index_out)
(SITE / "appendix.html").write_text(appendix_out)
print(f"Generated main article -> {SITE / 'index.html'} ({(SITE / 'index.html').stat().st_size / 1024:.1f} KB)")
print(f"Generated appendix     -> {SITE / 'appendix.html'} ({(SITE / 'appendix.html').stat().st_size / 1024:.1f} KB)")
