# Cost model

Written by `scripts/cost_model.py` from stored runs; see its docstring for the sources. Reader prices per million tokens in/out: gpt-4o-mini $0.15/$0.60, gpt-4o $2.50/$10.00.

## Reading, per question

| Test | System | Tokens in | Tokens out | Model calls | Answered with no model call | $ per 1,000 questions, gpt-4o-mini | $ per 1,000, gpt-4o |
|---|---|---|---|---|---|---|---|
| stress fresh2 (84) | Hybrid retrieval | 8,773 | 186 | 1.00 | 0% | $1.43 | $23.79 |
| stress fresh2 (84) | Ledger | 9,642 | 218 | 2.36 | 0% | $1.58 | $26.29 |
| stress fresh2 (84) | Ledger Sleeps | 5,120 | 100 | 1.25 | 48% | $0.83 | $13.80 |
| stress fresh2 (84) | LS-recall | 3,547 | 70 | 1.23 | 48% | $0.57 | $9.57 |
| FactConsolidation (100) | Hybrid retrieval | 9,641 | 190 | 1.00 | 0% | $1.56 | $26.01 |
| FactConsolidation (100) | Ledger | 12,023 | 201 | 2.81 | 0% | $1.92 | $32.07 |
| FactConsolidation (100) | Ledger Sleeps | 6,334 | 103 | 1.47 | 45% | $1.01 | $16.86 |
| FactConsolidation (100) | LS-recall | 6,520 | 104 | 1.58 | 45% | $1.04 | $17.34 |

## Writing and sleeping

- Extraction at ingest (gpt-4o-mini, 7,093 LongMemEval sessions): 3,809 tokens in and 1,169 out per session, $0.0013 per session, of which output is 55%; $0.0598 for a 47-session history.
- Sleep (no model call): median 40 s, at most 148 s over 300 held-out 115k-token histories; $0.0010 per median sleep at $0.0892/hour.

## When the sleep pays for itself

Questions per sleep at which the reader tokens Ledger Sleeps saves cover the CPU cost of one median sleep.

| Test | Against | gpt-4o-mini reader | gpt-4o reader |
|---|---|---|---|
| stress fresh2 (84) | Ledger | 1.3 | 0.1 |
| stress fresh2 (84) | Hybrid retrieval | 1.7 | 0.1 |
| FactConsolidation (100) | Ledger | 1.1 | 0.1 |
| FactConsolidation (100) | Hybrid retrieval | 1.8 | 0.1 |

## A month per user (assumed usage, gpt-4o-mini, fresh2 reading costs)

| User | Sessions | Memory questions | Sleeps | Hybrid retrieval | Ledger | Ledger Sleeps |
|---|---|---|---|---|---|---|
| light | 8 | 10 | 8 | $0.014 | $0.026 | $0.026 |
| regular | 30 | 60 | 30 | $0.086 | $0.13 | $0.12 |
| heavy | 60 | 300 | 30 | $0.43 | $0.55 | $0.35 |
