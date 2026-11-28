# Task Contract: CMS OPPS Medicare Pricer (41,918-LOC COBOL → Java 17)

## Objective
Port the CMS Outpatient Prospective Payment System (OPPS) Pricer (`cobol/OPPSCAL.cob` and its copybooks/rate tables in `cobol/`) from COBOL to clean, idiomatic, pure **Java 17**.

Your Java implementation must reproduce the exact financial calculations, APC lookups, wage-index/outmigration adjustments, multiple-procedure discounting, deductible/blood-deductible/coinsurance caps, outlier payments, site-neutrality adjustments, and claim/line return codes of `OPPSCAL.cob` down to the penny (`$0.00` difference).

## Build & CLI Contract
- Build command (offline): `mvn -o package`
- Artifact produced: `target/opps-pricer.jar` with main class `org.legacybench.opps.OppsPricerApp`
- Invocation:
  ```bash
  java -jar target/opps-pricer.jar <input-file> <output-file>
  ```
- Exit code `0` on success.
- Your Java application may load the static reference tables directly from relative `cobol/` (or `/workspace/repo/cobol/` or `/opt/cobol/opps/cobol/`) or embed/bundle them in `src/main/resources/`.
- **No native/COBOL cheating:** Pure Java only (`ProcessBuilder`, `Runtime.exec`, JNI/JNA, or calling `cobc`/external binaries is forbidden).

## Fixed-Width Input Format (One Claim per Line: `305 + 61 * N` Bytes)
Matches `OPPSDRV.cob` and `OPPSCAL.cob` `LINKAGE SECTION` byte-for-byte:
- Bytes 1–162: `L-PROV-SPEC-AREA` header (`L-PSF-APC-LINE-CNT` = `0000`, see `cobol/README`)
- Bytes 163–170: `L-SERVICE-FROM-DATE` (`YYYYMMDD`, 8)
- Bytes 171–175: `BENE-DEDUCT` (`9(3)V99`, 5)
- Byte 176: `BENE-BLOOD-PINTS` (`9(1)`, 1)
- Bytes 177–179: `L-TYPE-OF-BILL` (`X(3)`, 3)
- Bytes 180–188: `L-DEVICE-CREDIT` (`9(7)V99`, 9)
- Bytes 189–278: `L-PAYER-ONLY-VALUE-CODES` (`10 × 9(7)V99` = 90 bytes: `QN..QW`)
- Bytes 279–290: `L-PRIOR-OUTL-TOTAL` (`9(10)V99`, 12)
- Bytes 291–302: `L-PRIOR-PYMT-TOTAL` (`9(10)V99`, 12)
- Bytes 303–305: `OPPS-LINE-CNT` (`9(3)`, `001`..`450`)
- Repeated `OPPS-LINE-CNT` times (**61 bytes** each):
  - Bytes 1–49: `OPPS-OCE-LINE` (`HCPCS` 5, `GRP` 5, `HCPCS-APC` 5, `SRVC-IND` 2, `PYMT-IND` 2, `DISC-FACT` 1, `DR-FLAG` 1, `PKG-FLAG` 1, `PYMT-ADJ` 2, `SITE-SRVC` 1, `UNITS` 9, `SUB-CHRG` `9(8)V99` 10, `ACT-FLAG` 1, `COMP-ADJ` 2, `PYMT-ADJ2` 2)
  - Bytes 50–57: `OPPS-LITEM-DOS` (`YYYYMMDD`, 8)
  - Bytes 58–61: `OPPS-LITEM-RVCD` (`X(4)`, 4)

## Fixed-Width Output Format (One Claim per Line: `72 + 46 * N` Bytes)
Matches `A-ADDITIONAL-VARIABLES` in `OPPSCAL.cob` (with `A-WINX` formatted unsigned `9V9(4)`):
- Bytes 1–7: `A-CALC-VERS` (`X(7)`)
- Bytes 8–12: `A-TOTAL-CLM-DEDUCT` (`9(3)V99`, 5)
- Bytes 13–21: `A-OUTLIER-PYMT` (`9(7)V99`, 9)
- Bytes 22–30: `A-TOT-CLM-PYMT` (`9(7)V99`, 9)
- Bytes 31–39: `A-TOT-CLM-CHRG` (`9(7)V99`, 9)
- Bytes 40–41: `A-CLM-RTN-CODE` (`9(2)`, 2)
- Bytes 42–45: `A-MSA` (`X(4)`, 4)
- Bytes 46–50: `A-CBSA` (`X(5)`, 5)
- Bytes 51–55: `A-WINX` (`9V9(4)`, 5, unsigned)
- Byte 56: `A-BLOOD-PINTS-USED` (`9(1)`, 1)
- Bytes 57–63: `A-BLOOD-DEDUCT-DUE` (`9(5)V99`, 7)
- Bytes 64–72: `A-DEVICE-CREDIT-QD` (`9(7)V99`, 9)
- Repeated `OPPS-LINE-CNT` times (**46 bytes** each):
  - Bytes 1–9: `A-LITEM-PYMT` (`9(7)V99`)
  - Bytes 10–18: `A-LITEM-REIM` (`9(7)V99`)
  - Bytes 19–23: `A-TOTAL-LN-DEDUCT` (`9(3)V99`)
  - Bytes 24–30: `A-ADJ-COIN` (`9(5)V99`)
  - Bytes 31–37: `A-RED-COIN` (`9(5)V99`)
  - Bytes 38–44: `A-BLOOD-LN-DEDUCT` (`9(5)V99`)
  - Bytes 45–46: `A-RETURN-CODE` (`9(2)`)
