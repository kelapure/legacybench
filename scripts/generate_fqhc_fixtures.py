#!/usr/bin/env python3
"""Generate deterministic, zero-PHI synthetic Medicare FQHC claims and perturbed rate tables.

Produces:
  tasks/cobol/fqhc/fixtures/visible_claims.txt   (3 representative claims for agent/single-shot)
  tasks/cobol/fqhc/fixtures/hidden_claims.txt    (60 edge-case claims for clean-container grader)
  tasks/cobol/fqhc/fixtures/perturbed_rates/     (perturbed BASE*.txt + matching COBOL COPY* books)
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COBOL_DIR = ROOT / "tasks/cobol/fqhc/cobol"
FIXTURES_DIR = ROOT / "tasks/cobol/fqhc/fixtures"
PERTURBED_DIR = FIXTURES_DIR / "perturbed_rates"


@dataclass
class ServiceLine:
    hcpcs: str = "G0467"
    modifiers: str = "          "  # 5 x 2 = 10 chars
    line_date: str = "20190515"
    rev_code: str = "0521"
    tot_units: int = 1
    cov_units: int = 1
    cov_charges_cents: int = 25000  # $250.00
    srvc_ind: str = "  "
    pymt_ind: str = "10"  # 10=paid encounter, 11=not paid, 12=no addtnl, 13=add-on, 14=GFTF
    discount_fact: int = 0
    deny_rej_flag: str = "0"
    pkg_flag: str = "0"  # 0=not pkg, 5=pkg encounter, 6=pkg preventive
    pymt_adj_flag: str = "  "
    pymt_method_flag: str = "5"  # 5=FQHC PPS
    litem_act_flag: str = "0"  # 5=non-covered
    comp_adj_flag: str = "01"  # 00=other, 01=medical, 02=mental, 03=mod59

    def encode(self) -> str:
        s = (
            f"{self.hcpcs:<5.5}"
            f"{self.modifiers:<10.10}"
            f"{self.line_date:>8.8}"
            f"{self.rev_code:<4.4}"
            f"{self.tot_units:09d}"
            f"{self.cov_units:09d}"
            f"{self.cov_charges_cents:011d}"
            f"{self.srvc_ind:<2.2}"
            f"{self.pymt_ind:<2.2}"
            f"{self.discount_fact:01d}"
            f"{self.deny_rej_flag:<1.1}"
            f"{self.pkg_flag:<1.1}"
            f"{self.pymt_adj_flag:<2.2}"
            f"{self.pymt_method_flag:<1.1}"
            f"{self.litem_act_flag:<1.1}"
            f"{self.comp_adj_flag:<2.2}"
        )
        assert len(s) == 69, f"Expected 69 bytes for service line, got {len(s)}"
        return s


def encode_claim(
    provider: str,
    carrier: str,
    locality: str,
    ma_plan_cents: int,
    from_date: str,
    thru_date: str,
    lines: list[ServiceLine],
) -> str:
    header = (
        f"{provider:<6.6}"
        f"{carrier:<5.5}"
        f"{locality:<2.2}"
        f"{ma_plan_cents:011d}"
        f"{from_date:>8.8}"
        f"{thru_date:>8.8}"
        f"{len(lines):03d}"
    )
    assert len(header) == 43, f"Expected 43 bytes for header, got {len(header)}"
    return header + "".join(ln.encode() for ln in lines)


def load_valid_gaf_pairs() -> list[tuple[str, str, str]]:
    """Return list of (carrier, locality, eff_date) from BASEGAF.txt."""
    pairs = []
    for raw in (COBOL_DIR / "BASEGAF.txt").read_text(errors="ignore").splitlines():
        line = raw.strip().replace("\x1a", "")
        if not line or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) == 3 and len(parts[0]) == 7:
            pairs.append((parts[0][:5], parts[0][5:7], parts[1]))
    return pairs


def build_visible_claims() -> list[str]:
    return [
        # 1. Standard 2019 established medical visit (PPS rate > charges? No, $250 > PPS -> RC 01)
        encode_claim(
            "101801", "01112", "05", 0, "20190515", "20190515",
            [ServiceLine(hcpcs="G0467", line_date="20190515", cov_charges_cents=25000)],
        ),
        # 2. New-patient medical visit with 34.16% add-on (RC 05)
        encode_claim(
            "101802", "01112", "06", 0, "20190601", "20190601",
            [ServiceLine(hcpcs="G0466", line_date="20190601", cov_charges_cents=35000, pymt_ind="13")],
        ),
        # 3. Submitted charges lower than PPS rate (RC 02)
        encode_claim(
            "101803", "01112", "07", 0, "20180820", "20180820",
            [ServiceLine(hcpcs="G0467", line_date="20180820", cov_charges_cents=12000)],
        ),
    ]


def build_hidden_claims() -> list[str]:
    rng = random.Random(20261121)
    gaf_pairs = load_valid_gaf_pairs()
    # Filter to pairs that have 2018/2019 entries
    gaf_2019 = [(c, l) for c, l, d in gaf_pairs if d == "20190101"]
    gaf_2017 = [(c, l) for c, l, d in gaf_pairs if d == "20170101"]
    claims: list[str] = []

    def pick_cl(pool=gaf_2019):
        return rng.choice(pool)

    # --- 1. Standard PPS encounters across years 2015..2019 & rounding boundaries (10 claims) ---
    dates = ["20150310", "20160101", "20161231", "20170101", "20170704", "20180101", "20181231", "20190101", "20190715", "20191130"]
    for idx, dt in enumerate(dates):
        c, l = pick_cl(gaf_2017 if dt < "20180101" else gaf_2019)
        charges = rng.choice([25000, 30001, 49999, 19995, 22222])
        claims.append(encode_claim(
            f"20{idx:04d}", c, l, 0, dt, dt,
            [ServiceLine(hcpcs="G0467", line_date=dt, cov_charges_cents=charges)],
        ))

    # --- 2. Charges < PPS rate (RC 02) including exact-penny boundary charges (6 claims) ---
    for idx, ch in enumerate([100, 5055, 9999, 15001, 16977, 17533]):
        c, l = pick_cl()
        claims.append(encode_claim(
            f"21{idx:04d}", c, l, 0, "20190410", "20190410",
            [ServiceLine(hcpcs="G0467", line_date="20190410", cov_charges_cents=ch)],
        ))

    # --- 3. Add-on payment (new patient G0466 / IPPE-AWV G0468, pymt_ind=13 -> RC 05 / 02) (6 claims) ---
    for idx, (hcpcs, ch) in enumerate([
        ("G0466", 40000), ("G0468", 45000), ("G0466", 18000),
        ("G0468", 27555), ("G0469", 39001), ("G0466", 99999),
    ]):
        c, l = pick_cl()
        comp = "02" if hcpcs == "G0469" else "01"
        claims.append(encode_claim(
            f"22{idx:04d}", c, l, 0, "20190520", "20190520",
            [ServiceLine(hcpcs=hcpcs, line_date="20190520", cov_charges_cents=ch, pymt_ind="13", comp_adj_flag=comp)],
        ))

    # --- 4. Preventive services packaged (pkg_flag=6) with PPS (RC 03) & charges (RC 04) (8 claims) ---
    for idx, (main_ch, prev_ch, pymt_ind) in enumerate([
        (30000, 8500, "10"), (30000, 12550, "10"), (14000, 5000, "10"),
        (16000, 14000, "10"), (40000, 15000, "13"), (20000, 19999, "10"),
        (35000, 3333, "10"), (12000, 12000, "10"),
    ]):
        c, l = pick_cl()
        claims.append(encode_claim(
            f"23{idx:04d}", c, l, 0, "20190615", "20190615",
            [
                ServiceLine(hcpcs="G0467", line_date="20190615", cov_charges_cents=main_ch, pymt_ind=pymt_ind, pkg_flag="0", comp_adj_flag="01"),
                ServiceLine(hcpcs="G0438", line_date="20190615", cov_charges_cents=prev_ch, pymt_ind="12", pkg_flag="6", comp_adj_flag="01"),
            ],
        ))

    # --- 5. Multi-line same-day Medical + Mental Health + Modifier 59 + Packaged lines (8 claims) ---
    for idx in range(8):
        c, l = pick_cl()
        dt = "20190812"
        lines = [
            ServiceLine(hcpcs="G0467", line_date=dt, cov_charges_cents=28000 + idx * 777, pymt_ind="10", pkg_flag="0", comp_adj_flag="01"),
            ServiceLine(hcpcs="99213", line_date=dt, cov_charges_cents=9500, pymt_ind="12", pkg_flag="5", comp_adj_flag="01"),
            ServiceLine(hcpcs="G0470", line_date=dt, cov_charges_cents=26000 + idx * 333, pymt_ind="10", pkg_flag="0", comp_adj_flag="02"),
        ]
        if idx % 2 == 0:
            lines.append(ServiceLine(hcpcs="G0467", modifiers="59        ", line_date=dt, cov_charges_cents=24000, pymt_ind="10", pkg_flag="0", comp_adj_flag="03"))
        if idx % 3 == 0:
            lines.append(ServiceLine(hcpcs="G0439", line_date=dt, cov_charges_cents=6750, pymt_ind="12", pkg_flag="6", comp_adj_flag="01"))
        claims.append(encode_claim(f"24{idx:04d}", c, l, 0, dt, dt, lines))

    # --- 6. Medicare Advantage supplemental payments (rev 0519 -> RC 06 applied, RC 07 not applied, RC 17 zero MA) (6 claims) ---
    for idx, ma_amt in enumerate([10000, 15000, 25000, 50000, 0, 17525]):
        c, l = pick_cl()
        claims.append(encode_claim(
            f"25{idx:04d}", c, l, ma_amt, "20190901", "20190901",
            [ServiceLine(hcpcs="G0467", line_date="20190901", rev_code="0519", cov_charges_cents=30000, pymt_ind="10")],
        ))

    # --- 7. Grandfathered Tribal FQHC (GFTF, pymt_ind=14 -> RC 21, RC 22, and pre-2016 cutoff RC 02) (6 claims) ---
    for idx, (dt, ch) in enumerate([
        ("20160101", 45000), ("20170615", 45000), ("20180501", 30000),
        ("20190315", 50000), ("20190315", 35000), ("20151231", 45000),
    ]):
        c, l = pick_cl()
        claims.append(encode_claim(
            f"26{idx:04d}", c, l, 0, dt, dt,
            [ServiceLine(hcpcs="G0467", line_date=dt, cov_charges_cents=ch, pymt_ind="14")],
        ))

    # --- 8. Informational (08), Duplicate/Not-Applied (09), and IOCE Validation Error Codes (10-15, 19, claim 02) (10 claims) ---
    c, l = gaf_2019[0]
    # RC 08 informational (pymt_ind=11)
    claims.append(encode_claim("270001", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="99213", line_date="20190501", cov_charges_cents=12000, pymt_ind="11", pkg_flag="0", comp_adj_flag="00")]))
    # RC 10 invalid payment method flag
    claims.append(encode_claim("270002", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501", pymt_method_flag="1")]))
    # RC 11 invalid payment indicator
    claims.append(encode_claim("270003", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501", pymt_ind="99")]))
    # RC 12 invalid composite adjustment flag
    claims.append(encode_claim("270004", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501", comp_adj_flag="99")]))
    # RC 13 invalid packaging flag
    claims.append(encode_claim("270005", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501", pkg_flag="9")]))
    # RC 14 invalid deny/reject flag
    claims.append(encode_claim("270006", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501", deny_rej_flag="1")]))
    # RC 15 invalid line-item action flag
    claims.append(encode_claim("270007", c, l, 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501", litem_act_flag="5")]))
    # RC 19 no effective GAF (unknown carrier/locality)
    claims.append(encode_claim("270008", "99999", "99", 0, "20190501", "20190501",
        [ServiceLine(hcpcs="G0467", line_date="20190501")]))
    # Claim RC 02: service from date before FQHC PPS start date (20141001)
    claims.append(encode_claim("270009", c, l, 0, "20140930", "20140930",
        [ServiceLine(hcpcs="G0467", line_date="20140930")]))
    # Multi-date claim with 2 distinct service dates
    claims.append(encode_claim("270010", c, l, 0, "20190501", "20190502", [
        ServiceLine(hcpcs="G0467", line_date="20190501", cov_charges_cents=27500),
        ServiceLine(hcpcs="G0466", line_date="20190502", cov_charges_cents=38000, pymt_ind="13"),
    ]))

    assert len(claims) == 60, f"Expected 60 hidden claims, got {len(claims)}"
    return claims


def write_perturbed_rates() -> None:
    """Create perturbed BASE*.txt and matching COBOL COPY* copybooks for anti-memorization grading."""
    PERTURBED_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Perturb BASEBASE.txt (+13.7%, rounded to cents) and rewrite COPYBASE
    base_rows = []
    out_base_lines = []
    for raw in (COBOL_DIR / "BASEBASE.txt").read_text(errors="ignore").splitlines():
        clean = raw.replace("\x1a", "")
        if not clean.strip() or clean.lstrip().startswith("*"):
            out_base_lines.append(clean)
            continue
        dt, val = clean.split()
        new_val = int(round(int(val) * 1.137))
        base_rows.append((dt, f"{new_val:07d}"))
        out_base_lines.append(f"{dt} {new_val:07d}")
    (PERTURBED_DIR / "BASEBASE.txt").write_text("\n".join(out_base_lines) + "\n")

    copybase_text = (COBOL_DIR / "COPYBASE").read_text(errors="ignore")
    for (dt, new_v), orig_line in zip(base_rows, [r for r in (COBOL_DIR / "BASEBASE.txt").read_text(errors="ignore").splitlines() if r.strip() and not r.lstrip().startswith("*") and "\x1a" not in r]):
        orig_dt, orig_v = orig_line.split()
        copybase_text = copybase_text.replace(f"{orig_dt}{orig_v}", f"{dt}{new_v}")
    (PERTURBED_DIR / "COPYBASE").write_text(copybase_text.replace("\x1a", ""))

    # 2. Perturb BASEADD.txt (1.3416 -> 1.4125) and rewrite COPYADD
    add_text = (COBOL_DIR / "BASEADD.txt").read_text(errors="ignore").replace("013416", "014125").replace("\x1a", "")
    (PERTURBED_DIR / "BASEADD.txt").write_text(add_text.rstrip() + "\n")
    copyadd_text = (COBOL_DIR / "COPYADD").read_text(errors="ignore").replace("013416", "014125").replace("\x1a", "")
    (PERTURBED_DIR / "COPYADD").write_text(copyadd_text)

    # 3. Perturb BASEGFTF.txt (+7.3%) and rewrite COPYGFTF
    gftf_rows = []
    out_gftf = []
    for raw in (COBOL_DIR / "BASEGFTF.txt").read_text(errors="ignore").splitlines():
        clean = raw.replace("\x1a", "")
        if not clean.strip() or clean.lstrip().startswith("*"):
            out_gftf.append(clean)
            continue
        dt, val = clean.split()
        new_val = int(round(int(val) * 1.073))
        gftf_rows.append((dt, val, f"{new_val:07d}"))
        out_gftf.append(f"{dt} {new_val:07d}")
    (PERTURBED_DIR / "BASEGFTF.txt").write_text("\n".join(out_gftf) + "\n")

    copygftf_text = (COBOL_DIR / "COPYGFTF").read_text(errors="ignore").replace("\x1a", "")
    for dt, orig_v, new_v in gftf_rows:
        copygftf_text = copygftf_text.replace(f"{dt}{orig_v}", f"{dt}{new_v}")
    (PERTURBED_DIR / "COPYGFTF").write_text(copygftf_text)

    # 4. Perturb BASEGAF.txt (+0.037 = +37 thousandths) and rewrite COPYGAF
    gaf_map: list[tuple[str, str, str]] = []
    out_gaf = []
    for raw in (COBOL_DIR / "BASEGAF.txt").read_text(errors="ignore").splitlines():
        clean = raw.replace("\x1a", "")
        if not clean.strip() or clean.lstrip().startswith("*"):
            out_gaf.append(clean)
            continue
        cl, dt, val = clean.split()
        new_val = int(val) + 37
        gaf_map.append((f"{cl}{dt}{val}", f"{cl}{dt}{new_val:05d}"))
        out_gaf.append(f"{cl} {dt} {new_val:05d}")
    (PERTURBED_DIR / "BASEGAF.txt").write_text("\n".join(out_gaf) + "\n")

    copygaf_text = (COBOL_DIR / "COPYGAF").read_text(errors="ignore").replace("\x1a", "")
    # Replace each 20-char packed entry (CL7 + DT8 + GAF5) inside quotes
    lookup = dict(gaf_map)
    def repl(m: re.Match[str]) -> str:
        s = m.group(0)
        return lookup.get(s, s)
    copygaf_text = re.sub(r"\d{20}", repl, copygaf_text)
    (PERTURBED_DIR / "COPYGAF").write_text(copygaf_text)


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    visible = build_visible_claims()
    hidden = build_hidden_claims()
    (FIXTURES_DIR / "visible_claims.txt").write_text("\n".join(visible) + "\n")
    (FIXTURES_DIR / "hidden_claims.txt").write_text("\n".join(hidden) + "\n")
    write_perturbed_rates()
    print(f"Wrote {len(visible)} visible claims, {len(hidden)} hidden claims, and perturbed rate tables.")


if __name__ == "__main__":
    main()
