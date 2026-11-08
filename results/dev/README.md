# Results: dev

Split `dev` · 50 questions · profile `openai` · git `dd896ceb` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L | 8k | 50 | 72.0 [60.0–84.0] | 74.4 | 33.3 | 100.0 | 100.0 | 93.1 | 7,974 | 9,495 | 0.0016 | 4.80 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| L | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 85.7 | 69.2 | 33.3 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|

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
| L | 49 | 73.5 | 75.0 | 79.5 | 79.4 | 87.5 | 0.129 | 0.041 | 0.269 |

![risk-coverage](risk_coverage.png)
