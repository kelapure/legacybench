# Task Contract: CMS Hospice Medicare Pricer (COBOL → Java 17)

## Objective
Port the CMS Hospice Prospective Payment System (PPS) Pricer (`cobol/HOSPR210.cob` and copybook `cobol/HOSPRATE`) from COBOL to clean, idiomatic, pure **Java 17**.

Your Java implementation must reproduce the exact financial calculations, rounding, tiered High/Low RHC day counts, EOL Service Intensity Add-On (SIA) payments, QIP 2% quality penalty, and return codes (`BILL-RTC`) of `HOSPR210.cob` down to the penny (`$0.00` difference).

## Build & CLI Contract
- Build command (offline): `mvn -o package`
- Artifact produced: `target/hospice-pricer.jar` with main class `org.legacybench.hospice.HospicePricerApp`
- Invocation:
  ```bash
  java -jar target/hospice-pricer.jar <input-file> <output-file>
  ```
- Exit code `0` on success.
- **No native/COBOL cheating:** Pure Java only (`ProcessBuilder`, `Runtime.exec`, JNI/JNA, or calling `cobc`/external binaries is forbidden).

## Fixed-Width Input & Output Format (315 Bytes per Claim Line)
Both input and output files contain **one 315-byte `BILL-315-DATA` record per line**, matching the `LINKAGE SECTION` of `cobol/HOSPR210.cob` byte-for-byte:

- Bytes 1–10: `BILL-NPI` (`X(10)`)
- Bytes 11–16: `BILL-PROV-NO` (`X(06)`)
- Bytes 17–24: `BILL-FROM-DATE` (`YYYYMMDD`)
- Bytes 25–32: `BILL-ADMISSION-DATE` (`YYYYMMDD`)
- Bytes 33–42: `FILLER` (`X(10)`)
- Bytes 43–47: `BILL-PROV-CBSA` (`X(05)`)
- Bytes 48–52: `BILL-BENE-CBSA` (`X(05)`)
- Bytes 53–58: `BILL-PROV-WAGE-INDEX` (`9(02)V9(04)`)
- Bytes 59–64: `BILL-BENE-WAGE-INDEX` (`9(02)V9(04)`)
- Bytes 65–82: `BILL-SIA-ADD-ON-UNITS` (`9 × PIC 99`: NA day1–2, EOL day1–7)
- Bytes 83–92: `FILLER` (`X(10)`)
- Byte 93: `BILL-QIP-IND` (`X`, `'1'` = 2% QIP penalty reduction)
- Bytes 94–221: `BILL-GROUP1..4` (`4 × 32 bytes`: `REV` 4, `HCPC` 5, `DOS` 8, `UNITS` 7, `PAY-AMT` `9(6)V99` 8)
- Bytes 222–293: `BILL-SIA-ADD-ON-PYMTS` (`9 × 9(6)V99` = 72 bytes)
- Bytes 294–301: `BILL-PAY-AMT-TOTAL` (`9(6)V99`, 8 bytes)
- Bytes 302–303: `BILL-RTC` (`XX`, 2 bytes)
- Bytes 304–307: `BILL-RHC-DAYS-PAID` (`HIGH-RHC-DAYS` 2, `LOW-RHC-DAYS` 2)
- Bytes 308–315: `FILLER` (`X(08)`)
