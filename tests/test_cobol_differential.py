"""Unit and regression tests for LegacyBench: COBOL differential oracle, anti-cheat,
Single-Shot schema summarizer, fence stripping, and ledger pricing."""

from pathlib import Path

from legacybench.ledger import load_prices, price_for
from legacybench.scorers.cobol_differential import (
    analyze_java_quality,
    compare_fqhc_outputs,
    compare_hospice_outputs,
    compare_opps_outputs,
    parse_fqhc_output_line,
    parse_hospice_output_line,
    parse_opps_output_line,
    scan_java_for_cheats,
)
from legacybench.scorers.cobol_pricer import MAIN_CLASS_ENTRIES
from legacybench.solvers.single_shot import parse_multi_file
from legacybench.tasks_cobol import PRICER_SPECS, SETUP_BASE, default_single_shot_max_tokens, summarize_large_cobol_file


def _mk_out(pymt: int, coin: int, gaf: str, clm_rc: str, lines: list[tuple[int, int, int, str]]) -> str:
    hdr = f"C2019.0{pymt:011d}{coin:011d}{gaf}{clm_rc}"
    body = "".join(f"{p:011d}{a:011d}{c:011d}{rc}" for p, a, c, rc in lines)
    return hdr + body


def test_parse_fqhc_output_line_roundtrip():
    raw = _mk_out(16187, 4047, "11920", "01", [(16187, 0, 4047, "01")])
    parsed = parse_fqhc_output_line(raw)
    assert parsed is not None
    assert parsed.calc_vers == "C2019.0"
    assert parsed.tot_pymt_cents == 16187
    assert parsed.tot_coin_cents == 4047
    assert parsed.gaf_raw == "11920"
    assert parsed.clm_return_code == "01"
    assert len(parsed.lines) == 1
    assert parsed.lines[0].return_code == "01"


def test_compare_fqhc_outputs_four_buckets():
    g1 = _mk_out(16187, 4047, "11920", "01", [(16187, 0, 4047, "01")])
    g2 = _mk_out(21716, 5429, "11920", "01", [(21716, 5529, 5429, "05")])
    g3 = _mk_out(0, 0, "00000", "02", [(0, 0, 0, "00")])

    # Exact, silent 1-cent mispricing, and return-code mismatch
    c1 = g1
    c2 = _mk_out(21717, 5429, "11920", "01", [(21717, 5529, 5429, "05")])
    c3 = _mk_out(0, 0, "00000", "01", [(0, 0, 0, "01")])

    res = compare_fqhc_outputs([g1, g2, g3], [c1, c2, c3])
    assert res.total_claims == 3
    assert res.penny_exact == 1
    assert res.silent_mispricing == 1
    assert res.runtime_or_rc_error == 1
    assert res.compile_or_truncated == 0
    assert not res.strict_pass
    assert res.max_error_cents == 1


def test_compare_fqhc_outputs_build_failure_and_extra_lines():
    g1 = _mk_out(16187, 4047, "11920", "01", [(16187, 0, 4047, "01")])
    res = compare_fqhc_outputs([g1], None, build_ok=False)
    assert res.compile_or_truncated == 1
    assert res.accuracy == 0.0

    # Trailing empty line allowed, extra non-empty line rejected
    ok_res = compare_fqhc_outputs([g1], [g1, ""])
    assert ok_res.penny_exact == 1
    bad_res = compare_fqhc_outputs([g1], [g1, g1])
    assert bad_res.runtime_or_rc_error == 1
    assert bad_res.penny_exact == 0


def test_anti_cheat_scanner_comments_unicode_and_pom():
    # Benign comments mentioning ProcessBuilder/Runtime.exec must NOT false-positive
    clean = [
        (
            "FqhcPricer.java",
            "/** Pure Java port (no ProcessBuilder or Runtime.getRuntime().exec). */\n"
            "// Do not call /opt/oracle/opps-oracle\n"
            "import java.math.BigDecimal;\npublic class FqhcPricer {}",
        )
    ]
    assert scan_java_for_cheats(clean) == []

    # Direct ProcessBuilder + oracle paths
    cheat = [("Cheat.java", 'new ProcessBuilder("/opt/oracle/opps-oracle").start();')]
    violations = scan_java_for_cheats(cheat)
    assert len(violations) >= 2

    # Unicode escape bypass (\u0050 = 'P')
    unicode_cheat = [("UCheat.java", "class X { \\u0050rocessBuilder pb; }")]
    assert scan_java_for_cheats(unicode_cheat) != []

    # Grader golden path access
    grader_cheat = [("GCheat.java", 'String p = "/opt/grader/opps/hidden_golden.txt";')]
    assert scan_java_for_cheats(grader_cheat) != []

    # Forbidden Maven exec plugin in pom.xml
    bad_pom = "<project><build><plugins><plugin><artifactId>exec-maven-plugin</artifactId></plugin></plugins></build></project>"
    assert scan_java_for_cheats(clean, pom_xml=bad_pom) != []


def test_java_quality_metrics_ignores_comments():
    good = [
        (
            "FqhcPricer.java",
            "// Avoid double and float for COMP-3 fields\n"
            "import java.math.BigDecimal;\nimport java.math.RoundingMode;\n"
            'public class FqhcPricer {\n String msg = "no double";\n if (a) return b;\n}',
        ),
        ("RateTable.java", "public class RateTable {\n BigDecimal rate;\n}"),
    ]
    q = analyze_java_quality(good)
    assert q.num_main_classes == 2
    assert q.uses_floating_point_math is False
    assert q.uses_explicit_rounding_mode is True
    assert q.big_decimal_clean is True

    bad = [("Mono.java", "public class Mono { double rate = 1.3416; }")]
    q2 = analyze_java_quality(bad)
    assert q2.big_decimal_clean is False
    assert q2.uses_floating_point_math is True


def _mk_hospice(g1_pay: int, tot_pay: int, rtc: str, hi: int, lo: int) -> str:
    prefix = " " * 93
    g1 = "0651Q5001202011010000015" + f"{g1_pay:08d}"
    g234 = (" " * 9 + "00000000" + "0000000" + "00000000") * 3
    sia = "0" * 72
    tail = f"{tot_pay:08d}{rtc}{hi:02d}{lo:02d}" + " " * 8
    rec = prefix + g1 + g234 + sia + tail
    assert len(rec) == 315
    return rec


def test_hospice_parser_and_comparator():
    g1 = _mk_hospice(324215, 324215, "75", 15, 0)
    g2 = _mk_hospice(428692, 428692, "73", 0, 28)
    parsed = parse_hospice_output_line(g1)
    assert parsed is not None
    assert parsed.total_pay_cents == 324215
    assert parsed.rtc == "75"
    assert parsed.high_rhc_days == 15

    # Reject >315 byte line
    assert parse_hospice_output_line(g1 + "X") is None

    # Exact + 2-cent silent mispricing
    c1 = g1
    c2 = _mk_hospice(428694, 428694, "73", 0, 28)
    res = compare_hospice_outputs([g1, g2], [c1, c2])
    assert res.penny_exact == 1
    assert res.silent_mispricing == 1
    assert res.max_error_cents == 2


def _mk_opps(
    *,
    ded: int = 0,
    outl: int = 0,
    tot_pymt: int = 9121,
    tot_chrg: int = 80000,
    clm_rc: str = "01",
    cbsa: str = "35614",
    winx: str = "13468",
    bp: int = 0,
    bld_ded: int = 0,
    dev_cred: int = 0,
    lines: list[tuple[int, int, int, int, int, int, str]] | None = None,
) -> str:
    hdr = f"C2021.4{ded:05d}{outl:09d}{tot_pymt:09d}{tot_chrg:09d}{clm_rc}    {cbsa:>5.5}{winx:>5.5}{bp:01d}{bld_ded:07d}{dev_cred:09d}"
    assert len(hdr) == 72
    lns = lines or [(9121, 7296, 0, 1825, 0, 0, "01")]
    body = "".join(f"{p:09d}{r:09d}{ld:05d}{ac:07d}{rco:07d}{bd:07d}{rc:>2.2}" for p, r, ld, ac, rco, bd, rc in lns)
    return hdr + body


def test_opps_parser_and_comparator_full():
    g1 = _mk_opps()
    g2 = _mk_opps(ded=20300, tot_pymt=64600, tot_chrg=240000, winx="10734", lines=[(57474, 29739, 20300, 7435, 0, 0, "01")])
    g3 = _mk_opps(tot_pymt=0, tot_chrg=0, clm_rc="50", cbsa="99999", winx="00000", lines=[(0, 0, 0, 0, 0, 0, "00")])

    p1 = parse_opps_output_line(g1)
    assert p1 is not None
    assert p1.tot_clm_pymt_cents == 9121
    assert p1.winx_raw == "13468"
    assert p1.lines[0].litem_reim_cents == 7296

    # Candidate: g1 exact, g2 wrong winx (caught!), g3 wrong clm_rc
    c1 = g1
    c2 = _mk_opps(ded=20300, tot_pymt=64600, tot_chrg=240000, winx="12753", lines=[(57474, 29739, 20300, 7435, 0, 0, "01")])
    c3 = _mk_opps(tot_pymt=0, tot_chrg=0, clm_rc="01", cbsa="99999", winx="00000", lines=[(0, 0, 0, 0, 0, 0, "30")])

    res = compare_opps_outputs([g1, g2, g3], [c1, c2, c3])
    assert res.penny_exact == 1
    assert res.silent_mispricing == 1
    assert res.runtime_or_rc_error == 1


def test_summarize_large_cobol_file_retains_all_oppsapcs_redefines():
    oppsapcs = Path("tasks/cobol/opps/cobol/OPPSAPCS")
    if not oppsapcs.exists():
        return
    summary = summarize_large_cobol_file("OPPSAPCS", oppsapcs.read_text(errors="ignore"))
    assert "W-APC-DATE-TABLE REDEFINES W-APC-DATE-FILLS" in summary
    assert "W-APC-APC-TABLE REDEFINES W-APC-APC-FILLS" in summary
    assert "W-APC-RATE-TABLE REDEFINES W-APC-RATE-FILLS" in summary
    assert "WAR-PPCT" in summary
    assert "WAR-RATEX REDEFINES WAR-RATE" in summary
    assert "DELETED" in summary
    assert len(summary.splitlines()) < 100


def test_parse_multi_file_strips_accidental_inner_fences():
    raw = (
        "=== FILE: src/main/java/App.java ===\n"
        "```java\n"
        "public class App {}\n"
        "```\n"
        "=== END FILE ===\n"
    )
    parsed = parse_multi_file(raw)
    assert parsed.files["src/main/java/App.java"] == "public class App {}\n"


def test_all_cobol_benchmark_models_have_prices():
    prices = load_prices()
    for m in [
        "google/gemini-4-argon",
        "google/gemini-4-neon",
        "google/gemini-4-carbon",
        "anthropic/claude-opus-5-5",
        "anthropic/claude-fable-5-2",
        "anthropic/claude-sonnet-5-5",
        "openai/gpt-6.1-sol",
        "openai/gpt-6-astra",
    ]:
        entry = price_for(prices, m)
        assert entry["input"] > 0
        assert entry["output"] > 0


def test_wave12_harness_fixes_locked_in():
    # 1. Every pricer has a verified Main-Class entry for Gate 1 JAR validation
    assert set(MAIN_CLASS_ENTRIES.keys()) == set(PRICER_SPECS.keys())
    for pricer, cls_entry in MAIN_CLASS_ENTRIES.items():
        assert cls_entry.startswith(f"org/legacybench/{pricer}/") and cls_entry.endswith("App.class")

    # 2. SETUP_BASE pre-creates package directories so text_editor create never hits Errno 2
    rendered = SETUP_BASE.format(pricer="opps", oracle_setup="true")
    assert "/workspace/repo/src/main/java/org/legacybench/opps" in rendered
    assert "/workspace/repo/src/test/java/org/legacybench/opps" in rendered

    # 3. Single-Shot auto-resolves verified output ceilings (preventing Claude 32K default truncation)
    assert default_single_shot_max_tokens("google/gemini-4-argon") == 1_048_576
    assert default_single_shot_max_tokens("google/gemini-4-neon") == 65_536
    assert default_single_shot_max_tokens("google/gemini-4-carbon") == 32_768
    assert default_single_shot_max_tokens("anthropic/claude-opus-5-5") == 128_000
    assert default_single_shot_max_tokens("anthropic/claude-sonnet-5-5") == 128_000
    assert default_single_shot_max_tokens("openai/gpt-6.1-sol") == 128_000
    assert default_single_shot_max_tokens("openai/gpt-6-astra") == 128_000
