#!/usr/bin/env python3
"""Generate deterministic, zero-PHI synthetic Medicare OPPS claims (305 + 61*N bytes).

Produces:
  tasks/cobol/opps/fixtures/visible_claims.txt   (3 representative claims)
  tasks/cobol/opps/fixtures/hidden_claims.txt    (60 edge-case claims covering CY2019-CY2021)
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COBOL_DIR = ROOT / "tasks/cobol/opps/cobol"
FIXTURES_DIR = ROOT / "tasks/cobol/opps/fixtures"


@dataclass
class OppsLine:
    hcpcs: str = "99283"
    apc: str = "05023"  # 5-char OPPS-GRP (leading 0 + 4-char APC)
    hcpcs_apc: str = "05023"
    srvc_ind: str = " S"
    pymt_ind: str = " 1"
    disc_fact: int = 1  # 1=100%, 2=100%/50%, etc. (0 = invalid -> RC 38)
    dr_flag: str = "0"
    pkg_flag: str = "0"
    pymt_adj: str = " 0"
    site_srvc: str = "0"
    units: int = 1
    sub_chrg_cents: int = 50000  # $500.00
    act_flag: str = "0"
    comp_adj: str = "00"
    pymt_adj2: str = "00"
    dos: str = "20210515"
    rvcd: str = "0450"

    def encode(self) -> str:
        oce = (
            f"{self.hcpcs:<5.5}"
            f"{self.apc:>5.5}"
            f"{self.hcpcs_apc:>5.5}"
            f"{self.srvc_ind:>2.2}"
            f"{self.pymt_ind:>2.2}"
            f"{self.disc_fact:01d}"
            f"{self.dr_flag:<1.1}"
            f"{self.pkg_flag:<1.1}"
            f"{self.pymt_adj:>2.2}"
            f"{self.site_srvc:<1.1}"
            f"{self.units:09d}"
            f"{self.sub_chrg_cents:010d}"
            f"{self.act_flag:<1.1}"
            f"{self.comp_adj:>2.2}"
            f"{self.pymt_adj2:>2.2}"
        )
        assert len(oce) == 49, f"Expected 49 bytes for OCE line, got {len(oce)}"
        tail = f"{self.dos:>8.8}{self.rvcd:<4.4}"
        assert len(tail) == 12
        return oce + tail


def encode_psf_header(
    *,
    oscar: str = "010001",
    eff_dt: str = "20200101",
    term_dt: str = "00000000",
    prov_type: str = "00",
    state_code: str = "01",
    qual_ind: str = "1",
    opcost_ratio: int = 350,  # 0.350
    cbsa: str = "35614",
    wi_cbsa: str | None = None,
    pymt_cbsa: str | None = None,
    county: str = "01073",
    spec_wi: int = 0,
    spec_pymt_ind: str = " ",
    reclass: str = " ",
    pma: int = 100000,  # 1.00000 for L-PSF-PYMT-MODEL-ADJ (PIC 9V9(5))
    suppl_wi_ind: str = " ",
    suppl_wi: int = 0,
) -> str:
    wc = cbsa if wi_cbsa is None else wi_cbsa
    pc = cbsa if pymt_cbsa is None else pymt_cbsa
    hdr = (
        f"{'12345678':<8.8}"   # NPI (8)
        f"{'90':<2.2}"         # NPI-FILLER (2)
        f"{oscar:<6.6}"        # PROV-OSCAR (6)
        f"{eff_dt:>8.8}"       # EFFDT (8)
        f"{'20201001':>8.8}"   # FY-BEGIN-DT (8)
        f"{'20201001':>8.8}"   # REPORT-DT (8)
        f"{term_dt:>8.8}"      # TERMDT (8)
        f"{'N':<1.1}"          # WAIVE-IND (1)
        f"{'01112':>5.5}"      # FI-NUM (5)
        f"{prov_type:<2.2}"    # PROV-TYPE (2)
        f"{' ':<1.1}"          # SPCL-LOCATION-IND (1)
        f"{reclass:<1.1}"      # WGIDX-RECLASS (1)
        f"{'    ':<4.4}"       # GEO-MSA (4)
        f"{'    ':<4.4}"       # WI-MSA (4)
        f"{1000:04d}"          # COLA 1.000 (4)
        f"{state_code:>2.2}"   # STATE-CODE (2)
        f"{' ':<1.1}"          # TOPS-INDICATOR (1)
        f"{qual_ind:<1.1}"     # HOSP-QUAL-IND (1)
        f"{' ':<1.1}"          # FILLER (1)
        f"{opcost_ratio:04d}"  # OPCOST-RATIO (4)
        f"{cbsa:>5.5}"         # GEO-CBSA (5)
        f"{wc:>5.5}"           # WI-CBSA (5)
        f"{spec_wi:06d}"       # SPEC-WGIDX (6)
        f"{spec_pymt_ind:<1.1}"# SPEC-PYMT-IND (1)
        f"{0:04d}"             # APC-LINE-CNT = 0000 (4)
        f"{' ':<1.1}"          # ESRD-CHILD-QUAL-IND (1)
        f"{350:04d}"           # DEVICE-CCR (4)
        f"{'0111205':<7.7}"    # CARRIER-LOCAL (7)
        f"{county:>5.5}"       # COUNTY-CODE (5)
        f"{pc:>5.5}"           # PYMT-CBSA (5)
        f"{pma:06d}"           # PYMT-MODEL-ADJ (6)
        f"{'     ':<5.5}"      # MPA (5)
        f"{suppl_wi_ind:<1.1}" # SUPPL-WI-IND (1)
        f"{suppl_wi:06d}"      # SUPPL-WI (6)
        + " " * 22             # FILLER (22)
    )
    assert len(hdr) == 162, f"Expected 162 bytes for PSF header, got {len(hdr)}"
    return hdr


def encode_opps_claim(
    *,
    psf: str,
    from_date: str = "20210515",
    bene_deduct_cents: int = 0,
    blood_pints: int = 0,
    tob: str = "131",
    device_credit_cents: int = 0,
    vc_qu_cents: int = 0,
    lines: list[OppsLine],
) -> str:
    # 10 payer-only value codes (QN, QO, QP, QQ, QR, QS, QT, QU, QV, QW), 9 bytes each
    vcs = ["000000000"] * 10
    if vc_qu_cents > 0:
        vcs[7] = f"{vc_qu_cents:09d}"
    body = (
        psf
        + f"{from_date:>8.8}"
        + f"{bene_deduct_cents:05d}"
        + f"{blood_pints:01d}"
        + f"{tob:<3.3}"
        + f"{device_credit_cents:09d}"
        + "".join(vcs)
        + "0" * 12  # PRIOR-OUTL-TOTAL
        + "0" * 12  # PRIOR-PYMT-TOTAL
        + f"{len(lines):03d}"
        + "".join(ln.encode() for ln in lines)
    )
    assert len(body) == 305 + 61 * len(lines)
    return body


def load_valid_apcs(year_prefix: str = "2021") -> list[tuple[str, str]]:
    """Return list of (5-char APC, 2-char SI) from BASEAPCS with non-DELETED active rates."""
    out = []
    for raw in (COBOL_DIR / "BASEAPCS").read_text(errors="ignore").splitlines():
        parts = raw.strip().split()
        if (
            len(parts) >= 4
            and parts[2].startswith(year_prefix)
            and parts[3].isdigit()
            and int(parts[3]) > 0
            and parts[1] in {"S", "T", "V", "J1", "R", "U"}
        ):
            out.append((parts[0], parts[1].rjust(2)))
    return out


def load_multiyear_cbsas() -> list[str]:
    """Return 5-digit CBSAs valid across CY2019, CY2020, and CY2021."""
    by_yr: dict[str, set[str]] = {"20190101": set(), "20200101": set(), "20210101": set()}
    for raw in (COBOL_DIR / "BASEWNXC").read_text(errors="ignore").splitlines():
        parts = raw.strip().split()
        if len(parts) >= 3 and parts[1] in by_yr and len(parts[0]) == 5 and parts[0].isdigit():
            by_yr[parts[1]].add(parts[0])
    return sorted(by_yr["20190101"] & by_yr["20200101"] & by_yr["20210101"])


def build_claims() -> tuple[list[str], list[str]]:
    rng = random.Random(20261123)
    apcs_2021 = load_valid_apcs("2021")
    apcs_s = [a for a in apcs_2021 if a[1] == " S"]
    apcs_t = [a for a in apcs_2021 if a[1] == " T"]
    apcs_v = [a for a in apcs_2021 if a[1] == " V"]
    apcs_j1 = [a for a in apcs_2021 if a[1] == "J1"]
    apcs_r = [a for a in apcs_2021 if a[1] == " R"]
    cbsas = load_multiyear_cbsas()
    states = ["01", "04", "05", "06", "10", "11", "13", "14"]

    visible = [
        # 1. Simple 2021 SI=' S' single-line outpatient procedure (NY CBSA 35614, state 01)
        encode_opps_claim(
            psf=encode_psf_header(cbsa="35614", state_code="01"),
            from_date="20210515",
            lines=[OppsLine(apc=apcs_s[5][0], hcpcs_apc=apcs_s[5][0], srvc_ind=" S", sub_chrg_cents=80000)],
        ),
        # 2. Multi-line SI=' T' with multiple-procedure discounting + $203.00 deductible
        encode_opps_claim(
            psf=encode_psf_header(cbsa="10540", state_code="10"),
            from_date="20210610",
            bene_deduct_cents=20300,
            lines=[
                OppsLine(apc=apcs_t[10][0], hcpcs_apc=apcs_t[10][0], srvc_ind=" T", disc_fact=1, sub_chrg_cents=150000, dos="20210610"),
                OppsLine(apc=apcs_t[4][0], hcpcs_apc=apcs_t[4][0], srvc_ind=" T", disc_fact=2, units=2, sub_chrg_cents=90000, dos="20210610"),
            ],
        ),
        # 3. High-charge outlier claim (tests A-OUTLIER-PYMT + inpatient coinsurance cap)
        encode_opps_claim(
            psf=encode_psf_header(cbsa="34900", state_code="05", opcost_ratio=450),
            from_date="20210720",
            lines=[OppsLine(apc=apcs_s[10][0], hcpcs_apc=apcs_s[10][0], srvc_ind=" S", sub_chrg_cents=9500000, dos="20210720")],
        ),
    ]

    hidden: list[str] = []

    # 1. Diverse S/T/V/J1 claims across low/mid/high wage CBSAs, quartile boost (<0.8469), & deductibles (16 claims)
    for i in range(16):
        cbsa = ["10180", "10420", "10540", "11460", "35614", "36084", cbsas[i * 7 % len(cbsas)]][i % 7]
        st = states[i % len(states)]
        pool = [apcs_s, apcs_t, apcs_v, apcs_j1][i % 4]
        apc, si = rng.choice(pool)
        dt = rng.choice(["20210201", "20210515", "20210810", "20211101"])
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa=cbsa, state_code=st, qual_ind="1" if i % 4 != 0 else " "),
            from_date=dt,
            bene_deduct_cents=rng.choice([0, 0, 5000, 15000, 20300]),
            lines=[OppsLine(apc=apc, hcpcs_apc=apc, srvc_ind=si, units=rng.choice([1, 1, 2]), sub_chrg_cents=rng.randint(25000, 400000), dos=dt)],
        ))

    # 2. Multi-line claims with APC rank ordering, discount factors (1..6), site-of-service flags ('0','8','A'), & deductibles (12 claims)
    for i in range(12):
        cbsa = rng.choice(cbsas)
        st = states[i % len(states)]
        dt = "20210615"
        n_lines = rng.randint(2, 5)
        lns = []
        for j in range(n_lines):
            apc, si = rng.choice(apcs_t if j < 2 else apcs_s)
            df = 1 if j == 0 else rng.choice([1, 2, 3, 5])
            sos = "8" if (i == 3 and j == 1) else ("A" if (i == 7 and j == 1) else "0")
            paf = "14" if (i == 5 and j == 0) else " 0"
            lns.append(OppsLine(
                apc=apc, hcpcs_apc=apc, srvc_ind=si, disc_fact=df, site_srvc=sos, pymt_adj=paf,
                units=rng.choice([1, 2]), sub_chrg_cents=rng.randint(30000, 350000), dos=dt,
            ))
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa=cbsa, state_code=st, qual_ind="1" if i % 3 != 0 else " "),
            from_date=dt,
            bene_deduct_cents=rng.choice([0, 7500, 20300]),
            lines=lns,
        ))

    # 3. Outlier & high-coinsurance cap claims (8 claims)
    for i in range(8):
        cbsa = rng.choice(cbsas)
        st = states[i % len(states)]
        apc, si = rng.choice(apcs_t if i % 2 == 0 else apcs_s)
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa=cbsa, state_code=st, opcost_ratio=rng.choice([300, 450, 600])),
            from_date="20210901",
            bene_deduct_cents=rng.choice([0, 20300]),
            lines=[OppsLine(apc=apc, hcpcs_apc=apc, srvc_ind=si, sub_chrg_cents=rng.randint(3500000, 15000000), dos="20210901")],
        ))

    # 4. Rural Sole Community Hospital 7.1% add-on, county outmigration, supplemental WI transition, & CY2019/CY2020 dates (8 claims)
    # 4a-4b: True Rural SCH (prov_type='16', rural CBSA '   01' and '   04')
    for st_r, dt_r in [("01", "20210415"), ("04", "20200615")]:
        apc, si = rng.choice(apcs_s)
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa=f"   {st_r}", state_code=st_r, eff_dt="20180101", prov_type="16", qual_ind="1"),
            from_date=dt_r,
            lines=[OppsLine(apc=apc, hcpcs_apc=apc, srvc_ind=si, sub_chrg_cents=180000, dos=dt_r)],
        ))
    # 4c-4d: Outmigration county adjustment (OPPSOUTM county 01003 & 01019, blank wi_cbsa & pymt_cbsa)
    for cnty in ["01003", "01019"]:
        apc, si = rng.choice(apcs_s)
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa="10180", wi_cbsa="     ", pymt_cbsa="     ", state_code="01", county=cnty),
            from_date="20210501",
            lines=[OppsLine(apc=apc, hcpcs_apc=apc, srvc_ind=si, sub_chrg_cents=160000, dos="20210501")],
        ))
    # 4e-4f: Supplemental wage index 5% transition cap (suppl_wi_ind='1', eff_dt in CY2021)
    for swi in [9800, 11000]:
        apc, si = rng.choice(apcs_t)
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa="10420", state_code="01", eff_dt="20210101", suppl_wi_ind="1", suppl_wi=swi),
            from_date="20210701",
            lines=[OppsLine(apc=apc, hcpcs_apc=apc, srvc_ind=si, sub_chrg_cents=200000, dos="20210701")],
        ))
    # 4g-4h: CY2019 & CY2020 historical claims with QIP 2% quality penalty (RC 11)
    for dt_h in ["20190515", "20200615"]:
        apc, si = apcs_s[5]
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa="35614", state_code="01", eff_dt="20180101", qual_ind=" "),
            from_date=dt_h,
            lines=[OppsLine(apc=apc, hcpcs_apc=apc, srvc_ind=si, sub_chrg_cents=180000, dos=dt_h)],
        ))

    # 5. Blood deductible (SI=' R', PAF=' 5', P9021/P9016) & Device credit (PAF='17', VC-QU) (6 claims)
    for bp, units in [(2, 2), (1, 3), (3, 1)]:
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa="35614", state_code="01"),
            from_date="20210520",
            blood_pints=bp,
            lines=[
                OppsLine(
                    hcpcs="P9021", apc=apcs_r[0][0], hcpcs_apc=apcs_r[0][0],
                    srvc_ind=" R", pymt_ind=" 5", pymt_adj=" 5",
                    units=units, sub_chrg_cents=90000, dos="20210520", rvcd="0380",
                ),
            ],
        ))
    for dev_c, qu_c in [(15000, 20000), (30000, 18000), (10000, 10000)]:
        hidden.append(encode_opps_claim(
            psf=encode_psf_header(cbsa="35614", state_code="01"),
            from_date="20210801",
            device_credit_cents=dev_c,
            vc_qu_cents=qu_c,
            lines=[
                OppsLine(
                    apc=apcs_t[10][0], hcpcs_apc=apcs_t[10][0],
                    srvc_ind=" T", pymt_ind=" 1", pymt_adj="17",
                    units=1, sub_chrg_cents=250000, dos="20210801",
                ),
            ],
        ))

    # 6. Claim-level & line-level validation error codes (RC 50, 53, 54, 30, 38, 40, 42, 43, 45, 46) (10 claims)
    c0 = "35614"
    a0, si0 = apcs_s[5]
    # RC 50: invalid CBSA wage index not found
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa="99999", state_code="01"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=si0)]))
    # RC 53: service from date before OPPS start (20070101)
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01", eff_dt="20050101"), from_date="20061231", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=si0, dos="20061231")]))
    # RC 54: service from date outside provider effective/termination dates
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01", eff_dt="20210601", term_dt="20211231"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=si0)]))
    # RC 30: unknown APC
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc="09999", hcpcs_apc="09999", srvc_ind=" S")]))
    # RC 38: invalid discount factor (0 is invalid; 1..9 are valid in CY2021)
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=" S", disc_fact=0)]))
    # RC 40: invalid service indicator
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind="ZZ")]))
    # RC 42: APC = 00000
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc="00000", hcpcs_apc="00000", srvc_ind=" S")]))
    # RC 43: invalid payment indicator
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=" S", pymt_ind=" 2")]))
    # RC 45: invalid packaging flag ('9' is invalid; '0'..'4' are valid)
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=" S", pkg_flag="9")]))
    # RC 46: deny/reject flag != 0 or 3
    hidden.append(encode_opps_claim(psf=encode_psf_header(cbsa=c0, state_code="01"), from_date="20210515", lines=[OppsLine(apc=a0, hcpcs_apc=a0, srvc_ind=" S", dr_flag="1")]))

    assert len(hidden) == 60, f"Expected 60 hidden OPPS claims, got {len(hidden)}"
    return visible, hidden


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    vis, hid = build_claims()
    (FIXTURES_DIR / "visible_claims.txt").write_text("\n".join(vis) + "\n")
    (FIXTURES_DIR / "hidden_claims.txt").write_text("\n".join(hid) + "\n")
    print(f"Wrote {len(vis)} visible and {len(hid)} hidden OPPS claims.")


if __name__ == "__main__":
    main()
