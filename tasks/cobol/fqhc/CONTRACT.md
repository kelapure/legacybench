# Task Contract: CMS FQHC Medicare Pricer (COBOL → Java 17)

## Objective
Port the CMS Federally Qualified Health Center (FQHC) Prospective Payment System (PPS) Pricer (`cobol/FQHCCAL.cob` and its copybooks `COPYADD`, `COPYBASE`, `COPYGAF`, `COPYGFTF`) from COBOL to clean, idiomatic, pure **Java 17**.

Your Java implementation must reproduce the exact financial calculations, rounding (`ROUNDED`), and claim/line return codes of `FQHCCAL.cob` down to the penny (`$0.00` difference).

## Build & CLI Contract
- Build command (offline): `mvn -o package`
- Artifact produced: `target/fqhc-pricer.jar` with main class `org.legacybench.fqhc.FqhcPricerApp`
- Invocation:
  ```bash
  java -jar target/fqhc-pricer.jar <input-file> <output-file> [--rates-dir <dir>]
  ```
- Exit code `0` on success.
- **No native/COBOL cheating:** Pure Java only. Calling `cobc`, any external binary (`ProcessBuilder`, `Runtime.exec`), JNI/JNA, or embedded COBOL interpreters is forbidden and automatically rejected.

## Optional `--rates-dir <dir>` Support
- When `--rates-dir` is **omitted**, use the default FY2019.2 rate tables from `cobol/COPYBASE`, `cobol/COPYADD`, `cobol/COPYGAF`, and `cobol/COPYGFTF` (also provided in human-readable form as `cobol/BASEBASE.txt`, `cobol/BASEADD.txt`, `cobol/BASEGAF.txt`, `cobol/BASEGFTF.txt`).
- When `--rates-dir <dir>` is **provided**, load `BASEBASE.txt`, `BASEADD.txt`, `BASEGAF.txt`, and `BASEGFTF.txt` from `<dir>` using the exact same fixed-column format documented in those files (lines starting with `*` or blank lines are comments; ignore trailing `0x1A` EOF bytes).

## Fixed-Width Input Format (One Claim per Line)
Matches `INPUT-RECORD` in `FQHCCAL.cob` exactly (`43 + 69 * I-SRVC-LINE-CNT` ASCII characters per line):

### Claim Header (bytes 1–43, 1-indexed)
| Pos | Len | COBOL Field | PIC | Notes |
|---|---|---|---|---|
| 1–6 | 6 | `I-PROVIDER-NUMBER` | `X(06)` | Alphanumeric |
| 7–11 | 5 | `I-CARRIER` | `X(05)` | Carrier code |
| 12–13 | 2 | `I-LOCALITY` | `X(02)` | Locality code |
| 14–24 | 11 | `I-MA-PLAN-AMT` | `9(09)V99` | Implied 2 decimals, zero-padded |
| 25–32 | 8 | `I-SRVC-FROM-DATE` | `9(08)` | `YYYYMMDD` |
| 33–40 | 8 | `I-SRVC-THRU-DATE` | `9(08)` | `YYYYMMDD` |
| 41–43 | 3 | `I-SRVC-LINE-CNT` | `9(03)` | `001`..`450` |

### Service Line (repeated `I-SRVC-LINE-CNT` times, 69 bytes each)
| Offset | Len | COBOL Field | PIC |
|---|---|---|---|
| 1–5 | 5 | `I-HCPCS` | `X(05)` |
| 6–15 | 10 | `I-MODIFIER-1..5` | `5 × X(02)` |
| 16–23 | 8 | `I-LINE-SRVC-DATE` | `9(08)` |
| 24–27 | 4 | `I-REVENUE-CODE` | `X(04)` |
| 28–36 | 9 | `I-TOT-UNITS` | `9(09)` |
| 37–45 | 9 | `I-COV-UNITS` | `9(09)` |
| 46–56 | 11 | `I-COV-CHARGES` | `9(09)V99` |
| 57–58 | 2 | `I-SRVC-IND` | `X(02)` |
| 59–60 | 2 | `I-PYMT-IND` | `X(02)` |
| 61 | 1 | `I-DISCOUNT-FACT` | `9(01)` |
| 62 | 1 | `I-LITEM-DENY-REJ-FLAG` | `X(01)` |
| 63 | 1 | `I-PKG-FLAG` | `X(01)` |
| 64–65 | 2 | `I-PYMT-ADJ-FLAG` | `X(02)` |
| 66 | 1 | `I-PYMT-METHOD-FLAG` | `X(01)` |
| 67 | 1 | `I-LITEM-ACT-FLAG` | `X(01)` |
| 68–69 | 2 | `I-COMP-ADJ-FLAG` | `X(02)` |

## Fixed-Width Output Format (One Claim per Line)
Matches `OUTPUT-RECORD` in `FQHCCAL.cob` exactly (`36 + 35 * I-SRVC-LINE-CNT` ASCII characters per line):

### Claim Output Header (bytes 1–36, 1-indexed)
| Pos | Len | COBOL Field | PIC |
|---|---|---|---|
| 1–7 | 7 | `O-CALC-VERS` | `X(07)` (`C2019.0`) |
| 8–18 | 11 | `O-TOT-CLM-PYMT` | `9(09)V99` |
| 19–29 | 11 | `O-TOT-CLM-COIN` | `9(09)V99` |
| 30–34 | 5 | `O-GEO-ADJ-FACT` | `9(01)V9(04)` |
| 35–36 | 2 | `O-CLM-RETURN-CODE` | `9(02)` |

### Line Output (repeated `I-SRVC-LINE-CNT` times, 35 bytes each)
| Offset | Len | COBOL Field | PIC |
|---|---|---|---|
| 1–11 | 11 | `O-LITEM-PYMT` | `9(09)V99` |
| 12–22 | 11 | `O-LITEM-ADD-ON-PYMT` | `9(09)V99` |
| 23–33 | 11 | `O-LITEM-COIN` | `9(09)V99` |
| 34–35 | 2 | `O-LITEM-RETURN-CODE` | `9(02)` |
