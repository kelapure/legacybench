#!/usr/bin/env python3
"""Generate deterministic, zero-PHI synthetic Medicare Hospice claims (315-byte BILL-315-DATA).

Produces:
  tasks/cobol/hospice/fixtures/visible_claims.txt   (3 representative claims)
  tasks/cobol/hospice/fixtures/hidden_claims.txt    (60 edge-case claims covering FY2016-FY2021)
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = ROOT / "tasks/cobol/hospice/fixtures"


@dataclass
class CareGroup:
    rev: str = "    "
    hcpc: str = "     "
    dos: str = "00000000"
    units: int = 0
    pay_cents: int = 0

    def encode(self) -> str:
        s = f"{self.rev:<4.4}{self.hcpc:<5.5}{self.dos:>8.8}{self.units:07d}{self.pay_cents:08d}"
        assert len(s) == 32
        return s


def encode_hospice_claim(
    *,
    npi: str = "1234567890",
    prov_no: str = "101500",
    from_date: str = "20201101",
    adm_date: str = "20201101",
    prov_cbsa: str = "35614",
    bene_cbsa: str = "35614",
    prov_wi: int = 13215,   # 1.3215 (9(2)V9(4) -> 013215)
    bene_wi: int = 13215,
    sia_units: tuple[int, ...] = (0, 0, 0, 0, 0, 0, 0, 0, 0),
    qip_ind: str = " ",
    groups: list[CareGroup] | None = None,
) -> str:
    gs = list(groups or [])
    while len(gs) < 4:
        gs.append(CareGroup())
    assert len(sia_units) == 9
    sia_str = "".join(f"{u:02d}" for u in sia_units)
    rec = (
        f"{npi:<10.10}"
        f"{prov_no:<6.6}"
        f"{from_date:>8.8}"
        f"{adm_date:>8.8}"
        + " " * 10
        + f"{prov_cbsa:<5.5}"
        + f"{bene_cbsa:<5.5}"
        + f"{prov_wi:06d}"
        + f"{bene_wi:06d}"
        + sia_str
        + " " * 10
        + f"{qip_ind:<1.1}"
        + "".join(g.encode() for g in gs[:4])
        + "0" * 72   # BILL-SIA-ADD-ON-PYMTS (9 x 8)
        + "0" * 8    # BILL-PAY-AMT-TOTAL
        + "  "       # BILL-RTC
        + "0000"     # BILL-RHC-DAYS-PAID (2+2)
        + " " * 8    # FILLER
    )
    assert len(rec) == 315, f"Expected 315 bytes, got {len(rec)}"
    return rec


def build_visible_claims() -> list[str]:
    return [
        # 1. FY2021 High RHC (days 1-15, RC 75)
        encode_hospice_claim(
            prov_no="101501", from_date="20201101", adm_date="20201101",
            prov_wi=11234, bene_wi=11234,
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos="20201101", units=15)],
        ),
        # 2. FY2021 Low RHC (admitted >60 days prior, RC 73) with QIP penalty
        encode_hospice_claim(
            prov_no="101502", from_date="20210201", adm_date="20201015",
            prov_wi=9876, bene_wi=9876, qip_ind="1",
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos="20210201", units=28)],
        ),
        # 3. FY2021 High RHC + EOL SIA add-on units (RC 77)
        encode_hospice_claim(
            prov_no="101503", from_date="20210301", adm_date="20210220",
            prov_wi=12500, bene_wi=12500,
            sia_units=(0, 0, 8, 12, 16, 16, 4, 0, 0),
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos="20210301", units=10)],
        ),
    ]


def build_hidden_claims() -> list[str]:
    rng = random.Random(20261122)
    claims: list[str] = []

    # 1. Multi-year RHC High (FY2016..FY2021) with normal & QIP penalty (12 claims)
    fy_dates = [
        ("20160201", "20160201"), ("20161115", "20161110"), ("20170601", "20170520"),
        ("20171001", "20171001"), ("20180401", "20180320"), ("20181001", "20181001"),
        ("20190515", "20190501"), ("20191001", "20191001"), ("20200301", "20200225"),
        ("20201001", "20201001"), ("20210115", "20210101"), ("20210901", "20210820"),
    ]
    for i, (fdt, adt) in enumerate(fy_dates):
        wi = rng.randint(7800, 16500)
        claims.append(encode_hospice_claim(
            prov_no=f"20{i:04d}", from_date=fdt, adm_date=adt,
            prov_wi=wi, bene_wi=wi, qip_ind="1" if i % 3 == 0 else " ",
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos=fdt, units=rng.randint(5, 30))],
        ))

    # 2. High/Low RHC straddling Day 60 boundary (exact day-count arithmetic!) (10 claims)
    boundary_cases = [
        ("20201201", "20201005", 10),  # 57 days prior -> 4 high, 6 low
        ("20201201", "20201002", 15),  # 60 days prior -> 1 high, 14 low
        ("20201201", "20201001", 15),  # 61 days prior -> 0 high, 15 low (RC 73)
        ("20210301", "20210110", 20),  # 50 days prior -> 10 high, 10 low
        ("20210301", "20210101", 31),  # 59 days prior -> 1 high, 30 low
        ("20200301", "20200105", 15),  # Leap year 2020 (Feb has 29 days!)
        ("20210301", "20201201", 25),  # Pure Low RHC (>90 days)
        ("20191215", "20191020", 12),  # FY2020 boundary
        ("20181215", "20181020", 12),  # FY2019 boundary
        ("20210501", "20210315", 20),  # 47 days prior -> 13 high, 7 low
    ]
    for i, (fdt, adt, u) in enumerate(boundary_cases):
        wi = rng.randint(8500, 14500)
        claims.append(encode_hospice_claim(
            prov_no=f"21{i:04d}", from_date=fdt, adm_date=adt,
            prov_wi=wi, bene_wi=wi, qip_ind="1" if i % 4 == 0 else " ",
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos=fdt, units=u)],
        ))

    # 3. EOL Service Intensity Add-On (SIA) with High RHC (RC 77) & Low RHC (RC 74) (12 claims)
    for i in range(12):
        is_low = i >= 6
        fdt = "20210401" if i % 2 == 0 else "20201115"
        adt = "20200801" if is_low else fdt
        wi = rng.randint(8200, 15800)
        sia = tuple(0 if j < 2 else rng.choice([0, 4, 8, 12, 16]) for j in range(9))
        if sum(sia[2:]) == 0:
            sia = (0, 0, 8, 12, 0, 0, 0, 0, 0)
        claims.append(encode_hospice_claim(
            prov_no=f"22{i:04d}", from_date=fdt, adm_date=adt,
            prov_wi=wi, bene_wi=wi, qip_ind="1" if i % 3 == 0 else " ",
            sia_units=sia,
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos=fdt, units=rng.randint(7, 20))],
        ))

    # 4. Continuous Home Care (0652), Inpatient Respite (0655), General Inpatient (0656) (14 claims)
    for i in range(14):
        fdt = rng.choice(["20190601", "20201101", "20210515"])
        pwi = rng.randint(8500, 15500)
        bwi = rng.randint(8500, 15500)
        if i < 5:
            # CHC: units in hours or 15-min increments (>=8)
            gs = [CareGroup(rev="0651", hcpc="Q5001", dos=fdt, units=10),
                  CareGroup(rev="0652", hcpc="Q5001", dos=fdt, units=rng.choice([8, 12, 16, 24, 32]))]
        elif i < 10:
            # IRC (0655) & GIC (0656)
            gs = [CareGroup(rev="0651", hcpc="Q5001", dos=fdt, units=12),
                  CareGroup(rev="0652", hcpc="Q5001", dos=fdt, units=0),
                  CareGroup(rev="0655", hcpc="Q5004", dos=fdt, units=rng.randint(1, 5)),
                  CareGroup(rev="0656", hcpc="Q5006", dos=fdt, units=rng.randint(1, 7))]
        else:
            # Pure GIC / IRC without RHC
            gs = [CareGroup(rev="0651", hcpc="Q5001", dos=fdt, units=0),
                  CareGroup(rev="0652", hcpc="Q5001", dos=fdt, units=0),
                  CareGroup(rev="0655", hcpc="Q5004", dos=fdt, units=3 if i % 2 == 0 else 0),
                  CareGroup(rev="0656", hcpc="Q5006", dos=fdt, units=4 if i % 2 == 1 else 0)]
        claims.append(encode_hospice_claim(
            prov_no=f"23{i:04d}", from_date=fdt, adm_date=fdt,
            prov_wi=pwi, bene_wi=bwi, qip_ind="1" if i % 2 == 0 else " ",
            groups=gs,
        ))

    # 5. Distinct provider vs beneficiary wage index + extreme rounding precision (6 claims)
    for i, (pwi, bwi) in enumerate([
        (10001, 13333), (11111, 9999), (14999, 8001),
        (12345, 16789), (7505, 12505), (19999, 10005),
    ]):
        claims.append(encode_hospice_claim(
            prov_no=f"24{i:04d}", from_date="20210601", adm_date="20210520",
            prov_wi=pwi, bene_wi=bwi,
            sia_units=(0, 0, 7, 11, 13, 0, 0, 0, 0),
            groups=[
                CareGroup(rev="0651", hcpc="Q5001", dos="20210601", units=17),
                CareGroup(rev="0652", hcpc="Q5001", dos="20210601", units=19),
                CareGroup(rev="0655", hcpc="Q5004", dos="20210601", units=3),
                CareGroup(rev="0656", hcpc="Q5006", dos="20210601", units=5),
            ],
        ))

    # 6. Error return codes: RC 10 (all zero units) & RC 20 (CHC units < 8) (6 claims)
    for i in range(3):
        claims.append(encode_hospice_claim(
            prov_no=f"25{i:04d}", from_date="20210101", adm_date="20210101",
            prov_wi=10000, bene_wi=10000,
            groups=[CareGroup(rev="0651", hcpc="Q5001", dos="20210101", units=0)],
        ))
    for i, bad_u in enumerate([1, 4, 7]):
        claims.append(encode_hospice_claim(
            prov_no=f"26{i:04d}", from_date="20210101", adm_date="20210101",
            prov_wi=10000, bene_wi=10000,
            groups=[
                CareGroup(rev="0651", hcpc="Q5001", dos="20210101", units=5),
                CareGroup(rev="0652", hcpc="Q5001", dos="20210101", units=bad_u),
            ],
        ))

    assert len(claims) == 60, f"Expected 60 hidden hospice claims, got {len(claims)}"
    return claims


def main() -> None:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    vis = build_visible_claims()
    hid = build_hidden_claims()
    (FIXTURES_DIR / "visible_claims.txt").write_text("\n".join(vis) + "\n")
    (FIXTURES_DIR / "hidden_claims.txt").write_text("\n".join(hid) + "\n")
    print(f"Wrote {len(vis)} visible and {len(hid)} hidden Hospice claims.")


if __name__ == "__main__":
    main()
