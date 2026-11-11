# Results: changes_dev

Split `dev` · 50 questions · profile `openai` · git `75cd602e` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 50 | 68.0 [54.0–80.0] | 71.0 | 33.3 | 98.9 | 99.0 | 97.2 | 7,970 | 8,360 | 0.0014 | 0.11 |
| L | 8k | 50 | 72.0 [60.0–84.0] | 74.4 | 33.3 | 100.0 | 100.0 | 93.1 | 7,974 | 9,495 | 0.0016 | 0.15 |
| L+flag | 8k | 50 | 72.0 [60.0–84.0] | 74.4 | 33.3 | 100.0 | 100.0 | 93.1 | 7,974 | 9,484 | 0.0016 | 0.15 |
| L+assist | 8k | 50 | 72.0 [60.0–84.0] | 74.4 | 33.3 | 100.0 | 100.0 | 93.1 | 7,974 | 9,520 | 0.0016 | 0.17 |
| L+dates | 8k | 50 | 74.0 [62.0–86.0] | 75.7 | 33.3 | 100.0 | 100.0 | 92.1 | 8,025 | 9,692 | 0.0016 | 11.81 |
| L+all3 | 8k | 50 | 76.0 [64.0–88.0] | 77.1 | 33.3 | 100.0 | 100.0 | 92.1 | 8,027 | 9,562 | 0.0016 | 0.14 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 100.0 | 100.0 | 33.3 | 75.0 | 71.4 | 46.2 | 33.3 |
| L | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 85.7 | 69.2 | 33.3 |
| L+flag | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 85.7 | 69.2 | 33.3 |
| L+assist | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 85.7 | 69.2 | 33.3 |
| L+dates | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 85.7 | 76.9 | 33.3 |
| L+all3 | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 85.7 | 76.9 | 33.3 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B4@8k | 50 | 5 | 3 | +4.0 [-6.0, +16.0] | 0.727 | 1 |
| L+flag@8k | 50 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L+assist@8k | 50 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L+dates@8k | 50 | 1 | 2 | -2.0 [-10.0, +4.0] | 1 | 1 |
| L+all3@8k | 50 | 0 | 2 | -4.0 [-10.0, +0.0] | 0.5 | 1 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 10 | 09ba9854, 09d032c9, 0db4c65d, 2e6d26dc, 618f13b2, 982b5123, d01c6aa8, d682f1a2, e831120c, gpt4_98f46fc6 |
| reading/verification: evidence present, claims dropped | 2 | a89d7624, gpt4_a56e767c |
| answered an unanswerable question | 2 | a96c20ee_abs, gpt4_70e84552_abs |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 49 | 73.5 | 77.3 | 74.4 | 76.5 | 79.2 | 0.249 | 0.041 | 0.273 |
| L+flag | 49 | 73.5 | 77.3 | 74.4 | 76.5 | 79.2 | 0.252 | 0.041 | 0.261 |
| L+assist | 49 | 73.5 | 77.3 | 74.4 | 76.5 | 79.2 | 0.243 | 0.041 | 0.274 |
| L+dates | 48 | 77.1 | 79.1 | 78.9 | 79.4 | 87.5 | 0.125 | 0.031 | 0.231 |
| L+all3 | 49 | 77.6 | 79.5 | 79.5 | 79.4 | 87.5 | 0.136 | 0.030 | 0.221 |

![risk-coverage](risk_coverage.png)
