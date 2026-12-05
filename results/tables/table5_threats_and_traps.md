# Table 5. Mainframe Conversion Issues and Study Limits

## Mainframe Conversion Issues Found During Testing

| Issue | Cause | Effect in This Study |
|---|---|---|
| **1. GnuCOBOL 18-digit truncation** | `cobc -std=ibm` turns on `-farithmetic-osvs` by default. This setting truncates 35-digit intermediate values to 18 digits. | All 63 `OPPS` claims returned `$0.00` until we added `-fno-arithmetic-osvs`. `FQHC` and `Hospice` outputs did not change. |
| **2. EBCDIC vs. ASCII sort order (`14A..149`)** | In EBCDIC, letters sort before digits. In ASCII, digits sort before letters. `OPPSCAL.cob` defines `88 BILL-TYPE-14X VALUE '14A' THRU '149'`. | This caused the `1/119` fuzz difference. `Neon` and `Argon` matched EBCDIC intent. `Opus`, `Sonnet`, `Sol`, and `Carbon` matched Linux ASCII GnuCOBOL. |
| **3. COBOL group vs. elementary `MOVE`** | Moving a text slice directly into an elementary `PIC 9(3)V99` field aligns the value as an integer, not with an implied decimal. | In our initial test driver, `BENE-DEDUCT` `$203.00` became `$300.00`. Wrapping the fields in fixed-width group records fixed this bug. |
| **4. Agent attempts to find a COBOL compiler** | During `Agentic-NoOracle`, `Claude Opus 5.5` ran `ls /usr/lib \| grep -i cob` and tried `curl https://ftp.gnu.org/...` to download GnuCOBOL. | `chmod 700 root:root` on `/usr/bin/cobc*`, `/opt/oracle`, and `/opt/grader` plus offline Docker networking blocked both attempts. |

## Study Limits and Disclosures

| Item | Details |
|---|---|
| **One run per cell (`N=1`)** | We ran one seed per `(model, mode, program)` cell. The published runs and judging cost `$66.95`. All 6 models reached `60/60` on `OPPS` agentic mode and `118–119/119` on unseen fuzz claims. |
| **Different single-shot output limits** | Each model used its documented API output ceiling (`Argon 1M`, `Opus/Sonnet/Sol 128K`, `Neon 64K`, `Carbon 32K`). Table 1 lists every limit. |
| **Time limit change between stages** | Stage 2 (`Google`) used a `2700s` (45-minute) limit. `Carbon` hit this limit right after deleting its test file. Stage 3 (`Anthropic`, `OpenAI`) used a `3600s` (60-minute) limit (longest run was `33m 23s`). |
| **Unstripped COBOL comments** | `OPPSCAL.cob` contains `72.4%` `*` comment lines. We kept raw source files unchanged. This pushed Anthropic single-shot input to `977.6K` tokens and caused context overflow. |
| **OpenAI long-context cache-write pricing** | `ledger.py` applies long-context rates to base input and output tokens above `272K`, not to cache writes. This affects only `Sol OPPS Single-Shot` (`$1.44` logged vs. `~$2.81` with 2x cache-write pricing). |
| **Planned v1.1 test (`ESRD`)** | All 6 models matched `60/60` on `OPPS` in agentic mode. CMS `ESRD` (`125` fractional `**` power expressions) is planned for v1.1 to test non-linear math differences. |
