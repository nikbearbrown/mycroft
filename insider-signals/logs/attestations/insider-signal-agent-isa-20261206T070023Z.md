# Attestation — insider-signal-agent, run isa-20261206T070023Z

> **Self-attestation** by the domain owner during development (G6 reviewer: Gomathy S.). External review pending.
> This record attests to the review packet of run `isa-20261206T070023Z` only.
> It is not a claim that the signals have value. No return has been read and the Rule 14 backtest has not run.

## Attestation
- Recipe: insider-signal-agent v0.1.0
- By: Gomathy S. · 2026-12-07
- Run: `isa-20261206T070023Z`
- Packet: `reports/review_packet_isa-20261206T070023Z.md`, SHA-256 `a9b1a1cdc88e595dd528a1e7a1d01f3e28ae800890aa3573f578abe768618afc`
- Sample: 5 STRONG clusters drawn at random from the 518 by Claude (seed `1345668390440083216`): C00562, C00994, C02659, C02794, C03913. Of these, C02794 (Xerox Holdings Corp, CIK 1770450, signal date 2025-05-27, score 14, 4 insiders) was checked in full by hand on sec.gov: all four member filings, plus the score and the label. The table lists only that check.

### Tested
| Ran | Saw | Expected |
|---|---|---|
| Opened `0000950170-25-077397` on sec.gov (https://www.sec.gov/Archives/edgar/data/1770450/000095017025077397/) | Issuer Xerox Holdings Corp (CIK 1770450); owner CIK 0001930249, officer, title CFO; code P, acquired; traded 2025-05-23, filed 2025-05-27; `aff10b5One` false; 10,000 × $4.41 ≈ $44,100 | Member of C02794 as listed in the packet: owner 0001930249, filed 2025-05-27; an open-market purchase not under a 10b5-1 plan |
| Opened `0000950170-25-077399` on sec.gov (https://www.sec.gov/Archives/edgar/data/1770450/000095017025077399/) | Owner CIK 0001741602, director; code P; traded 2025-05-23, filed 2025-05-27; `aff10b5One` false; 25,000 × $4.43 ≈ $110,750 | As listed in the packet: owner 0001741602, filed 2025-05-27; code P; not a plan buy |
| Opened `0000950170-25-077406` on sec.gov (https://www.sec.gov/Archives/edgar/data/1770450/000095017025077406/) | Owner CIK 0001407036, director and officer, title CEO; code P; traded 2025-05-23, filed 2025-05-27; `aff10b5One` false; 22,300 × $4.48 ≈ $99,904 | As listed in the packet: owner 0001407036, filed 2025-05-27; code P; not a plan buy |
| Opened `0000950170-25-077411` on sec.gov (https://www.sec.gov/Archives/edgar/data/1770450/000095017025077411/) | Owner CIK 0001283118, director and officer, title President and COO; code P; traded 2025-05-23, filed 2025-05-27; `aff10b5One` false; 25,000 × $4.38 ≈ $109,500 | As listed in the packet: owner 0001283118, filed 2025-05-27; code P; not a plan buy |
| Compared the four owner CIKs | All four distinct | 4 distinct insiders, as in the packet |
| Recomputed the score by hand under Rule 13 (role weight × size factor, highest weight wins) | CFO 3 × 1 + director 2 × 2 + CEO 3 × 1 + director (COO title is not CEO/CFO) 2 × 2 = 14 | Score 14, as in the packet |
| Checked the STRONG conditions of Rule 13 by hand | Score 14 ≥ T_strong 12; 4 insiders including a CEO and a CFO; no plan or unknown 10b5-1 buy | Label STRONG, as in the packet; "CEO/CFO yes"; 0 plan/unknown buys |
| **Deliberate break attempt:** with no record in `logs/attestations/`, ran `python langgraph_pipeline.py --resume isa-20261206T070023Z --checkpoint-db <byte-identical copy of logs/checkpoints/agent.sqlite>` (run by Claude at the reviewer's request, on a copy because a refused resume ends the run; output shown to the reviewer) | Exit 2; `agent: NOT attested; no report. no attestation record at insider-signal-agent-isa-20261206T070023Z.md`; no `reports/signal_report_*` written; SHA-256 of the real checkpoint (`ece8e333…a0d4`), run log (`1744917a…30f26`) and packet (`a9b1a1cd…618afc`) unchanged | The gate refuses and no report is written |

### Did not test
- Only one break attempt was made: a resume with no record. Not tried: a record that exists but is malformed (wrong run id, no self-attestation statement, empty Did not test), and the refusal on the real checkpoint (it was run on a copy).
- The other 4 sampled STRONG clusters (C00562, C00994, C02659, C03913), the remaining 513 STRONG clusters, and all 3,823 WATCH clusters.
- SKIP buys (23,303): none were sampled to see whether a skip was wrong.
- Counts, skip rates and T_strong (12) were not recomputed. They rest on the packet's gate checks (10 of 10 PASS) and on G4.
- Scores and labels of any cluster other than C02794 were not recomputed.
- Filing-link resolution beyond the four links opened here. This rests on the G5 sample (25 of 25 resolve, seed `12227732368492747101`).
- Insider names, roles and purchase values for any filing outside C02794 (the packet lists owner CIKs only).
- Returns: none read. The Rule 14 backtest has not run. Nothing here says whether STRONG or WATCH clusters beat the market.
- Price exposure before the backtest: see Deviations disclosed (one buy's entry and exit prices printed; no return computed).
- Survivorship: 8,808 buys have no price data, likely including delisted companies. This can bias later results upward.
- Symbol reuse: 32 symbols are used by more than one issuer (729 buys). Rule 9 does not catch all reuse.
- T_strong is set from scores over the whole study period, including clusters after a given signal date (look-ahead in the threshold).
- Model research notes: none (`--no-llm`); AI notes are out of scope for v1.
- The signal report itself: it is written only after this record exists, so it has not been read.
- External review: not done; pending.

### Broke during testing, fixed
- Nothing broke in the checks listed above.

### Deviations disclosed
- **Price exposure before the Rule 14 backtest (2026-12-07).** While cross-checking filing `0000950170-25-077397` against `data/verified/enriched_buys.csv`, Claude's lookup printed that row's entry price and its 21-day and 63-day exit prices, because the column filter was too narrow. This was one buy of 78,495. No return field was printed and no return was computed. It was disclosed to the reviewer straight away. Later lookups printed named columns only, with no price fields.
