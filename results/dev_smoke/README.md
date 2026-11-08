# Results: dev_smoke

Split `dev` · 20 questions · profile `openai` · git `405c5b73` · frozen: False

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | 8k | 20 | 15.0 [0.0–30.0] | 0.0 | 100.0 | 0.0 | – | – | 7.0 | 398 | 0.0001 | 0.91 |
| B1 | full | 20 | 40.0 [20.0–60.0] | 38.9 | 33.3 | 100.0 | 100.0 | 72.3 | 106,026 | 106,417 | 0.0161 | 10.74 |
| B1t | 8k | 20 | 20.0 [5.0–40.0] | 11.1 | 66.7 | 11.8 | 100.0 | 42.9 | 7,712 | 8,103 | 0.0013 | 3.60 |
| B2 | 8k | 20 | 20.0 [5.0–40.0] | 11.1 | 66.7 | 8.8 | 100.0 | 28.6 | 7,863 | 8,254 | 0.0013 | 2.74 |
| B3 | 8k | 20 | 55.0 [35.0–75.0] | 55.6 | 33.3 | 100.0 | 100.0 | 89.3 | 7,967 | 8,358 | 0.0014 | 3.63 |
| B4 | 8k | 20 | 70.0 [50.0–90.0] | 75.0 | 33.3 | 100.0 | 97.7 | 95.1 | 7,975 | 8,366 | 0.0014 | 2.92 |
| B4P | 8k | 20 | 60.0 [40.0–80.0] | 63.9 | 33.3 | 100.0 | 100.0 | 92.9 | 7,975 | 8,917 | 0.0015 | 3.80 |
| B5 | 8k | 20 | 35.0 [15.0–55.0] | 36.1 | 33.3 | 0.0 | 0.0 | – | 3,326 | 3,717 | 0.0006 | 1.94 |
| B6 | 8k | 20 | 55.0 [35.0–75.0] | 58.3 | 33.3 | 100.0 | 100.0 | 91.3 | 2,474 | 2,865 | 0.0006 | 3.21 |
| L | 8k | 20 | 70.0 [50.0–90.0] | 77.8 | 33.3 | 100.0 | 100.0 | 93.4 | 7,990 | 10,508 | 0.0018 | 6.52 |
| O | full | 20 | 65.0 [45.0–85.0] | 69.4 | 33.3 | 100.0 | 100.0 | 100.0 | 4,966 | 5,357 | 0.0009 | 4.02 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B0 | 8k | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 |
| B1 | full | 100.0 | 66.7 | 0.0 | 0.0 | 66.7 | 0.0 | 33.3 |
| B1t | 8k | 0.0 | 33.3 | 0.0 | 0.0 | 33.3 | 0.0 | 66.7 |
| B2 | 8k | 0.0 | 33.3 | 0.0 | 0.0 | 33.3 | 0.0 | 66.7 |
| B3 | 8k | 100.0 | 100.0 | 0.0 | 33.3 | 100.0 | 0.0 | 33.3 |
| B4 | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 100.0 | 50.0 | 33.3 |
| B4P | 8k | 100.0 | 66.7 | 0.0 | 66.7 | 100.0 | 50.0 | 33.3 |
| B5 | 8k | 33.3 | 33.3 | 0.0 | 33.3 | 66.7 | 50.0 | 33.3 |
| B6 | 8k | 100.0 | 100.0 | 33.3 | 0.0 | 66.7 | 50.0 | 33.3 |
| L | 8k | 100.0 | 100.0 | 33.3 | 33.3 | 100.0 | 100.0 | 33.3 |
| O | full | 100.0 | 100.0 | 0.0 | 66.7 | 100.0 | 50.0 | 33.3 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B0@8k | 20 | 13 | 2 | +55.0 [+25.0, +80.0] | 0.00739 | 0.0571 |
| B1@full | 20 | 6 | 0 | +30.0 [+10.0, +50.0] | 0.0312 | 0.188 |
| B1t@8k | 20 | 11 | 1 | +50.0 [+25.0, +75.0] | 0.00635 | 0.0571 |
| B2@8k | 20 | 11 | 1 | +50.0 [+25.0, +75.0] | 0.00635 | 0.0571 |
| B3@8k | 20 | 3 | 0 | +15.0 [+0.0, +30.0] | 0.25 | 1 |
| B4@8k | 20 | 1 | 1 | +0.0 [-15.0, +15.0] | 1 | 1 |
| B4P@8k | 20 | 3 | 1 | +10.0 [-10.0, +30.0] | 0.625 | 1 |
| B5@8k | 20 | 8 | 1 | +35.0 [+10.0, +60.0] | 0.0391 | 0.195 |
| B6@8k | 20 | 3 | 0 | +15.0 [+0.0, +30.0] | 0.25 | 1 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading/verification: evidence present, claims dropped | 2 | 09ba9854, a89d7624 |
| reading: evidence present, answer wrong | 2 | 09d032c9, 2e6d26dc |
| answered an unanswerable question | 2 | a96c20ee_abs, gpt4_70e84552_abs |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 19 | 73.7 | 82.4 | 86.7 | 92.3 | 90.0 | 0.094 | 0.045 | 0.275 |

![risk-coverage](risk_coverage.png)
