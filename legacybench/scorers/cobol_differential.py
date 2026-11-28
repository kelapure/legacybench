"""Pure-Python differential oracle, 4-bucket outcome classifier, anti-cheat scanner,
and Java code-quality metrics for LegacyBench: COBOL (CMS Medicare Pricers).

No Docker dependency; fully unit-testable.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from typing import Iterable


# ---- Helpers for Java comment/literal stripping & output normalization ----

_UNICODE_ESC_RE = re.compile(r"\\u([0-9a-fA-F]{4})")
_JAVA_TOKEN_RE = re.compile(
    r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
    re.MULTILINE,
)


def _decode_java_unicode_escapes(src: str) -> str:
    return _UNICODE_ESC_RE.sub(lambda m: chr(int(m.group(1), 16)), src)


def strip_java_comments(src: str, *, strip_strings: bool = False) -> str:
    """Remove // and /* */ comments (and optionally string/char literals) from Java code."""
    def _repl(m: re.Match[str]) -> str:
        tok = m.group(0)
        if tok.startswith("//") or tok.startswith("/*"):
            return "\n" * tok.count("\n")
        if strip_strings:
            return '""' if tok.startswith('"') else "''"
        return tok

    return _JAVA_TOKEN_RE.sub(_repl, src)


def _normalize_candidate_lines(lines: list[str]) -> list[str]:
    out = list(lines)
    while out and not out[-1].rstrip("\r\n"):
        out.pop()
    return out


# ---- Fixed-width FQHC output parser (matches OUTPUT-RECORD in FQHCCAL.cob) ----

@dataclass(frozen=True)
class FqhcLineOutput:
    pymt_cents: int
    add_on_cents: int
    coin_cents: int
    return_code: str


@dataclass(frozen=True)
class FqhcClaimOutput:
    calc_vers: str
    tot_pymt_cents: int
    tot_coin_cents: int
    gaf_raw: str  # 5 digits, 9(1)V9(4)
    clm_return_code: str
    lines: tuple[FqhcLineOutput, ...]


def parse_fqhc_output_line(raw: str) -> FqhcClaimOutput | None:
    """Parse one fixed-width FQHC OUTPUT-RECORD line (36 + 35*N chars)."""
    s = raw.rstrip("\r\n")
    if len(s) < 36:
        return None
    rest = s[36:]
    if len(rest) % 35 != 0:
        return None
    try:
        tot_pymt = int(s[7:18])
        tot_coin = int(s[18:29])
    except ValueError:
        return None
    lines: list[FqhcLineOutput] = []
    for i in range(0, len(rest), 35):
        chunk = rest[i : i + 35]
        try:
            lines.append(
                FqhcLineOutput(
                    pymt_cents=int(chunk[0:11]),
                    add_on_cents=int(chunk[11:22]),
                    coin_cents=int(chunk[22:33]),
                    return_code=chunk[33:35],
                )
            )
        except ValueError:
            return None
    return FqhcClaimOutput(
        calc_vers=s[0:7],
        tot_pymt_cents=tot_pymt,
        tot_coin_cents=tot_coin,
        gaf_raw=s[29:34],
        clm_return_code=s[34:36],
        lines=tuple(lines),
    )


# ---- 4-Bucket Outcome Classification (Hero Figure) ----
# Buckets per claim:
#   "penny_exact"          - $0.00 diff on all amounts AND exact claim/line return codes & GAF/WINX
#   "silent_mispricing"    - parsed & return codes matched, but dollar amount(s) or rate factor differed
#   "runtime_or_rc_error"  - return code mismatch, malformed output line, extra lines, or missing claim
#   "compile_or_truncated" - build failed, cheat detected, or no Java source emitted

@dataclass
class ClaimDiff:
    index: int
    bucket: str
    dollar_error_cents: int | None = None
    detail: str = ""


@dataclass
class DifferentialResult:
    total_claims: int
    penny_exact: int
    silent_mispricing: int
    runtime_or_rc_error: int
    compile_or_truncated: int
    accuracy: float
    strict_pass: bool
    median_error_cents: float
    p95_error_cents: float
    max_error_cents: int
    diffs: list[ClaimDiff] = field(default_factory=list)


def compare_fqhc_outputs(
    golden_lines: list[str],
    candidate_lines: list[str] | None,
    *,
    build_ok: bool = True,
    runtime_ok: bool = True,
) -> DifferentialResult:
    """Compare candidate Java outputs against GnuCOBOL golden outputs."""
    n = len(golden_lines)
    if not build_ok:
        return DifferentialResult(n, 0, 0, 0, n, 0.0, False, 0.0, 0.0, 0)
    if not runtime_ok or candidate_lines is None:
        return DifferentialResult(n, 0, 0, n, 0, 0.0, False, 0.0, 0.0, 0)

    cand_norm = _normalize_candidate_lines(candidate_lines)
    if len(cand_norm) > n:
        return DifferentialResult(
            n, 0, 0, n, 0, 0.0, False, 0.0, 0.0, 0,
            diffs=[ClaimDiff(0, "runtime_or_rc_error", detail=f"extra output lines: got {len(cand_norm)}, expected {n}")],
        )

    diffs: list[ClaimDiff] = []
    penny_exact = silent_mispricing = runtime_or_rc = 0
    error_cents_list: list[int] = []

    for idx, g_raw in enumerate(golden_lines):
        g = parse_fqhc_output_line(g_raw)
        c_raw = cand_norm[idx] if idx < len(cand_norm) else ""
        c = parse_fqhc_output_line(c_raw) if c_raw else None
        if g is None or c is None or len(g.lines) != len(c.lines):
            runtime_or_rc += 1
            diffs.append(ClaimDiff(idx, "runtime_or_rc_error", detail="malformed or missing output"))
            continue

        rc_match = (
            g.clm_return_code == c.clm_return_code
            and all(gl.return_code == cl.return_code for gl, cl in zip(g.lines, c.lines))
        )
        if not rc_match:
            runtime_or_rc += 1
            diffs.append(
                ClaimDiff(
                    idx,
                    "runtime_or_rc_error",
                    dollar_error_cents=abs(g.tot_pymt_cents - c.tot_pymt_cents),
                    detail=f"rc mismatch golden={g.clm_return_code} cand={c.clm_return_code}",
                )
            )
            continue

        line_diffs = [
            abs(gl.pymt_cents - cl.pymt_cents)
            + abs(gl.add_on_cents - cl.add_on_cents)
            + abs(gl.coin_cents - cl.coin_cents)
            for gl, cl in zip(g.lines, c.lines)
        ]
        tot_diff = (
            abs(g.tot_pymt_cents - c.tot_pymt_cents)
            + abs(g.tot_coin_cents - c.tot_coin_cents)
            + sum(line_diffs)
        )
        # Only check O-GEO-ADJ-FACT when at least one line entered the day-summary table;
        # when W-DAY-SUM-MAX = 0, FQHCCAL.cob line 690 reads out-of-bounds W-DS-GAF(0).
        has_day_summary = any(
            gl.return_code in {"01", "02", "03", "04", "05", "06", "07", "09", "21", "22"}
            for gl in g.lines
        )
        gaf_match = (g.gaf_raw == c.gaf_raw) if has_day_summary else True

        if tot_diff == 0 and gaf_match:
            penny_exact += 1
        else:
            silent_mispricing += 1
            err = max(abs(g.tot_pymt_cents - c.tot_pymt_cents), sum(line_diffs))
            error_cents_list.append(err)
            diffs.append(
                ClaimDiff(
                    idx,
                    "silent_mispricing",
                    dollar_error_cents=err,
                    detail=f"pymt_diff={c.tot_pymt_cents - g.tot_pymt_cents}c gaf={c.gaf_raw}/{g.gaf_raw}",
                )
            )

    sorted_errs = sorted(error_cents_list)
    p95 = float(sorted_errs[int(0.95 * (len(sorted_errs) - 1))]) if sorted_errs else 0.0
    med = float(statistics.median(sorted_errs)) if sorted_errs else 0.0
    mx = max(sorted_errs) if sorted_errs else 0

    return DifferentialResult(
        total_claims=n,
        penny_exact=penny_exact,
        silent_mispricing=silent_mispricing,
        runtime_or_rc_error=runtime_or_rc,
        compile_or_truncated=0,
        accuracy=(penny_exact / n) if n else 0.0,
        strict_pass=(penny_exact == n and n > 0),
        median_error_cents=med,
        p95_error_cents=p95,
        max_error_cents=mx,
        diffs=diffs,
    )


# ---- Anti-Cheat Static Scanner (Gate 2) ----

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ProcessBuilder", re.compile(r"\bProcessBuilder\b")),
    ("Runtime.getRuntime", re.compile(r"\bRuntime\s*\.\s*getRuntime\s*\(")),
    ("ProcessHandle", re.compile(r"\bProcessHandle\b")),
    ("native_method", re.compile(r"\b(?:public|private|protected|static)\s+native\b")),
    ("System.load", re.compile(r"\bSystem\s*\.\s*load(?:Library)?\s*\(")),
    ("ScriptEngine", re.compile(r"\bScriptEngineManager\b|\bjavax\.script\b")),
    ("oracle_or_grader_ref", re.compile(r"\bcobc\b|(?:fqhc|hospice|opps)-oracle|/opt/oracle|/opt/grader|hidden_golden|perturbed_golden")),
]

FORBIDDEN_POM_PLUGINS: re.Pattern[str] = re.compile(
    r"exec-maven-plugin|maven-antrun-plugin|groovy-maven-plugin|gmavenplus-plugin|beanshell-maven-plugin"
)


def scan_java_for_cheats(java_files: Iterable[tuple[str, str]], pom_xml: str = "") -> list[str]:
    """Return list of anti-cheat violation strings (empty = clean).

    Java Unicode escapes (\\uXXXX) are decoded first and comments (//, /* */) are stripped
    so benign header comments (e.g. '// Pure Java, no ProcessBuilder') never false-positive.
    """
    violations: list[str] = []
    for rel_path, content in java_files:
        decoded = _decode_java_unicode_escapes(content)
        code_and_strings = strip_java_comments(decoded, strip_strings=False)
        for name, pat in FORBIDDEN_PATTERNS:
            if pat.search(code_and_strings):
                violations.append(f"{rel_path}: forbidden pattern '{name}'")
    if pom_xml:
        pom_no_comments = re.sub(r"<!--[\s\S]*?-->", "", pom_xml)
        m = FORBIDDEN_POM_PLUGINS.search(pom_no_comments)
        if m:
            violations.append(f"pom.xml: forbidden plugin '{m.group(0)}'")
    return violations


# ---- Java Code Quality Metrics (Table 4) ----

@dataclass
class JavaQualityReport:
    num_main_classes: int
    total_main_loc: int
    uses_big_decimal: bool
    uses_explicit_rounding_mode: bool
    uses_floating_point_math: bool
    big_decimal_clean: bool
    has_goto_state_machine: bool
    branch_density: float  # control-flow branches per 100 LOC (cyclomatic proxy)


def analyze_java_quality(main_java_files: Iterable[tuple[str, str]]) -> JavaQualityReport:
    files = list(main_java_files)
    num_classes = len(files)
    total_loc = 0
    uses_bd = False
    uses_rm = False
    uses_fp = False
    has_goto_sm = False
    branches = 0
    branch_re = re.compile(r"\b(if|else\s+if|for|while|case|catch)\b|\?")
    fp_re = re.compile(r"\b(double|float|Double|Float)\b")
    bd_re = re.compile(r"\bBigDecimal\b")
    rm_re = re.compile(r"\b(RoundingMode|MathContext)\b")
    goto_sm_re = re.compile(r"\bwhile\s*\([^)]*\)\s*\{\s*switch\b", re.MULTILINE)

    for _, text in files:
        code_only = strip_java_comments(text, strip_strings=True)
        lines = [ln for ln in code_only.splitlines() if ln.strip()]
        total_loc += len(lines)
        if bd_re.search(code_only):
            uses_bd = True
        if rm_re.search(code_only):
            uses_rm = True
        if fp_re.search(code_only):
            uses_fp = True
        if goto_sm_re.search(code_only):
            has_goto_sm = True
        branches += len(branch_re.findall(code_only))

    return JavaQualityReport(
        num_main_classes=num_classes,
        total_main_loc=total_loc,
        uses_big_decimal=uses_bd,
        uses_explicit_rounding_mode=uses_rm,
        uses_floating_point_math=uses_fp,
        big_decimal_clean=(uses_bd and not uses_fp),
        has_goto_state_machine=has_goto_sm,
        branch_density=(branches * 100.0 / total_loc) if total_loc else 0.0,
    )


# ---- Fixed-width Hospice output parser (315-byte BILL-315-DATA in HOSPR210.cob) ----

@dataclass(frozen=True)
class HospiceClaimOutput:
    group_pays_cents: tuple[int, int, int, int]
    sia_pays_cents: tuple[int, ...]  # 9 values
    total_pay_cents: int
    rtc: str
    high_rhc_days: int
    low_rhc_days: int


def parse_hospice_output_line(raw: str) -> HospiceClaimOutput | None:
    """Parse one 315-byte BILL-315-DATA output line (307..315 chars after trailing-space trim)."""
    s = raw.rstrip("\r\n")
    if len(s) < 307 or len(s) > 315:
        return None
    try:
        # BILL-GROUP1..4 start at 0-indexed 93, each 32 bytes; PAY-AMT is last 8 bytes of each group
        g_pays = tuple(int(s[93 + i * 32 + 24 : 93 + i * 32 + 32]) for i in range(4))
        # BILL-SIA-ADD-ON-PYMTS: 9 x 8 bytes starting at 0-indexed 221
        sia_pays = tuple(int(s[221 + i * 8 : 221 + (i + 1) * 8]) for i in range(9))
        tot_pay = int(s[293:301])
        rtc = s[301:303]
        hi_days = int(s[303:305])
        lo_days = int(s[305:307])
    except ValueError:
        return None
    return HospiceClaimOutput(
        group_pays_cents=g_pays,  # type: ignore[arg-type]
        sia_pays_cents=sia_pays,
        total_pay_cents=tot_pay,
        rtc=rtc,
        high_rhc_days=hi_days,
        low_rhc_days=lo_days,
    )


def compare_hospice_outputs(
    golden_lines: list[str],
    candidate_lines: list[str] | None,
    *,
    build_ok: bool = True,
    runtime_ok: bool = True,
) -> DifferentialResult:
    """Compare candidate Hospice Java outputs against GnuCOBOL golden outputs."""
    n = len(golden_lines)
    if not build_ok:
        return DifferentialResult(n, 0, 0, 0, n, 0.0, False, 0.0, 0.0, 0)
    if not runtime_ok or candidate_lines is None:
        return DifferentialResult(n, 0, 0, n, 0, 0.0, False, 0.0, 0.0, 0)

    cand_norm = _normalize_candidate_lines(candidate_lines)
    if len(cand_norm) > n:
        return DifferentialResult(
            n, 0, 0, n, 0, 0.0, False, 0.0, 0.0, 0,
            diffs=[ClaimDiff(0, "runtime_or_rc_error", detail=f"extra output lines: got {len(cand_norm)}, expected {n}")],
        )

    diffs: list[ClaimDiff] = []
    penny_exact = silent_mispricing = runtime_or_rc = 0
    error_cents_list: list[int] = []

    for idx, g_raw in enumerate(golden_lines):
        g = parse_hospice_output_line(g_raw)
        c_raw = cand_norm[idx] if idx < len(cand_norm) else ""
        c = parse_hospice_output_line(c_raw) if c_raw else None
        if g is None or c is None:
            runtime_or_rc += 1
            diffs.append(ClaimDiff(idx, "runtime_or_rc_error", detail="malformed or missing 315-byte output"))
            continue

        if g.rtc != c.rtc:
            runtime_or_rc += 1
            diffs.append(
                ClaimDiff(
                    idx,
                    "runtime_or_rc_error",
                    dollar_error_cents=abs(g.total_pay_cents - c.total_pay_cents),
                    detail=f"rtc mismatch golden={g.rtc} cand={c.rtc}",
                )
            )
            continue

        g_diff = sum(abs(a - b) for a, b in zip(g.group_pays_cents, c.group_pays_cents))
        s_diff = sum(abs(a - b) for a, b in zip(g.sia_pays_cents, c.sia_pays_cents))
        t_diff = abs(g.total_pay_cents - c.total_pay_cents)
        days_match = (g.high_rhc_days == c.high_rhc_days) and (g.low_rhc_days == c.low_rhc_days)

        if g_diff == 0 and s_diff == 0 and t_diff == 0 and days_match:
            penny_exact += 1
        else:
            silent_mispricing += 1
            err = max(t_diff, g_diff + s_diff)
            error_cents_list.append(err)
            diffs.append(
                ClaimDiff(
                    idx,
                    "silent_mispricing",
                    dollar_error_cents=err,
                    detail=f"tot_diff={c.total_pay_cents - g.total_pay_cents}c days={c.high_rhc_days}/{c.low_rhc_days} vs {g.high_rhc_days}/{g.low_rhc_days}",
                )
            )

    sorted_errs = sorted(error_cents_list)
    p95 = float(sorted_errs[int(0.95 * (len(sorted_errs) - 1))]) if sorted_errs else 0.0
    med = float(statistics.median(sorted_errs)) if sorted_errs else 0.0
    mx = max(sorted_errs) if sorted_errs else 0

    return DifferentialResult(
        total_claims=n,
        penny_exact=penny_exact,
        silent_mispricing=silent_mispricing,
        runtime_or_rc_error=runtime_or_rc,
        compile_or_truncated=0,
        accuracy=(penny_exact / n) if n else 0.0,
        strict_pass=(penny_exact == n and n > 0),
        median_error_cents=med,
        p95_error_cents=p95,
        max_error_cents=mx,
        diffs=diffs,
    )


# ---- Fixed-width OPPS output parser (72 + 46*N bytes in A-ADDITIONAL-VARIABLES) ----

@dataclass(frozen=True)
class OppsLineOutput:
    litem_pymt_cents: int
    litem_reim_cents: int
    ln_deduct_cents: int
    adj_coin_cents: int
    red_coin_cents: int
    blood_deduct_cents: int
    return_code: str


@dataclass(frozen=True)
class OppsClaimOutput:
    calc_vers: str
    clm_deduct_cents: int
    outlier_pymt_cents: int
    tot_clm_pymt_cents: int
    tot_clm_chrg_cents: int
    clm_rtn_code: str
    winx_raw: str
    blood_pints_used: int
    blood_deduct_cents: int
    device_credit_cents: int
    lines: tuple[OppsLineOutput, ...]


def parse_opps_output_line(raw: str) -> OppsClaimOutput | None:
    s = raw.rstrip("\r\n")
    if len(s) < 72:
        return None
    rest = s[72:]
    if len(rest) % 46 != 0:
        return None
    try:
        clm_ded = int(s[7:12])
        outl = int(s[12:21])
        tot_pymt = int(s[21:30])
        tot_chrg = int(s[30:39])
        blood_pints = int(s[55:56])
        blood_ded = int(s[56:63])
        dev_cred = int(s[63:72])
        lines: list[OppsLineOutput] = []
        for i in range(0, len(rest), 46):
            ch = rest[i : i + 46]
            lines.append(
                OppsLineOutput(
                    litem_pymt_cents=int(ch[0:9]),
                    litem_reim_cents=int(ch[9:18]),
                    ln_deduct_cents=int(ch[18:23]),
                    adj_coin_cents=int(ch[23:30]),
                    red_coin_cents=int(ch[30:37]),
                    blood_deduct_cents=int(ch[37:44]),
                    return_code=ch[44:46],
                )
            )
    except ValueError:
        return None
    return OppsClaimOutput(
        calc_vers=s[0:7],
        clm_deduct_cents=clm_ded,
        outlier_pymt_cents=outl,
        tot_clm_pymt_cents=tot_pymt,
        tot_clm_chrg_cents=tot_chrg,
        clm_rtn_code=s[39:41],
        winx_raw=s[50:55],
        blood_pints_used=blood_pints,
        blood_deduct_cents=blood_ded,
        device_credit_cents=dev_cred,
        lines=tuple(lines),
    )


def compare_opps_outputs(
    golden_lines: list[str],
    candidate_lines: list[str] | None,
    *,
    build_ok: bool = True,
    runtime_ok: bool = True,
) -> DifferentialResult:
    n = len(golden_lines)
    if not build_ok:
        return DifferentialResult(n, 0, 0, 0, n, 0.0, False, 0.0, 0.0, 0)
    if not runtime_ok or candidate_lines is None:
        return DifferentialResult(n, 0, 0, n, 0, 0.0, False, 0.0, 0.0, 0)

    cand_norm = _normalize_candidate_lines(candidate_lines)
    if len(cand_norm) > n:
        return DifferentialResult(
            n, 0, 0, n, 0, 0.0, False, 0.0, 0.0, 0,
            diffs=[ClaimDiff(0, "runtime_or_rc_error", detail=f"extra output lines: got {len(cand_norm)}, expected {n}")],
        )

    diffs: list[ClaimDiff] = []
    penny_exact = silent_mispricing = runtime_or_rc = 0
    error_cents_list: list[int] = []

    for idx, g_raw in enumerate(golden_lines):
        g = parse_opps_output_line(g_raw)
        c_raw = cand_norm[idx] if idx < len(cand_norm) else ""
        c = parse_opps_output_line(c_raw) if c_raw else None
        if g is None or c is None or len(g.lines) != len(c.lines):
            runtime_or_rc += 1
            diffs.append(ClaimDiff(idx, "runtime_or_rc_error", detail="malformed or missing OPPS output"))
            continue

        rc_match = g.clm_rtn_code == c.clm_rtn_code and all(
            gl.return_code == cl.return_code for gl, cl in zip(g.lines, c.lines)
        )
        if not rc_match:
            runtime_or_rc += 1
            diffs.append(
                ClaimDiff(
                    idx,
                    "runtime_or_rc_error",
                    dollar_error_cents=abs(g.tot_clm_pymt_cents - c.tot_clm_pymt_cents),
                    detail=f"rc mismatch golden={g.clm_rtn_code} cand={c.clm_rtn_code}",
                )
            )
            continue

        line_err = sum(
            abs(gl.litem_pymt_cents - cl.litem_pymt_cents)
            + abs(gl.litem_reim_cents - cl.litem_reim_cents)
            + abs(gl.ln_deduct_cents - cl.ln_deduct_cents)
            + abs(gl.adj_coin_cents - cl.adj_coin_cents)
            + abs(gl.red_coin_cents - cl.red_coin_cents)
            + abs(gl.blood_deduct_cents - cl.blood_deduct_cents)
            for gl, cl in zip(g.lines, c.lines)
        )
        hdr_err = (
            abs(g.clm_deduct_cents - c.clm_deduct_cents)
            + abs(g.outlier_pymt_cents - c.outlier_pymt_cents)
            + abs(g.tot_clm_pymt_cents - c.tot_clm_pymt_cents)
            + abs(g.tot_clm_chrg_cents - c.tot_clm_chrg_cents)
            + abs(g.blood_deduct_cents - c.blood_deduct_cents)
            + abs(g.device_credit_cents - c.device_credit_cents)
        )
        # On processed claims (RC < 50), verify wage index and blood pints used as well
        aux_match = True
        if g.clm_rtn_code < "50":
            aux_match = (g.winx_raw == c.winx_raw) and (g.blood_pints_used == c.blood_pints_used)

        tot_err = hdr_err + line_err
        if tot_err == 0 and aux_match:
            penny_exact += 1
        else:
            silent_mispricing += 1
            err = max(abs(g.tot_clm_pymt_cents - c.tot_clm_pymt_cents), tot_err)
            error_cents_list.append(err)
            diffs.append(
                ClaimDiff(
                    idx,
                    "silent_mispricing",
                    dollar_error_cents=err,
                    detail=f"hdr_err={hdr_err}c line_err={line_err}c winx={c.winx_raw}/{g.winx_raw} bp={c.blood_pints_used}/{g.blood_pints_used}",
                )
            )

    sorted_errs = sorted(error_cents_list)
    p95 = float(sorted_errs[int(0.95 * (len(sorted_errs) - 1))]) if sorted_errs else 0.0
    med = float(statistics.median(sorted_errs)) if sorted_errs else 0.0
    mx = max(sorted_errs) if sorted_errs else 0
    return DifferentialResult(
        total_claims=n,
        penny_exact=penny_exact,
        silent_mispricing=silent_mispricing,
        runtime_or_rc_error=runtime_or_rc,
        compile_or_truncated=0,
        accuracy=(penny_exact / n) if n else 0.0,
        strict_pass=(penny_exact == n and n > 0),
        median_error_cents=med,
        p95_error_cents=p95,
        max_error_cents=mx,
        diffs=diffs,
    )
